import json
import sys
from datetime import date, timedelta

import httpx
import pytest
import respx
import yaml

from freetier_radar import scout
from freetier_radar.discovery import Evidence, Hit, fetch_page_texts
from freetier_radar.models import (SOURCE_RECHECK_DAYS, WATCH_RECHECK_DAYS, Entry, Source,
                                   Watched, load_registry, save_registry)
from freetier_radar.scout import (
    FALLBACK_OPENROUTER_MODEL, OPENROUTER_BASE_URL, OVH_BASE_URL, Deadline, LLMClient, _ask,
    RETIREMENT_PAGE_CHARS, apply_new, apply_retirements, apply_updates, extract_yaml_block,
    pick_openrouter_model,
    published_model_ids, run_scout, supersede_proposals,
)

TODAY = date(2026, 7, 19)

BASE = {
    "name": "X", "category": "api-free-tier", "url": "https://x.ai",
    "offering": "old offering", "limits": "old limits",
    # Verified today: the scout runs straight after the probes, so a live entry
    # is one the same run has just re-verified.
    "first_seen": date(2026, 1, 1), "last_verified": TODAY,
    "probe": {"type": "page-keywords", "endpoint": "https://x.ai", "keywords": ["x-mini-2", "free"]},
}


def make(**kw) -> Entry:
    d = {**BASE, "id": kw.pop("id", "x"), **kw}
    return Entry.model_validate(d)


def proposal(id: str = "new1", url: str = "https://n.ai") -> dict:
    return {
        "id": id, "name": "New", "category": "trial", "url": url, "offering": "trial",
        "free_part": "unnamed", "border": {"left_out": [], "source": url},
        "probe": {"type": "page-keywords", "endpoint": url, "keywords": ["n-flash-1", "free"]},
    }


class StubLLM:
    def __init__(self, replies: dict[str, str]):
        self.replies = replies
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        for key, reply in self.replies.items():
            if key in prompt:
                return reply
        return "```yaml\n{}\n```"


def test_extract_yaml_block():
    assert extract_yaml_block("blah\n```yaml\na: 1\n```\nend") == "a: 1\n"
    assert extract_yaml_block("a: 1") == "a: 1"


def test_apply_updates_only_editable():
    entries = [make()]
    applied, rejected = apply_updates(
        entries, [{"id": "x", "limits": "new limits", "id_hack": "y", "name": "Hacked"}])
    assert applied == ["x"] and rejected == []
    assert entries[0].limits == "new limits"
    assert entries[0].name == "X"
    assert entries[0].id == "x"


def test_apply_updates_reads_a_null_as_unchanged():
    """A model says "leave the probe alone" as `probe: null`, so a null reads as
    unchanged, never as "erase the probe"."""
    entries = [make()]
    applied, rejected = apply_updates(entries, [{"id": "x", "probe": None, "limits": "new limits"}])
    assert applied == ["x"] and rejected == []
    assert entries[0].probe.endpoint == "https://x.ai"
    assert entries[0].limits == "new limits"


def test_apply_updates_with_nothing_to_change_is_a_no_op():
    entries = [make()]
    assert apply_updates(entries, [{"id": "x", "probe": None}]) == ([], [])
    assert entries[0].limits == "old limits"


def test_apply_updates_rejects_an_invalid_update_instead_of_raising():
    """A rejected update names the field and pydantic's reason: the PR body is
    what a human reads, and an exception type alone says nothing there."""
    entries = [make()]
    applied, rejected = apply_updates(entries, [{"id": "x", "probe": {"type": "telepathy"}}])
    assert applied == []
    assert rejected == ["x: invalid update to probe — probe.type: Input should be "
                        "'api-models' or 'page-keywords'; probe.endpoint: Field required"]
    assert entries[0].probe.endpoint == "https://x.ai"  # left as it was


@pytest.mark.parametrize("replacement", ["x-mini-3", "x-mini-4"])
def test_an_update_may_only_use_the_exact_reviewed_replacement(replacement):
    """A family carrying `superseded_by` is one a human already said to replace,
    and replacing it is what the stale-models flag on such a row asks for."""
    entries = [make(models=[{"family": "x-mini-2", "superseded_by": "x-mini-3"}])]
    applied, rejected = apply_updates(
        entries, [{"id": "x", "models": [{"family": replacement}]}])
    if replacement == "x-mini-3":
        assert applied == ["x"] and rejected == []
        assert [m.family for m in entries[0].models] == [replacement]
    else:
        assert applied == []
        assert rejected == ["x: withdrawing x-mini-2 needs review of every free access mode"]
        assert [m.family for m in entries[0].models] == ["x-mini-2"]


def test_apply_updates_verifies_the_corrected_entry_and_not_the_old_one():
    seen = []
    entries = [make()]
    applied, rejected = apply_updates(
        entries, [{"id": "x", "limits": "new limits"}],
        verifier=lambda e: seen.append(e.limits),  # append returns None: verified
    )
    assert applied == ["x"] and rejected == []
    assert seen == ["new limits"]
    assert entries[0].limits == "new limits"


@pytest.mark.parametrize("keep_model_clause", [False, True])
@respx.mock
def test_scout_must_keep_the_free_model_clause_when_repairing_a_probe(keep_model_clause):
    clause = "The Free plan includes X Mini 2 for coding."
    generic = "Free agent requests within the included usage allowance."
    entry = make(free_part="models", models=[{"family": "x-mini-2"}],
                 probe={**BASE["probe"], "keywords": [clause]})
    entries = [entry]
    keywords = [clause, generic] if keep_model_clause else [generic]
    html = f"<p>{generic}</p><p>Premium models: X Mini 2.</p>"
    if keep_model_clause:
        html += f"<p>{clause}</p>"
    respx.get(entry.probe.endpoint).respond(200, html=html)

    with httpx.Client() as client:
        applied, rejected = apply_updates(
            entries, [{"id": entry.id, "probe": {"keywords": keywords}}],
            verifier=lambda candidate: scout.probe_check_sync(candidate, client),
        )

    if keep_model_clause:
        assert applied == [entry.id] and not rejected
        assert entries[0].probe.keywords == keywords
    else:
        assert not applied and entries == [entry]
        assert "free-model evidence" in rejected[0]


@respx.mock
def test_scout_keeps_the_reviewed_prose_model_source():
    entry = make(free_part="models", models=[{"family": "x-mini-2"}],
                 probe={**BASE["probe"], "endpoint": "https://x.ai/pricing",
                        "model_name_source": "https://x.ai/models"})
    offer = respx.get(entry.probe.endpoint).respond(200, text=" ".join(entry.probe.keywords))
    names = respx.get(entry.probe.model_name_source).respond(200, text="The coding model is X Mini 2.")
    entries = [entry]
    with httpx.Client() as client:
        applied, rejected = apply_updates(
            entries, [{"id": entry.id, "limits": "Keep the reviewed offer."}],
            verifier=lambda candidate: scout.probe_check_sync(candidate, client),
        )
    assert applied == [entry.id] and not rejected and offer.called and names.called
    applied, rejected = apply_updates(entries, [{"id": entry.id,
        "probe": {**entry.probe.model_dump(), "model_name_source": "https://x.ai/other-models"}}])
    assert not applied and "free-model evidence" in rejected[0]
    assert entries[0].probe.model_name_source == entry.probe.model_name_source


@respx.mock
def test_scout_reads_structured_sources_for_a_fix_without_a_duplicate_source_list():
    entry = make(quotas=[{"unit": "requests", "amount": 10, "scope": "account", "period": "day",
                         "source": "https://x.ai/quota", "quote": "10 requests every day"}])
    quota = respx.get(entry.quotas[0].source).respond(200, text=entry.quotas[0].quote)
    roster = respx.get(entry.probe.endpoint).respond(200, text="X Mini 2 is in the Free plan.")
    llm = StubLLM({})

    run_scout(llm, [entry], [{"id": entry.id, "status": "fail"}], fetch_page_texts, TODAY)

    assert roster.called and quota.called
    assert "X Mini 2 is in the Free plan." in llm.prompts[0]
    assert entry.quotas[0].quote in llm.prompts[0]


def test_apply_new_skips_duplicates_and_invalid():
    entries = [make()]
    added, rejected = apply_new(entries, [
        {"id": "x", "name": "dup"},
        proposal(),
        {"id": "broken"},
    ], TODAY)
    assert added == ["new1"]
    assert any(r.startswith("broken") for r in rejected)
    assert len(entries) == 2
    new = entries[1]
    assert new.provisional is True and new.first_seen == TODAY and new.last_verified == TODAY


def test_a_proposed_row_says_what_its_free_part_is_and_a_sum_names_no_model():
    """The discovery prompt asks every proposal which kind of free it is, since
    freetier-check refuses a live row that does not say; a proposal whose credit
    is spent on the models it names is turned away with the rule, not added for a
    reviewer to find."""
    assert "free_part: models | sum | unnamed" in scout.DISCOVER_PROMPT
    entries = [make()]
    credit = {**proposal(id="credit", url="https://c.ai"), "free_part": "sum",
              "models": [{"family": "c-flash-1"}]}
    added, rejected = apply_new(entries, [credit, {**proposal(), "free_part": "models"}], TODAY)
    assert added == ["new1"] and entries[1].free_part == "models"
    assert len(rejected) == 1 and rejected[0].startswith("credit: invalid")
    assert "sum to spend" in rejected[0]


def test_apply_new_rejects_blocklisted_domain():
    entries = [make()]
    added, rejected = apply_new(entries, [proposal(id="p", url="https://developer.puter.com/x")],
                                TODAY, blocklist={"puter.com": "browser sdk"})
    assert added == []
    assert rejected == ["p: blocklisted domain"]


def test_apply_new_rejects_covered_domain():
    entries = [make()]
    added, rejected = apply_new(entries, [proposal(id="clone", url="https://www.x.ai/deep")], TODAY)
    assert added == []
    assert rejected == ["clone: domain already covered"]


def test_apply_new_rejects_a_listed_vendor_proposed_at_another_of_its_hosts():
    """A subdomain, a parent or the API host of a listed row is the same vendor,
    so the proposal is turned away before it costs a probe."""
    entries = [make(url="https://z.ai", source_urls=["https://docs.z.ai/guides/overview/pricing"]),
               make(id="nvidia-nim", url="https://build.nvidia.com",
                    api={"base_url": "https://integrate.api.nvidia.com/v1"})]
    probed = []
    added, rejected = apply_new(entries, [proposal(id="zai-free", url="https://api.z.ai/api/paas/v4"),
                                          proposal(id="nvidia-nim-free", url="https://nvidia.com")],
                                TODAY, verifier=lambda e: probed.append(e.id))
    assert added == [] and probed == []
    assert rejected == ["zai-free: domain already covered", "nvidia-nim-free: domain already covered"]


def test_the_discovery_prompt_names_a_listed_repository_owner_and_not_the_whole_host():
    """Told "github.com" is covered, the model is told every repository is."""
    llm = StubLLM({})
    evidence = Evidence(hits=[Hit("https://n.ai", "New tool", "free plan", "hn")], providers=["hn"])
    run_scout(llm, [make(url="https://github.com/features/copilot")], [], lambda urls: {}, TODAY,
              evidence=evidence)
    prompt = next(p for p in llm.prompts if "DISCOVER-NEW" in p)
    assert "Domains already covered (do not repeat): github.com/features\n" in prompt


def test_apply_new_lets_a_new_repository_through_on_the_host_a_listed_row_uses():
    """A row at github.com/features/copilot covers that owner's pages, not an
    open-source agent proposed at its own repository."""
    entries = [make(url="https://github.com/features/copilot")]
    added, rejected = apply_new(entries, [proposal(id="agent", url="https://github.com/newvendor/agent")],
                                TODAY)
    assert added == ["agent"] and rejected == []


