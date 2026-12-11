"""Documented free access is checked at the HTTP boundary.

FreeInference: https://doc.freeinference.org/models, checked 2026-12-07. The explicit Free table provides
the public entitlement; authenticated catalogs determine each key's access.
"""
import httpx
import pytest

from freetier_radar.prober import ProbeStatus, probe_entry


@pytest.mark.parametrize('current_input,minimum_input,expected', [
    (25000, 5000, ProbeStatus.PASS),
    (20000, 5000, ProbeStatus.STALE_IDS),
    (25000, 4000, ProbeStatus.STALE_IDS),
])
async def test_cheapllm_current_and_guaranteed_allowances_are_checked_independently(
        registry_entry, current_input, minimum_input, expected):
    # https://cheapllm.shop/docs and /terms, checked 2026-12-11.
    entry = registry_entry('cheapllm-shop')
    docs = f"""Free accounts get {current_input:,} input and 2,000 output tokens per hour on
    deepseek-v4.1-flash-1017. qwen4-35b-a3b is free with no hourly limit.
    Every account has a permanent free tier, per account over a rolling hour."""
    terms = f"""Every account keeps a free tier on the main model of at least {minimum_input:,}
    input tokens and 1,000 output tokens per hour, without a card."""
    def respond(request):
        if request.url.path == '/docs':
            return httpx.Response(200, text=docs)
        if request.url.path == '/terms':
            return httpx.Response(200, text=terms)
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
