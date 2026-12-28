import httpx
import pytest
import respx

from freetier_radar.discovery import (
    OFFER_CATALOG_URL, Evidence, Hit, _feed_excerpt, domain_of, fetch_page_texts, format_evidence,
    gather_evidence, github_headers, github_search, hn_search, models_dev_digest, tavily_search,
)
from freetier_radar.models import Entry, known_domains

MODELS_DEV = "https://models.dev/api.json"


@pytest.fixture(autouse=True)
def no_live_offer_catalog(monkeypatch):
    monkeypatch.setattr("freetier_radar.discovery.OFFER_CATALOG_URL", "")


def provider(pid, api, *costs, doc=None, name=None):
    """One models.dev provider: a cost pair per model, in that catalog's shape."""
    return {
        "id": pid, "name": name or pid.title(), "api": api, "doc": doc,
        "models": {f"m{i}": {"id": f"{pid}/m{i}", "cost": {"input": c[0], "output": c[1]}}
                   for i, c in enumerate(costs)},
    }


def test_domain_of():
    assert domain_of("https://www.x.ai/pricing?a=1") == "x.ai"
    assert domain_of("https://sub.x.ai/") == "sub.x.ai"


@respx.mock
def test_tavily_search():
    respx.post("https://api.tavily.com/search").mock(return_value=httpx.Response(
        200, json={"results": [{"url": "https://a.dev", "title": "A", "content": "free tier"},
                               {"title": "no url, skipped"}]}
    ))
    with httpx.Client() as c:
        hits = tavily_search(c, "key", "free llm api")
    assert hits == [Hit("https://a.dev", "A", "free tier", "tavily")]


@respx.mock
def test_hn_search_falls_back_to_item_link():
    respx.get("https://hn.algolia.com/api/v1/search").mock(return_value=httpx.Response(
        200, json={"hits": [{"url": "https://c.dev", "title": "C"},
                            {"url": None, "title": "Ask HN", "objectID": "42"}]}
    ))
    with httpx.Client() as c:
        hits = hn_search(c, "free llm api")
    assert hits[0].url == "https://c.dev"
    assert hits[1].url == "https://news.ycombinator.com/item?id=42"


@respx.mock
def test_github_search_filters_low_stars():
    respx.get("https://api.github.com/search/repositories").mock(return_value=httpx.Response(
        200, json={"items": [
            {"html_url": "https://github.com/a/big", "full_name": "a/big",
             "description": "free llm", "stargazers_count": 500},
            {"html_url": "https://github.com/a/tiny", "full_name": "a/tiny",
             "description": "", "stargazers_count": 3},
        ]}
    ))
    with httpx.Client() as c:
        hits = github_search(c, "free llm api")
    assert [h.url for h in hits] == ["https://github.com/a/big"]


@respx.mock
def test_gather_evidence_keyless_dedup_and_filters(monkeypatch):
    import freetier_radar.discovery as disc
    monkeypatch.setattr(disc, "CURATED_FEEDS", ["https://raw.example.com/list.md"])
    respx.get("https://hn.algolia.com/api/v1/search").mock(return_value=httpx.Response(
        200, json={"hits": [{"url": "https://newtool.dev/pricing", "title": "New tool"},
                            {"url": "https://newtool.dev/pricing", "title": "dup"},
                            {"url": "https://reddit.com/r/thread", "title": "noise"},
                            {"url": "https://x.ai/known", "title": "already covered"}]}
    ))
    respx.get("https://api.github.com/search/repositories").mock(return_value=httpx.Response(
        200, json={"items": []}
    ))
    respx.get("https://raw.example.com/list.md").mock(return_value=httpx.Response(200, text="- curated"))
    respx.get("https://newtool.dev/pricing").mock(return_value=httpx.Response(
        200, text="<html><body>Generous free tier</body></html>"
    ))
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={}))
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], {"x.ai"}, env={}, http=c)
    assert [h.url for h in ev.hits] == ["https://newtool.dev/pricing"]
    assert ev.pages["https://newtool.dev/pricing"].strip() == "Generous free tier"
    assert ev.feeds == {"https://raw.example.com/list.md": "- curated"}
    assert ev.providers == ["hn", "curated-feeds"]
    assert ev.search_outcomes["github"] == {"q1": 0}