@respx.mock
def test_probe_check_rejects_a_proposal_naming_a_family_the_page_does_not():
    """A new entry is authored from scratch, so there is no live row to protect
    and no reason to accept a family the page does not name."""
    e = make(id="new1", models=[{"family": "x-mini-2", "tier": "strong"},
                                {"family": "x-ultra-9", "tier": "strong"}])
    respx.get("https://x.ai").mock(return_value=httpx.Response(
        200, text="x-mini-2 is free for everyone"))
    with httpx.Client() as client:
        assert scout.probe_check_sync(e, client) == (
            "listed families the page does not name: x-ultra-9")


@respx.mock
def test_probe_check_accepts_a_family_the_page_spells_differently():
    e = make(id="new1", models=[{"family": "x-mini-2", "tier": "strong"}])
    respx.get("https://x.ai").mock(return_value=httpx.Response(
        200, text="X Mini 2 is free for everyone, and x-mini-2 is its id"))
    with httpx.Client() as client:
        assert scout.probe_check_sync(e, client) is None


@pytest.mark.parametrize("eligible", [False, True])
@respx.mock
def test_a_refreshed_probe_keyword_cannot_replace_the_remaining_free_offer(eligible):
    offer = "Free-plan users can claim recurring credits."
    entry = make(
        probe={"type": "page-keywords", "endpoint": "https://x.ai",
               "keywords": ["100 credits per claim"]},
        remaining_free={"source": "https://x.ai", "quote": offer, "free_part": "sum"},
    )
    page = offer if eligible else "Only active trial users can claim recurring credits."
    route = respx.get("https://x.ai").respond(200, text=f"{page} 100 credits per claim.")
    with httpx.Client() as client:
        result = scout.probe_check_sync(entry, client)
    assert result == (None if eligible else
                      "remaining free offer: eligibility quote no longer on its source")
    assert route.call_count == 1


@respx.mock
def test_probe_check_reads_the_page_a_followed_index_names():
    """A row whose probe starts at a docs index is vetted, and its families
    looked for, on the page the index names — the index is a JSON blob that
    names no model."""
    e = make(id="indexed", models=[{"family": "x-mini-2", "tier": "strong"}],
             probe={"type": "page-keywords", "endpoint": "https://x.ai/api/doc-index",
                    "keywords": ["x-mini-2"],
                    "follow": {"field": "Data.TargetPrefix", "suffix": "/limits.md"}})
    respx.get("https://x.ai/api/doc-index").mock(return_value=httpx.Response(
        200, json={"Data": {"TargetPrefix": "https://docs.x.ai/2026-9-10"}}))
    respx.get("https://docs.x.ai/2026-9-10/limits.md").mock(return_value=httpx.Response(
        200, text="x-mini-2 is free for everyone"))
    with httpx.Client() as client:
        assert scout.probe_check_sync(e, client) is None
        assert scout.named_by_row(client)(e, "x-mini-2") is True


@respx.mock
def test_a_catalog_without_prices_is_read_with_its_free_list_by_the_scout_too():
    """A generation bump is measured against what the row serves free, and on a
    catalog that prices nothing only the vendor's free list says what that is;
    a list that cannot be read fails the check and leaves the answer unknown."""
    e = make(id="nimmy", models=[{"family": "kimi-k3", "tier": "strong"}],
             probe={"type": "api-models", "endpoint": "https://integrate.x.ai/v1/models",
                    "require_zero_price": True, "free_list": "https://api.x.ai/search?q=free"})
    respx.get("https://integrate.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "moonshotai/kimi-k3"}, {"id": "moonshotai/kimi-k2.6"}]}))
    free = {"resultTotal": 1, "resultPageTotal": 1, "results": [{"groupValue": "ENDPOINT", "resources": [
        {"name": "kimi-k3", "labels": [
            {"key": "general", "unresolvedValues": ["playgroundtype_chat", "nim_type_preview"]},
            {"key": "publisher", "values": ["moonshotai"]}], "attributes": []}]}]}
    route = respx.get("https://api.x.ai/search?q=free").mock(
        return_value=httpx.Response(200, json=free))
    with httpx.Client() as client:
        assert scout.probe_check_sync(e, client) is None
        named = scout.named_by_row(client)
        assert named(e, "kimi-k3") is True
        assert named(e, "kimi-k2.6") is False

    route.mock(return_value=httpx.Response(403, text="denied"))
    with httpx.Client() as client:
        assert "free list" in scout.probe_check_sync(e, client)
        assert scout.named_by_row(client)(e, "kimi-k3") is None


def test_apply_new_uses_verifier():
    entries = [make()]
    added, rejected = apply_new(
        entries, [proposal(), proposal(id="bad", url="https://bad.ai")], TODAY,
        verifier=lambda e: None if e.id == "new1" else "missing keywords: free",
    )
    assert added == ["new1"]
    assert rejected == ["bad: probe failed (missing keywords: free)"]


def test_supersede_is_proposed_never_written():
    """A mark decides what the README calls free, but the model proposing it sees
    only family names and can bury a free family behind a paid one, so the
    registry is left alone and a human decides."""
    entries = [make(models=[{"family": "old"}, {"family": "cur"}])]
    proposed, suppressed, filtered = supersede_proposals(
        entries, [{"family": "old", "superseded_by": "new"}, {"family": "nope", "superseded_by": "new"}])
    assert proposed == ["x: old → new"] and suppressed == [] and filtered == []
    assert entries[0].models[0].superseded_by is None
    assert entries[0].models[1].superseded_by is None


def test_supersede_proposals_skip_marks_already_in_place():
    """A mark already in place is not proposed again: the PR claims only what its
    diff changes."""
    entries = [make(models=[{"family": "old", "superseded_by": "cur"}, {"family": "cur"}])]
    assert supersede_proposals(entries, [{"family": "old", "superseded_by": "cur"}]) == ([], [], [])
    assert supersede_proposals(entries, [{"family": "cur", "superseded_by": "next"}]) \
        == (["x: cur → next"], [], [])


def test_a_dismissed_bump_is_reported_as_suppressed_not_proposed():
    """dismissed.yaml remembers a rejected bump, which nothing in the registry
    records, and the suppression is reported rather than hidden."""
    entries = [make(models=[{"family": "old"}])]
    proposed, suppressed, _ = supersede_proposals(
        entries, [{"family": "old", "superseded_by": "cur"}], {("x", "old", "cur")})
    assert proposed == [] and suppressed == ["x: old → cur"]
    # Dismissing one target does not dismiss the family: a later generation is
    # a different question.
    proposed, suppressed, _ = supersede_proposals(
        entries, [{"family": "old", "superseded_by": "later"}], {("x", "old", "cur")})
    assert proposed == ["x: old → later"] and suppressed == []


def test_a_bump_to_a_family_the_row_already_lists_is_filtered_out():
    """A bump to a family the row already lists would only hide a model the row
    still hands out."""
    entries = [make(models=[{"family": "nemotron-3-super"}, {"family": "nemotron-3-ultra"}])]
    proposed, suppressed, filtered = supersede_proposals(
        entries, [{"family": "nemotron-3-super", "superseded_by": "nemotron-3-ultra"}])
    assert proposed == [] and suppressed == []
    assert filtered == ["x: nemotron-3-super → nemotron-3-ultra (the row already lists it)"]


def test_a_bump_to_a_model_of_the_same_family_is_filtered_out():
    """The prompt forbids a bump to a model of the same family ("nemotron is not
    superseded by nemotron-3-ultra"), and the filter holds the answers that
    break it to the same rule."""
    entries = [make(models=[{"family": "qwen3.8"}, {"family": "nemotron"}])]
    proposed, _, filtered = supersede_proposals(
        entries, [{"family": "qwen3.8", "superseded_by": "qwen3.8-max"},
                  {"family": "nemotron", "superseded_by": "nemotron-3-nano-omni"},
                  {"family": "qwen3.8", "superseded_by": "qwen3.9"}])
    assert filtered == ["x: qwen3.8 → qwen3.8-max (a model of the same family)",
                        "x: nemotron → nemotron-3-nano-omni (a model of the same family)"]
    assert proposed == ["x: qwen3.8 → qwen3.9"]


def test_a_bump_the_rows_own_probe_does_not_name_is_filtered_out_and_an_unread_one_is_not():
    """A newer generation this vendor does not serve cannot supersede one it
    does. Where the row's page could not be read nothing is known, and the bump
    reaches a human."""
    entries = [make(models=[{"family": "qwen3.6"}]), make(id="y", models=[{"family": "qwen3.6"}])]
    asked = []

    def named(entry, family):
        asked.append((entry.id, family))
        return {"x": False, "y": None}[entry.id]

    proposed, _, filtered = supersede_proposals(
        entries, [{"family": "qwen3.6", "superseded_by": "qwen3.7-flash"}], named=named)
    assert filtered == ["x: qwen3.6 → qwen3.7-flash (not named where the row's probe reads)"]
    assert proposed == ["y: qwen3.6 → qwen3.7-flash"]
    assert asked == [("x", "qwen3.7-flash"), ("y", "qwen3.7-flash"), ("y", "qwen3.6")]


def test_a_bump_is_ruled_out_while_the_row_still_serves_the_family_it_would_hide():
    """A vendor often keeps a family free after its successor arrives, and a mark
    there hides a model it still hands out. What is left to propose is the bump
    that means something: the old family gone from the row's evidence, the new
    one there."""
    entries = [make(models=[{"family": "glm-5"}]), make(id="y", models=[{"family": "glm-5"}]),
               make(id="z", models=[{"family": "glm-5"}])]
    served = {("x", "glm-5"): True, ("y", "glm-5"): False, ("z", "glm-5"): None}
    proposed, _, filtered = supersede_proposals(
        entries, [{"family": "glm-5", "superseded_by": "glm-5.1"}],
        named=lambda e, f: True if f == "glm-5.1" else served[(e.id, f)])
    assert filtered == ["x: glm-5 → glm-5.1 (the row's probe still names glm-5 too)"]
    assert proposed == ["y: glm-5 → glm-5.1", "z: glm-5 → glm-5.1"]


def test_a_dismissed_or_already_listed_bump_costs_no_page_read():
    entries = [make(models=[{"family": "old"}, {"family": "cur"}])]
    asked = []
    supersede_proposals(entries, [{"family": "old", "superseded_by": "cur"},
                                  {"family": "old", "superseded_by": "gone"}],
                        {("x", "old", "gone")}, named=lambda e, f: asked.append(f))
    assert asked == []


@respx.mock
def test_the_rows_page_is_read_once_however_many_bumps_name_it():
    route = respx.get("https://x.ai").mock(return_value=httpx.Response(
        200, text="qwen3.7-flash and qwen3.9 are both free here"))
    respx.get("https://y.ai").mock(return_value=httpx.Response(403, text="denied"))
    x, y = make(), make(id="y", url="https://y.ai",
                        probe={"type": "page-keywords", "endpoint": "https://y.ai",
                               "keywords": ["y-mini-2", "free"]})
    with httpx.Client() as client:
        named = scout.named_by_row(client)
        assert named(x, "qwen3.7-flash") is True
        assert named(x, "qwen3.9") is True
        assert named(x, "qwen4") is False
        assert named(y, "qwen3.9") is None
    assert route.call_count == 1


@respx.mock
def test_a_row_is_not_read_once_the_runs_budget_is_spent():
    """The generation check runs last, on whatever the run has left."""
    route = respx.get("https://x.ai").mock(return_value=httpx.Response(200, text="qwen3.9"))
    with httpx.Client() as client:
        assert scout.named_by_row(client, time_left=lambda: 0)(make(), "qwen3.9") is None
    assert route.call_count == 0


def test_load_dismissed_reads_triples_and_ignores_junk(tmp_path):
    path = tmp_path / "dismissed.yaml"
    path.write_text(
        "dismissed:\n"
        "  - entry: zai-glm\n    family: glm-4.7-flash\n    superseded_by: glm-5.2\n"
        "    reason: the flagship is not on the free tier\n"
        "  - entry: half\n    family: written\n",  # no target: not a decision about anything
        encoding="utf-8")
    assert scout.load_dismissed(path) == {("zai-glm", "glm-4.7-flash", "glm-5.2")}
    assert scout.load_dismissed(tmp_path / "absent.yaml") == set()


def test_an_archived_entry_gets_no_generation_bumps():
    """An archived row serves nothing, so its families are not asked about and
    the PR body carries no bump for them."""
    llm = StubLLM({"MODEL-GENERATIONS":
                   "```yaml\nsupersede:\n  - family: old\n    superseded_by: cur\n```"})
    entries = [make(models=[{"family": "old"}], retired_on=date(2026, 6, 1))]
    result = run_scout(llm, entries, [], lambda urls: {}, TODAY)
    assert result["supersede"] == []
    assert not any("MODEL-GENERATIONS" in p for p in llm.prompts)


def test_a_family_an_archived_row_shares_with_a_live_one_is_bumped_on_the_live_row_only():
    """Bumps are matched against the live rows the families were asked about: an
    archived row's probe page may belong to a service rejected for cause, and
    the check behind a bump would read it."""
    llm = StubLLM({"MODEL-GENERATIONS":
                   "```yaml\nsupersede:\n  - family: old\n    superseded_by: cur\n```"})
    entries = [make(id="live", models=[{"family": "old"}]),
               make(id="gone", models=[{"family": "old"}], retired_on=date(2026, 6, 1))]
    result = run_scout(llm, entries, [], lambda urls: {}, TODAY)
    assert result["supersede"] == ["live: old → cur"]


def test_apply_retirements_needs_the_quote_on_the_page():
    pages = {"https://x.ai": "we are shutting the free tier down on 30 september 2026, thanks"}
    entries = [make(source_urls=["https://x.ai"])]

    invented = apply_retirements(entries, [{
        "id": "x", "retired_on": "2026-09-30",
        "quote": "the free tier will be discontinued next quarter"}], pages)
    assert invented == [] and entries[0].retired_on is None

    grounded = apply_retirements(entries, [{
        "id": "x", "retired_on": "2026-09-30",
        "quote": "We are shutting the free tier down on 30 September 2026"}], pages)
    assert grounded == ["x (2026-09-30)"] and entries[0].retired_on == date(2026, 9, 30)


@pytest.mark.parametrize("status", [200, 302, 304, 401, 403, 404, 410, 429, 503])
def test_retirement_evidence_requires_a_successful_http_read(status):
    quote = "The free tier will be permanently shut down on 30 September 2026."
    entry = make(source_urls=["https://x.ai/blog"])
    llm = StubLLM({"FIND-RETIREMENTS": f"```yaml\nretire:\n  - id: x\n    quote: {quote}\n```"})
    transport = httpx.MockTransport(lambda request: httpx.Response(status, text=quote))
    with httpx.Client(transport=transport) as client:
        result = run_scout(llm, [entry], [], lambda urls: fetch_page_texts(urls, client), TODAY)
    assert any("FIND-RETIREMENTS" in prompt for prompt in llm.prompts) is (status == 200)
    assert result['retired'] == (["x (2026-09-30)"] if status == 200 else [])
    assert entry.retired_on == (date(2026, 9, 30) if status == 200 else None)


@pytest.mark.parametrize('quote, proposed_date, expected', [
    ('The experiment will end on 8 December 2026.', '2026-12-08', True),
    ('The experiment will end on December 8, 2026.', '2026-12-08', True),
    ('The experiment will end on 8 December 2026.', '2026-11-30', False),
    ('The experiment will end on 2026-12-08, revised from 2026-11-30.', '2026-11-30', False),
    ('The experiment will end later this year.', '2026-11-30', False),
])
def test_retirement_date_must_be_unambiguous_in_the_vendor_quote(quote, proposed_date, expected):
    row = make(source_urls=['https://x.ai/blog'])
    llm = StubLLM({'FIND-RETIREMENTS': '```yaml\nretire:\n  - id: x\n'
                   f'    retired_on: {proposed_date}\n    quote: {quote}\n```'})
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=quote))
    with httpx.Client(transport=transport) as client:
        result = run_scout(llm, [row], [], lambda urls: fetch_page_texts(urls, client), TODAY)

    assert row.retired_on == (date.fromisoformat(proposed_date) if expected else None)
    if not expected:
        assert result['rejected'] and row.id in result['rejected'][0]


