"""Page evidence policy exercised through synchronous and asynchronous HTTP reads."""
import httpx
import pytest

from freetier_radar.discovery import Evidence, fetch_page_texts, format_evidence
from freetier_radar.models import Entry, utc_today
from freetier_radar.prober import (
    ProbeStatus, _fetch_page, probe_entry, probe_document, probe_page_url_sync, read_indices,
)
from freetier_radar.quotes import check_entries
from freetier_radar.scout import named_by_row, probe_check_sync

URL = "https://vendor.example/pricing"
QUOTE = "Our free tier stays available"


def entry() -> Entry:
    today = utc_today()
    return Entry.model_validate({
        "id": "vendor", "name": "Vendor", "category": "api-free-tier",
        "url": URL, "source_urls": [URL], "offering": "A free tier",
        "limits": f'The page says "{QUOTE}".',
        "first_seen": today, "last_verified": today,
        "probe": {"type": "page-keywords", "endpoint": URL, "keywords": [QUOTE]},
    })


@pytest.mark.parametrize("status", [200, 202, 302, 304, 401, 403, 404, 410, 429, 503])
async def test_all_page_readers_agree_on_which_bodies_can_supply_evidence(status):
    calls = []

    def answer(request):
        calls.append(request)
        return httpx.Response(status, text=QUOTE)

    transport = httpx.MockTransport(answer)
    unread = []
    accepted = status in (200, 202)
    with httpx.Client(transport=transport) as client:
        pages = fetch_page_texts([URL], client, on_unread=unread.append)
        assert pages == {URL: QUOTE if accepted else ""}
        assert unread == ([] if accepted else [f"{URL}: HTTP {status}"])
        assert probe_check_sync(entry(), client) == (None if accepted else f"HTTP {status}")
        assert named_by_row(client)(entry(), "absent-model") is (False if accepted else None)

    async with httpx.AsyncClient(transport=transport) as client:
        missing, unread = await check_entries([entry()], client)
        assert unread == ({} if accepted else {"vendor": [f"{URL}: HTTP {status}"]})
        assert [(m.quote, m.unverified) for m in missing] == ([] if accepted else [(QUOTE, True)])
        result = await probe_entry(client, entry(), attempts=2, backoff=0)
        expected = (ProbeStatus.PASS if accepted else ProbeStatus.FAIL if status in (404, 410)
                    else ProbeStatus.INCONCLUSIVE)
        assert result.status is expected
        if not accepted:
            assert f"HTTP {status}" in result.detail
        response, failure = await _fetch_page(client, URL, attempts=2, backoff=0)
        assert (response is not None) is accepted
        assert bool(failure) is not accepted
    # Only the two probe reads retry 5xx; quote and scout reads remain single-shot.
    assert len(calls) == (8 if status == 503 else 6)


@pytest.mark.parametrize('script_attrs,content,mount_attrs,rendered', [
    ('type="module"', '', 'id="root"', False),
    ('async', '', 'id="root"', False),
    ('defer', '', 'id="root"', False),
    ('type="module"', QUOTE, 'id="root"', True),
    ('type="module"', '<template data-mint="manifest">' + QUOTE + '</template>', 'id="root"', False),
    ('async', '', '', False),
    ('async', QUOTE, '', True),
    ('async', '<noscript>' + QUOTE + '</noscript>', '', False),
    ('async', '<noscript><div data-prerender-content="complete" data-prerender-route="/pricing">'
     '<p>' + QUOTE + '</p></div></noscript>', '', True),
    ('async', '<noscript><div data-prerender-content="complete" data-prerender-route="/elsewhere">'
     + QUOTE + '</div></noscript>', '', False),
    ('async', '<noscript><div data-prerender-content="complete" data-prerender-route="/pricing">'
     '<template>' + QUOTE + '</template></div></noscript>', '', False),
    ('async', '<script type="application/ld+json">{"@type":"FAQPage","mainEntity":'
     '[{"@type":"Question","name":"What is free?","acceptedAnswer":'
     '{"@type":"Answer","text":"' + QUOTE + '"}}]}</script>', '', True),
])
async def test_client_rendered_shell_is_unreadable_even_when_metadata_names_the_offer(tmp_path, rendered, script_attrs, content, mount_attrs):
    from freetier_radar import review

    body = ('<html><head><title>' + QUOTE + '</title>'
            '<script ' + script_attrs + ' src="/assets/index.js"></script></head>'
            '<body><div ' + mount_attrs + '>' + content + '</div></body></html>')
    def answer(request):
        return httpx.Response(200, text=body, headers={'content-type': 'text/html'})
    transport = httpx.MockTransport(answer)

    with httpx.Client(transport=transport) as client:
        unread = []
        pages = fetch_page_texts([URL], client, on_unread=unread.append)
        assert bool(pages[URL]) is rendered
        assert bool(unread) is (not rendered)
        assert (probe_check_sync(entry(), client) is None) is rendered
        assert named_by_row(client)(entry(), 'absent-model') is (False if rendered else None)

    async with httpx.AsyncClient(transport=transport) as client:
        missing, unread = await check_entries([entry()], client)
        assert bool(unread) is (not rendered)
        assert bool(missing) is (not rendered)
        if missing:
            assert missing[0].unverified
        result = await probe_entry(client, entry(), attempts=1, backoff=0)
        assert result.status is (ProbeStatus.PASS if rendered else ProbeStatus.INCONCLUSIVE)
        bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
        check = await review.fetch(client, URL, bundle, page=True)
        assert check['passed'] is rendered


