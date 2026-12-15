import httpx
import pytest
import respx

from freetier_radar.models import Entry, _row_payload
from freetier_radar.prober import ProbeStatus, probe_entry


@pytest.mark.parametrize(("card", "expected"), [
    ({"id": "org/m", "lane": {"free": True}}, ProbeStatus.PASS),
    ({"id": "other", "lane": {"free": True}}, ProbeStatus.STALE_IDS),
    ({"id": "org/m", "lane": {"free": 1}}, ProbeStatus.STALE_IDS),
    ({"detail": "Model card not found"}, ProbeStatus.STALE_IDS),
    (None, ProbeStatus.STALE_IDS),
])
@respx.mock
async def test_live_offer_checks_each_callable_card(card, expected):
    prefix = "https://vendor.example/card?id=chat%3A"
    source = prefix + "org%2Fm"
    entry = Entry.model_validate({
        "id": "vendor", "name": "Vendor", "url": "https://vendor.example",
        "category": "api-free-tier", "offering": "Free chat models",
        "first_seen": "2026-09-01", "last_verified": "2026-10-05",
        "api": {"base_url": "https://vendor.example/v1", "model_ids": ["ok", "org/m"]},
        "probe": {"type": "page-keywords", "endpoint": "https://vendor.example/offer",
                  "keywords": ["Free chat models for developers"],
                  "model_cards": {"url_prefix": prefix,
                                  "id_path": "id", "requires": {"lane.free": True}}},
    })
    respx.get(entry.probe.endpoint).respond(200, text="Free chat models for developers")
    respx.get(prefix + "ok").respond(200, json={"id": "ok", "lane": {"free": True}})
    if card:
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