@pytest.mark.parametrize('markup,expected', [
    ('<template>{quote}</template>', False),
    ('<!-- {quote} -->', False),
    ('<script data-type="application/ld+json">{quote}</script>', False),
    ('<p>{quote}</p>', True),
])
def test_retirement_evidence_requires_published_prose_beside_a_live_offer(markup, expected):
    quote = 'The free tier will be permanently shut down on 30 September 2026.'
    entry = make(source_urls=['https://x.ai/blog'])
    body = '<p>The free tier is available.</p>' + markup.format(quote=quote)
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body))
    with httpx.Client(transport=transport) as client:
        pages = fetch_page_texts(entry.source_urls, client)
    applied = apply_retirements([entry], [{'id': entry.id, 'retired_on': '2026-09-30',
                                          'quote': quote}], pages)
    assert applied == (['x (2026-09-30)'] if expected else [])
    assert entry.retired_on == (date(2026, 9, 30) if expected else None)


@pytest.mark.parametrize("retired_on,expected", [
    (date(2026, 7, 13), False),
    (TODAY, True),
    (date(2026, 7, 30), True),
])
def test_retirement_cannot_override_a_later_successful_verification(retired_on, expected):
    # JetBrains licensing page, checked 2026-10-19: a July13 China restriction
    # coexists with current AI Free. A quoted date can contradict a live probe.
    quote = (f"The free tier is no longer available in China since {retired_on}."
             if not expected else f"The free tier will be retired on {retired_on}.")
    llm = StubLLM({"FIND-RETIREMENTS": "```yaml\nretire:\n  - id: x\n"
                  f"    retired_on: '{retired_on}'\n    quote: {quote}\n```"})
    entry = make(source_urls=["https://x.ai/blog"])
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=quote))
    with httpx.Client(transport=transport) as client:
        result = run_scout(llm, [entry], [], lambda urls: fetch_page_texts(urls, client), TODAY)

    assert entry.retired_on == (retired_on if expected else None)
    assert result["retired"] == ([f"x ({retired_on})"] if expected else [])
    if not expected:
        assert any("successful verification" in item and str(TODAY) in item
                   for item in result["rejected"])


def test_apply_retirements_ignores_bad_dates_and_short_quotes():
    pages = {"https://x.ai": "the free tier ends soon, we are shutting the free tier down"}
    entries = [make(source_urls=["https://x.ai"])]
    assert apply_retirements(entries, [
        {"id": "x", "retired_on": "soon", "quote": "we are shutting the free tier down"},
        {"id": "x", "retired_on": "2026-09-30", "quote": "ends soon"},
        {"id": "nobody", "retired_on": "2026-09-30", "quote": "we are shutting the free tier down"},
    ], pages) == []
    assert entries[0].retired_on is None


def test_the_retirement_sweep_reads_no_page_of_a_delisted_row():
    """A delisted row is off the list already; its pages are the ones whose
    offer ended or never qualified, and some are on services the blocklist says
    never to fetch."""
    fetched: list[str] = []
    llm = StubLLM({"FIND-RETIREMENTS": "```yaml\nretire: []\n```"})
    entries = [make(source_urls=["https://x.ai/blog"]),
               make(id="gone", url="https://n.ai", source_urls=["https://n.ai/blog"],
                    delisted={"on": TODAY, "reason": "no free lane"})]
    run_scout(llm, entries, [], lambda urls: fetched.extend(urls) or {u: "" for u in urls}, TODAY)
    assert "https://n.ai/blog" not in fetched


def test_run_scout_skips_the_llm_when_no_page_hints_at_a_retirement():
    """Almost every sweep answers "nothing retiring", so pages with no signal
    never reach the LLM: sending them all costs tokens and can overflow a
    backend's context."""
    llm = StubLLM({})
    entries = [make(source_urls=["https://x.ai/blog"])]
    run_scout(llm, entries, [], lambda urls: {u: "our free tier, as always" for u in urls}, TODAY)
    assert not any("FIND-RETIREMENTS" in p for p in llm.prompts)


def test_the_retirement_sweep_names_the_entries_it_flagged(capsys):
    """The sweep's log line names the rows whose page carries a signal, so which
    one tripped it is known without re-fetching every page by hand."""
    llm = StubLLM({"FIND-RETIREMENTS": "```yaml\nretire: []\n```"})
    pages = {"https://x.ai/blog": "our free tier, as always",
             "https://y.ai/docs": "release notes deprecations libraries migration"}
    entries = [make(id="x", source_urls=["https://x.ai/blog"]),
               make(id="y", source_urls=["https://y.ai/docs"])]
    run_scout(llm, entries, [], lambda urls: {u: pages[u] for u in urls}, TODAY)
    assert "retirement sweep: 1/2 pages carry a signal (y)" in capsys.readouterr().out


def test_the_retirement_excerpt_is_cut_around_the_signal_and_not_from_the_top():
    """The signal is searched in every character the fetcher keeps, so the
    excerpt is cut around it: the sentence the model must copy verbatim has to
    be in front of it."""
    filler = " ".join(["pricing table row"] * 400)
    assert len(filler) > RETIREMENT_PAGE_CHARS
    notice = "the free tier will be retired on 2026-07-30, use the paid plan"
    llm = StubLLM({"FIND-RETIREMENTS": "```yaml\nretire: []\n```"})
    entries = [make(source_urls=["https://x.ai/blog"])]
    run_scout(llm, entries, [], lambda urls: {u: filler + " " + notice for u in urls}, TODAY)
    prompt = next(p for p in llm.prompts if "FIND-RETIREMENTS" in p)
    assert notice in prompt


def test_retirement_sweep_failure_does_not_sink_the_run():
    class Flaky(StubLLM):
        def complete(self, prompt: str) -> str:
            if "FIND-RETIREMENTS" in prompt:
                self.prompts.append(prompt)
                raise RuntimeError("all LLM backends failed: context too long")
            return super().complete(prompt)

    llm = Flaky({"MODEL-GENERATIONS": "```yaml\nsupersede:\n  - family: old\n    superseded_by: cur\n```"})
    entries = [make(source_urls=["https://x.ai/blog"], models=[{"family": "old"}])]
    result = run_scout(llm, entries, [],
                       lambda urls: {u: "the free tier will be discontinued" for u in urls}, TODAY)
    assert result["retired"] == []
    assert result["supersede"] == ["x: old → cur"]  # the rest of the scout still ran


