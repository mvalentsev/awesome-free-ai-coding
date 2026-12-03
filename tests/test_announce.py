from datetime import date, datetime, timedelta, timezone
from functools import partial
from pathlib import Path

import httpx
import pytest
import respx

from freetier_radar.announce import (
    MAX_AGE_DAYS, POST_LIMIT, POSTS_PER_RUN, Bluesky, Mastodon, channels_from_env, compose,
    event_key, half_configured, link_facets, load_ledger, run, select,
)
from freetier_radar.history import Event, EventType
from freetier_radar.models import Entry, save_registry
from test_history import append_history

TODAY = date(2026, 9, 6)
NOW = datetime(2026, 9, 6, 5, 30, tzinfo=timezone.utc)
PAGE = "https://mvalentsev.github.io/awesome-free-ai-coding/providers/"


def entry(**kw) -> Entry:
    d = {"id": "x", "name": "X", "category": "api-free-tier", "url": "https://x.ai",
         "offering": "Free inference on open models, no card",
         "first_seen": date(2026, 9, 1), "last_verified": TODAY,
         "probe": {"type": "page-keywords", "endpoint": "https://x.ai", "keywords": ["x-mini-2"]}}
    return Entry.model_validate({**d, **kw})


def event(kind: EventType, ts: datetime = NOW, **kw) -> Event:
    d = {"ts": ts, "event": kind, "id": "x", "name": "X", "url": "https://x.ai"}
    return Event.model_validate({**d, **kw})


def test_every_kind_of_event_composes_a_post_that_fits_and_links_the_row():
    """The post is the history line in a reader's feed: what happened, to whom,
    and one link to the page that carries the evidence. Bluesky's 300 is the
    tightest limit of the channels, so it is the limit for all of them."""
    by_id = {"x": entry()}
    for kind, words in ((EventType.ADDED, "New on the free-LLM radar"),
                        (EventType.ARCHIVED, "Archived"),
                        (EventType.RESTORED, "Back"),
                        (EventType.MODELS, "free models changed")):
        text = compose(event(kind, detail="3 failed probes", models=["a", "b"]), by_id)
        assert words in text and "X" in text and PAGE + "x/" in text, (kind, text)
        assert len(text) <= POST_LIMIT
    # a row that was deleted has no page any more; the list itself is the link
    gone = compose(event(EventType.REMOVED, id="gone", name="Gone"), by_id)
    assert "Delisted" in gone and "github.com/mvalentsev/awesome-free-ai-coding" in gone


def test_a_delisting_post_carries_the_reason_the_archive_keeps():
    """A delisted row is in the Archive with its reason and its page, so the post
    says why and links there instead of to the front of the list."""
    by_id = {"gone": entry(id="gone", name="Gone",
                           delisted={"on": TODAY, "reason": "the free lane is gone"})}
    text = compose(event(EventType.REMOVED, id="gone", name="Gone"), by_id)
    assert "the free lane is gone" in text and PAGE + "gone/" in text
    archived = compose(event(EventType.ARCHIVED, detail="vendor-announced shutdown on 2026-09-01"),
                       {"x": entry()})
    assert "stops verifying" not in archived


def test_a_long_offer_is_cut_at_a_word_and_the_link_always_survives():
    by_id = {"x": entry(offering="word " * 120)}
    text = compose(event(EventType.ADDED), by_id)
    assert len(text) <= POST_LIMIT
    assert text.endswith(PAGE + "x/")
    assert "…" in text and "wor…" not in text


def test_a_post_names_the_free_models_from_the_log_and_still_fits():
    """A post names the free models from the history line, as `offering` names
    none. A row of dozens names as many as fit and how many more: the link is
    never the part that gives way."""
    by_id = {"x": entry()}
    added = compose(event(EventType.ADDED, models=["kimi-k3", "glm-5.3"]), by_id)
    assert "Free models: kimi-k3, glm-5.3" in added and "Free inference on open models" in added
    plain = compose(event(EventType.ADDED), by_id)
    assert "Verified by a live probe" in plain
    many = [f"model-number-{i}" for i in range(35)]
    for kind in (EventType.ADDED, EventType.MODELS):
        text = compose(event(kind, models=many), by_id)
        assert len(text) <= POST_LIMIT, (kind, len(text))
        assert text.endswith(PAGE + "x/") and "model-number-0" in text
        assert " more" in text, text


def test_link_facets_use_utf8_byte_offsets():
    """Bluesky addresses rich text by UTF-8 byte, not by character: the dash
    before the URL is one character and three bytes, so offsets counted in
    characters would put the facet two bytes early."""
    text = "New — https://example.org/p/ · done"
    facets = link_facets(text)
    assert len(facets) == 1
    start, end = facets[0]["index"]["byteStart"], facets[0]["index"]["byteEnd"]
    assert text.encode("utf-8")[start:end].decode() == "https://example.org/p/"
    assert facets[0]["features"][0]["uri"] == "https://example.org/p/"


