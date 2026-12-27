import httpx
import pytest
import respx

from freetier_radar.models import Entry, _row_payload
from freetier_radar.prober import ProbeStatus, probe_entry


def card_entry(*, dated=False):
    api = {"base_url": "https://vendor.example/v1", "model_ids": ["org/m"]}
    cards = {"url_prefix": "https://vendor.example/card?id=chat%3A",
             "id_path": "id", "requires": {"lane.free": True}}
    if dated:
        cards["until_path"] = "lane.ends"
        api["model_access"] = {"org/m": {"until": "2027-01-01T00:00:00Z"}}
    else:
        api["model_ids"].insert(0, "ok")
    return Entry.model_validate({
        "id": "vendor", "name": "Vendor", "url": "https://vendor.example",
        "category": "api-free-tier", "offering": "Free chat models", "free_part": "models",
        "first_seen": "2026-09-01", "last_verified": "2026-10-05", "api": api,
        "probe": {"type": "page-keywords", "endpoint": "https://vendor.example/offer",
                  "keywords": ["Free chat models for developers"], "model_cards": cards},
    })


@pytest.mark.parametrize(("card", "expected"), [
    ({"id": "org/m", "lane": {"free": True}}, ProbeStatus.PASS),
    ({"id": "other", "lane": {"free": True}}, ProbeStatus.STALE_IDS),
    ({"id": "org/m", "lane": {"free": 1}}, ProbeStatus.STALE_IDS),
    ('{"id":"org/m","lane":{"free":false,"free":true}}', ProbeStatus.STALE_IDS),
    ({"detail": "Model card not found"}, ProbeStatus.STALE_IDS),
    (None, ProbeStatus.STALE_IDS),
])
@respx.mock
async def test_live_offer_checks_each_callable_card(card, expected):
    entry = card_entry()
    prefix = entry.probe.model_cards.url_prefix
    source = prefix + "org%2Fm"
    respx.get(entry.probe.endpoint).respond(200, text="Free chat models for developers")
    respx.get(prefix + "ok").respond(200, json={"id": "ok", "lane": {"free": True}})
    if isinstance(card, str):
        respx.get(source).respond(200, text=card)
    elif card:
        respx.get(source).respond(200, json=card)
    else:
        respx.get(source).respond(404)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is expected, result.detail
    assert source in Entry.model_validate(_row_payload(entry)).primary_sources
    assert source not in _row_payload(entry).get("source_urls", [])
    if expected != ProbeStatus.PASS:
        assert "org/m" in result.detail


@pytest.mark.parametrize(("dated", "deadline", "expected"), [
    (True, {"ends": "2027-01-01T05:00:00+05:00"}, ProbeStatus.PASS),
    (True, {"ends": "2026-12-31T23:59:59Z"}, ProbeStatus.STALE_IDS),
    (True, {"ends": "2027-01-01T00:00:00"}, ProbeStatus.STALE_IDS),
    (True, {"ends": None}, ProbeStatus.STALE_IDS),
    (False, {"ends": None}, ProbeStatus.PASS),
    (False, {"ends": "2027-01-01T00:00:00Z"}, ProbeStatus.STALE_IDS),
    (False, {"ends": "unknown"}, ProbeStatus.STALE_IDS),
    (False, {}, ProbeStatus.STALE_IDS),
])
@respx.mock
async def test_card_retirement_even_while_marked_free(dated, deadline, expected):
    entry = card_entry(dated=True)
    if not dated:
        entry.api.model_access.clear()
    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    respx.get(entry.card_sources["org/m"]).respond(200, json={"id": "org/m", "lane": {"free": True, **deadline}})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is expected, result.detail
    if expected is ProbeStatus.STALE_IDS:
        assert "lane.ends" in result.detail


def test_last_card_expires_and_keeps_its_evidence():
    from freetier_radar.models import expire_entries

    entry = card_entry(dated=True)
    row = _row_payload(entry)
    assert "source" not in row["api"]["model_access"]["org/m"]
    access = Entry.model_validate(row).api.model_access["org/m"]
    assert access.source == "https://vendor.example/card?id=chat%3Aorg%2Fm"
    expired, = expire_entries([entry], access.ends_at)
    assert not expired.api.model_ids and not expired.card_sources
    assert expired.retired_on == access.ends_at.date()
    assert Entry.model_validate(_row_payload(expired)).api.model_access["org/m"] == access