def test_run_scout_orchestration(monkeypatch):
    monkeypatch.setattr(scout, "ANCHOR_PHRASE_WORDS", 5)
    monkeypatch.setattr(scout, "MAX_NEW_PROPOSALS", 4)
    no_border = proposal("no-border", "https://missing.example")
    del no_border["border"]
    unread = proposal("unread", "https://unread.example")
    mismatch = proposal("mismatch", "https://mismatch.example")
    mismatch["border"] = {"served": ["CA"], "source": mismatch["url"]}
    llm = StubLLM({
        "FIX-FAILED": "```yaml\nupdates:\n  - id: x\n    limits: fixed\n```",
        "DISCOVER-NEW": yaml.safe_dump({"new_entries": [no_border, unread, mismatch, proposal(),
                                                       proposal("overflow", "https://extra.example")]}),
        "MODEL-GENERATIONS": "```yaml\nsupersede:\n  - family: old\n    superseded_by: cur\n```",
    })
    entries = [make(models=[{"family": "old"}])]
    evidence = Evidence(hits=[Hit("https://n.ai", "New tool", "free plan", "hn")], providers=["hn"],
                        pages={"https://n.ai": "n-flash-1 free",
                               "https://mismatch.example": "Available in Germany"})
    verified = []
    result = run_scout(llm, entries, [{"id": "x", "status": "fail", "detail": "boom"}],
                       lambda urls: {u: "page text" for u in urls}, TODAY,
                       evidence=evidence, verifier=lambda e: verified.append(e.id))
    assert result["updates"] == ["x"]
    assert result["new"] == ["new1"]
    assert any(line.startswith("no-border:") and "has no border" in line
               for line in result["rejected"])
    assert any(line.startswith("unread:") and "source was not checked" in line
               for line in result["rejected"])
    assert any(line.startswith("mismatch:") and "no longer names Canada" in line
               for line in result["rejected"])
    assert "discovery: reviewed only the first 4 proposals" in result["rejected"]
    assert verified == ["new1", "x"]
    assert entries[-1].border.on == TODAY
    assert result["supersede"] == ["x: old → cur"]
    assert result["providers"] == ["hn"]
    assert entries[0].limits == "fixed"
    assert entries[0].models[0].superseded_by is None  # proposed, not written
    assert any("FAILURE: fail — boom" in p for p in llm.prompts)
    assert any("Max 4. Empty list" in p for p in llm.prompts if "DISCOVER-NEW" in p)
    for task in ("FIX-FAILED", "DISCOVER-NEW"):
        prompt = next(p for p in llm.prompts if task in p)
        assert "sentence of five or more words" in prompt


def test_run_scout_survives_a_bad_fix_and_still_discovers():
    """A single unusable correction does not abort the run, which cannot be
    rerun (see test_main_reports_a_broken_scout_instead_of_failing_the_workflow)."""
    llm = StubLLM({
        "FIX-FAILED": "```yaml\nupdates:\n  - id: x\n    probe: null\n    offering: ''\n```",
        "DISCOVER-NEW": yaml.safe_dump({"new_entries": [proposal()]}),
    })
    entries = [make()]
    evidence = Evidence(hits=[Hit("https://n.ai", "New tool", "free plan", "hn")], providers=["hn"],
                        pages={"https://n.ai": "n-flash-1 free"})
    result = run_scout(llm, entries, [{"id": "x", "status": "fail", "detail": "page gone: HTTP 410"}],
                       lambda urls: {u: "page text" for u in urls}, TODAY,
                       evidence=evidence, verifier=lambda e: None)
    assert result["updates"] == ["x"]
    assert entries[0].probe.endpoint == "https://x.ai"  # the null did not erase it
    assert entries[0].offering == ""
    assert result["new"] == ["new1"]  # discovery still ran


def test_run_scout_reports_rejected_fixes_alongside_rejected_proposals():
    llm = StubLLM({
        "FIX-FAILED": "```yaml\nupdates:\n  - id: x\n    probe: {type: telepathy}\n```",
        "DISCOVER-NEW": "```yaml\nnew_entries:\n  - id: broken\n```",
    })
    entries = [make()]
    evidence = Evidence(hits=[Hit("https://n.ai", "New tool", "free plan", "hn")], providers=["hn"])
    result = run_scout(llm, entries, [{"id": "x", "status": "fail", "detail": "boom"}],
                       lambda urls: {u: "page text" for u in urls}, TODAY,
                       evidence=evidence, verifier=lambda e: None)
    assert result["updates"] == []
    # Both halves name the field that failed, not the exception's class.
    assert result["rejected"] == ["broken: invalid — name: Field required; "
                                  "category: Field required; url: Field required",
                                  "x: invalid update to probe — probe.type: Input should be "
                                  "'api-models' or 'page-keywords'; probe.endpoint: Field required"]
    # The row the scout could not repair is still failing, and says so.
    assert result["unfixed"] == ["x: fail — boom"]


@pytest.mark.parametrize("visible", [True, False])
@respx.mock
def test_scout_can_repair_page_keywords_without_replacing_the_probe(visible):
    keyword = "Ten free requests per account"
    entry = make(api={"base_url": "https://api.x.ai/v1", "model_ids": ["x-mini-2"]},
                 probe={**BASE["probe"], "catalog": "https://api.x.ai/v1/models",
                        "machinery_keywords": ["x-mini-2"]})
    entries = [entry]
    reply = {"updates": [{"id": entry.id, "probe": {"keywords": [keyword]}}]}
    llm = StubLLM({"FIX-FAILED": json.dumps(reply)})
    html = f'<script>const model = "x-mini-2";</script>'
    html += f'<p>{keyword}</p>' if visible else f'<script>{keyword}</script>'
    route = respx.get(entry.probe.endpoint).respond(200, html=html)
    with httpx.Client() as client:
        result = run_scout(
            llm, entries, [{"id": entry.id, "status": "fail", "detail": "missing keywords"}],
            lambda urls: {url: html for url in urls}, TODAY, evidence=None,
            verifier=lambda candidate: scout.probe_check_sync(candidate, client),
        )
    assert route.call_count == 1
    if visible:
        assert result["updates"] == [entry.id]
        assert entries[0].probe.model_dump() == {**entry.probe.model_dump(), "keywords": [keyword]}
    else:
        assert result["updates"] == []
        assert result["unfixed"] == [f"{entry.id}: fail — missing keywords"]
        assert "in the page's machinery only" in result["rejected"][0]
        assert entries == [entry]


def test_a_fix_the_probe_rejects_leaves_the_row_on_the_unfixed_list():
    """A repair the run cannot stand behind must not read as a repair. `updates`
    is what the pull request calls fixed and what drops off `unfixed`, so an
    unverified correction there hides a failing row twice over."""
    llm = StubLLM({"FIX-FAILED": "```yaml\nupdates:\n  - id: x\n    models: [{family: y-pro-1}]\n```"})
    entry = make()
    entries = [entry]
    result = run_scout(llm, entries, [{"id": "x", "status": "fail", "detail": "boom"}],
                       lambda urls: {u: "page text" for u in urls}, TODAY,
                       evidence=None, verifier=lambda e: "missing families: y-pro-1")
    assert result["updates"] == []
    assert entries == [entry]
    assert result["rejected"] == ["x: update to models still fails the probe — missing families: y-pro-1"]
    assert result["unfixed"] == ["x: fail — boom"]


def test_a_repaired_row_keeps_its_ids_half_on_the_unfixed_list():
    """The fix prompt tells the model to leave a failure line's ids half alone, so
    a row repaired on its families stays on `unfixed` with that half, which is a
    human's to act on."""
    llm = StubLLM({"FIX-FAILED": "```yaml\nupdates:\n  - id: x\n"
                                 "    models: [{family: x-mini-2}]\n```"})
    entries = [make(models=[{"family": "x-mini-2"}, {"family": "x-old-1",
                                                   "superseded_by": "x-mini-2"}])]
    ids_half = ("api.model_ids the catalog no longer answers for: "
                "vendor/x-old-1 is not in the catalog")
    result = run_scout(llm, entries,
                       [{"id": "x", "status": "fail",
                         "detail": f"missing families: x-old-1 | {ids_half}"}],
                       lambda urls: {u: "page text" for u in urls}, TODAY,
                       evidence=None, verifier=lambda e: None)
    assert result["updates"] == ["x"]
    assert result["unfixed"] == [f"x: {ids_half}"]


@respx.mock
def test_the_fix_phase_reports_a_missing_family_without_withdrawing_it():
    llm = StubLLM({"FIX-FAILED": "```yaml\nupdates:\n  - id: x\n"
                                 "    models: [{family: x-mini-2}]\n```"})
    entries = [make(models=[{"family": "x-mini-2"}, {"family": "x-pro-1"}])]
    route = respx.get("https://x.ai").respond(200, text="x-mini-2 is free")
    with httpx.Client() as client:
        result = run_scout(
            llm, entries, [{"id": "x", "status": "fail", "detail": "missing families: x-pro-1"}],
            lambda urls: {u: "x-mini-2 is free" for u in urls}, TODAY,
            verifier=lambda entry: scout.probe_check_sync(entry, client),
            named=scout.named_by_row(client),
        )
    assert [m.family for m in entries[0].models] == ["x-mini-2", "x-pro-1"]
    assert result["updates"] == []
    assert result["rejected"] == ["x: withdrawing x-pro-1 needs review of every free access mode"]
    assert result["unfixed"] == ["x: fail — missing families: x-pro-1"]
    assert route.call_count == 0


@respx.mock
def test_scout_rejects_repaired_keywords_that_leave_a_stale_shared_quota():
    current = "Up to 3 short requests without signing up."
    entry = make(quotas=[{"amount": 10, "unit": "requests", "period": "day", "scope": "ip",
                          "quote": "10 requests a day"}])
    route = respx.get(entry.probe.endpoint).respond(200, text=current)
    entries = [entry]
    with httpx.Client() as client:
        applied, rejected = apply_updates(
            entries, [{"id": entry.id, "probe": {"keywords": [current]}}],
            verifier=lambda candidate: scout.probe_check_sync(candidate, client, today=TODAY),
        )
    assert route.call_count == 1
    assert not applied and entries == [entry]
    assert "quotas[0]: quota quote no longer on its source" in rejected[0]


@respx.mock
def test_scout_repairs_only_rows_sent_for_repair():
    from freetier_radar.models import ARCHIVE_AFTER_FAILURES

    entries = [make(id="gone", probe_failures=ARCHIVE_AFTER_FAILURES),
               make(id="ids"), make(id="healthy"), make(id="broken")]
    failures = [{"id": "gone", "status": "fail"}, {"id": "ids", "status": "stale-ids"},
                {"id": "broken", "status": "fail"}]
    paid = "Personal Core $15 /month"
    free = "Ten free requests per account"
    page = f"<p>{paid}</p><p>{free}</p>"
    route = respx.get("https://x.ai").respond(200, html=page)
    updates = [{"id": e.id, "probe": {"keywords": [free if e.id == "broken" else paid]}}
               for e in entries]
    llm = StubLLM({"FIX-FAILED": json.dumps({"updates": updates})})
    with httpx.Client() as client:
        result = run_scout(llm, entries, failures, lambda urls: {u: page for u in urls}, TODAY,
                           verifier=lambda e: scout.probe_check_sync(e, client))
    assert result["updates"] == ["broken"]
    assert result["unfixed"] == ["gone: fail", "ids: stale-ids"]
    assert route.call_count == 1
    assert all(e.probe.keywords == BASE["probe"]["keywords"] for e in entries[:-1])
    assert not any("id: gone" in p for p in llm.prompts if "FIX-FAILED" in p)


def test_a_stale_ids_row_is_reported_rather_than_handed_to_the_model():
    """What that row needs is an exact id copied out of a vendor catalog, and
    `api` is not a key the fix prompt may write — so every correction the model
    could return would change something that is not broken. It has to reach the
    pull request as a line for a human instead."""
    llm = StubLLM({"FIX-FAILED": "```yaml\nupdates:\n  - id: x\n    limits: guessed\n```"})
    entries = [make()]
    result = run_scout(llm, entries,
                       [{"id": "x", "status": "stale-ids",
                         "detail": "api.model_ids the catalog no longer answers for: "
                                   "vendor/gone is not in the catalog"}],
                       lambda urls: {u: "page text" for u in urls}, TODAY,
                       evidence=None, verifier=lambda e: None)
    assert result["updates"] == []
    assert entries[0].limits != "guessed"
    assert not any("FIX-FAILED" in p for p in llm.prompts)
    assert result["unfixed"] == ["x: stale-ids — api.model_ids the catalog no longer "
                                 "answers for: vendor/gone is not in the catalog"]