def test_select_takes_the_recent_unannounced_events_oldest_first_and_capped():
    """Enabling a channel a month after the list started must not replay the
    whole history into a new account's feed: only the last MAX_AGE_DAYS count,
    at most POSTS_PER_RUN a run, in the order they happened."""
    old = event(EventType.ADDED, ts=NOW - timedelta(days=MAX_AGE_DAYS + 1), id="old")
    recent = [event(EventType.ADDED, ts=NOW - timedelta(hours=h), id=f"r{h}")
              for h in range(POSTS_PER_RUN + 3)]
    done = {(event_key(recent[-1]), "bluesky")}
    chosen = select([old, *recent], done, "bluesky", NOW)
    assert old not in chosen
    assert recent[-1] not in chosen  # already announced on this channel
    assert len(chosen) == POSTS_PER_RUN
    assert chosen == sorted(chosen, key=lambda ev: ev.ts)
    # the same event is still due on a channel that has not posted it
    assert recent[-1] in select([old, *recent], done, "mastodon", NOW)


def test_no_channel_configured_means_no_post_and_no_ledger(tmp_path: Path):
    reg, hist, ledger = tmp_path / "registry.yaml", tmp_path / "history.jsonl", tmp_path / "announced.jsonl"
    save_registry(reg, [entry()])
    append_history(hist, [event(EventType.ADDED)])
    assert channels_from_env({}) == []
    posted = run(hist, reg, ledger, env={}, now=NOW)
    assert posted == [] and not ledger.exists()


@pytest.mark.parametrize('deploys', [False, True])
@respx.mock
def test_scheduled_announcement_waits_for_its_pages_commit(tmp_path, monkeypatch, deploys):
    from freetier_radar import announce, indexnow

    reg, hist, ledger = tmp_path / 'registry.yaml', tmp_path / 'history.jsonl', tmp_path / 'announced.jsonl'
    save_registry(reg, [entry()])
    append_history(hist, [event(EventType.ADDED)])
    target, old = 'a' * 40, 'b' * 40
    polls = []
    deployed = iter([old, target if deploys else old])
    api = 'https://api.github.com/repos/mvalentsev/awesome-free-ai-coding/deployments'

    def pages(request):
        sha = next(deployed)
        polls.append(sha)
        return httpx.Response(200, json=[{'sha': sha, 'id': 42, 'environment': 'github-pages'}])

    respx.get(api).mock(side_effect=pages)
    respx.get(api + '/42/statuses').respond(
        200, json=[{'state': 'success', 'environment_url': indexnow.PAGES_URL}])
    monkeypatch.setattr(announce, 'wait_for_pages', partial(indexnow.wait_for_pages,
                                                          attempts=2, sleep=lambda _: None), raising=False)
    env = {'MASTODON_BASE_URL': 'https://fosstodon.org/', 'MASTODON_ACCESS_TOKEN': 'tok'}

    def post(request):
        assert polls[-1] == target
        return httpx.Response(200, json={'url': 'https://fosstodon.org/@radar/1'})

    delivered = respx.post('https://fosstodon.org/api/v1/statuses').mock(side_effect=post)

    posted = run(hist, reg, ledger, env, now=NOW, after_pages_build=target)
    assert polls == [old, target if deploys else old]
    assert delivered.call_count == len(posted) == int(deploys)
    assert ledger.exists() is deploys
    if deploys:
        assert delivered.calls[0].request.headers['Idempotency-Key'] == event_key(event(EventType.ADDED))