@respx.mock
def test_search_page_and_prompt_budgets_include_later_sources(monkeypatch):
    import freetier_radar.discovery as disc
    monkeypatch.setattr(disc, "CURATED_FEEDS", ())
    respx.post("https://api.tavily.com/search").mock(return_value=httpx.Response(429))
    early = [f"https://hn{i}.example/" for i in range(4)]
    later = "https://github.com/newvendor/new-tool"
    respx.get("https://hn.algolia.com/api/v1/search").mock(return_value=httpx.Response(
        200, json={"hits": [{"url": url} for url in early]}))
    respx.get("https://api.github.com/search/repositories").mock(return_value=httpx.Response(
        200, json={"items": [{"html_url": later, "stargazers_count": 25}]}))
    pages = respx.get(url__regex=r"^https://(hn\d\.example|github\.com/newvendor)/").mock(
        return_value=httpx.Response(200, text="<html><body>Free plan</body></html>"))
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={}))

    with httpx.Client() as client:
        evidence = gather_evidence(["free plan"], set(), {"TAVILY_API_KEY": "test"},
                                   http=client, max_pages=2)

    assert [str(call.request.url) for call in pages.calls] == [early[0], later]
    assert later in format_evidence(evidence, max_hits=2)
    assert evidence.search_outcomes == {
        "tavily": {"free plan": "HTTP 429"},
        "hn": {"free plan": 4},
        "github": {"free plan": 1},
    }


@respx.mock
def test_a_repository_hit_survives_when_the_registry_cites_other_repositories(monkeypatch):
    """What the GitHub search is for: an open-source gateway nobody has listed.
    Rows on github.com (Copilot's, the Codex row's source) cover their own
    owners' repositories, not every repository on the host."""
    import freetier_radar.discovery as disc
    monkeypatch.setattr(disc, "CURATED_FEEDS", [])
    respx.get("https://hn.algolia.com/api/v1/search").mock(
        return_value=httpx.Response(200, json={"hits": []}))
    respx.get("https://api.github.com/search/repositories").mock(return_value=httpx.Response(
        200, json={"items": [
            {"html_url": "https://github.com/newvendor/free-llm-gateway",
             "full_name": "newvendor/free-llm-gateway", "description": "free tier",
             "stargazers_count": 90},
            {"html_url": "https://github.com/openai/codex", "full_name": "openai/codex",
             "description": "", "stargazers_count": 90000},
        ]}))
    respx.get("https://github.com/newvendor/free-llm-gateway").mock(
        return_value=httpx.Response(200, text="<html><body>readme</body></html>"))
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={}))
    listed = [Entry.model_validate({
        "id": i, "name": i, "category": "agent-cli", "url": url, "source_urls": sources,
        "offering": "o", "probe": {"type": "page-keywords", "endpoint": url,
                                   "keywords": ["free for every signed-in user"]},
        "first_seen": "2026-07-19", "last_verified": "2026-07-19",
    }) for i, url, sources in [
        ("github-copilot-free", "https://github.com/features/copilot", []),
        ("openai-codex-cli", "https://developers.openai.com/codex",
         ["https://github.com/openai/codex"]),
    ]]
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], known_domains(listed), env={}, http=c)
    assert [h.url for h in ev.hits] == ["https://github.com/newvendor/free-llm-gateway"]


def test_a_search_whose_every_hit_was_filtered_is_reported_with_zero_kept():
    """A source is listed when it answers, with how many of its hits the filter
    kept, so a search that feeds the model nothing reads as "0 hits kept", not
    as a working source."""
    ev = Evidence(hits=[Hit("https://n.dev", "N", "", "hn"), Hit("https://m.dev", "M", "", "hn")],
                  providers=["hn", "github", "curated-feeds"])
    assert ev.describe_providers() == "hn (2 hits kept), github (0 hits kept), curated-feeds"


def test_a_feed_that_fits_the_limit_is_read_whole():
    assert _feed_excerpt("- one lead", limit=100) == "- one lead"


def test_an_oversized_feed_is_read_from_both_ends():
    """A feed over the limit keeps both ends and drops the middle: a list can keep
    its provider-to-URL map at the very end, and the middle is model rows for
    providers both ends already name."""
    text = "HEAD" + "x" * 200 + "TAIL"
    excerpt = _feed_excerpt(text, limit=100)
    assert excerpt.startswith("HEAD") and excerpt.endswith("TAIL")
    assert "108 characters elided" in excerpt


@respx.mock
def test_gather_evidence_stores_the_excerpt_not_the_whole_feed(monkeypatch):
    import freetier_radar.discovery as disc
    monkeypatch.setattr(disc, "CURATED_FEEDS", ["https://raw.example.com/list.md"])
    monkeypatch.setattr(disc, "FEED_TEXT_LIMIT", 80)
    respx.get("https://hn.algolia.com/api/v1/search").mock(
        return_value=httpx.Response(200, json={"hits": []}))
    respx.get("https://api.github.com/search/repositories").mock(
        return_value=httpx.Response(200, json={"items": []}))
    respx.get("https://raw.example.com/list.md").mock(
        return_value=httpx.Response(200, text="first provider" + "." * 100 + "last provider"))
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={}))
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], set(), env={}, http=c)
    feed = ev.feeds["https://raw.example.com/list.md"]
    assert feed.startswith("first provider") and feed.endswith("last provider")