def test_a_dead_backend_chain_keeps_the_fixes_the_scout_already_made():
    """Discovery holds the longest prompt of the run and dies first when the
    backends give out; the fix phase's work must survive that."""
    class Flaky(StubLLM):
        def complete(self, prompt: str) -> str:
            if "FIX-FAILED" not in prompt:
                self.prompts.append(prompt)
                raise RuntimeError("all LLM backends failed: openrouter: JSONDecodeError")
            return super().complete(prompt)

    llm = Flaky({"FIX-FAILED": "```yaml\nupdates:\n  - id: x\n    limits: fixed\n```"})
    entries = [make(models=[{"family": "old"}])]
    evidence = Evidence(hits=[Hit("https://n.ai", "New tool", "free plan", "hn")], providers=["hn"])
    result = run_scout(llm, entries, [{"id": "x", "status": "fail", "detail": "boom"}],
                       lambda urls: {u: "page text" for u in urls}, TODAY,
                       evidence=evidence, verifier=lambda e: None)
    assert result["updates"] == ["x"] and entries[0].limits == "fixed"
    assert result["new"] == [] and result["supersede"] == []


def test_discovery_runs_before_a_slow_repair_spends_the_remaining_budget():
    clock = [0.0]

    class SlowRepair(StubLLM):
        def complete(self, prompt):
            if "FIX-FAILED" in prompt:
                clock[0] += 20
            return super().complete(prompt)

    llm = SlowRepair({"FIX-FAILED": "updates: []",
                      "DISCOVER-NEW": yaml.safe_dump({"new_entries": [proposal()]})})
    evidence = Evidence(pages={"https://n.ai": "n-flash-1 free"})
    entries = [make()]
    result = run_scout(llm, entries, [{"id": "x", "status": "fail"}],
                       lambda urls: {}, TODAY, evidence=evidence,
                       deadline=Deadline(10, clock=lambda: clock[0]))
    assert result["new"] == ["new1"]
    assert "DISCOVER-NEW" in llm.prompts[0]


def test_a_repair_outage_does_not_discard_discovery():
    class DeadRepair(StubLLM):
        def complete(self, prompt):
            if "FIX-FAILED" in prompt:
                raise RuntimeError("all backends failed during repair")
            return super().complete(prompt)

    llm = DeadRepair({"DISCOVER-NEW": yaml.safe_dump({"new_entries": [proposal()]})})
    result = run_scout(llm, [make()], [{"id": "x", "status": "fail"}],
                       lambda urls: {}, TODAY,
                       evidence=Evidence(pages={"https://n.ai": "n-flash-1 free"}))
    assert result["new"] == ["new1"]
    assert result["llm_outages"] == ["fixes"]


@pytest.mark.parametrize("reply", ["message: declined", "new_entries: null", "new_entries: {malformed"])
def test_invalid_discovery_is_distinct_from_an_explicit_empty_proposal_list(reply):
    evidence = Evidence(pages={"https://n.ai": "n-flash-1 free"})
    for answer, outages in [(reply, ["discovery"]), ("new_entries: []", [])]:
        result = run_scout(StubLLM({"DISCOVER-NEW": answer}), [make()], [], lambda urls: {}, TODAY,
                           evidence=evidence)
        assert result["llm_outages"] == outages


@respx.mock
def test_discovery_tries_another_backend_when_the_reply_has_no_proposal_list():
    first = respx.post("https://first.example/v1/chat/completions").respond(
        200, json={"choices": [{"message": {"content": "message: declined"}}]})
    second = respx.post("https://second.example/v1/chat/completions").respond(
        200, json={"choices": [{"message": {"content": "new_entries: []"}}]})
    with httpx.Client() as client:
        llm = LLMClient(custom_base_url="https://first.example/v1", custom_model="first",
                        fallback_base_url="https://second.example/v1", fallback_model="second",
                        http=client)
        assert llm.complete_discovery("find offers") == []
        assert llm.answered_by == "custom-fallback"
    assert first.call_count == second.call_count == 1


def test_run_scout_skips_discovery_without_evidence():
    llm = StubLLM({})
    entries = [make()]
    result = run_scout(llm, entries, [], lambda urls: {}, TODAY, evidence=Evidence())
    assert result["new"] == []
    assert not any("DISCOVER-NEW" in p for p in llm.prompts)


@respx.mock
def test_pick_openrouter_model_prefers_known_free():
    respx.get("https://openrouter.ai/api/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/paid-model"},
                            {"id": "qwen/qwen3-coder:free"},
                            {"id": "acme/other:free"}]}
    ))
    with httpx.Client() as http:
        assert pick_openrouter_model(http) == "qwen/qwen3-coder:free"


@respx.mock
def test_pick_openrouter_model_falls_back_on_error():
    respx.get("https://openrouter.ai/api/v1/models").mock(return_value=httpx.Response(500))
    with httpx.Client() as http:
        assert pick_openrouter_model(http) == FALLBACK_OPENROUTER_MODEL


def _ovh_answers(content: str) -> None:
    """OVH's keyless lane, the chain's last backend: a catalog of one model, and
    a completion that says `content`."""
    respx.get(f"{OVH_BASE_URL}/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "gpt-oss-120b"}]}))
    respx.post(f"{OVH_BASE_URL}/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": content}}]}))


@respx.mock
def test_llm_chain_falls_back_to_keyless_ovh(monkeypatch):
    import freetier_radar.scout as scout_mod
    monkeypatch.setattr(scout_mod, "RETRY_429_SLEEP", 0)
    respx.get(f"{OVH_BASE_URL}/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "Meta-Llama-3_3-70B"}, {"id": "gpt-oss-120b"}]}
    ))
    route = respx.post(f"{OVH_BASE_URL}/chat/completions")
    route.side_effect = [
        httpx.Response(429),
        httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]}),
    ]
    with httpx.Client() as http:
        llm = LLMClient(http=http)  # zero keys configured
        assert llm.complete("hi") == "ok"
    assert route.call_count == 2
    assert "Authorization" not in route.calls[0].request.headers
    assert b"gpt-oss-120b" in route.calls[0].request.content


@pytest.mark.parametrize(('status', 'wait'), [
    (429, '120'),
    (429, 'Wed, 04 Nov 2026 00:00:00 GMT'),
    (429, 'not-a-wait'),
    (429, '-1'),
    (503, '120'),
])
@respx.mock
def test_scout_honors_retry_after_across_phases_without_blocking_other_backends(monkeypatch, status, wait):
    pauses = []
    monkeypatch.setattr(scout.time, 'sleep', pauses.append)
    route = respx.post('https://limited.example/v1/chat/completions').respond(
        status, headers={'Retry-After': wait}, json={'error': 'wait'})
    _ovh_answers('fallback')
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url='https://limited.example/v1', custom_model='first',
                        models_by_base_url={'https://limited.example/v1': ['first', 'second']},
                        http=http, clock=lambda: 0)
        assert llm.complete('first phase') == 'fallback'
        assert llm.complete('second phase') == 'fallback'
    assert route.call_count == 1
    assert pauses == []


@respx.mock
def test_scout_can_reuse_a_backend_only_after_its_numeric_retry_after(monkeypatch):
    clock = [0.0]
    pauses = []
    monkeypatch.setattr(scout.time, 'sleep', pauses.append)
    route = respx.post('https://limited.example/v1/chat/completions').mock(side_effect=[
        httpx.Response(429, headers={'Retry-After': '120'}),
        httpx.Response(200, json={'choices': [{'message': {'content': 'recovered'}}]}),
    ])
    _ovh_answers('fallback')
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url='https://limited.example/v1', custom_model='first',
                        http=http, clock=lambda: clock[0])
        assert llm.complete('first phase') == 'fallback'
        clock[0] = 119
        assert llm.complete('second phase') == 'fallback'
        clock[0] = 120
        assert llm.complete('third phase') == 'recovered'
    assert route.call_count == 2
    assert pauses == []


@respx.mock
def test_scout_keeps_short_retry_after_recovery_with_the_existing_pause(monkeypatch):
    clock = [0.0]
    pauses = []
    def sleep(seconds):
        pauses.append(seconds)
        clock[0] += seconds
    monkeypatch.setattr(scout.time, 'sleep', sleep)
    route = respx.post('https://limited.example/v1/chat/completions').mock(side_effect=[
        httpx.Response(429, headers={'Retry-After': '5'}),
        httpx.Response(200, json={'choices': [{'message': {'content': 'recovered'}}]}),
    ])
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url='https://limited.example/v1', custom_model='first',
                        http=http, force='custom', clock=lambda: clock[0])
        assert llm.complete('fresh phase') == 'recovered'
    assert route.call_count == 2
    assert pauses == [scout.RETRY_429_SLEEP]


@respx.mock
def test_scout_retains_the_last_attempts_short_wait_for_the_next_phase(monkeypatch):
    monkeypatch.setattr(scout, 'RETRY_429_ATTEMPTS', 1)
    clock = [0.0]
    route = respx.post('https://limited.example/v1/chat/completions').mock(side_effect=[
        httpx.Response(429, headers={'Retry-After': '5'}),
        httpx.Response(200, json={'choices': [{'message': {'content': 'recovered'}}]}),
    ])
    _ovh_answers('fallback')
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url='https://limited.example/v1', custom_model='first',
                        http=http, clock=lambda: clock[0])
        assert llm.complete('first phase') == 'fallback'
        assert llm.complete('second phase') == 'fallback'
        clock[0] = 5
        assert llm.complete('third phase') == 'recovered'
    assert route.call_count == 2


@respx.mock
def test_scout_does_not_sleep_past_the_remaining_run_budget(monkeypatch):
    clock = [0.0]
    pauses = []
    def sleep(seconds):
        pauses.append(seconds)
        clock[0] += seconds
    monkeypatch.setattr(scout.time, 'sleep', sleep)
    route = respx.post('https://limited.example/v1/chat/completions').respond(
        429, headers={'Retry-After': '5'})
    _ovh_answers('fallback')
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url='https://limited.example/v1', custom_model='first',
                        http=http, clock=lambda: clock[0], deadline=Deadline(10, clock=lambda: clock[0]))
        assert llm.complete('fresh phase') == 'fallback'
    assert route.call_count == 1
    assert pauses == []


@respx.mock
def test_llm_chain_skips_backend_on_empty_content():
    respx.post("https://nim.example/v1/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": None}}]})
    )
    _ovh_answers("ok")
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url="https://nim.example/v1", custom_model="m",
                        custom_key="k", http=http)
        assert llm.complete("hi") == "ok"


@pytest.mark.parametrize('first_answer', [None, 'initial answer'])
@respx.mock
def test_gemini_fallback_reports_its_own_requested_model(first_answer):
    custom = respx.post('https://primary.example/v1/chat/completions').mock(side_effect=[
        httpx.Response(200, json={'choices': [{'message': {'content': first_answer}}]}),
        httpx.Response(503),
    ])
    gemini = respx.post('https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent').respond(
        200, json={'candidates': [{'content': {'parts': [{'text': 'Gemini answer'}]}}]})
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url='https://primary.example/v1', custom_model='primary-model',
                        gemini_key='secret-test-key', gemini_model='gemini-test', http=http)
        if first_answer:
            assert llm.complete('first phase') == first_answer
        assert llm.complete('fallback phase') == 'Gemini answer'
    assert llm.answered_by == 'gemini'
    assert llm.answered_model == 'gemini-test'
    assert llm.describe().endswith('answered by gemini (gemini-test)')
    assert custom.call_count == (2 if first_answer else 1)
    assert gemini.call_count == 1


