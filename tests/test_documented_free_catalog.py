"""Documented free access is checked at the HTTP boundary.

FreeInference: https://doc.freeinference.org/models, checked 2026-12-07. The explicit Free table provides
the public entitlement; authenticated catalogs determine each key's access.
"""
import httpx
import pytest

from freetier_radar.prober import ProbeStatus, probe_entry


@pytest.mark.parametrize('access,slots,expected', [
    ('free', 4, ProbeStatus.PASS),
    ('paid', 4, ProbeStatus.FAIL),
    ('free', 2, ProbeStatus.STALE_IDS),
])
async def test_free_route_and_concurrency_check_docs_even_when_both_ids_exist(
        registry_entry, access, slots, expected):
    # https://cheapllm.shop/docs and /v1/models, checked 2026-12-17.
    entry = registry_entry('cheapllm-shop')
    docs = f"""deepseek-v4.1-flash-1017 Credit only, no free tier
    qwen4-35b-a3b is {access} with no hourly limit and needs no credit.
    Up to {slots} requests at once per account"""

    def respond(request):
        if request.url.path == '/docs':
            return httpx.Response(200, text=docs)
        if request.url.path == '/v1/models':
            return httpx.Response(200, json={'data': [{'id': mid} for mid in ('deepseek-v4.1-flash-1017', 'qwen4-35b-a3b')]})
        return httpx.Response(401)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is expected, result.detail


@pytest.mark.parametrize('glm_access,expected', [('Free', ProbeStatus.PASS), ('Pro', ProbeStatus.STALE_MODELS)])
async def test_documented_free_table_controls_models_when_catalog_is_access_filtered(registry_entry, glm_access, expected):
    entry = registry_entry('freeinference')
    api = entry.api.model_copy(update={'anthropic_base_url': None, 'codex': None})
    entry = entry.model_copy(update={'quotas': [], 'border': None, 'data_use': None, 'api': api})
    items = [('glm-5.3-flash', glm_access), ('deepseek-v4-flash', 'Free'), ('qwen3.6-35b', 'Free'),
             ('glm-5.2', 'Pro'), ('kimi-k2.7-code', 'Pro')]
    headers = ('Model ID', 'Access', 'Context', 'Max Output', 'Input', 'Highlights')
    cells = ''.join(f'<th>{header}</th>' for header in headers)
    rows = ''.join(f'<tr><td>{mid}</td><td>{access}</td><td>1M</td><td>8K</td><td>Text</td><td>Tools</td></tr>'
                   for mid, access in items)
    page = f'Models marked Free work for every account. FreeInference does not charge you. <table><tr>{cells}</tr>{rows}</table>'
    # Missing here means this public/access-filtered view lacks the ID. The
    # primary docs explicitly require the reader's authenticated catalog.
    calls = []
    def respond(request):
        calls.append(str(request.url))
        if str(request.url) == entry.probe.endpoint:
            return httpx.Response(200, text=page)
        assert str(request.url) == 'https://freeinference.org/v1/models'
        return httpx.Response(200, json={'data': [{'id': mid} for mid, _ in items if mid != 'glm-5.3-flash']})
    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is expected, result.detail
    assert calls == [entry.probe.endpoint]