@respx.mock
def test_a_feed_url_fragment_starts_the_read_at_that_heading(monkeypatch):
    """A fragment names the heading the read starts from, for a list whose table
    sits mid-file with prose at both ends (OmniRoute's FREE_TIERS.md); a heading
    the file no longer carries falls back to the whole file rather than to
    nothing."""
    import freetier_radar.discovery as disc
    feed = "https://raw.example.com/FREE_TIERS.md#per-provider-free-tier"
    monkeypatch.setattr(disc, "CURATED_FEEDS", [feed])
    monkeypatch.setattr(disc, "FEED_TEXT_LIMIT", 120)
    respx.get("https://hn.algolia.com/api/v1/search").mock(
        return_value=httpx.Response(200, json={"hits": []}))
    respx.get("https://api.github.com/search/repositories").mock(
        return_value=httpx.Response(200, json={"items": []}))
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={}))
    page = ("# Free Tiers\n" + "methodology prose. " * 40 +
            "\n## Per-provider free-tier (refreshed 2026-09-02)\n| `nara` | recurring |\n")
    route = respx.get("https://raw.example.com/FREE_TIERS.md").mock(
        return_value=httpx.Response(200, text=page))
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], set(), env={}, http=c)
    assert route.called
    assert ev.feeds[feed].startswith("## Per-provider free-tier")
    assert "`nara`" in ev.feeds[feed] and "methodology prose" not in ev.feeds[feed]

    route.mock(return_value=httpx.Response(200, text="# Renamed\n| `nara` | recurring |\n"))
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], set(), env={}, http=c)
    assert ev.feeds[feed] == "# Renamed\n| `nara` | recurring |\n"


def _quiet_searches():
    respx.get("https://hn.algolia.com/api/v1/search").mock(
        return_value=httpx.Response(200, json={"hits": []}))
    respx.get("https://api.github.com/search/repositories").mock(
        return_value=httpx.Response(200, json={"items": []}))
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={}))


@respx.mock
def test_curated_directory_keeps_middle_providers_and_key_links_with_one_read(monkeypatch):
    """nejib1/Free-LLM, checked 2026-11-06: its directory and key table
    together exceed the excerpt budget; both contain distinct service leads."""
    import freetier_radar.discovery as disc
    url = "https://raw.githubusercontent.com/nejib1/Free-LLM/HEAD/README.md"
    feeds = [feed for feed in disc.CURATED_FEEDS if feed.startswith(url + "#")]
    monkeypatch.setattr(disc, "CURATED_FEEDS", feeds)
    _quiet_searches()
    body = ("## Provider Directory\n" + "other model details\n" * 850 +
            "### One-time trial credits\n"
            "| [Middle provider](https://middle.example/free) | Recurring free quota |\n" +
            "## Quick Reference — Base URLs & API Keys\n" +
            "| Middle provider | [Get key](https://middle.example/keys) |\n" +
            "other connection details\n" * 870 + "## Guides & Tutorials\n")
    route = respx.get(url).mock(return_value=httpx.Response(200, text=body))
    respx.get("https://api.github.com/repos/nejib1/Free-LLM").mock(
        return_value=httpx.Response(200, json={"archived": False}))
    with httpx.Client() as client:
        evidence = gather_evidence(["q1"], set(), env={}, http=client)
    rendered = format_evidence(evidence)
    assert "https://middle.example/free" in rendered
    assert "Recurring free quota" in rendered
    assert "https://middle.example/keys" in rendered
    assert "".join(evidence.feeds.values()) == body.partition("## Guides")[0]
    assert not evidence.feed_warnings
    assert route.call_count == 1


@respx.mock
def test_numbered_directory_and_linked_provider_headings_keep_all_offers(monkeypatch):
    import freetier_radar.discovery as disc

    repo = "open-free-llm-api/awesome-freellm-apis"
    url = f"https://raw.githubusercontent.com/{repo}/HEAD/README.md"
    monkeypatch.setattr(disc, "CURATED_FEEDS", [f for f in disc.CURATED_FEEDS if f.startswith(url + "#")])
    _quiet_searches()
    directory = "## Contents\n## 47 Free Provider Directory\n| Provider | Access |\n## Top Free Models\n"
    details = ("## Provider Details\n" + "| free model | 10 RPM |\n" * 600 +
               '### <img src="icon" /> <a href="https://example.org/">Cloudflare Workers AI</a>\n' +
               "| free model | 5 RPM |\n" * 600)
    route = respx.get(url).respond(200, text="intro\n" + directory + details + "## One-Click Setup\n")
    metadata = respx.get(f"https://api.github.com/repos/{repo}").respond(200, json={"archived": False})
    with httpx.Client() as client:
        ev = gather_evidence(["q1"], set(), env={}, http=client)
    assert not ev.feed_warnings and not ev.feed_overflow
    assert "".join(ev.feeds.values()) == directory + details
    assert route.call_count == metadata.call_count == 1