@respx.mock
def test_failed_phase_does_not_report_the_previous_phases_answerer():
    respx.post('https://primary.example/v1/chat/completions').mock(side_effect=[
        httpx.Response(200, json={'choices': [{'message': {'content': 'initial answer'}}]}),
        httpx.Response(503),
    ])
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url='https://primary.example/v1', custom_model='primary-model',
                        http=http, force='custom')
        assert llm.complete('first phase') == 'initial answer'
        with pytest.raises(RuntimeError):
            llm.complete('failed phase')
    assert llm.answered_by is None
    assert llm.answered_model is None
    assert llm.describe().endswith('answered by nothing')


@respx.mock
def test_llm_chain_skips_a_backend_that_answers_something_other_than_json():
    """A 200 whose body is not JSON (a truncated answer) fails that backend, and
    the chain moves on to the next."""
    respx.get(f"{OPENROUTER_BASE_URL}/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free"}]}
    ))
    respx.post(f"{OPENROUTER_BASE_URL}/chat/completions").mock(
        return_value=httpx.Response(200, text='{"choices": [{"message": {"cont')
    )
    _ovh_answers("ok")
    with httpx.Client() as http:
        assert LLMClient(openrouter_key="o", http=http).complete("hi") == "ok"


def test_main_reports_a_broken_scout_instead_of_failing_the_workflow(tmp_path, monkeypatch):
    """main() runs after the verification commit is pushed, and a failed run
    cannot be rerun — so whatever the scout hits, the job has to end clean."""
    registry = tmp_path / "registry.yaml"
    save_registry(registry, [make()])
    before = registry.read_text()
    pr_body = tmp_path / "scout-pr.md"

    def boom(*args, **kwargs):
        raise ValueError("backend answered HTML")

    monkeypatch.setattr(scout, "gather_evidence", lambda *a, **k: Evidence())
    monkeypatch.setattr(scout, "run_scout", boom)
    monkeypatch.setattr(sys, "argv", _scout_argv(tmp_path))
    scout.main()  # must not raise
    assert "Scout aborted: backend answered HTML" in pr_body.read_text()
    assert registry.read_text() == before  # a half-run scout writes no registry
    # Ending clean is not the same as passing unremarked: the workflow's last
    # step reads this and turns the run red once the report has landed.
    assert json.loads((tmp_path / "scout-status.json").read_text()) == {
        "llm_outages": [], "aborted": "backend answered HTML", "feed_warnings": []}


@respx.mock
def test_llm_chain_uses_the_second_endpoint_before_openrouter():
    """Two configured free providers beat one: the primary timing out should
    reach the spare, not hand the run to OpenRouter."""
    respx.post("https://primary.example/v1/chat/completions").mock(
        side_effect=httpx.ReadTimeout("too slow"))
    spare = respx.post("https://spare.example/v1/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "spare"}}]}))
    openrouter = respx.post(f"{OPENROUTER_BASE_URL}/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "or"}}]}))
    with httpx.Client() as http:
        llm = LLMClient(openrouter_key="o",
                        custom_base_url="https://primary.example/v1", custom_model="m",
                        custom_key="k1",
                        fallback_base_url="https://spare.example/v1/", fallback_model="m2",
                        fallback_key="k2", http=http)
        assert llm.complete("hi") == "spare"
    assert spare.calls[0].request.headers["Authorization"] == "Bearer k2"
    assert b'"m2"' in spare.calls[0].request.content
    assert not openrouter.called


@respx.mock
def test_a_half_configured_fallback_is_ignored():
    _ovh_answers("ovh")
    with httpx.Client() as http:
        llm = LLMClient(fallback_base_url="https://spare.example/v1", http=http)  # no model
        assert llm.complete("hi") == "ovh"


@respx.mock
def test_a_retired_pin_costs_a_candidate_and_not_the_endpoint():
    """A 400 is news about the model, not the endpoint, so the ids the registry
    publishes for that base url stand behind a pin the vendor has retired."""
    route = respx.post("https://zen.example/v1/chat/completions")
    route.side_effect = [
        httpx.Response(400, json={"error": {"message": "unknown model"}}),
        httpx.Response(200, json={"choices": [{"message": {"content": "zen"}}]}),
    ]
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url="https://zen.example/v1",
                        custom_model="retired-free", custom_key="k",
                        models_by_base_url={"https://zen.example/v1": ["still-free"]},
                        http=http)
        assert llm.complete("hi") == "zen"
    assert b'"retired-free"' in route.calls[0].request.content
    assert b'"still-free"' in route.calls[1].request.content
    assert llm.answered_model == "still-free"


@respx.mock
def test_a_disowned_model_is_reported_with_the_vendor_s_reason():
    """A 400 can mean a retired id or a lane closed to this client, and only the
    vendor's sentence tells the two repairs apart, so the failure carries it."""
    respx.post("https://zen.example/v1/chat/completions").mock(return_value=httpx.Response(
        400, json={"type": "error", "error": {
            "type": "MissingSessionID",
            "message": "Error from provider (Console): OpenCode's free tier can only "
                       "be used in OpenCode"}}))
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url="https://zen.example/v1", custom_model="gone-free",
                        custom_key="k", http=http, force="custom")
        with pytest.raises(RuntimeError) as failed:
            llm.complete("hi")
    assert ("gone-free (400: Error from provider (Console): OpenCode's free tier can only "
            "be used in OpenCode)") in str(failed.value)


@respx.mock
def test_an_upstream_error_answered_as_200_costs_a_candidate_and_says_why():
    """A gateway can answer an overloaded upstream with HTTP 200 and an error
    object instead of choices (Kilo's does). The error is about the model it
    names, so it costs that candidate, not the backend, and the log keeps the
    vendor's sentence."""
    route = respx.post("https://gw.example/v1/chat/completions")
    route.side_effect = [
        httpx.Response(200, json={"error": {
            "message": "Upstream error from Nvidia: Service temporarily overloaded", "code": 502}}),
        httpx.Response(200, json={"choices": [{"message": {"content": "routed"}}]}),
    ]
    with httpx.Client() as http:
        llm = LLMClient(fallback_base_url="https://gw.example/v1", fallback_model="big-model:free",
                        models_by_base_url={"https://gw.example/v1": ["big-model:free", "router/free"]},
                        http=http, force="custom-fallback")
        assert llm.complete("hi") == "routed"
    assert llm.answered_model == "router/free"

    route.side_effect = [httpx.Response(200, json={"error": {"message": "overloaded"}})] * 2
    with httpx.Client() as http:
        llm = LLMClient(fallback_base_url="https://gw.example/v1", fallback_model="big-model:free",
                        models_by_base_url={"https://gw.example/v1": ["big-model:free", "router/free"]},
                        http=http, force="custom-fallback")
        with pytest.raises(RuntimeError) as failed:
            llm.complete("hi")
    assert "big-model:free (no completion: overloaded)" in str(failed.value)
    assert "KeyError" not in str(failed.value)


@pytest.mark.parametrize(("body", "reason"), [
    (b'{"error": {"message": "Model  gone-free\\n is not supported"}}',
     "Model gone-free is not supported"),
    (b'{"error": "payment required"}', "payment required"),
    (b'{"message": "unknown model"}', "unknown model"),
    (b"upstream said no", "upstream said no"),
    (b"<!DOCTYPE html><html><body>400 Bad Request</body></html>", ""),
    (b"", ""),
])
def test_a_refusal_reads_as_the_vendor_s_own_sentence(body, reason):
    assert scout.refusal_reason(body) == reason


def test_a_refusal_reason_fits_a_log_line():
    assert len(scout.refusal_reason(b"x" * 10_000)) == scout.REFUSAL_REASON_CHARS


@respx.mock
def test_a_spent_wallet_fails_the_backend_and_not_one_model():
    """A 402 is about the account, not the model: walking the endpoint's other
    ids would only spend more calls on a wallet with nothing in it."""
    route = respx.post("https://wallet.example/v1/chat/completions").mock(
        return_value=httpx.Response(402, json={"error": "payment required"}))
    _ovh_answers("ovh")
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url="https://wallet.example/v1", custom_key="k",
                        models_by_base_url={"https://wallet.example/v1": ["a", "b", "c"]},
                        http=http)
        assert llm.complete("hi") == "ovh"
        assert llm.complete("next phase") == "ovh"
    assert route.call_count == 1


@respx.mock
def test_a_retired_model_is_paid_for_once_a_run():
    """Four LLM phases against one endpoint: without a memory of what it
    disowned, the run buys the same 400 four times."""
    route = respx.post("https://zen.example/v1/chat/completions")
    route.side_effect = [
        httpx.Response(400),
        httpx.Response(200, json={"choices": [{"message": {"content": "one"}}]}),
        httpx.Response(200, json={"choices": [{"message": {"content": "two"}}]}),
    ]
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url="https://zen.example/v1", custom_model="gone",
                        models_by_base_url={"https://zen.example/v1": ["live"]}, http=http)
        assert llm.complete("hi") == "one"
        assert llm.complete("again") == "two"
    assert route.call_count == 3
    assert sum(b'"gone"' in call.request.content for call in route.calls) == 1


@respx.mock
def test_a_backend_with_no_pin_runs_on_what_the_registry_publishes():
    """SCOUT_MODEL names a deliberate choice; it is not what keeps the backend
    configured. An endpoint this registry describes needs nothing typed."""
    route = respx.post("https://zen.example/v1/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "zen"}}]}))
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url="https://zen.example/v1/", custom_key="k",
                        models_by_base_url={"https://zen.example/v1": ["first", "second"]},
                        http=http)
        assert llm.complete("hi") == "zen"
    assert b'"first"' in route.calls[0].request.content


def test_published_model_ids_leaves_out_the_rows_a_vendor_has_retired():
    """An archived row's ids, retired or delisted, are not ones its lane serves
    free."""
    entries = [
        make(id="live", api={"base_url": "https://a.example/v1", "model_ids": ["x", "y"]}),
        make(id="also-live", retired_on=TODAY + timedelta(days=1),
             api={"base_url": "https://a.example/v1/", "model_ids": ["z"]}),
        make(id="gone", retired_on=date(2026, 6, 1),
             api={"base_url": "https://a.example/v1", "model_ids": ["dead"]}),
        make(id="taken-off", url="https://b.example", delisted={"on": TODAY, "reason": "no free lane"},
             api={"base_url": "https://a.example/v1", "model_ids": ["metered"]}),
        make(id="no-api"),
    ]
    assert published_model_ids(entries, TODAY) == {"https://a.example/v1": ["x", "y", "z"]}


@respx.mock
def test_a_pin_the_registry_does_not_list_is_named_in_the_report():
    """The chain survives a retired pin quietly, and a quiet recovery is still a
    decision for a human: either the variable wants retyping or the row's ids
    are wrong."""
    respx.post("https://zen.example/v1/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "zen"}}]}))
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url="https://zen.example/v1", custom_model="not-listed",
                        models_by_base_url={"https://zen.example/v1": ["listed"]}, http=http)
        assert llm.unlisted_pins == ["custom: not-listed on https://zen.example/v1"]
        # Reported, not overruled: the pin is still what gets tried first.
        assert llm.complete("hi") == "zen"
        assert llm.answered_model == "not-listed"


def test_no_claim_is_made_about_an_endpoint_the_registry_does_not_describe():
    """A base URL the registry does not describe (SCOUT_BASE_URL pointed at Groq,
    say) has no listed ids to hold a pin to, so nothing is reported."""
    llm = LLMClient(custom_base_url="https://groq.example/v1", custom_model="whatever",
                    models_by_base_url={"https://elsewhere.example/v1": ["x"]})
    assert llm.unlisted_pins == []


def ticking(step: float):
    """A clock that advances `step` seconds every time it is read."""
    state = {"t": 0.0}

    def clock() -> float:
        state["t"] += step
        return state["t"]
    return clock