@pytest.mark.parametrize('retry_after', ['120', 'Wed, 04 Nov 2026 00:00:00 GMT', 'invalid'])
async def test_a_source_503_with_an_unwaited_retry_after_stays_inconclusive(retry_after):
    calls = []
    def answer(request):
        calls.append(request)
        return httpx.Response(503, headers={'Retry-After': retry_after}, text=QUOTE)
    async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as client:
        result = await probe_entry(client, entry(), attempts=3, backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert retry_after in result.detail
    assert len(calls) == 1


@pytest.mark.parametrize("final_status", [200, 403])
async def test_redirect_evidence_comes_from_the_final_response(final_status):
    final_url = "https://vendor.example/current"

    def answer(request):
        if str(request.url) == URL:
            return httpx.Response(302, headers={"Location": final_url}, text="untrusted redirect body")
        return httpx.Response(final_status, text=QUOTE)

    transport = httpx.MockTransport(answer)
    unread = []
    with httpx.Client(transport=transport) as client:
        pages = fetch_page_texts([URL], client, on_unread=unread.append)
    assert pages == {URL: QUOTE if final_status == 200 else ""}
    assert unread == ([] if final_status == 200 else [f"{URL}: HTTP 403"])
    async with httpx.AsyncClient(transport=transport) as client:
        missing, unread = await check_entries([entry()], client)
        result = await probe_entry(client, entry(), backoff=0)
    assert len(missing) == (0 if final_status == 200 else 1)
    assert bool(unread) is (final_status != 200)
    assert result.status is (ProbeStatus.PASS if final_status == 200 else ProbeStatus.INCONCLUSIVE)


@pytest.mark.parametrize("status", [200, 302, 403, 503])
async def test_an_unread_index_cannot_choose_the_evidence_url(status):
    data = entry().model_dump()
    data["probe"]["follow"] = {"field": "docs"}
    e = Entry.model_validate(data)
    selected = "https://vendor.example/current"
    transport = httpx.MockTransport(lambda request: httpx.Response(status, json={"docs": selected}))
    with httpx.Client(transport=transport) as client:
        assert probe_page_url_sync(client, e.probe) == (selected if status == 200 else URL)
    async with httpx.AsyncClient(transport=transport) as client:
        indices = await read_indices(client, {URL}, 1, 0)
        assert probe_document(e.probe, indices) == (selected if status == 200 else None)


async def test_network_failure_keeps_diagnostics_without_inventing_page_evidence():
    def answer(request):
        raise httpx.ReadTimeout("private transport detail", request=request)

    transport = httpx.MockTransport(answer)
    unread = []
    with httpx.Client(transport=transport) as client:
        pages = fetch_page_texts([URL], client, on_unread=unread.append)
    assert pages == {URL: ""} and unread == [f"{URL}: ReadTimeout"]
    ev = Evidence(pages=pages, page_warnings=unread)
    assert URL not in format_evidence(ev)
    assert "private transport detail" not in format_evidence(ev)
    async with httpx.AsyncClient(transport=transport) as client:
        missing, unread = await check_entries([entry()], client)
        result = await probe_entry(client, entry(), attempts=2, backoff=0)
    assert len(missing) == 1 and missing[0].unverified
    assert unread == {"vendor": [f"{URL}: ReadTimeout"]}
    assert result.status is ProbeStatus.INCONCLUSIVE


async def test_a_redirect_loop_is_unread_instead_of_page_evidence():
    transport = httpx.MockTransport(lambda request: httpx.Response(
        302, headers={"Location": URL}, text=QUOTE))
    unread = []
    with httpx.Client(transport=transport, max_redirects=2) as client:
        assert fetch_page_texts([URL], client, on_unread=unread.append) == {URL: ""}
    assert unread == [f"{URL}: TooManyRedirects"]
    async with httpx.AsyncClient(transport=transport, max_redirects=2) as client:
        missing, unread = await check_entries([entry()], client)
        result = await probe_entry(client, entry(), attempts=2, backoff=0)
    assert len(missing) == 1 and missing[0].unverified
    assert unread == {"vendor": [f"{URL}: TooManyRedirects"]}
    assert result.status is ProbeStatus.INCONCLUSIVE


@pytest.mark.parametrize("change", ["", "another-route", "private", "deleted", "different-layout", "blank"])
async def test_only_the_current_public_document_supplies_text_from_an_empty_app(change):
    import json

    endpoint = "https://vendor.example/ide/privacy"
    ops = [{"insert": " " if change == "blank" else QUOTE}]
    zones = {"0": {"ops": ops}, "unused": {"ops": [{"insert": "stale navigation"}]}}
    node = {"componentType": "local.component.Text", "props": {"value": {"t": zones}}}
    metadata = {"app_id": "1", "lang": "en", "status": 1}
    doc = {**metadata, "scope": "public", "visibility": 1, "deleted": change == "deleted",
           "path": "elsewhere" if change == "another-route" else "privacy", "content": {"children": [node]}}
    state = {"isPublic": change != "private", "pageDetail": {**metadata, "path": "ide"},
             "docDetail": doc, "navigation": "stale navigation"}
    layout = {} if change == "different-layout" else state
    payload = json.dumps({"loaderData": {"$": state, "layout": layout}, "errors": None})
    body = ('<body><div id="root"></div><script src="/client.js"></script>'
            f'<script>window._ROUTER_DATA = {payload}</script></body>')
    transport = httpx.MockTransport(lambda _: httpx.Response(200, html=body))
    async with httpx.AsyncClient(transport=transport) as client:
        response, failure = await _fetch_page(client, endpoint, attempts=1, backoff=0)
    if change:
        assert response is None and failure
    else:
        assert response is not None and QUOTE in response.text
        assert "navigation" not in response.text
        assert response.extensions["page_read_attempts"][0]["body"] == body.encode()