@respx.mock
def test_omniroute_reaches_the_prompt_with_the_complete_table_and_corrections(monkeypatch):
    import freetier_radar.discovery as disc

    url = "https://raw.githubusercontent.com/cheaper-inference/OmniRoute/HEAD/docs/reference/FREE_TIERS.md"
    monkeypatch.setattr(disc, "CURATED_FEEDS", [feed for feed in disc.CURATED_FEEDS if feed.startswith(url + "#")])
    _quiet_searches()
    table = "## Per-provider free-tier (catalog audited)\n\n" + "| Known | Free with an account |\n" * 410
    change = "- Corrected terms: https://provider.example/pricing has a limited trial.\n"
    corrections = "## What changed since the shipped catalog (`freeNote`)\n\n"
    corrections += change + "- An unrelated older note from the feed.\n" * 220
    route = respx.get(url).mock(return_value=httpx.Response(200, text=table+corrections+"## Glossary\n"))
    respx.get("https://api.github.com/repos/cheaper-inference/OmniRoute").respond(200, json={"archived": False})
    with httpx.Client() as client:
        evidence = gather_evidence(["q1"], set(), env={}, http=client)
    assert list(evidence.feeds.values()) == [table, corrections]
    assert change.strip() in format_evidence(evidence)
    assert not evidence.feed_warnings
    assert route.call_count == 1


@respx.mock
def test_directory_budget_stays_with_its_source_and_reports_real_overflow(monkeypatch):
    import freetier_radar.discovery as disc

    url = "https://raw.example.com/list.md"
    other = "https://raw.example.com/other.md"
    feeds = disc._sections(url, "first", "second", "end")
    monkeypatch.setattr(disc, "CURATED_FEEDS", [*feeds, other])
    monkeypatch.setattr(disc, "FEED_TEXT_LIMIT", 120)
    _quiet_searches()
    first = "## First\n" + "a" * 220 + "\n"
    second = "## Second\nshort\n"
    respx.get(url).respond(200, text=first + second + "## End\n")
    respx.get(other).respond(200, text="short")
    with httpx.Client() as client:
        ev = gather_evidence([], set(), env={}, http=client)
    assert list(ev.feed_overflow) == feeds[:1]
    assert ev.feeds[feeds[1]] == second
    assert ev.feeds[other] == "short"


@respx.mock
def test_a_feed_that_degrades_says_so_instead_of_going_quiet(monkeypatch):
    """A feed that cannot be read, whose fragment's heading is gone, or that has
    outgrown the excerpt reaches the run's log as one line saying what to do
    about it."""
    import freetier_radar.discovery as disc
    gone = "https://raw.example.com/gone.md"
    moved = "https://raw.example.com/moved.md#provider-table"
    grown = "https://raw.example.com/grown.md"
    fine = "https://raw.example.com/fine.md"
    monkeypatch.setattr(disc, "CURATED_FEEDS", [gone, moved, grown, fine])
    monkeypatch.setattr(disc, "FEED_TEXT_LIMIT", 100)
    _quiet_searches()
    respx.get(gone).mock(return_value=httpx.Response(404))
    respx.get("https://raw.example.com/moved.md").mock(
        return_value=httpx.Response(200, text="# Renamed\n| nara | recurring |\n"))
    respx.get(grown).mock(return_value=httpx.Response(200, text="x" * 400))
    respx.get(fine).mock(return_value=httpx.Response(200, text="| nara | recurring |\n"))
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], set(), env={}, http=c)
    assert ev.feed_warnings == [
        "raw.example.com/gone.md: not read — HTTP 404",
        "raw.example.com/moved.md: no heading matches #provider-table any more, so the "
        "whole file was read",
        "raw.example.com/grown.md: 300 of its 400 characters (75%) never reach the scout "
        "— point the feed at the part that is the list",
    ]
    assert gone not in ev.feeds and fine in ev.feeds


@respx.mock
def test_even_small_feed_overflow_keeps_the_omitted_public_link_without_its_query(monkeypatch):
    import freetier_radar.discovery as disc

    feed = "https://raw.example.com/provider-list.md"
    monkeypatch.setattr(disc, "CURATED_FEEDS", [feed])
    monkeypatch.setattr(disc, "FEED_TEXT_LIMIT", 240)
    _quiet_searches()
    url = "https://vendor.example/pricing?access=private"
    body = "p" * 182 + "\n" + url + "\n" + "t" * 62
    respx.get(feed).respond(200, text=body)
    with httpx.Client() as client:
        evidence = gather_evidence(["q1"], set(), env={}, http=client)
    overflow = evidence.discovery_report()["feed_overflow"][feed]
    assert overflow == {"section_characters": len(body), "omitted_characters": len(body)-240,
                        "omitted_urls": ["https://vendor.example/pricing"]}
    assert evidence.feed_warnings
    assert "private" not in repr(overflow)