@respx.mock
def test_a_trickling_backend_is_cut_off_at_its_wall_clock_deadline():
    """httpx restarts its read timeout on every byte, so a backend that dribbles
    output is never "too slow" by that measure; the call's wall-clock deadline
    cuts it off."""
    respx.post("https://slow.example/v1/chat/completions").mock(
        return_value=httpx.Response(200, content=iter([b'{"choi', b'ces": [', b'{}]}'])))
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url="https://slow.example/v1", custom_model="m",
                        http=http, call_deadline=5.0, clock=ticking(3.0))
        with pytest.raises(RuntimeError, match="all LLM backends failed"):
            llm.complete("hi")  # no OVH mock: the chain must die having tried


@respx.mock
def test_gemini_stream_deadline_does_not_expose_its_query_credential(capsys):
    secret = 'test-secret-that-must-not-reach-diagnostics'
    route = respx.post('https://generativelanguage.googleapis.com/v1beta/models/gemini-test:generateContent').respond(
        200, content=iter([b'{"candidates":', b'[{"content":', b'{"parts": []}}]}']))
    with httpx.Client() as http:
        llm = LLMClient(gemini_key=secret, gemini_model='gemini-test', http=http,
                        force='gemini', call_deadline=5, clock=ticking(3))
        with pytest.raises(RuntimeError, match='still streaming after 5s') as failed:
            llm.complete('fresh phase')
    captured = capsys.readouterr()
    assert secret not in str(failed.value) + captured.out + captured.err
    assert route.call_count == 1


def test_an_expired_run_budget_stops_a_backend_being_called_at_all():
    """The budget belongs to the run, not to the call: once it is gone, opening
    another connection only delays the report the workflow still has to write —
    and that includes the catalog a backend reads to pick its model."""
    def refuse(request):
        raise AssertionError(f"a spent budget opened a connection to {request.url}")

    spent = Deadline(0.0, clock=ticking(1.0))
    with httpx.Client(transport=httpx.MockTransport(refuse)) as http:
        llm = LLMClient(custom_base_url="https://x.example/v1", custom_model="m",
                        openrouter_key="k", http=http, deadline=spent)
        with pytest.raises(RuntimeError, match="all LLM backends failed") as failed:
            llm.complete("hi")
    said = str(failed.value)
    assert "opened a connection" not in said, said
    assert said.count("no wall-clock budget left") == 3, said  # custom, openrouter, ovh


def test_a_phase_budget_is_a_slice_of_the_run_and_expires_before_it():
    """A share gives a phase a deadline of its own inside the run's: the evidence
    phase runs before the first LLM call, and one hung host there must not spend
    the run and leave every later phase "skipped"."""
    now = {"t": 0.0}
    run = Deadline(100.0, clock=lambda: now["t"])
    share = run.share(0.25)
    assert share.remaining() == 25.0

    now["t"] = 30.0
    assert share.expired() and not run.expired()


def test_a_share_is_taken_from_what_is_left_not_from_the_whole_run():
    """Otherwise a phase starting late would be handed a budget the run cannot
    honour, and the cap would quietly stop capping anything."""
    now = {"t": 0.0}
    run = Deadline(100.0, clock=lambda: now["t"])
    now["t"] = 90.0
    assert run.share(0.25).remaining() == 2.5


def test_run_scout_skips_its_phases_when_the_budget_is_spent():
    llm = StubLLM({})
    entries = [make(models=[{"family": "old"}], source_urls=["https://x.ai/blog"])]
    evidence = Evidence(hits=[Hit("https://n.ai", "New tool", "free plan", "hn")], providers=["hn"])
    result = run_scout(llm, entries, [{"id": "x", "status": "fail", "detail": "boom"}],
                       lambda urls: {u: "the free tier will be discontinued" for u in urls},
                       TODAY, evidence=evidence, verifier=lambda e: None,
                       deadline=Deadline(0.0, clock=ticking(1.0)))
    assert result["skipped"] == ["discovery", "fixes", "retirement sweep", "generation check"]
    assert llm.prompts == []


@respx.mock
def test_forcing_a_backend_skips_the_ones_before_it():
    """A backend the chain never reaches while the primary answers is exercised
    by asking for it by name, which skips the ones before it."""
    primary = respx.post("https://primary.example/v1/chat/completions")
    spare = respx.post("https://spare.example/v1/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "spare"}}]}))
    with httpx.Client() as http:
        llm = LLMClient(custom_base_url="https://primary.example/v1", custom_model="m",
                        fallback_base_url="https://spare.example/v1", fallback_model="m2",
                        http=http, force="custom-fallback")
        assert llm.complete("hi") == "spare"
    assert spare.called and not primary.called
    assert llm.describe() == ("forced custom-fallback (configured: custom → custom-fallback → "
                              "ovh-anonymous) — answered by custom-fallback (m2)")


def test_forcing_a_backend_that_is_not_configured_is_an_error():
    """Falling through to another backend would defeat the point of asking for
    this one, and the run would report a green chain it never tested."""
    llm = LLMClient(force="gemini")  # no GEMINI_API_KEY configured
    with pytest.raises(RuntimeError, match="forced backend 'gemini' is not configured"):
        llm.complete("hi")


def test_auto_means_no_forced_backend():
    """A dispatch sends the input's default, "auto"; a scheduled run has no
    inputs and sends an empty string. Both mean the usual chain."""
    assert LLMClient(force="auto")._force is None
    assert LLMClient(force="")._force is None


def test_ask_retries_malformed_yaml_then_degrades():
    class FlakyLLM:
        def __init__(self, replies: list[str]):
            self.replies = replies

        def complete(self, prompt: str) -> str:
            return self.replies.pop(0)

    bad = "```yaml\nnew_entries:\n- id: x\n 百家乐 GLM-4.6 desencadenado\n```"
    good = "```yaml\nnew_entries: []\n```"
    assert _ask(FlakyLLM([bad, good]), "p") == {"new_entries": []}
    assert _ask(FlakyLLM([bad, bad]), "p") == {}


@respx.mock
def test_llm_chain_custom_endpoint_first():
    route = respx.post("https://nim.example/v1/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": "custom"}}]})
    )
    with httpx.Client() as http:
        llm = LLMClient(gemini_key="g", openrouter_key="o",
                        custom_base_url="https://nim.example/v1/", custom_model="m",
                        custom_key="k", http=http)
        assert llm.complete("hi") == "custom"
    assert route.calls[0].request.headers["Authorization"] == "Bearer k"


def watch(domain: str = "n.ai", checked_on: str = "2026-07-01") -> Watched:
    return Watched.model_validate({
        "domains": [domain], "name": "Watched Co", "checked_on": checked_on,
        "reason": "no zero-priced row in its catalog. Every model is metered",
        "reopen_if": "a zero-priced row appears"})


def source(name: str = "someone/a-list", checked_on: str = TODAY.isoformat()) -> Source:
    return Source.model_validate({
        "url": f"https://github.com/{name}", "name": name, "checked_on": checked_on,
        "reason": "carries no provider-level data", "reopen_if": "it starts publishing endpoints"})


def test_apply_new_rejects_a_service_the_watchlist_already_answered():
    """A watched service usually still serves a page, so without this the
    proposal would spend a live probe re-asking a question a human answered."""
    entries = [make()]
    added, rejected = apply_new(entries, [proposal(id="w", url="https://api.n.ai/v1")],
                                TODAY, watchlist=[watch()])
    assert added == []
    assert rejected == ["w: on the watchlist since 2026-07-01 — "
                        "no zero-priced row in its catalog. Every model is metered"]


def test_a_long_watch_reason_is_cut_by_length_not_at_the_first_full_stop():
    """The reasons are full of hostnames and prices, so splitting on '.' cuts
    'api.llm7.io' in half and reads as a typo in the PR body."""
    entries = [make()]
    long_reason = watch()
    long_reason.reason = "api.llm7.io serves 35 models and " + "every one of them is metered " * 8
    _, rejected = apply_new(entries, [proposal(id="w", url="https://api.n.ai/v1")],
                            TODAY, watchlist=[long_reason])
    quoted = rejected[0].split(" — ", 1)[1]
    assert quoted.startswith("api.llm7.io serves 35 models")
    assert quoted.endswith("…") and len(quoted) <= scout.WATCH_REASON_IN_PR


def test_a_delisted_row_leaves_its_domain_to_its_verdict():
    """A delisted row is the record of a row, not coverage of a vendor. Its
    verdict lives in the watchlist, which expires so the question comes back;
    if the row itself counted as coverage the scout would never raise the
    vendor again — nor see its evidence."""
    entries = [make(), make(id="gone", url="https://n.ai",
                            delisted={"on": TODAY, "reason": "no free lane"})]
    added, rejected = apply_new(entries, [proposal(id="w", url="https://api.n.ai/v1")], TODAY)
    assert added == ["w"] and rejected == []


def test_a_proposal_that_reuses_an_archived_rows_id_is_reported_not_dropped():
    """An id belongs to a published page for good. A vendor coming back under
    the id its archived row holds is news for the reviewer, who restores the
    row — silently skipping it as a duplicate would lose that lead."""
    entries = [make(id="gone", url="https://n.ai", delisted={"on": TODAY, "reason": "no free lane"})]
    added, rejected = apply_new(entries, [proposal(id="gone", url="https://n.ai")], TODAY)
    assert added == []
    assert rejected == ["gone: an archived row holds this id — if the offer is back, "
                        "restore that row instead of adding a second one"]


def test_an_expired_watch_verdict_lets_the_proposal_through():
    entries = [make()]
    stale = watch(checked_on=(TODAY - timedelta(days=WATCH_RECHECK_DAYS + 1)).isoformat())
    added, rejected = apply_new(entries, [proposal(id="w", url="https://api.n.ai/v1")],
                                TODAY, watchlist=[stale])
    assert added == ["w"] and rejected == []


def test_the_discovery_prompt_carries_only_verdicts_the_file_still_trusts():
    fresh, stale = watch("fresh.ai"), watch("stale.ai", checked_on="2026-01-01")
    text = scout.format_watchlist([fresh, stale], TODAY)
    assert "fresh.ai" in text and "reopen if: a zero-priced row appears" in text
    assert "stale.ai" not in text
    assert scout.format_watchlist([], TODAY) == "none"


def test_run_scout_reports_verdicts_due_for_a_recheck():
    """An expired verdict stops suppressing and appears in the PR body instead,
    so the question reaches a human."""
    expired = (TODAY - timedelta(days=WATCH_RECHECK_DAYS + 1)).isoformat()
    result = scout.run_scout(StubLLM({}), [make()], [], lambda urls: {}, TODAY,
                             watchlist=[watch("fresh.ai"), watch("stale.ai", checked_on=expired)])
    assert result["stale_watch"] == [f"Watched Co (checked {expired})"]


def test_run_scout_reports_sources_due_for_a_re_read():
    """Nothing else reopens sources.yaml, and the scout does not read those
    lists, so it carries the question to the PR body for a human."""
    expired = (TODAY - timedelta(days=SOURCE_RECHECK_DAYS + 1)).isoformat()
    future = (TODAY + timedelta(days=1)).isoformat()
    result = scout.run_scout(StubLLM({}), [make()], [], lambda urls: {}, TODAY,
                             sources=[source(), source("stale/list", checked_on=expired),
                                      source("future/list", checked_on=future)])
    assert result["stale_sources"] == [f"stale/list (read {expired})", f"future/list (read {future})"]


EMPTY_RUN = {"providers": [], "updates": [], "new": [], "rejected": [], "supersede": [],
             "suppressed": [], "supersede_filtered": [], "stale_watch": [], "stale_sources": [],
             "retired": [], "skipped": [], "unfixed": [], "llm_outages": []}


class DeadChainLLM:
    """What `LLMClient.complete` raises once every backend has failed."""

    unlisted_pins = ()

    def describe(self):
        return "unavailable"

    def complete(self, prompt: str) -> str:
        raise RuntimeError("all LLM backends failed: custom: HTTPStatusError: 402")


