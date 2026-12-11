import httpx
import pytest

from freetier_radar.models import Entry
from freetier_radar.prober import ProbeStatus, probe_entry


@pytest.mark.parametrize("change", ["none", "priced-output", "other-model", "two-rows",
                                    "other-host", "missing-module", "bad-record"])
async def test_free_prices_follow_the_current_model_record(change):
    home = "https://vendor.example/api"
    guide = "https://vendor.example/guide"
    label = "Model A / B"
    entry = Entry.model_validate({
        "id": "vendor", "name": "Vendor", "category": "api-free-tier", "url": home,
        "source_urls": [guide], "offering": "Free text generation for the two model IDs",
        "free_part": "models", "api": {"base_url": "https://vendor.example/v1",
            "auth": "api-key", "key_url": home, "openai_compatible": True, "model_ids": ["model-a", "model-b"]},
        "probe": {"type": "page-keywords", "endpoint": guide, "keywords": ["Free text generation for both models"],
                  "module_price_model": label}, "first_seen": "2026-01-01", "last_verified": "2026-12-01"})
    calls = []
    def serve(request):
        calls.append(str(request.url))
        if str(request.url) == guide:
            return httpx.Response(200, text="Free text generation for both models")
        if str(request.url) == home:
            src = "https://other.example/old.js" if change == "other-host" else "/assets/current.js"
            html = "" if change == "missing-module" else f'<script type="module" src="{src}"></script>'
            return httpx.Response(200, text=f"<html><head>{html}</head><body></body></html>",
                                  headers={"content-type": "text/html"})
        assert str(request.url) == "https://vendor.example/assets/current.js"
        name = "Other" if change == "other-model" else label
        cost = 1 if change == "priced-output" else 0
        record = (f'{{model:"{name}",kind:"chat",standard:{{input:0,output:0}},'
                  f'free:{{output:{cost},input:0}}}}')
        if change == "bad-record":
            record = record.replace("input:0}", "input:getRate()}")
        records = record + "," + record if change == "two-rows" else record
        return httpx.Response(200, text='const plans=['+records+'];',
                              headers={"content-type":"application/javascript"})
    async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
        result = await probe_entry(client, entry, attempts=1)
    if change == "none":
        assert result.status is ProbeStatus.PASS, result.detail
        assert "https://vendor.example/assets/current.js" in calls
    else:
        assert result.status is ProbeStatus.INCONCLUSIVE, result.detail
        assert "Free input and output prices" in result.detail
    assert not any("other.example" in u for u in calls)



@pytest.mark.parametrize("wrap", [
    "/* [{}] */", "// [{}]\n", "const note = '[{}]';",
    "const note = `[{}]`;", "const pattern = /[{}]/;",
])
def test_inert_price_records_cannot_supply_or_hide_a_model_price(wrap):
    from freetier_radar.module_prices import free_module_tariff

    row = '{model:"A",free:{input:0,output:0}}'
    inert = wrap.format(row)
    assert not free_module_tariff(inert, "A")
    assert free_module_tariff(inert + "\nconst rates=[" + row + "];", "A")