@respx.mock
def test_a_fragment_can_name_where_the_list_ends_too(monkeypatch):
    """`#from:until` stops at the first heading after the start whose anchor
    begins with `until`, for a list whose table sits between a pitch and a longer
    catalog (awesome-freellm-apis). GitHub anchors carry no colon, so the pair
    cannot be mistaken for one heading; an end the file no longer has reads on
    to the end of the file."""
    import freetier_radar.discovery as disc
    feed = "https://raw.example.com/README.md#provider-directory:best-free-models"
    monkeypatch.setattr(disc, "CURATED_FEEDS", [feed])
    _quiet_searches()
    page = ("# List\nthe pitch\n## Provider Directory\n| nara | recurring |\n"
            "## Quick Reference\n| nara | https://router.bynara.id |\n"
            "## Best Free Models by Provider\n| nara | glm |\n## Links\n")
    route = respx.get("https://raw.example.com/README.md").mock(
        return_value=httpx.Response(200, text=page))
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], set(), env={}, http=c)
    assert ev.feeds[feed] == ("## Provider Directory\n| nara | recurring |\n"
                              "## Quick Reference\n| nara | https://router.bynara.id |\n")
    assert ev.feed_warnings == []

    route.mock(return_value=httpx.Response(200, text=page.replace("Best Free Models", "Top Models")))
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], set(), env={}, http=c)
    assert ev.feeds[feed].startswith("## Provider Directory") and ev.feeds[feed].endswith("## Links\n")
    assert "no end heading matches #best-free-models" in ev.feed_warnings[0]


def test_a_github_call_carries_the_token_only_where_one_is_given():
    """The search, a feed's archive check and the Pages build read GitHub's API
    with one set of headers; with no token the call goes keyless."""
    assert github_headers("t0k") == {"Accept": "application/vnd.github+json",
                                     "Authorization": "Bearer t0k"}
    assert github_headers(None) == github_headers("") == {"Accept": "application/vnd.github+json"}


@respx.mock
def test_an_archived_list_is_named_as_one(monkeypatch):
    """A feed whose GitHub repository is archived still answers 200 on every run,
    so the warning names it as a list that no longer changes."""
    import freetier_radar.discovery as disc
    old = "https://raw.githubusercontent.com/someone/old-list/HEAD/README.md"
    live = "https://raw.githubusercontent.com/someone/live-list/HEAD/README.md"
    monkeypatch.setattr(disc, "CURATED_FEEDS", [old, live])
    _quiet_searches()
    respx.get(old).mock(return_value=httpx.Response(200, text="| a |\n"))
    respx.get(live).mock(return_value=httpx.Response(200, text="| b |\n"))
    repo = respx.get("https://api.github.com/repos/someone/old-list").mock(
        return_value=httpx.Response(200, json={"archived": True,
                                                "pushed_at": "2026-02-23T16:51:38Z"}))
    respx.get("https://api.github.com/repos/someone/live-list").mock(
        return_value=httpx.Response(200, json={"archived": False}))
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], set(), env={"GITHUB_TOKEN": "t"}, http=c)
    assert ev.feed_warnings == [
        "someone/old-list: archived on GitHub, last pushed 2026-02-23 — its list no "
        "longer changes; put it down in sources.yaml"]
    assert repo.calls.last.request.headers["Authorization"] == "Bearer t"


def test_every_github_feed_is_read_at_the_branch_its_repository_works_on():
    """A branch named in the URL goes on answering 200 after a project moves its
    work to another branch, serving a copy that no longer changes; HEAD follows
    the repository's default branch."""
    from urllib.parse import urlparse

    from freetier_radar.discovery import CURATED_FEEDS
    github = [f for f in CURATED_FEEDS if urlparse(f).netloc == "raw.githubusercontent.com"]
    assert github
    for feed in github:
        owner, repo, ref = urlparse(feed).path.split("/")[1:4]
        assert ref == "HEAD", f"{owner}/{repo} is read at {ref!r}, not at HEAD"


@respx.mock
def test_gather_evidence_collects_the_models_dev_digest(monkeypatch):
    import freetier_radar.discovery as disc
    monkeypatch.setattr(disc, "CURATED_FEEDS", [])
    respx.get("https://hn.algolia.com/api/v1/search").mock(
        return_value=httpx.Response(200, json={"hits": []}))
    respx.get("https://api.github.com/search/repositories").mock(
        return_value=httpx.Response(200, json={"items": []}))
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={
        "newgw": provider("newgw", "https://api.newgw.com/v1", (0, 0)),
        "known": provider("known", "https://api.known.ai/v1", (0, 0)),
    }))
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], {"known.ai"}, env={}, http=c)
    assert "newgw" in ev.digests[MODELS_DEV] and "known" not in ev.digests[MODELS_DEV]
    assert "models.dev" in ev.providers