def test_a_phase_that_loses_every_backend_says_so_instead_of_going_quiet():
    """A run that could not think and a run that found nothing would write the
    same empty result, so a phase that lost every backend is named in
    `llm_outages`."""
    result = run_scout(DeadChainLLM(), [make(models=[{"family": "old"}])], [],
                       lambda urls: {}, TODAY)

    assert result["llm_outages"] == ["generation check"]
    # `skipped` is the phase that never asked, and the two mean opposite things
    # about the run.
    assert result["skipped"] == []


def test_main_writes_the_outage_the_workflows_last_step_reads(tmp_path, monkeypatch):
    save_registry(tmp_path / "registry.yaml", [make()])
    url = "https://newtool.dev/pricing?token=private"
    evidence = Evidence(hits=[Hit(url, "New tool", "Untrusted snippet", "hn")],
                        pages={url: "Raw evidence"})
    monkeypatch.setattr(scout, "gather_evidence", lambda *a, **k: evidence)
    monkeypatch.setattr(scout, "LLMClient", lambda **kwargs: DeadChainLLM())
    report = tmp_path / "discovery.json"
    monkeypatch.setattr(sys, "argv", _scout_argv(tmp_path, "--dry-run",
                                                "--discovery-report", str(report)))

    scout.main()

    assert json.loads((tmp_path / "scout-status.json").read_text()) == {
        "llm_outages": ["discovery"], "aborted": None, "feed_warnings": []}
    assert "discovery" in (tmp_path / "scout-pr.md").read_text()
    raw = report.read_text()
    assert json.loads(raw)["hits"] == [{
        "url": "https://newtool.dev/pricing", "source": "hn",
        "selected_for_prompt": True, "page": "read",
    }]
    assert all(secret not in raw for secret in ("private", "Raw evidence", "Untrusted snippet"))


def test_a_feed_that_went_quiet_reaches_the_status_file_and_the_pull_request(
        tmp_path, monkeypatch, capsys):
    """The warnings discovery collects about the curated feeds go where a human
    reads: the run's log, the pull request, and the status file the workflow's
    last step turns into annotations."""
    save_registry(tmp_path / "registry.yaml", [make()])
    warning = "someone/old-list: archived on GitHub, last pushed 2026-02-23"
    monkeypatch.setattr(scout, "gather_evidence",
                        lambda *a, **k: Evidence(feed_warnings=[warning]))
    monkeypatch.setattr(scout, "run_scout", lambda *a, **k: EMPTY_RUN)
    monkeypatch.setattr(sys, "argv", _scout_argv(tmp_path, "--dry-run"))

    scout.main()

    assert json.loads((tmp_path / "scout-status.json").read_text())["feed_warnings"] == [warning]
    assert f"Curated feeds that need a look: {warning}" in (tmp_path / "scout-pr.md").read_text()
    assert f"feed warning: {warning}" in capsys.readouterr().out


def test_main_keeps_a_candidate_tree_without_the_existing_row_repairs(tmp_path, monkeypatch):
    registry = tmp_path / "registry.yaml"
    parent = make()
    save_registry(registry, [parent])
    monkeypatch.setattr(scout, "utc_today", lambda: TODAY)
    monkeypatch.setattr(scout, "gather_evidence", lambda *a, **k: Evidence())

    def run(llm, entries, *args, **kwargs):
        entries[0].limits = "a change that fails the branch checks"
        entries.append(make(id="new1", url="https://n.ai"))
        return {**EMPTY_RUN, "new": ["new1"], "updates": [parent.id]}

    monkeypatch.setattr(scout, "run_scout", run)
    candidates = tmp_path / "candidates"
    monkeypatch.setattr(sys, "argv", _scout_argv(tmp_path, "--candidate-dir", str(candidates)))
    scout.main()

    original, added = load_registry(candidates / "registry.yaml")
    assert original == parent and added.id == "new1"
    assert load_registry(registry)[0].limits == "a change that fails the branch checks"
    assert "New entries (probe-verified): new1" in (candidates / "report.md").read_text()


@respx.mock
def test_unread_discovery_and_retirement_pages_keep_their_status_in_the_run_log(
        tmp_path, monkeypatch, capsys):
    url = "https://x.ai/blog"
    save_registry(tmp_path / "registry.yaml", [make(source_urls=[url])])
    warning = "https://newtool.dev/pricing: HTTP 429"
    monkeypatch.setattr(scout, "gather_evidence",
                        lambda *a, **k: Evidence(page_warnings=[warning]))
    respx.get(url).mock(return_value=httpx.Response(403, text="permanently shut down"))

    def run(llm, entries, failures, page_fetcher, *args, **kwargs):
        assert page_fetcher([url]) == {url: ""}
        return EMPTY_RUN

    monkeypatch.setattr(scout, "run_scout", run)
    monkeypatch.setattr(sys, "argv", _scout_argv(tmp_path, "--dry-run"))
    scout.main()
    log = capsys.readouterr().out
    assert f"page warning: {warning}" in log
    assert f"page warning: {url}: HTTP 403" in log
    assert "permanently shut down" not in log


def _scout_argv(tmp_path, *extra) -> list[str]:
    return ["freetier-scout", "--registry", str(tmp_path / "registry.yaml"),
            "--pr-body", str(tmp_path / "scout-pr.md"),
            "--failures", str(tmp_path / "none.json"),
            "--blocklist", str(tmp_path / "none.yaml"),
            "--dismissed", str(tmp_path / "none-dismissed.yaml"),
            "--watchlist", str(tmp_path / "none-watchlist.yaml"),
            "--sources", str(tmp_path / "none-sources.yaml"),
            "--status", str(tmp_path / "scout-status.json"), *extra]


def test_the_pr_body_carries_every_line_the_template_promises(tmp_path, monkeypatch):
    """The template is formatted once, in main, from the keys run_scout puts in
    the result, so a key added to one and not the other would fail nowhere but
    the scheduled run, after the verification commit is pushed."""
    save_registry(tmp_path / "registry.yaml", [make()])
    monkeypatch.setattr(scout, "gather_evidence", lambda *a, **k: Evidence())
    monkeypatch.setattr(scout, "run_scout", lambda *a, **k: {
        **EMPTY_RUN, "stale_sources": ["someone/a-list (read 2026-01-01)"]})
    monkeypatch.setattr(sys, "argv", _scout_argv(tmp_path, "--dry-run"))

    scout.main()

    body = (tmp_path / "scout-pr.md").read_text()
    assert "someone/a-list (read 2026-01-01)" in body
    assert f"older than {SOURCE_RECHECK_DAYS} days" in body


def test_the_pr_body_shows_the_bumps_it_filtered_out(tmp_path, monkeypatch):
    """A filter nobody can see is a filter nobody can correct."""
    save_registry(tmp_path / "registry.yaml", [make()])
    monkeypatch.setattr(scout, "gather_evidence", lambda *a, **k: Evidence())
    monkeypatch.setattr(scout, "run_scout", lambda *a, **k: {
        **EMPTY_RUN, "supersede_filtered": ["x: qwen3.8 → qwen3.8-max (a model of the same family)"]})
    monkeypatch.setattr(sys, "argv", _scout_argv(tmp_path, "--dry-run"))

    scout.main()

    assert "x: qwen3.8 → qwen3.8-max (a model of the same family)" in (
        tmp_path / "scout-pr.md").read_text()


def test_run_scout_hands_the_generation_check_its_page_reader():
    llm = StubLLM({"MODEL-GENERATIONS":
                   "```yaml\nsupersede:\n  - family: old\n    superseded_by: newer\n```"})
    result = run_scout(llm, [make(models=[{"family": "old"}])], [], lambda urls: {}, TODAY,
                       named=lambda e, f: False)
    assert result["supersede"] == []
    assert result["supersede_filtered"] == ["x: old → newer (not named where the row's probe reads)"]


def test_the_pr_body_says_how_many_hits_each_search_kept(tmp_path, monkeypatch):
    save_registry(tmp_path / "registry.yaml", [make()])
    monkeypatch.setattr(scout, "gather_evidence", lambda *a, **k: Evidence(
        hits=[Hit("https://n.dev", "N", "", "hn")], providers=["hn", "github"]))
    monkeypatch.setattr(scout, "run_scout", lambda *a, **k: {**EMPTY_RUN, "providers": ["hn", "github"]})
    monkeypatch.setattr(sys, "argv", _scout_argv(tmp_path, "--dry-run"))

    scout.main()

    assert "Discovery sources used: hn (1 hit kept), github (0 hits kept)" in (
        tmp_path / "scout-pr.md").read_text()


def test_answered_domains_are_the_current_watchlist_and_the_whole_blocklist():
    """What leaves the models.dev digest: the watchlist's current verdicts and
    the whole blocklist. An expired verdict's domain goes back in (see
    `answered_domains`)."""
    today = date(2026, 9, 5)
    watchlist = [
        Watched(domains=["current.ai", "api.current.ai"], name="Current", checked_on=today,
                reason="nothing free", reopen_if="a free lane"),
        Watched(domains=["expired.ai"], name="Expired",
                checked_on=today - timedelta(days=WATCH_RECHECK_DAYS + 1),
                reason="nothing free", reopen_if="a free lane"),
    ]
    blocklist = {"relay.example": "pooled access"}
    assert scout.answered_domains(watchlist, blocklist, today) == {
        "current.ai", "api.current.ai", "relay.example"}


def test_a_proposal_brings_no_tier_of_its_own():
    """A tier is read from Artificial Analysis by freetier-tiers, never taken
    from a model's say-so: a new family arrives without one, and a family the
    registry has already measured arrives with the registry's marks, so the
    pull request never contradicts one tier per family."""
    measured = make(id="known", models=[{"family": "glm-5.3", "tier": "frontier", "aa_model": "glm-5-3"}])
    entries = [measured]
    added, rejected = apply_new(entries, [{**proposal(), "free_part": "models", "models": [
        {"family": "glm-5.3", "tier": "strong"},
        {"family": "n-flash-1", "tier": "frontier", "aa_model": "made-up"}]}], TODAY)
    assert added == ["new1"] and rejected == []
    new = next(e for e in entries if e.id == "new1")
    assert [(m.family, m.tier, m.aa_model) for m in new.models] == [
        ("glm-5.3", "frontier", "glm-5-3"), ("n-flash-1", None, None)]


def test_an_update_keeps_the_marks_the_registry_measured():
    e = make(models=[{"family": "x-mini-2", "tier": "strong", "aa_model": "x-mini-2"}])
    entries = [e]
    applied, rejected = apply_updates(entries, [{"id": "x", "models": [
        {"family": "x-mini-2"}, {"family": "x-mini-3", "tier": "frontier"}]}])
    assert applied == ["x"] and rejected == []
    assert [(m.family, m.tier, m.aa_model) for m in entries[0].models] == [
        ("x-mini-2", "strong", "x-mini-2"), ("x-mini-3", None, None)]


@pytest.mark.parametrize("binding", [None, "reviewed-checkpoint"])
def test_a_scout_update_preserves_the_rows_own_measurement_decision(binding):
    model = {"family": "x-mini-2", "aa_auto": False, "aa_model": binding,
             "tier": "strong" if binding else None}
    entries = [make(models=[model]), make(id="peer", models=[
        {"family": "x-mini-2", "tier": "strong", "aa_model": "another-checkpoint"}])]
    before = entries[0].models[0]
    applied, rejected = apply_updates(entries, [{"id": "x", "models": [
        {"family": "x-mini-2", "tier": "frontier", "aa_model": "invented"}]}],
        verifier=lambda entry: pytest.fail("unchanged entry should not be re-probed"))
    assert applied == [] and rejected == []
    assert entries[0].models == [before]
    assert entries[1].models[0].aa_model == "another-checkpoint"