@respx.mock
def test_bluesky_and_mastodon_post_each_event_once_and_the_ledger_remembers(tmp_path: Path):
    reg, hist, ledger = tmp_path / "registry.yaml", tmp_path / "history.jsonl", tmp_path / "announced.jsonl"
    save_registry(reg, [entry(), entry(id="y", name="Y")])
    append_history(hist, [event(EventType.ADDED), event(EventType.ARCHIVED, id="y", name="Y",
                                                         detail="3 failed probes")])
    session = respx.post("https://bsky.social/xrpc/com.atproto.server.createSession").mock(
        return_value=httpx.Response(200, json={"accessJwt": "jwt", "did": "did:plc:abc"}))
    record = respx.post("https://bsky.social/xrpc/com.atproto.repo.createRecord").mock(
        return_value=httpx.Response(200, json={"uri": "at://did:plc:abc/app.bsky.feed.post/1", "cid": "c"}))
    toot = respx.post("https://fosstodon.org/api/v1/statuses").mock(
        return_value=httpx.Response(200, json={"id": "1", "url": "https://fosstodon.org/@radar/1"}))
    env = {"BLUESKY_HANDLE": "radar.bsky.social", "BLUESKY_APP_PASSWORD": "pw",
           "MASTODON_BASE_URL": "https://fosstodon.org/", "MASTODON_ACCESS_TOKEN": "tok"}
    posted = run(hist, reg, ledger, env=env, now=NOW)
    assert len(posted) == 4 and session.call_count == 1 and record.call_count == 2 and toot.call_count == 2
    # the record is what Bluesky needs: repo, collection, a typed record with byte facets
    import json
    body = json.loads(record.calls[0].request.content)
    assert body["repo"] == "did:plc:abc" and body["collection"] == "app.bsky.feed.post"
    assert body["record"]["$type"] == "app.bsky.feed.post" and body["record"]["facets"][0]["index"]["byteStart"] > 0
    assert record.calls[0].request.headers["Authorization"] == "Bearer jwt"
    # Mastodon gets the idempotency key of the event, so a retried run cannot double-post
    assert toot.calls[0].request.headers["Idempotency-Key"] == event_key(event(EventType.ADDED))
    assert toot.calls[0].request.headers["Authorization"] == "Bearer tok"
    assert len(load_ledger(ledger)) == 4
    # a second run has nothing left to say
    assert run(hist, reg, ledger, env=env, now=NOW) == []


@respx.mock
def test_a_channel_that_fails_is_retried_next_run_and_does_not_stop_the_other(tmp_path: Path):
    reg, hist, ledger = tmp_path / "registry.yaml", tmp_path / "history.jsonl", tmp_path / "announced.jsonl"
    save_registry(reg, [entry()])
    append_history(hist, [event(EventType.ADDED)])
    respx.post("https://bsky.social/xrpc/com.atproto.server.createSession").mock(
        return_value=httpx.Response(500))
    toot = respx.post("https://fosstodon.org/api/v1/statuses").mock(
        return_value=httpx.Response(200, json={"id": "1", "url": "https://fosstodon.org/@radar/1"}))
    env = {"BLUESKY_HANDLE": "radar.bsky.social", "BLUESKY_APP_PASSWORD": "pw",
           "MASTODON_BASE_URL": "https://fosstodon.org", "MASTODON_ACCESS_TOKEN": "tok"}
    posted = run(hist, reg, ledger, env=env, now=NOW)
    assert [p["channel"] for p in posted] == ["mastodon"] and toot.call_count == 1
    assert load_ledger(ledger) == {(event_key(event(EventType.ADDED)), "mastodon")}


@respx.mock
def test_a_dry_run_posts_nothing_and_records_nothing(tmp_path: Path, capsys):
    reg, hist, ledger = tmp_path / "registry.yaml", tmp_path / "history.jsonl", tmp_path / "announced.jsonl"
    save_registry(reg, [entry()])
    append_history(hist, [event(EventType.ADDED)])
    route = respx.post(url__regex=r".*").mock(return_value=httpx.Response(200, json={}))
    env = {"MASTODON_BASE_URL": "https://fosstodon.org", "MASTODON_ACCESS_TOKEN": "tok"}
    posted = run(hist, reg, ledger, env=env, now=NOW, dry_run=True)
    assert posted == [] and not route.called and not ledger.exists()
    assert "New on the free-LLM radar: X" in capsys.readouterr().out


def test_channels_need_both_halves_of_their_credentials():
    assert [c.name for c in channels_from_env({"BLUESKY_HANDLE": "h", "BLUESKY_APP_PASSWORD": "p"})] == ["bluesky"]
    assert channels_from_env({"BLUESKY_HANDLE": "h"}) == []
    assert [c.name for c in channels_from_env({"MASTODON_BASE_URL": "https://m.example", "MASTODON_ACCESS_TOKEN": "t"})] == ["mastodon"]
    assert isinstance(channels_from_env({"BLUESKY_HANDLE": "h", "BLUESKY_APP_PASSWORD": "p"})[0], Bluesky)
    assert isinstance(channels_from_env({"MASTODON_BASE_URL": "https://m.example", "MASTODON_ACCESS_TOKEN": "t"})[0], Mastodon)


def test_the_digest_lists_the_rows_in_the_order_every_page_does():
    """The digest's tables follow the list's own order, the card tie rule
    included: a row that needs a card never leads the no-card rows it ties with."""
    from freetier_radar.announce import build_digest
    rows = [entry(id="card", name="A Card", rank=5, card_required=True),
            entry(id="free", name="B Free", rank=5)]
    _, body = build_digest(rows, [], TODAY)
    table = body.split("## Every live offer")[1]
    assert table.index("[B Free]") < table.index("[A Card]")