@respx.mock
def test_gather_evidence_opens_no_connection_once_its_budget_is_gone():
    """Nothing is mocked here on purpose: respx raises on any request, so a phase
    that starts spending a budget it does not have fails loudly instead of
    quietly eating the LLM phases' share of the run."""
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], set(), env={}, http=c, time_left=lambda: 0.0)
    assert ev.is_empty() and ev.providers == []


@respx.mock
def test_gather_evidence_keeps_what_it_paid_for_when_the_budget_runs_out(monkeypatch):
    """Partial evidence is still evidence. The phase stops buying more; it does
    not throw away the hits it already has. Neither the page nor the feed is
    mocked — fetching either one after the budget is gone is the failure."""
    import freetier_radar.discovery as disc
    monkeypatch.setattr(disc, "CURATED_FEEDS", ["https://raw.example.com/list.md"])
    budget = {"left": 30.0}

    def spend_it_all(request):
        budget["left"] = 0.0
        return httpx.Response(200, json={"hits": [{"url": "https://newtool.dev/pricing",
                                                   "title": "New tool"}]})

    respx.get("https://hn.algolia.com/api/v1/search").mock(side_effect=spend_it_all)
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], set(), env={}, http=c, time_left=lambda: budget["left"])
    assert [h.url for h in ev.hits] == ["https://newtool.dev/pricing"]
    assert ev.pages == {} and ev.feeds == {}
    assert ev.providers == ["hn"]


@respx.mock
def test_fetch_page_texts_stops_at_the_deadline():
    """Ten arbitrary hosts, 30 seconds of read timeout each: the loop is where an
    unbounded evidence phase actually runs out of run."""
    budget = {"left": 30.0}

    def spend_it_all(request):
        budget["left"] = 0.0
        return httpx.Response(200, text="<p>first</p>")

    respx.get("https://a.dev").mock(side_effect=spend_it_all)
    with httpx.Client() as c:
        pages = fetch_page_texts(["https://a.dev", "https://b.dev"], c,
                                 time_left=lambda: budget["left"])
    assert list(pages) == ["https://a.dev"]


def test_discovery_keeps_failed_page_diagnostics_out_of_the_prompt(monkeypatch):
    import freetier_radar.discovery as discovery
    url = "https://newtool.dev/pricing"
    monkeypatch.setattr(discovery, "_searchers", lambda client, env: [
        ("hn", lambda query: [Hit(url, "New tool", "A discovery lead", "hn")])])
    monkeypatch.setattr(discovery, "CURATED_FEEDS", ())
    monkeypatch.setattr(discovery, "models_dev_digest", lambda *args: "")
    transport = httpx.MockTransport(lambda request: httpx.Response(
        403, text="This service has been permanently shut down."))
    with httpx.Client(transport=transport) as client:
        ev = gather_evidence(["query"], set(), {}, http=client)
    assert ev.pages == {url: ""}
    assert ev.page_warnings == [f"{url}: HTTP 403"]
    assert "permanently shut down" not in format_evidence(ev)
    assert "HTTP 403" not in format_evidence(ev)


@respx.mock
def test_a_page_fetch_never_outlives_the_budget_it_is_spending():
    """Checking the clock between requests bounds how many are made; capping the
    request itself is what stops one hung host from spending what is left."""
    route = respx.get("https://slow.dev").mock(return_value=httpx.Response(200, text="ok"))
    with httpx.Client() as c:
        fetch_page_texts(["https://slow.dev"], c, time_left=lambda: 4.0)
    timeout = route.calls.last.request.extensions["timeout"]
    assert timeout == {"connect": 4.0, "read": 4.0, "write": 4.0, "pool": 4.0}


@respx.mock
def test_a_page_fetch_keeps_its_own_timeout_when_the_budget_is_wide():
    """The cap only ever shrinks: with the run's budget intact the fetch keeps
    the timeouts the module set for it."""
    route = respx.get("https://ok.dev").mock(return_value=httpx.Response(200, text="ok"))
    with httpx.Client() as c:
        fetch_page_texts(["https://ok.dev"], c, time_left=lambda: 900.0)
    timeout = route.calls.last.request.extensions["timeout"]
    assert timeout == {"connect": 10.0, "read": 30.0, "write": 30.0, "pool": 30.0}


@respx.mock
def test_page_text_is_the_page_and_not_its_machinery():
    """Scripts, styles, menus, footers and the JavaScript-required notice are
    dropped, so the character cap is spent on the page's own words and a menu's
    "Deprecations" is no retirement signal. JSON-LD stays: Freebuff prints most
    of its FAQ answers only there."""
    respx.get("https://p.dev").mock(return_value=httpx.Response(200, text=(
        '<html><head><style>.nav{color:red}</style>'
        '<script>window.__d={"retired":true}</script>'
        '<script type="application/ld+json">{"@type":"Question","name":"Is it free?"}</script>'
        '</head><body><nav>Release notes Deprecations Libraries</nav>'
        '<noscript>Please enable JavaScript</noscript>'
        '<p>Free tier: <!-- -->1,000<!-- --> requests a day</p>'
        '<template data-mint="manifest">This product is discontinued.</template>'
        '<!-- This product will be retired soon. -->'
        '<footer>Product shut down notices</footer></body></html>')))
    with httpx.Client() as c:
        text = fetch_page_texts(["https://p.dev"], c)["https://p.dev"]
    assert "Free tier: 1,000 requests a day" in text
    assert "Is it free?" in text
    for noise in ("Deprecations", "retired", "discontinued", "shut down", "enable JavaScript", "color:red"):
        assert noise not in text


@respx.mock
def test_a_json_page_is_kept_as_it_is():
    """A JSON body skips the tag stripper, which would read a "<" in a model's
    description as a tag and eat everything up to the next ">"."""
    respx.get("https://c.dev/models").mock(return_value=httpx.Response(
        200, json=[{"name": "fast", "description": "for prompts < 4k tokens"},
                   {"name": "big", "description": "everything > that"}],
    ))
    with httpx.Client() as c:
        text = fetch_page_texts(["https://c.dev/models"], c)["https://c.dev/models"]
    assert '"big"' in text and "everything > that" in text


@respx.mock
def test_the_digest_names_a_provider_with_a_zero_cost_row():
    """models.dev carries a machine-readable price per model, so a provider with
    a zero-cost row is a lead: the digest names it with its API, its count of
    free rows and their ids."""
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={
        "newgw": provider("newgw", "https://api.newgw.com/v1", (0, 0), (1.5, 3.0),
                          doc="https://newgw.com/docs", name="NewGW"),
        "paidgw": provider("paidgw", "https://api.paidgw.com/v1", (1.0, 2.0)),
    }))
    with httpx.Client() as c:
        digest = models_dev_digest(c, known_domains=set())
    assert "newgw (NewGW)" in digest and "https://api.newgw.com/v1" in digest
    assert "1/2 rows at cost 0" in digest and "newgw/m0" in digest
    assert "paidgw" not in digest


@respx.mock
def test_the_digest_leaves_out_what_the_curated_files_already_answer():
    """A digest that re-proposes the registry is noise the scout pays for twice."""
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={
        "known": provider("known", "https://api.known.ai/v1", (0, 0)),
        "sub": provider("sub", "https://api.sub.known.ai/v1", (0, 0)),
    }))
    with httpx.Client() as c:
        digest = models_dev_digest(c, known_domains={"known.ai"})
    assert digest == ""


@respx.mock
def test_the_digest_leaves_out_a_local_runtime():
    """LMStudio and its kin publish a loopback address and a catalog of models
    priced 0 — free because you are the one hosting them, which is not an offer
    anyone can be pointed at."""
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={
        "lmstudio": provider("lmstudio", "http://127.0.0.1:1234/v1", (0, 0)),
        "local": provider("local", "http://localhost:8080/v1", (0, 0)),
    }))
    with httpx.Client() as c:
        assert models_dev_digest(c, known_domains=set()) == ""


@respx.mock
def test_the_digest_says_what_a_zero_in_this_catalog_does_not_mean():
    """A zero in models.dev can be a price in another currency or usage a
    subscription pays for (the *-coding-plan providers), so the digest carries
    that caveat for the scout."""
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={
        "newgw": provider("newgw", "https://api.newgw.com/v1", (0, 0)),
    }))
    with httpx.Client() as c:
        digest = models_dev_digest(c, known_domains=set())
    assert "subscription" in digest and "currency" in digest


@respx.mock
def test_the_digest_is_empty_rather_than_raising_when_the_catalog_is_down():
    """An optional source must never sink the phase that carries the others."""
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(503))
    with httpx.Client() as c:
        assert models_dev_digest(c, known_domains=set()) == ""


def test_format_evidence_renders_a_digest_under_its_own_heading():
    ev = Evidence(digests={MODELS_DEV: "- newgw (NewGW) ..."})
    text = format_evidence(ev)
    assert "DERIVED FROM" in text and MODELS_DEV in text and "- newgw (NewGW) ..." in text


def test_format_evidence_and_is_empty():
    assert Evidence().is_empty()
    ev = Evidence(hits=[Hit("https://a.dev", "A", "snippet", "hn")],
                  pages={"https://a.dev": "text", "https://empty.dev": ""},
                  feeds={"https://feed.md": "- item"})
    text = format_evidence(ev)
    assert "- [hn] A — https://a.dev :: snippet" in text
    assert "PAGE https://a.dev:\ntext" in text
    assert "https://empty.dev" not in text
    assert "CURATED FEED https://feed.md" in text