def test_half_a_credential_is_said_so_in_the_run_log(tmp_path, capsys):
    """Half a channel's credentials configures nothing, and the run's log says
    which half is missing: a secret mistyped in the repository settings would
    otherwise post nothing and look like a quiet week."""
    assert half_configured({"BLUESKY_HANDLE": "h", "MASTODON_ACCESS_TOKEN": "t"}) == [
        "announce: bluesky posts nothing — BLUESKY_HANDLE is set and BLUESKY_APP_PASSWORD is not",
        "announce: mastodon posts nothing — MASTODON_ACCESS_TOKEN is set and MASTODON_BASE_URL "
        "is not"]
    assert half_configured({"BLUESKY_HANDLE": "h", "BLUESKY_APP_PASSWORD": "p"}) == []
    run(tmp_path / "history.jsonl", tmp_path / "registry.yaml", tmp_path / "announced.jsonl",
        {"BLUESKY_HANDLE": "h"})
    assert "bluesky posts nothing" in capsys.readouterr().out


def _digest_fixture(tmp_path: Path):
    from freetier_radar.models import save_registry
    reg, hist, ledger = tmp_path / "registry.yaml", tmp_path / "history.jsonl", tmp_path / "announced.jsonl"
    save_registry(reg, [entry(rank=1), entry(id="y", name="Y", category="aggregator", rank=2),
                        entry(id="dead", name="Dead", probe_failures=3)])
    append_history(hist, [
        event(EventType.ADDED, ts=datetime(2026, 8, 20, tzinfo=timezone.utc)),
        event(EventType.ARCHIVED, ts=datetime(2026, 8, 28, tzinfo=timezone.utc), id="dead",
              name="Dead", detail="3 failed probes"),
        # July is not "last month" on a September run
        event(EventType.ADDED, ts=datetime(2026, 7, 3, tzinfo=timezone.utc), id="y", name="Y"),
    ])
    return reg, hist, ledger


def test_the_monthly_digest_is_the_list_in_one_article(tmp_path: Path):
    """One article a month on a site with readers and a search rank: the state
    of the list, what changed last month, every live row with its page. Built
    from the registry, so it can never name an offer the list stopped backing."""
    from freetier_radar.announce import build_digest
    from freetier_radar.history import load_history
    from freetier_radar.models import load_registry
    reg, hist, _ = _digest_fixture(tmp_path)
    title, body = build_digest(load_registry(reg), load_history(hist), TODAY)
    assert "September 2026" in title and "2 verified" in title
    assert "## What changed in August" in body
    assert "Archived" in body and "Dead" in body and "3 failed probes" in body
    assert body.index("## What changed in August") < body.index("## Every live offer")
    assert PAGE + "x/" in body and PAGE + "y/" in body
    # the archived row is history, not an offer
    live = body.split("## Every live offer")[1]
    assert "Dead" not in live
    assert "github.com/mvalentsev/awesome-free-ai-coding" in body


@respx.mock
def test_the_digest_goes_out_once_a_month_and_the_ledger_remembers(tmp_path: Path):
    from freetier_radar.announce import digest_key
    reg, hist, ledger = _digest_fixture(tmp_path)
    article = respx.post("https://dev.to/api/articles").mock(
        return_value=httpx.Response(201, json={"url": "https://dev.to/radar/free-llm-apis-sept-2026"}))
    env = {"DEVTO_API_KEY": "k"}
    posted = run(hist, reg, ledger, env=env, now=NOW)
    assert [p["channel"] for p in posted] == ["devto"] and posted[0]["key"] == digest_key(TODAY)
    import json
    sent = json.loads(article.calls[0].request.content)["article"]
    assert sent["published"] is True and "September 2026" in sent["title"] and sent["tags"]
    assert article.calls[0].request.headers["api-key"] == "k"
    # same month, nothing more; next month, a new one
    assert run(hist, reg, ledger, env=env, now=NOW) == []
    october = datetime(2026, 10, 5, tzinfo=timezone.utc)
    assert [p["key"] for p in run(hist, reg, ledger, env=env, now=october)] == ["digest|2026-10"]


@respx.mock
def test_a_dry_run_prints_the_digest_and_sends_nothing(tmp_path: Path, capsys):
    reg, hist, ledger = _digest_fixture(tmp_path)
    route = respx.post(url__regex=r".*").mock(return_value=httpx.Response(201, json={}))
    assert run(hist, reg, ledger, env={"DEVTO_API_KEY": "k"}, now=NOW, dry_run=True) == []
    assert not route.called and not ledger.exists()
    assert "September 2026" in capsys.readouterr().out