@respx.mock
def test_the_digest_leaves_out_a_provider_whose_only_url_is_a_code_host():
    """A package page or a repository (an npm package, a GitHub repo) names a
    client, not a vendor, so nothing on it can be matched to the registry or
    probed as an offer."""
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={
        "pkg": provider("pkg", None, (0, 0), doc="https://www.npmjs.com/package/@pkg/provider"),
        "repo": provider("repo", None, (0, 0), doc="https://github.com/org/repo"),
    }))
    with httpx.Client() as c:
        assert models_dev_digest(c, known_domains=set()) == ""


@respx.mock
def test_gather_evidence_keeps_an_answered_domain_out_of_the_digest_but_in_the_hits(monkeypatch):
    """A watchlist verdict is a zero somebody already followed, so its digest
    line is prompt spent twice; a search hit about the same vendor is the fresh
    evidence a reopen_if is waiting for, so it stays."""
    import freetier_radar.discovery as disc
    monkeypatch.setattr(disc, "CURATED_FEEDS", [])
    respx.get("https://hn.algolia.com/api/v1/search").mock(
        return_value=httpx.Response(200, json={"hits": [
            {"url": "https://watched.ai/blog/free-lane", "title": "Watched opens a free lane"}]}))
    respx.get("https://api.github.com/search/repositories").mock(
        return_value=httpx.Response(200, json={"items": []}))
    respx.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={
        "newgw": provider("newgw", "https://api.newgw.com/v1", (0, 0)),
        "watched": provider("watched", "https://api.watched.ai/v1", (0, 0)),
    }))
    with httpx.Client() as c:
        ev = gather_evidence(["q1"], set(), env={}, http=c, max_pages=0,
                             answered_domains={"watched.ai"})
    assert "newgw" in ev.digests[MODELS_DEV] and "watched" not in ev.digests[MODELS_DEV]
    assert [h.url for h in ev.hits] == ["https://watched.ai/blog/free-lane"]


@respx.mock(assert_all_called=False)
def test_offer_catalog_adds_new_links_without_replacing_search_evidence(respx_mock, monkeypatch):
    import freetier_radar.discovery as disc

    catalog = OFFER_CATALOG_URL
    monkeypatch.setattr(disc, "OFFER_CATALOG_URL", catalog)
    monkeypatch.setattr(disc, "CURATED_FEEDS", [])
    vendor = "https://new.example/pricing"
    record = {"category": "coding", "updatedAt": "2026-11-30T00:00:00Z",
              "headline": "Third-party claim", "status": "listed"}
    feed = respx_mock.get(catalog).mock(return_value=httpx.Response(200, json={"offers": [
        {**record, "vendorUrl": vendor + "?ref=listing"},
        {**record, "vendorUrl": vendor},
        {**record, "vendorUrl": "https://known.example/pricing"},
        {**record, "vendorUrl": "https://blocked.example/pricing"},
        {**record, "vendorUrl": "https://127.0.0.1/pricing"},
        {**record, "category": "audio", "vendorUrl": "https://voice.example/pricing"},
        {**record, "category": "api-credits", "vendorUrl": "https://second.example/pricing"},
    ]}))
    respx_mock.get("https://hn.algolia.com/api/v1/search").mock(
        return_value=httpx.Response(200, json={"hits": [{"url": vendor, "title": "Independent search title"}]}))
    respx_mock.get("https://api.github.com/search/repositories").mock(
        return_value=httpx.Response(200, json={"items": []}))
    respx_mock.get(MODELS_DEV).mock(return_value=httpx.Response(200, json={}))
    read_urls = []

    def read_public_page(url, time_left):
        read_urls.append(url)
        return httpx.Response(200, text="<p>Only vendor text</p>",
                              request=httpx.Request("GET", url))

    monkeypatch.setattr(disc, "read_public_page", read_public_page)
    with httpx.Client() as client:
        evidence = gather_evidence(["q1"], {"known.example"}, {}, http=client, max_pages=1,
                                   answered_domains={"blocked.example"})

    assert feed.called
    assert read_urls == [vendor]
    assert "Only vendor text" in format_evidence(evidence)
    assert "Independent search title" in format_evidence(evidence)
    assert "Third-party claim" not in format_evidence(evidence)
    report = evidence.discovery_report()
    assert report["offer_catalog"] == {"url": catalog, "status": "read"}
    assert [(h["url"], h["page"], h["source"]) for h in report["hits"]] == [
        (vendor, "read", "hn"),
        ("https://second.example/pricing", "not_fetched", disc.OFFER_CATALOG_SOURCE)]
