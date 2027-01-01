import json
import uuid
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest
import respx

from freetier_radar.models import ApiInfo, CodexRoute, DataUse, Entry, FreePart, ModelFamily, load_registry, save_registry
from freetier_radar.prober import (
    ProbeResult, ProbeStatus, _amain, apply_results, check_content, family_named, for_a_human,
    free_list_dates, is_model_stale, probe_entry,
)

BASE = {
    "id": "x",
    "name": "X",
    "category": "api-free-tier",
    "url": "https://x.ai",
    "offering": "stuff",
    "first_seen": date(2026, 1, 1),
    "last_verified": date(2026, 1, 1),
}


def api_entry() -> Entry:
    return Entry.model_validate({
        **BASE,
        "models": [{"family": "qwen3-coder", "tier": "strong"}],
        "probe": {
            "type": "api-models",
            "endpoint": "https://api.x.ai/v1/models",
            "free_marker": ":free",
        },
    })


def page_entry() -> Entry:
    return Entry.model_validate({
        **BASE,
        "id": "pagey",
        "probe": {
            "type": "page-keywords",
            "endpoint": "https://x.ai/pricing",
            "keywords": ["qwen3-coder", "free tier", "no credit card"],
        },
    })


@pytest.mark.parametrize(("named_id", "identity", "status", "finding"), [
    ("model-stable", "This route serves Model 2026.", ProbeStatus.PASS, ""),
    ("model-stable", "This route serves Model Preview.", ProbeStatus.STALE_IDS, "identity quote"),
    ("model-stable-preview", "This route serves Model 2026.", ProbeStatus.STALE_MODELS, "page does not name"),
])
@respx.mock
async def test_page_api_rechecks_a_named_callable_alias_and_its_identity(named_id, identity, status, finding):
    source = "https://x.ai/models/stable"
    offer = "https://x.ai/free"
    quote = "This route serves Model 2026."
    entry = Entry.model_validate({
        **BASE, "models": [{"family": "model-2026"}], "free_part": "models",
        "probe": {"type": "page-keywords", "endpoint": offer, "keywords": ["Use the shared free tier"]},
        "api": {
            "base_url": "https://x.ai/v1", "model_ids": ["model-stable"],
            "model_bindings": {"model-stable": {"family": "model-2026", "quote": quote, "source": source}},
        },
    })
    respx.get(offer).respond(200, html=f"<h1>Use the shared free tier</h1><p>Send <code>{named_id}</code>.</p>")
    binding = respx.get(source).respond(200, html=f"<h1>Current model</h1><p>{identity}</p>")
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert binding.call_count == 1
    assert result.status is status, result.detail
    assert finding in result.detail


@pytest.mark.parametrize(("change", "expected"), [
    (None, ProbeStatus.PASS),
    (("300,000 tokens per month", "100,000 tokens per month"), ProbeStatus.FAIL),
    (("20 CUH per month", "10 CUH per month"), ProbeStatus.FAIL),
    (("2 inference requests per second", "1 inference request per second"), ProbeStatus.FAIL),
    (("A free plan with limited capacity.", "A paid plan with limited capacity."), ProbeStatus.FAIL),
])
@respx.mock
async def test_ibm_lite_uses_the_reachable_official_article_and_keeps_its_limits(registry_entry, change, expected):
    # IBM's official Cloud docs embed the same Lite article as page data:
    # https://dataplatform.cloud.ibm.com/docs/content/wsj/getting-started/wml-plans.html?context=wx
    # Checked 2026-11-01: the www.ibm.com alias returns 403 from Actions.
    entry = registry_entry('ibm-watsonx-ai')
    entry = entry.model_copy(update={"data_use": None, "border": None})
    article = ("<h1>watsonx.ai Runtime plans</h1><dl><dt>Lite plan</dt>"
               "<dd>A free plan with limited capacity.</dd></dl>"
               "<table><tr><th>Resource</th><th>Lite</th></tr>"
               "<tr><td>Foundation model inferencing</td><td>300,000 tokens per month</td></tr>"
               "<tr><td>Runtime usage</td><td>20 CUH per month</td></tr>"
               "<tr><td>Rate limit per plan ID</td><td>2 inference requests per second</td></tr></table>")
    if change:
        article = article.replace(*change)
    body = '<h1>watsonx.ai Runtime service plans</h1><script>window.page=' + json.dumps({"content": article}) + '</script>'
    respx.get("https://www.ibm.com/docs/en/watsonx/saas?topic=cloud-watsonxai-runtime-plans").respond(403)
    respx.get("https://dataplatform.cloud.ibm.com/docs/content/wsj/getting-started/wml-plans.html?context=wx").respond(200, text=body)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is expected, result.detail


@pytest.mark.parametrize(("fields", "free"), [
    ({"pricing": "free"}, True),
    ({"pricing": "paid"}, False),
    ({"pricing": "0"}, False),
    ({"pricing": 0}, False),
    ({}, False),
    ({"pricing": "free", "isFree": False}, False),
    ({"pricing": "free", "available": False}, False),
    ({"pricing": {"prompt": "0", "completion": "0"}}, True),
])
@respx.mock
async def test_catalog_explicit_free_price_label_and_withdrawal_controls(fields, free):
    row = {**BASE, "models": [{"family": "glm-4.7-flash"}],
           "probe": {"type": "api-models", "endpoint": "https://api.x.ai/v1/models",
                     "require_zero_price": True}}
    # NovAI /v1/models publishes pricing="free" (checked 2026-10-22):
    # https://aiapi-pro.com/v1/models. Missing prices on its paid rows are not free.
    respx.get(row["probe"]["endpoint"]).respond(
        200, json={"data": [{"id": "glm-4.7-flash", "owned_by": "zhipu", **fields}]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, Entry.model_validate(row), backoff=0)
    assert (result.status is ProbeStatus.PASS) is free


@pytest.mark.parametrize(('fields', 'free'), [
    ({'tier': 'free'}, True),
    ({'tier': 'paid'}, False),
    ({'tier': True}, False),
    ({'tier': 'free', 'isFree': False}, False),
    ({'tier': 'free', 'available': False}, False),
    ({'tier': 'free', 'pricing': {'prompt': '0.1', 'completion': '0.2'}}, False),
    ({'tier': 'paid', 'pricing': {'prompt': '0', 'completion': '0'}}, True),
    ({'tier': 'free', 'pricing': {'prompt': 'unknown', 'completion': 'unknown'}}, False),
    ({'tier': 'free', 'input_cost_per_token': None}, False),
    ({'tier': 'free', 'quota_type': 1, 'model_price': 'unknown'}, False),
    ({'tier': 'free', 'min_request_price': 0.1}, False),
    ({'tier': 'free', 'min_request_price': 'unknown'}, False),
    ({'tier': 'free', 'price': 0.1}, False),
    ({'tier': 'free', 'price_sc_input': 0.1, 'price_sc_output': 0}, False),
    ({'tier': 'paid', 'price_sc_input': 0, 'price_sc_output': 0}, True),
])
@respx.mock
async def test_unpriced_catalog_tier_does_not_override_published_billing(fields, free):
    # Kiosapi's public catalog uses tier=free/paid without token prices:
    # https://api.kiosapi.id/v1/models, checked 2026-11-02.
    row = {**BASE, 'models': [{'family': 'glm-4.7-flash'}],
           'probe': {'type': 'api-models', 'endpoint': 'https://api.x.ai/v1/models',
                     'require_zero_price': True}}
    respx.get(row['probe']['endpoint']).respond(
        200, json={'data': [{'id': 'glm-4.7-flash', **fields}]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, Entry.model_validate(row), attempts=1, backoff=0)
    assert (result.status is ProbeStatus.PASS) is free, result.detail


@pytest.mark.parametrize('fields', [
    {'tier': 'paid'}, {'tier': 'free', 'available': False},
    {'pricing': {'prompt': '0.1', 'completion': '0.2'}},
])
@respx.mock
async def test_a_catalog_without_qualified_families_still_needs_a_free_offer(fields):
    row = {**BASE, 'models': [], 'free_part': 'models',
           'api': {'base_url': 'https://api.x.ai/v1', 'key_url': 'https://x.ai/keys',
                   'auth': 'api-key', 'model_ids': ['glm-4.7-flash']},
           'probe': {'type': 'api-models', 'endpoint': 'https://api.x.ai/v1/models',
                     'require_zero_price': True}}
    respx.get(row['probe']['endpoint']).respond(200, json={'data': [{'id': 'glm-4.7-flash', **fields}]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, Entry.model_validate(row), attempts=1, backoff=0)
    assert result.status is ProbeStatus.FAIL, result.detail


@pytest.mark.parametrize(('promo', 'price', 'free'), [
    ({'status': 'active', 'is_free': True}, 0.000001, True),
    ({'status': 'ended', 'is_free': True}, 0.000001, False),
    ({'status': 'scheduled', 'is_free': True}, 0.000001, False),
    ({'is_free': True}, 0.000001, False),
    ({'status': 'active', 'is_free': 'true'}, 0.000001, False),
    ({'status': 'active', 'is_free': False}, 0.000001, False),
    ({'status': 'active', 'is_free': False}, 0, True),
    (None, 0.000001, False),
    (None, 0, True),
])
@respx.mock
async def test_catalog_model_group_active_promotion_and_paid_controls(promo, price, free):
    # Haimaker's public/model_hub, checked 2026-10-30, keeps ordinary token
    # prices beside promo.status/is_free: https://api.haimaker.ai/public/model_hub.
    endpoint = 'https://api.x.ai/public/model_hub'
    row = Entry.model_validate({
        **BASE, 'models': [{'family': 'glm-5.3'}],
        'api': {'base_url': 'https://api.x.ai/v1', 'key_url': 'https://x.ai/keys',
                'auth': 'api-key', 'model_ids': ['z-ai/glm-5.3']},
        'probe': {'type': 'api-models', 'endpoint': endpoint, 'require_zero_price': True}})
    model = {'model_group': 'z-ai/glm-5.3', 'model_name': 'GLM 5.3 display title', 'input_cost_per_token': price,
             'output_cost_per_token': price, 'promo': promo}
    respx.get(endpoint).respond(200, json=[model])
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, row, backoff=0)
    assert (result.status is ProbeStatus.PASS) is free


@pytest.mark.parametrize('free_remains', [True, False])
@respx.mock
async def test_experiential_partial_promotion_change_does_not_end_the_whole_offer(free_remains):
    source = 'https://platform.experientiallabs.ai/llms.txt'
    current = Entry.model_validate({
        **BASE, 'id': 'experiential-labs', 'source_urls': [source],
        'probe': {'type': 'page-keywords', 'endpoint': source,
                  'keywords': ['some platform-funded models carry a promotional free daily tier']},
        'quotas': [{'amount': 30000, 'unit': 'tokens', 'period': 'hour',
                    'scope': 'organization-model', 'label': 'Fable 5.1 promotional output',
                    'source': source, 'quote': 'Fable 5.1: 30k output tokens per hour',
                    'value_phrase': '30k output tokens', 'period_quote': 'per hour',
                    'reviewed_on': '2026-10-26'}]})
    # The independent Free tiers documented here are separate from plan discounts:
    # https://platform.experientiallabs.ai/llms.txt, captured 2026-10-26.
    body = ('Free tiers: some platform-funded models carry a promotional free daily tier '
            '(today gpt-6-astra). Eligibility: the org has a saved card AND one settled $1+ charge. '
            'Astra has 500k input tokens per UTC day. '
            '<slug>:free works on models with a free tier and is free only: '
            'past the allowance it stops with a free limit message and is never charged.')
    if not free_remains:
        body = 'All model inference requires a paid subscription; no promotional allowance remains.'
    respx.get(source).respond(200, text=body)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, current, backoff=0)
    assert result.status is (ProbeStatus.STALE_IDS if free_remains else ProbeStatus.FAIL)


@pytest.mark.parametrize("table_state", ["present", "missing", "ambiguous"])
@respx.mock
async def test_page_models_require_free_input_and_output_in_the_bound_table(table_state):
    row = page_entry().model_dump()
    row["models"] = [{"family": name} for name in ("alpha", "beta", "gamma")]
    row["probe"]["keywords"] = ["Alpha model free access"]
    row["probe"]["model_prices"] = {"headers": ["Model", "Input", "Output"],
                                     "name_column": "Model", "price_columns": ["Input", "Output"]}
    body = '<p>Alpha model free access. Beta and Gamma are also available.</p><table>' \
           '<tr><th>Model</th><th>Input</th><th>Output</th><th>Cached Read</th></tr>' \
           '<tr><td>Alpha</td><td>Free</td><td>Free</td><td>Free</td></tr>' \
           '<tr><td>Beta</td><td>$1</td><td>$2</td><td>Free</td></tr>' \
           '<tr><td>Gamma</td><td>$1</td><td>Free</td><td>Free</td></tr></table>'
    if table_state == "missing":
        body = "Alpha model free access. Beta and Gamma are available."
    elif table_state == "ambiguous":
        body += body[body.index('<table>'):]
    respx.get(row["probe"]["endpoint"]).respond(200, text=body)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, Entry.model_validate(row), backoff=0)
    assert result.status is ProbeStatus.STALE_MODELS
    assert "beta" in result.detail and "gamma" in result.detail
    assert ("alpha" in result.detail) is (table_state != "present")


@pytest.mark.parametrize("table_state", ["present", "missing", "ambiguous", "duplicate-model", "duplicate-header"])
@pytest.mark.parametrize("included", ["✅", "All plans"])
@respx.mock
async def test_page_models_require_inclusion_in_the_bound_free_plan(table_state, included):
    row = page_entry().model_dump()
    row["models"] = [{"family": name} for name in ("alpha", "beta", "gamma")]
    row["probe"]["keywords"] = ["Alpha model free access"]
    row["probe"]["model_plan"] = {"headers": ["Model", "Free", "Enterprise"],
                                   "name_column": "Model", "plan_column": "Free",
                                   "included_value": included}
    body = '<p>Alpha model free access. Beta and Gamma are available.</p><table>' \
           '<tr><th>Model</th><th>Free</th><th>Enterprise</th></tr>' \
           '<tr><td>Alpha</td><td>✅</td><td>✅</td></tr>' \
           '<tr><td>Beta</td><td>❌</td><td>✅</td></tr>' \
           '<tr><td>Gamma</td><td></td><td>✅</td></tr>'
    if table_state == "duplicate-model":
        body += '<tr><td>Alpha</td><td>❌</td><td>✅</td></tr>'
    body += '</table><table><tr><th>Model</th><th>Paid</th></tr>' \
            '<tr><td>Beta</td><td>✅</td></tr></table>'
    if table_state == "missing":
        body = "Alpha model free access. Beta and Gamma are available."
    elif table_state == "ambiguous":
        body += body[body.index('<table>'):]
    elif table_state == "duplicate-header":
        body = body.replace('<th>Enterprise</th>', '<th>Free</th><th>Enterprise</th>')
    if included == "All plans":
        body = body.replace('<td>Alpha</td><td>✅', '<td>Alpha</td><td>All plans')
        body = body.replace('<td>❌</td>', '<td>Plus and Pro</td>')
    respx.get(row["probe"]["endpoint"]).respond(200, text=body)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, Entry.model_validate(row), backoff=0)
    assert result.status is ProbeStatus.STALE_MODELS
    assert "beta" in result.detail and "gamma" in result.detail
    assert ("alpha" in result.detail) is (table_state != "present")


@respx.mock
async def test_api_models_ok():
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free"}, {"id": "other/paid"}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, api_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_api_models_accepts_a_bare_list():
    """A bare array instead of {"data": [...]} is read as the model list."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=[{"id": "vendor/qwen3-coder:free"}]
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, api_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_api_models_missing_family_is_fail():
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder"}]}  # listed, but without the :free marker
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, api_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "qwen3-coder" in result.detail


def zero_price_entry() -> Entry:
    e = api_entry()
    e.probe.require_zero_price = True
    return e


FREE_QWEN = {"id": "qwen/qwen3-coder:free", "pricing": {"prompt": "0", "completion": "0"}}


@pytest.mark.parametrize("fields, expected", [
    ({"min_prompt_price": 0, "min_completion_price": 0}, ProbeStatus.PASS),
    ({"min_prompt_price": "0", "min_completion_price": "0"}, ProbeStatus.PASS),
    ({"min_prompt_price": 0.1, "min_completion_price": 0}, ProbeStatus.FAIL),
    ({"min_prompt_price": 0, "min_completion_price": 0.1}, ProbeStatus.FAIL),
    ({"min_prompt_price": 0}, ProbeStatus.FAIL),
    ({"min_prompt_price": 0, "min_completion_price": None}, ProbeStatus.FAIL),
    ({"min_prompt_price": False, "min_completion_price": 0}, ProbeStatus.FAIL),
    ({"min_prompt_price": 0.1, "min_completion_price": 0, "is_free": True}, ProbeStatus.FAIL),
    ({"min_prompt_price": 0, "is_free": True}, ProbeStatus.FAIL),
    ({"min_prompt_price": 0, "min_completion_price": 0, "min_request_price": 0.14}, ProbeStatus.FAIL),
    ({"min_prompt_price": 0, "min_completion_price": 0, "is_display_only": True}, ProbeStatus.FAIL),
    ({"pricing": {"prompt": 0, "completion": 0}, "is_display_only": "true"}, ProbeStatus.FAIL),
    ({"min_prompt_price": 0, "min_completion_price": 0, "is_display_only": False}, ProbeStatus.PASS),
])
@respx.mock
async def test_catalog_minimum_token_prices_and_display_only_at_http_boundary(fields, expected):
    # Infron's public catalog includes zero token prices on paid video rows
    # and display-only cards: https://llm.onerouter.pro/v1/models, 2026-10-31.
    entry = zero_price_entry()
    entry.api = ApiInfo(base_url="https://api.x.ai/v1", model_ids=[FREE_QWEN["id"]])
    respx.get(entry.probe.endpoint).respond(200, json={"data": [{"id": FREE_QWEN["id"], **fields}]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is expected, result.detail


@pytest.mark.parametrize("fields, expected", [
    ({"enabled": True, "status": "available"}, ProbeStatus.PASS),
    ({"enabled": False, "status": "planned"}, ProbeStatus.FAIL),
    ({"enabled": "false"}, ProbeStatus.FAIL),
    ({"status": "planned"}, ProbeStatus.FAIL),
    ({"available": True, "enabled": False}, ProbeStatus.FAIL),
    ({"available": False, "enabled": True}, ProbeStatus.FAIL),
    ({"enabled": True, "status": "available", "price_sc_input": 1}, ProbeStatus.FAIL),
    ({"enabled": True, "status": "available", "price_sc_output": 1}, ProbeStatus.FAIL),
    ({"enabled": True, "status": "available", "price_sc_cached": 0.5}, ProbeStatus.PASS),
    ({"enabled": True, "pricing": {"request": 1}}, ProbeStatus.FAIL),
])
@respx.mock
async def test_flat_token_prices_and_catalog_state_at_http_boundary(fields, expected):
    """A free-tier label does not make a planned or metered SC alias callable.

    Public contract: https://simplellm.eu/docs/models.md, checked 2026-10-14.
    """
    entry = zero_price_entry()
    entry.api = ApiInfo(base_url="https://api.x.ai/v1", model_ids=[FREE_QWEN["id"]])
    row = {"id": FREE_QWEN["id"], "is_free": True,
           "price_sc_input": 0, "price_sc_output": 0, **fields}
    respx.get(entry.probe.endpoint).respond(200, json=[row])
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is expected, result.detail


@pytest.mark.parametrize("fields, expected", [
    ({"price_sc_input": 0, "price_sc_output": 0}, ProbeStatus.PASS),
    ({"price_sc_input": 0}, ProbeStatus.FAIL),
    ({"price_sc_input": 0, "price_sc_output": None}, ProbeStatus.FAIL),
    ({"price_sc_input": False, "price_sc_output": 0}, ProbeStatus.FAIL),
])
@respx.mock
async def test_flat_token_price_requires_both_published_sides(fields, expected):
    respx.get("https://api.x.ai/v1/models").respond(
        200, json=[{"id": FREE_QWEN["id"], **fields}])
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is expected, result.detail


@pytest.mark.parametrize("id_field", ["id", "model_id"])
@pytest.mark.parametrize("catalog_limits, detail", [
    ({"context_length": 131042, "top_provider": {"max_completion_tokens": 16384}}, ""),
    ({"context_length": 131042, "max_output_tokens": 16384}, ""),
    ({"context_length": 131042, "max_output": 16384}, ""),
    ({"context_length": 131042, "max_output_tokens": 8192,
      "top_provider": {"max_completion_tokens": 32768}},
     "output_tokens=8192 (recorded 16384)"),
    ({"context_length": 131042, "max_output_tokens": 32768,
      "top_provider": {"max_completion_tokens": 16384}}, ""),
    ({"context_length": 131042, "max_output_tokens": True}, "output_tokens unavailable"),
    ({"context_length": 65536, "top_provider": {"max_completion_tokens": 8192}},
     "context_tokens=65536 (recorded 131042), output_tokens=8192 (recorded 16384)"),
    ({"context_length": 131042, "top_provider": {"context_length": 65536, "max_completion_tokens": 16384}},
     "context_tokens=65536 (recorded 131042)"),
    ({"context_length": 131042}, "output_tokens unavailable"),
    ({"context_length": True, "top_provider": {"max_completion_tokens": "16384"}},
     "context_tokens unavailable, output_tokens unavailable"),
])
@respx.mock
async def test_catalog_rechecks_limits_used_by_generated_clients(catalog_limits, detail, id_field):
    row = zero_price_entry().model_dump()
    row["api"] = {
        "base_url": "https://api.x.ai/v1", "model_ids": [FREE_QWEN["id"]],
        "model_limits": {FREE_QWEN["id"]: {
            "context_tokens": 131042, "output_tokens": 16384,
        }},
    }
    model = {**FREE_QWEN, **catalog_limits}
    model[id_field] = model.pop("id")
    # A matching first occurrence must not hide a tighter or missing limit.
    matching = {**FREE_QWEN, "context_length": 131042, "max_output_tokens": 16384}
    respx.get(row["probe"]["endpoint"]).respond(200, json={"data": [{"id": []}, matching, model]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, Entry.model_validate(row), backoff=0)
    assert result.status is (ProbeStatus.STALE_IDS if detail else ProbeStatus.PASS)
    if detail:
        assert f"api.model_limits {FREE_QWEN['id']}: {detail}" in result.detail


def two_family_entry() -> Entry:
    e = zero_price_entry()
    e.models = [ModelFamily(family="qwen3-coder"), ModelFamily(family="llama-4")]
    return e


@pytest.mark.parametrize("limits, detail", [
    ({"context_window": 1000000, "max_tokens": 32768}, ""),
    ({"context_window": 524288, "max_tokens": 16384},
     "context_tokens=524288 (recorded 1000000), output_tokens=16384 (recorded 32768)"),
    ({"context_window": 1000000, "max_tokens": True}, "output_tokens unavailable"),
    ({"context_window": 1000000, "max_tokens": "32768"}, "output_tokens unavailable"),
    ({"context_window": True, "max_tokens": 32768},
     "context_tokens unavailable, output_tokens unavailable"),
    ({"context_length": 1000000, "max_tokens": 32768}, "output_tokens unavailable"),
])
@respx.mock
async def test_catalog_rechecks_vercel_context_window_and_output_tokens(limits, detail):
    """Vercel's paired catalog fields are token maxima, not request defaults.

    Source: https://vercel.com/ai-gateway/models/ampersand-v0.1 and its
    /v1/models record at https://ai-gateway.vercel.sh/v1/models, read 2026-11-07.
    """
    endpoint = "https://ai-gateway.vercel.sh/v1/models"
    mid = "humansand/ampersand-v0.1"
    row = zero_price_entry().model_dump()
    row["models"] = [{"family": "ampersand-v0.1"}]
    row["probe"]["endpoint"] = endpoint
    row["probe"]["free_marker"] = ""
    row["api"] = {
        "base_url": "https://ai-gateway.vercel.sh/v1", "model_ids": [mid],
        "model_limits": {mid: {
            "context_tokens": 1000000, "output_tokens": 32768, "source": endpoint,
        }},
    }
    respx.get(endpoint).respond(200, json={"data": [{
        "id": mid, "object": "model", "name": "Ampersand v0.1",
        "pricing": {"input": "0", "output": "0"}, **limits,
    }]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, Entry.model_validate(row), backoff=0)
    assert result.status is (ProbeStatus.STALE_IDS if detail else ProbeStatus.PASS)
    if detail:
        assert f"api.model_limits {mid}: {detail}" in result.detail


@pytest.mark.parametrize("parameters, supported", [(None, False), (["max_tokens"], False),
                                                   (["max_completion_tokens"], False),
                                                   (["max_tokens", "max_completion_tokens"], True)])
@respx.mock
async def test_catalog_reports_lost_support_for_a_client_output_budget(parameters, supported):
    row = zero_price_entry().model_dump()
    row["api"] = {"base_url": "https://api.x.ai/v1", "model_ids": [FREE_QWEN["id"]],
                  "opencode_output_tokens": {FREE_QWEN["id"]: 8000}}
    respx.get(row["probe"]["endpoint"]).respond(200, json={"data": [
        {**FREE_QWEN, "supported_parameters": parameters}]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, Entry.model_validate(row), backoff=0)
    assert result.status is (ProbeStatus.PASS if supported else ProbeStatus.STALE_IDS)
    if not supported:
        assert "unavailable" in result.detail


@pytest.mark.parametrize("limits", [
    {"max_output_tokens": 4000, "top_provider": {"max_completion_tokens": 16000}},
    {"max_output_tokens": 16000, "top_provider": {"max_completion_tokens": 4000}},
])
@respx.mock
async def test_client_budget_respects_each_published_output_limit(limits):
    row = zero_price_entry().model_dump()
    row["api"] = {"base_url": "https://api.x.ai/v1", "model_ids": [FREE_QWEN["id"]],
                  "opencode_output_tokens": {FREE_QWEN["id"]: 8000}}
    model = {**FREE_QWEN, "supported_parameters": ["max_tokens", "max_completion_tokens"]}
    respx.get(row["probe"]["endpoint"]).respond(200, json={"data": [
        {**model, "max_output_tokens": 16000}, {**model, **limits}]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, Entry.model_validate(row), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "budget 8000 exceeds output limit 4000" in result.detail


@respx.mock
async def test_a_family_that_left_beside_one_that_stands_flags_the_column_not_the_offer():
    """A lane that still serves one listed family free is alive: the family that
    left is a Models-column flag, not a failure, so one rotating model cannot
    archive the row."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [FREE_QWEN, {"id": "meta/llama-4-70b"}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, two_family_entry(), backoff=0)
    assert result == ProbeResult(ProbeStatus.STALE_MODELS, "missing families: llama-4")


@respx.mock
async def test_a_family_that_started_billing_beside_a_free_one_flags_the_column():
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [FREE_QWEN, {"id": "meta/llama-4-70b:free",
                                         "pricing": {"prompt": "0.0000001", "completion": "0.0000003"}}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, two_family_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_MODELS
    assert result.detail.startswith("no longer free: ") and "llama-4-70b:free" in result.detail


@respx.mock
async def test_a_lane_that_serves_none_of_its_families_still_fails_the_row():
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder"}, {"id": "meta/llama-4-70b"}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, two_family_entry(), backoff=0)
    assert result == ProbeResult(ProbeStatus.FAIL, "missing families: qwen3-coder, llama-4")


@respx.mock
async def test_a_column_flagged_on_a_catalog_still_carries_what_it_says_about_the_ids():
    """The column flag leads and the id check still runs, as on a page row: the
    run that loses a family is the one most likely to have lost its id."""
    entry = two_family_entry()
    entry.api = ApiInfo(base_url="https://api.x.ai/v1",
                        model_ids=["qwen/qwen3-coder:free", "meta/llama-4-70b:free"])
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [FREE_QWEN]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result == ProbeResult(ProbeStatus.STALE_MODELS,
                                 "missing families: llama-4 | api.model_ids the catalog no longer "
                                 "answers for: meta/llama-4-70b:free is not in the catalog")


@respx.mock
async def test_a_family_is_not_kept_alive_by_a_more_specific_familys_id():
    """An id vouches only for the most specific of the row's families that names
    it: coding-glm-5.2-free contains glm-5 too, and must not keep glm-5 alive
    once glm-5's own ids have left."""
    entry = Entry.model_validate({**BASE, "models": [{"family": "glm-5"}, {"family": "glm-5.2"}],
                                  "probe": {"type": "api-models", "require_zero_price": True,
                                            "endpoint": "https://api.x.ai/v1/models"}})
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "coding-glm-5.2-free",
                             "pricing": {"prompt": "0", "completion": "0"}}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result == ProbeResult(ProbeStatus.STALE_MODELS, "missing families: glm-5")


def test_a_repair_is_still_held_to_every_family_it_lists():
    """check_content still fails a listed family the lane no longer serves: the
    scout vets its repair with it, and a reply that keeps the flagged family must
    be refused."""
    catalog = httpx.Response(200, json={"data": [FREE_QWEN]})
    assert check_content(catalog, two_family_entry()) == "missing families: llama-4"


@respx.mock
async def test_zero_priced_model_passes():
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free", "pricing": {"prompt": "0", "completion": "0"}}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_free_id_that_acquired_a_price_is_fail():
    """An aggregator can keep a `:free` id and start charging for it, so a
    published nonzero price fails the id whatever its name says."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"id": "qwen/qwen3-coder:free", "pricing": {"prompt": "0.0000002", "completion": "0.0000008"}},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "no longer free" in result.detail and "2e-07/8e-07" in result.detail


@respx.mock
async def test_zero_price_accepts_vercel_style_input_output_rows():
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/qwen3-coder:free", "pricing": {"input": "0", "output": "0"}}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_zero_price_reads_a_row_quoted_with_its_unit():
    """Routeway wraps each price in the unit it is quoted in; the zero inside the
    wrapper is a published zero, not "publishes no price"."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/qwen3-coder:free", "pricing": {
            "input": {"unit": "1M tokens", "price_per_million_t": 0},
            "output": {"unit": "1M tokens", "price_per_million_t": 0.0}}}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_unit_quoted_row_that_acquired_a_price_is_fail():
    """A nonzero price inside a unit wrapper fails the id like a bare one."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/qwen3-coder:free", "pricing": {
            "input": {"unit": "1M tokens", "price_per_million_t": 0.2},
            "output": {"unit": "1M tokens", "price_per_million_t": 0.8}}}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "no longer free" in result.detail and "0.2/0.8" in result.detail


@respx.mock
async def test_a_unit_wrapper_without_a_number_is_not_a_zero():
    """An empty wrapper is silence, not a published zero."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/qwen3-coder:free", "pricing": {
            "input": {"unit": "1M tokens"}, "output": {"unit": "1M tokens"}}}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "publishes no price" in result.detail


@respx.mock
async def test_zero_price_reads_a_price_published_one_tier_per_row():
    """Requesty ships `pricing` as a list of usage tiers instead of one object; a
    list of zero tiers is a published zero, not "publishes no price"."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/qwen3-coder:free",
                             "input_price": 0, "output_price": 0, "pricing": [
                                 {"prompt_tokens_threshold": 0,
                                  "input_price": 0, "cached_price": 0, "output_price": 0}]}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_tier_that_starts_billing_above_a_threshold_is_not_free():
    """Every tier is read: free up to a token threshold and metered above it is a
    discount, not a free model."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/qwen3-coder:free", "pricing": [
            {"prompt_tokens_threshold": 0, "input_price": 0, "output_price": 0},
            {"prompt_tokens_threshold": 200000, "input_price": 0.3, "output_price": 0.9}]}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "no longer free" in result.detail and "0.3/0.9" in result.detail


@respx.mock
async def test_an_empty_tier_list_is_not_a_zero():
    """A catalog that stopped publishing its tiers is silent, not free."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/qwen3-coder:free", "pricing": []}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "publishes no price" in result.detail


@pytest.mark.parametrize(('output', 'status', 'detail'), [
    (0, ProbeStatus.PASS, ''),
    (0.25, ProbeStatus.FAIL, '0/0.25'),
    (None, ProbeStatus.FAIL, 'publishes no price'),
    (False, ProbeStatus.FAIL, 'publishes no price'),
])
@respx.mock
async def test_catalog_reads_text_prices_by_billable_item(output, status, detail):
    prices = [
        {'billable': 'input.text', 'unit': 'mtok', 'usd': 0},
        {'billable': 'cache.read', 'unit': 'mtok', 'usd': 0.1},
    ]
    if output is not None:
        prices.append({'billable': 'output.text', 'unit': 'mtok', 'usd': output})
    respx.get('https://api.x.ai/v1/models').mock(return_value=httpx.Response(
        200, json={'data': [{'id': 'vendor/qwen3-coder:free', 'pricing': prices}]},
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is status
    assert detail in result.detail


@respx.mock
async def test_zero_price_ignores_cache_and_image_rows():
    """A free lane is priced by ordinary tokens; vendors publish cache and image
    rows next to them, and a nonzero one there does not make the model paid."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free", "pricing": {
            "prompt": "0", "completion": "0", "input_cache_read": "0.0000001", "image": "0.001"}}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_zero_price_needs_a_published_price():
    """Silence is not a zero: a row listed for its zero price fails when the
    catalog stops publishing one."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free"}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "publishes no price" in result.detail


@respx.mock
async def test_one_free_variant_is_enough():
    """One zero-priced id carries the family, though its paid twin sits in the
    same catalog under the same family name."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"id": "vendor/qwen3-coder:free-preview", "pricing": {"prompt": "0.001", "completion": "0.002"}},
            {"id": "vendor/qwen3-coder:free", "pricing": {"prompt": "0", "completion": "0"}},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_free_id_the_catalog_marks_unavailable_is_fail():
    """A zero-priced id marked `available: false` (Routeway's field) fails: the
    price stays 0 while nobody can call the lane."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/qwen3-coder:free", "available": False, "pricing": {
            "input": {"unit": "1M tokens", "price_per_million_t": 0},
            "output": {"unit": "1M tokens", "price_per_million_t": 0}}}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "marked unavailable" in result.detail and "qwen3-coder:free" in result.detail



@respx.mock
async def test_a_free_id_past_the_retirement_its_own_catalog_dates_is_withdrawn():
    """A retirement date the row publishes, once it has come, withdraws the id even
    at a price of 0: Requesty's `retires` (Unix time, 1789948800 is 2026-09-21)
    and OpenRouter's and Kilo's `expiration_date` day alike."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"id": "qwen/qwen3-coder:free", "retires": 1789948800,
             "pricing": {"prompt": "0", "completion": "0"}},
            {"id": "qwen/qwen3-coder-next:free", "expiration_date": "2026-09-01",
             "pricing": {"prompt": "0", "completion": "0"}},
        ]}
    ))
    entry = zero_price_entry()
    entry.api = ApiInfo(base_url="https://api.x.ai/v1",
                        model_ids=["qwen/qwen3-coder:free", "qwen/qwen3-coder-next:free"])
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "qwen/qwen3-coder:free retired on 2026-09-21" in result.detail
    assert "qwen/qwen3-coder-next:free retired on 2026-09-01" in result.detail


@respx.mock
async def test_a_retirement_date_still_to_come_leaves_the_id_callable():
    """A retirement date still ahead is notice, not a withdrawal: the id answers
    until then (see _retired_on)."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free", "retires": 4102444800,
                             "expiration_date": "2099-12-31",
                             "pricing": {"prompt": "0", "completion": "0"}}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@pytest.mark.parametrize("field,value", [
    ("expiration_date", "2026-10-05"),
    ("retires", 1791216000),  # 2026-10-05 16:00 UTC
    ("expiration_date", "2026-10-05T19:00:00+03:00"),
])
@respx.mock
async def test_retirement_does_not_invent_an_earlier_instant(monkeypatch, field, value):
    from datetime import datetime, timezone
    import freetier_radar.prober as prober

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 10, 5, 15, 0, tzinfo=timezone.utc)

    monkeypatch.setattr(prober, "datetime", Clock)
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free", field: value,
                             "pricing": {"prompt": "0", "completion": "0"}}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@pytest.mark.parametrize("field,value", [
    ("expiration_date", "2026-10-04"),
    ("retires", 1791212400),  # 2026-10-05 15:00 UTC
    ("expiration_date", "2026-10-05T18:00:00+03:00"),
])
@respx.mock
async def test_retirement_is_withdrawn_after_the_published_boundary(monkeypatch, field, value):
    from datetime import datetime, timezone
    import freetier_radar.prober as prober

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 10, 5, 15, 0, tzinfo=timezone.utc)

    monkeypatch.setattr(prober, "datetime", Clock)
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free", field: value,
                             "pricing": {"prompt": "0", "completion": "0"}}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "retired on" in result.detail

@respx.mock
async def test_a_withdrawn_row_does_not_vouch_for_a_family_that_now_bills():
    """The withdrawn row is the free one, the callable row is priced. Counting
    both as matches would read the family as still having a free lane."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"id": "vendor/qwen3-coder:free", "available": False,
             "pricing": {"prompt": "0", "completion": "0"}},
            {"id": "vendor/qwen3-coder:free-v2", "available": True,
             "pricing": {"prompt": "0.001", "completion": "0.002"}},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "no longer free" in result.detail and "0.001/0.002" in result.detail
    # The withdrawn row is not the reason and must not be quoted as the price.
    assert "qwen3-coder:free priced 0/0" not in result.detail


@respx.mock
async def test_availability_is_read_when_a_vendor_stringifies_the_flag():
    """`available: "false"` as a string is a withdrawal too, or a gateway that
    stringifies the flag would never trip the check."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/qwen3-coder:free", "available": "false",
                             "pricing": {"prompt": "0", "completion": "0"}}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "marked unavailable" in result.detail


@respx.mock
async def test_an_outdated_marker_is_not_an_availability_verdict():
    """`outdated: true` (Routeway's mark on superseded but callable models) does not
    withdraw an id: a model's age is is_model_stale's question."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "vendor/qwen3-coder:free", "available": True,
                             "outdated": True, "pricing": {"prompt": "0", "completion": "0"}}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_availability_is_checked_without_a_price_requirement():
    """Availability is read without require_zero_price too: every api-models row
    claims its family is callable."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free", "available": False}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, api_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "marked unavailable" in result.detail


LANES_URL = "https://api.x.ai/api/v1/ai/recommended-models"


def keyed_lanes(free: list[str], cline_pass: list[str] = (), recommended: list[str] = ()) -> dict:
    """The shape Cline serves at api.cline.bot/api/v1/ai/cline/recommended-models:
    lanes side by side under keys of their own, one object per model, and no price
    or free flag — the lane a model sits in is all it says about cost."""
    def rows(ids):
        return [{"id": i, "name": i.split("/")[-1], "description": "", "tags": []} for i in ids]
    return {"recommended": rows(recommended), "free": rows(free),
            "clinePass": rows(cline_pass), "clineCloud": rows(["cline-cloud/glm-5.2"])}


def lane_entry() -> Entry:
    return Entry.model_validate({
        **BASE,
        "id": "laney",
        "category": "agent-cli",
        "models": [{"family": "deepseek-v4-flash", "tier": "strong"}],
        "probe": {"type": "api-models", "endpoint": LANES_URL, "lane": "free"},
    })


@respx.mock
async def test_a_family_is_read_from_the_lane_its_vendor_names():
    """Read as an OpenAI catalog this document holds no model rows at all: there
    is no `data`, only lanes, and the `free` one is the offer."""
    respx.get(LANES_URL).mock(return_value=httpx.Response(200, json=keyed_lanes(
        free=["deepseek/deepseek-v4-flash", "poolside/laguna-s-2.1:free"],
        cline_pass=["cline-pass/glm-5.2"])))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, lane_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_family_only_a_paid_lane_names_is_not_free():
    """Only the named lane counts: a paid lane (ClinePass) lists the same models,
    so a family matched anywhere in the document would outlive its free promotion."""
    respx.get(LANES_URL).mock(return_value=httpx.Response(200, json=keyed_lanes(
        free=["poolside/laguna-s-2.1:free"],
        cline_pass=["cline-pass/deepseek-v4-flash"],
        recommended=["deepseek/deepseek-v4-flash"])))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, lane_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "deepseek-v4-flash" in result.detail


@respx.mock
async def test_an_empty_or_missing_lane_fails_and_says_which_lane():
    """An empty lane (no promotion running) and a missing lane key both fail and
    name the lane, in different words: an ended promotion and a renamed key want
    different repairs."""
    details = []
    for body in (keyed_lanes(free=[], cline_pass=["cline-pass/deepseek-v4-flash"]),
                 {"recommended": [], "clinePass": []}):
        respx.get(LANES_URL).mock(return_value=httpx.Response(200, json=body))
        async with httpx.AsyncClient() as client:
            result = await probe_entry(client, lane_entry(), backoff=0)
        assert result.status is ProbeStatus.FAIL
        assert "lane" in result.detail and "free" in result.detail
        details.append(result.detail)
    assert details[0] != details[1]


@respx.mock
async def test_config_ids_are_read_from_the_lane_too():
    """`api.model_ids` makes the Models column's claim in config form, so it is
    checked against the same lane: an id the document still names elsewhere, but
    no longer lists as free, is a dead config line."""
    entry = lane_entry()
    entry.api = ApiInfo(base_url="https://api.x.ai/v1",
                        model_ids=["deepseek/deepseek-v4-flash", "z-ai/glm-5.3-flash"])
    respx.get(LANES_URL).mock(return_value=httpx.Response(200, json=keyed_lanes(
        free=["deepseek/deepseek-v4-flash"], recommended=["z-ai/glm-5.3-flash"])))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "z-ai/glm-5.3-flash" in result.detail
    assert "deepseek/deepseek-v4-flash" not in result.detail


def client_lane_entry(*model_ids: str) -> Entry:
    return Entry.model_validate({
        **BASE,
        "id": "laney",
        "category": "agent-cli",
        "models": [{"family": "deepseek-v4.1-flash", "tier": "strong"}],
        "probe": {"type": "api-models", "endpoint": LANES_URL, "lane": "free"},
        "client_lane": {"model_ids": list(model_ids)},
    })


@respx.mock
async def test_a_client_lane_is_held_to_its_lane_in_both_directions():
    """client_lane.model_ids is checked against the lane as api.model_ids is
    against a catalog: an id that left and one that arrived are notes for a
    human, and ids in the paid lanes beside it are ignored."""
    respx.get(LANES_URL).mock(return_value=httpx.Response(200, json=keyed_lanes(
        free=["cline-free/deepseek-v4.1-flash", "cline-free/gemini-3.8-flash"],
        cline_pass=["cline-pass/glm-5.3"], recommended=["anthropic/claude-opus-5"])))
    entry = client_lane_entry("cline-free/deepseek-v4.1-flash", "cline-free/solar-pro4")
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "cline-free/solar-pro4" in result.detail
    assert "cline-free/gemini-3.8-flash" in result.detail
    assert "glm-5.3" not in result.detail and "claude-opus-5" not in result.detail
    assert result.detail.startswith("client_lane.model_ids ")
    # Addressed to a human, like every note about the ids: the fix prompt leaves it alone.
    assert for_a_human(f"missing families: x | {result.detail}") == result.detail

    entry = client_lane_entry("cline-free/deepseek-v4.1-flash", "cline-free/gemini-3.8-flash")
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


NIM_CATALOG = "https://integrate.api.nvidia.com/v1/models"
NGC_SEARCH = "https://api.ngc.nvidia.com/v2/search/catalog/resources/ENDPOINT?q=free"


def nim_catalog(*ids: str) -> dict:
    """NVIDIA's catalog shape: ids and their owners, with no price and no free flag."""
    return {"object": "list", "data": [
        {"id": i, "object": "model", "created": 735790403, "owned_by": i.split("/")[0]}
        for i in ids]}


def ngc_endpoint(publisher: str, name: str, deprecation: str | None = None,
                 free: bool = True, created: str | None = "2026-08-27T20:40:37.796Z") -> dict:
    """One endpoint as NGC's catalog search answers it: named without its
    publisher, the publisher in a label of its own, the free mark as the label
    value NVIDIA displays as "Free Endpoint", a retirement as a DEPRECATION
    attribute in MM/DD/YYYY, and the moment NVIDIA created it as `dateCreated`."""
    general = ["playgroundtype_chat", "nim_type_run_anywhere"] + (["nim_type_preview"] if free else [])
    attributes = [{"key": "AVAILABLE", "value": "false"}, {"key": "PREVIEW", "value": "true"}]
    if deprecation:
        attributes.append({"key": "DEPRECATION", "value": deprecation})
    endpoint = {"resourceType": "ENDPOINT", "resourceId": f"qc69jvmznzxy/{name}", "name": name,
                "labels": [{"key": "general", "values": ["chat"], "unresolvedValues": general},
                           {"key": "publisher", "values": [publisher],
                            "unresolvedValues": [publisher]}],
                "attributes": attributes}
    if created is not None:
        endpoint.update(dateCreated=created, dateModified=created)
    return endpoint


def ngc_search(*endpoints: dict, pages: int = 1) -> dict:
    return {"resultTotal": len(endpoints), "resultPageTotal": pages,
            "results": [{"groupValue": "_scored", "resources": list(endpoints[:1])},
                        {"groupValue": "ENDPOINT", "resources": list(endpoints[1:])}]}


def nim_entry(**api) -> Entry:
    return Entry.model_validate({
        **BASE,
        "id": "nimmy",
        "models": [{"family": "kimi-k3", "tier": "strong"}],
        "api": {"base_url": "https://integrate.api.nvidia.com/v1",
                "model_ids": ["moonshotai/kimi-k3", "z-ai/glm-5.3"], **api},
        "probe": {"type": "api-models", "endpoint": NIM_CATALOG,
                  "require_zero_price": True, "free_list": NGC_SEARCH},
    })


def mock_nim(catalog: dict, search: dict | httpx.Response) -> None:
    respx.get(NIM_CATALOG).mock(return_value=httpx.Response(200, json=catalog))
    respx.get(NGC_SEARCH).mock(return_value=search if isinstance(search, httpx.Response)
                               else httpx.Response(200, json=search))


@respx.mock
async def test_a_catalog_that_prices_nothing_reads_free_off_the_vendor_s_free_list():
    """A catalog id is free only where the vendor's free list marks it, since
    NVIDIA's catalog also hosts unmarked ids; the list names an endpoint as its
    page URL does, glm-5-3 for z-ai/glm-5.3."""
    mock_nim(nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3", "nvidia/nemotron-nano-3-30b-a3b"),
             ngc_search(ngc_endpoint("moonshotai", "kimi-k3"), ngc_endpoint("z-ai", "glm-5-3")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_account_group_prices_join_to_exact_callable_ids():
    # https://crowllm.com/api/pricing and /v1/models, checked 2026-12-11.
    def price(mid, ratio, *, groups=("free",), per_call=None):
        return {"model_name": mid, "enable_groups": list(groups), "model_ratio": ratio,
                "quota_type": int(per_call is not None), "model_price": per_call or 0}

    prices = [price("moonshotai/kimi-k3", 0), price("z-ai/glm-5.3", 0),
              price("paid", 0, per_call=0.02), price("pro-only", 0, groups=("pro",)),
              price("not-listed", 0), price("alias-free", 0), price("ambiguous", 0),
              price("ambiguous", 1)]
    catalog = nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3", "paid", "pro-only",
                          "alias:free", "ambiguous")
    tariff = {"success": True, "usable_group": {"free": ""}, "data": prices}
    mock_nim(catalog, tariff)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS, result.detail


@respx.mock
async def test_live_tariff_needs_a_serving_route_and_both_sets_of_zero_prices():
    # https://api.inferall.ai/ai/v1/models and /v1/models, checked 2026-12-24.
    def tariff(**fields):
        return dict(type="token", inputPerM=0, outputPerM=0, billedInputPerM=0,
                    billedOutputPerM=0) | fields

    prices = {"moonshotai/kimi-k3": tariff(), "z-ai/glm-5.3": tariff(),
              "down": tariff(status="down"), "billed": tariff(billedOutputPerM=1),
              "metered": tariff(), "wrong-id": tariff(), "missing": tariff(billedInputPerM=None)}
    catalog = nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3", "down", "billed",
                          "metered", "wrong.id", "missing")
    for row in catalog["data"]:
        row["pricing"] = {"prompt": "0", "completion": "1" if row["id"] == "metered" else "0"}
    mock_nim(catalog, prices)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0)
        assert result.status is ProbeStatus.PASS, result.detail
        prices["z-ai/glm-5.3"]["status"] = "down"
        mock_nim(catalog, prices)
        result = await probe_entry(client, nim_entry(), backoff=0)
        assert result.status is ProbeStatus.STALE_IDS and "z-ai/glm-5.3" in result.detail
    assert free_list_dates(httpx.Response(200, json=prices), list(prices)) == {}


@respx.mock
async def test_a_family_the_free_list_no_longer_marks_is_no_longer_free():
    """A catalog id the free list no longer marks free fails: the catalog keeps
    the id either way, so the mark is the offer."""
    mock_nim(nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3"),
             ngc_search(ngc_endpoint("moonshotai", "kimi-k3", free=False),
                        ngc_endpoint("z-ai", "glm-5-3")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "no longer free" in result.detail and "moonshotai/kimi-k3" in result.detail


@respx.mock
async def test_the_free_mark_is_read_per_endpoint_and_per_publisher():
    """The free mark belongs to one publisher's endpoint: another lab's model under
    the same name does not carry it to this one."""
    mock_nim(nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3"),
             ngc_search(ngc_endpoint("somelab", "kimi-k3"), ngc_endpoint("z-ai", "glm-5-3")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "moonshotai/kimi-k3" in result.detail


@respx.mock
async def test_an_elapsed_deprecation_date_requires_current_endpoint_review():
    """An announcement expires verification without inventing a withdrawal."""
    mock_nim(nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3"),
             ngc_search(ngc_endpoint("moonshotai", "kimi-k3"),
                        ngc_endpoint("z-ai", "glm-5-3", deprecation="10/06/2026")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0, today=date(2026, 10, 7))
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert "current endpoint availability requires review" in result.detail

    mock_nim(nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3"),
             ngc_search(ngc_endpoint("moonshotai", "kimi-k3", deprecation="10/06/2026"),
                        ngc_endpoint("z-ai", "glm-5-3")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0, today=date(2026, 10, 7))
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert "moonshotai/kimik3" in result.detail


@pytest.mark.parametrize("day,status", [
    (None, ProbeStatus.PASS),
    (date(2026, 10, 15), ProbeStatus.PASS),
    (date(2026, 10, 19), ProbeStatus.PASS),
    (date(2026, 10, 20), ProbeStatus.INCONCLUSIVE),
])
@respx.mock
async def test_free_endpoint_announcement_does_not_prematurely_withdraw_it(day, status, monkeypatch):
    from datetime import datetime, timezone
    from freetier_radar import models, prober

    class LocalDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 10, 20)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            assert tz is timezone.utc
            return cls(2026, 10, 19, 23, 30, tzinfo=tz)

    monkeypatch.setattr(prober, 'date', LocalDate)
    monkeypatch.setattr(models, 'datetime', Clock)
    mock_nim(nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3"),
             ngc_search(ngc_endpoint("moonshotai", "kimi-k3"),
                        ngc_endpoint("z-ai", "glm-5-3", deprecation="10/19/2026")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0, today=day)
    assert result.status is status


@respx.mock
async def test_unreadable_retirement_date_leaves_offer_unchecked():
    mock_nim(nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3"),
             ngc_search(ngc_endpoint("moonshotai", "kimi-k3"),
                        ngc_endpoint("z-ai", "glm-5-3", deprecation="later this month")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0, today=date(2026, 10, 15))
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert "retirement date" in result.detail


@respx.mock
async def test_future_retirement_does_not_override_catalog_unavailability():
    catalog = nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3")
    catalog["data"][1]["available"] = False
    mock_nim(catalog, ngc_search(ngc_endpoint("moonshotai", "kimi-k3"),
                                ngc_endpoint("z-ai", "glm-5-3", deprecation="10/19/2026")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0, today=date(2026, 10, 15))
    assert result.status is ProbeStatus.STALE_IDS
    assert "marked unavailable" in result.detail


@respx.mock
async def test_a_free_model_the_row_does_not_list_is_reported_until_it_is_read():
    """An endpoint the free list marks free, the catalog serves and api.model_ids
    lacks is reported on every run until it is added or put in api.ignored_ids;
    one the catalog does not serve (a speech or vision service) is not the row's."""
    catalog = nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3", "deepseek-ai/deepseek-v4.1-flash",
                          "nvidia/nemotron-3-embed-1b")
    search = ngc_search(ngc_endpoint("moonshotai", "kimi-k3"), ngc_endpoint("z-ai", "glm-5-3"),
                        ngc_endpoint("deepseek-ai", "deepseek-v4.1-flash"),
                        ngc_endpoint("nvidia", "nemotron-3-embed-1b"),
                        ngc_endpoint("nvidia", "magpie-tts-zeroshot"))
    mock_nim(catalog, search)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert result.detail.startswith("ids the free list marks free that api.model_ids does not list")
    assert "deepseek-ai/deepseek-v4.1-flash" in result.detail
    assert "nvidia/nemotron-3-embed-1b" in result.detail
    assert "magpie" not in result.detail
    # Addressed to a human, like every note about the ids: the fix prompt leaves it alone.
    assert for_a_human(f"no longer free: x | {result.detail}") == result.detail

    read = nim_entry(ignored_ids=["nvidia/nemotron-3-embed-1b"])
    read.api.model_ids.append("deepseek-ai/deepseek-v4.1-flash")
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, read, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_free_list_that_cannot_be_read_leaves_the_offer_unchecked():
    """A free list that is walled, in another shape or runs past the one page read
    is inconclusive and named: read as marking nothing free, it would fail every
    family of a live row."""
    unreadable = [
        httpx.Response(403, text="<html>Access denied</html>"),
        httpx.Response(200, text="<html>maintenance</html>"),
        httpx.Response(200, json={"data": [{"id": "moonshotai/kimi-k3"}]}),
        httpx.Response(200, json=ngc_search(ngc_endpoint("moonshotai", "kimi-k3"),
                                            ngc_endpoint("z-ai", "glm-5-3"), pages=2)),
    ]
    for answer in unreadable:
        mock_nim(nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3"), answer)
        async with httpx.AsyncClient() as client:
            result = await probe_entry(client, nim_entry(), backoff=0)
        assert result.status is ProbeStatus.INCONCLUSIVE, answer
        assert "free list" in result.detail and NGC_SEARCH in result.detail


@respx.mock
async def test_a_free_list_that_marks_nothing_free_fails_the_row():
    """A free list in its own shape that marks nothing free is the vendor's word
    that the offer is over, like an empty free lane."""
    mock_nim(nim_catalog("moonshotai/kimi-k3", "z-ai/glm-5.3"),
             {"resultTotal": 0, "resultPageTotal": 0, "results": []})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, nim_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "no longer free" in result.detail


def _read(url: str, **body) -> httpx.Response:
    return httpx.Response(200, request=httpx.Request("GET", url), **body)


def test_a_free_list_dates_each_free_id_the_day_the_vendor_created_its_endpoint():
    """A free id's date is the UTC day NVIDIA created its endpoint, which can start
    the two-week bar before the row's first read; an endpoint not marked free, or
    named without a date, gives no date rather than a guess."""
    search = _read(NGC_SEARCH, json=ngc_search(
        ngc_endpoint("z-ai", "glm-5-3", created="2026-09-15T19:47:58.961Z"),
        ngc_endpoint("moonshotai", "kimi-k3", created="2026-08-27T23:40:37.796Z"),
        ngc_endpoint("nvidia", "nemotron-3-embed-1b", created="2026-09-01T08:00:00Z", free=False),
        ngc_endpoint("z-ai", "glm-5-3-flash", created=None)))
    ids = ["z-ai/glm-5.3", "moonshotai/kimi-k3", "nvidia/nemotron-3-embed-1b",
           "z-ai/glm-5.3-flash", "somelab/unlisted"]
    assert free_list_dates(search, ids) == {"z-ai/glm-5.3": date(2026, 9, 15),
                                            "moonshotai/kimi-k3": date(2026, 8, 27)}


def test_a_free_list_that_cannot_be_read_dates_nothing_and_says_why():
    """An empty answer would read as a vendor that dates none of its free ids,
    and the bars would quietly fall back to the row's own dates; a reason lets
    the report say which list it could not read."""
    for answer in (_read(NGC_SEARCH, text="<html>maintenance</html>"),
                   _read(NGC_SEARCH, json={"data": [{"id": "z-ai/glm-5.3"}]}),
                   _read(NGC_SEARCH, json=ngc_search(ngc_endpoint("z-ai", "glm-5-3"), pages=2))):
        said = free_list_dates(answer, ["z-ai/glm-5.3"])
        assert isinstance(said, str) and said, answer


def test_a_newer_family_is_named_only_where_the_rows_own_page_names_it():
    """A generation bump must clear family_named before a human reads it: the
    scout can propose a newer family the row's own page never names."""
    page = _read("https://x.ai/pricing", text="qwen/qwen3.8-27b at 30 RPM. Gemini 3.6 Flash is free.")
    assert family_named(page, page_entry(), "gemini-3.6-flash") is True
    assert family_named(page, page_entry(), "qwen3.7-flash") is False


def test_a_family_served_in_another_lane_or_at_a_price_is_not_named_free():
    """family_named reads only the row's free lane and zero prices: a family the
    catalog serves in a paid lane or at a price is not named free."""
    lanes = _read(LANES_URL, json=keyed_lanes(free=["cline-free/deepseek-v4.1-flash"],
                                             cline_pass=["cline-pass/glm-5.2"]))
    assert family_named(lanes, lane_entry(), "deepseek-v4.1-flash") is True
    assert family_named(lanes, lane_entry(), "glm-5.2") is False

    priced = Entry.model_validate({**BASE, "probe": {
        "type": "api-models", "endpoint": "https://api.x.ai/v1/models", "require_zero_price": True}})
    catalog = _read("https://api.x.ai/v1/models", json={"data": [
        {"id": "vendor/llama-3.3-70b:free", "pricing": {"prompt": "0", "completion": "0"}},
        {"id": "vendor/llama-4-maverick", "pricing": {"prompt": "0.00000011", "completion": "0.00000044"}},
    ]})
    assert family_named(catalog, priced, "llama-3.3") is True
    assert family_named(catalog, priced, "llama-4") is False


def test_a_catalog_that_cannot_be_read_names_no_family_either_way():
    maintenance = _read("https://api.x.ai/v1/models", text="<html>back soon</html>")
    assert family_named(maintenance, api_entry(), "qwen3.8") is None
    empty_lane = _read(LANES_URL, json=keyed_lanes(free=[]))
    assert family_named(empty_lane, lane_entry(), "deepseek-v4.1-flash") is None


def new_api_entry() -> Entry:
    """A catalog shaped the way the new-api family of gateways ships it:
    `model_name` for the id, and multipliers instead of a pricing object."""
    e = Entry.model_validate({
        **BASE,
        "models": [{"family": "kimi-k3", "tier": "frontier"}],
        "probe": {
            "type": "api-models",
            "endpoint": "https://api.x.ai/v1/models",
            "free_marker": "free",
            "require_zero_price": True,
        },
    })
    return e


@respx.mock
async def test_new_api_names_the_id_field_model_name():
    """new-api gateways put the id in `model_name`; read as `id` alone, the whole
    catalog answers "no model ids in response"."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"model_name": "moonshotai/kimi-k3-free", "quota_type": 0,
             "model_ratio": 0, "model_price": 0, "completion_ratio": 1},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, new_api_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_new_api_free_lane_that_acquired_a_ratio_is_fail():
    """The multiplier is the price here: the id keeps its `-free` suffix and the
    row starts billing the moment `model_ratio` stops being zero."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"model_name": "moonshotai/kimi-k3-free", "quota_type": 0,
             "model_ratio": 1.5, "completion_ratio": 5},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, new_api_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "no longer free" in result.detail and "1.5/7.5" in result.detail


@respx.mock
async def test_new_api_paid_twin_does_not_vouch_for_the_free_lane():
    """`kimi-k3` and `kimi-k3-free` share a family name; only the second one is
    the offer, which is what free_marker keeps the check pointed at."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"model_name": "moonshotai/kimi-k3", "quota_type": 0, "model_ratio": 1.5},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, new_api_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "kimi-k3" in result.detail


@respx.mock
async def test_new_api_per_request_billing_is_read_from_model_price():
    """`quota_type` 1 bills per call, and then `model_ratio` is meaningless —
    reading it anyway would call a per-request-priced model free."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"model_name": "moonshotai/kimi-k3-free", "quota_type": 1,
             "model_ratio": 0, "model_price": 0.01},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, new_api_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "0.01" in result.detail


@respx.mock
async def test_new_api_per_request_billing_sent_as_a_string():
    """Same row, `quota_type` quoted. Compared strictly it would miss the
    per-request branch and read the zero `model_ratio` as a free lane."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"model_name": "moonshotai/kimi-k3-free", "quota_type": "1",
             "model_ratio": 0, "model_price": 0.01},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, new_api_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "0.01" in result.detail


@respx.mock
async def test_new_api_row_without_any_price_field_is_not_free():
    """Same rule as the OpenAI-shaped catalogs: silence is not a zero."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"model_name": "moonshotai/kimi-k3-free"}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, new_api_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "publishes no price" in result.detail


@respx.mock
async def test_a_non_breaking_space_does_not_hide_the_keyword():
    """A non-breaking or thin space character matches a keyword's plain space."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder free\u00a0tier no\u202fcredit\u2009card"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_an_entity_in_the_page_source_reads_as_its_character():
    """A page source that writes a space, an apostrophe or an ampersand as an
    entity shows the reader the character, and the keyword quoted from what the
    reader sees still matches — a framework that starts escaping apostrophes does
    not end the offer."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="<p>qwen3-coder free&nbsp;tier, no credit card &amp; it&#39;s free "
                  "for R&amp;D &#x2014; 100&#160;million tokens</p>"))
    entry = page_entry()
    entry.probe.keywords = ["qwen3-coder free tier", "it's free for R&D",
                            "\u2014 100 million tokens"]
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS, result.detail


@respx.mock
async def test_a_comment_in_the_page_source_splits_no_sentence():
    """React writes an empty comment on each side of a value it prints into a
    sentence; a reader sees one sentence and so does the keyword quoted from it
    (Experiential Labs' pricing, 2026-09-29). What a comment holds is no more on
    the page than a script is."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="<p>The hosted gateway with <!-- -->500<!-- --> credits a month once you verify "
                  "a card, on qwen3-coder with no credit card</p><!-- free tier ended -->"))
    entry = page_entry()
    entry.probe.keywords = ["500 credits a month once you verify a card"]
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS, result.detail

    entry.probe.keywords = ["free tier ended"]
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert result.detail.startswith("missing keywords: free tier ended (in the page's machinery only)")


@respx.mock
async def test_a_keyword_the_page_source_wraps_across_lines_still_matches():
    """Any run of whitespace in the source reads as one space, as a browser renders
    it, for keywords and dead markers alike — the way freetier-quotes reads it."""
    wrapped = ("<p>Shared and rate-limited: 2 concurrent requests and 2M tokens\n"
               "    per day per address. qwen3-coder free tier, no credit card</p>")
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=wrapped))
    entry = page_entry()
    entry.probe.keywords = ["2 concurrent requests and 2M tokens per day per address"]
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS

    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text=wrapped + "<p>The free tier has been\n  discontinued.</p>"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.FAIL and "offer withdrawn" in result.detail


def titled_entry() -> Entry:
    """A catalog that publishes both field names with opposite meanings:
    `model_id` is what goes in the request body, `model_name` is the human
    title beside it."""
    return Entry.model_validate({
        **BASE,
        "models": [{"family": "coding-glm-5.1", "tier": "frontier"}],
        "probe": {
            "type": "api-models",
            "endpoint": "https://api.x.ai/v1/models",
            "free_marker": "free",
            "require_zero_price": True,
        },
    })


@respx.mock
async def test_the_callable_id_wins_over_the_title_beside_it():
    """`model_id` is read before `model_name`: AIHubMix puts a spaced-out title in
    `model_name`, where a hyphenated family never matches."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"model_id": "coding-glm-5.1-free", "model_name": "Coding GLM 5.1 (free)",
             "pricing": {"input": 0, "output": 0}},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, titled_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_titled_row_that_started_billing_is_reported_by_its_id():
    """The price is still the offer here, and the failure has to name the string
    a reader can look up — the id, not the title."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"model_id": "coding-glm-5.1-free", "model_name": "Coding GLM 5.1 (free)",
             "pricing": {"input": 0.6, "output": 2.2}},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, titled_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "no longer free" in result.detail
    assert "coding-glm-5.1-free priced 0.6/2.2" in result.detail


@respx.mock
async def test_a_price_row_that_is_not_a_number_is_not_a_zero():
    """A price row that is null or not a number means the vendor stopped
    publishing a price; the other row's zero must not make the id free."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"id": "qwen/qwen3-coder:free", "pricing": {"prompt": None, "completion": "0"}},
        ]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, zero_price_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "publishes no price" in result.detail


@respx.mock
async def test_page_keywords_missing_is_fail():
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text="Free tier for everyone"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "no credit card" in result.detail


@respx.mock
async def test_withdrawal_wording_fails_even_when_keywords_match():
    """Withdrawal wording fails the row even while the page still advertises the
    offer above it."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder on the free tier, no credit card. "
                  "Update: the free API service has ended on 2026-07-26."))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "offer withdrawn" in result.detail and "free api service has ended" in result.detail


@respx.mock
async def test_bot_challenge_is_inconclusive_not_a_dead_offer():
    """A bot wall served with HTTP 200 carries none of the keywords; counting it
    as a failure would archive a live service."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="<html><title>Just a moment...</title>"
                  "<body>Enable JavaScript and cookies to continue</body></html>"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE and "bot challenge" in result.detail


@respx.mock
async def test_a_noscript_notice_beside_a_live_offer_still_passes():
    """A page that serves its offer beside a <noscript> JavaScript notice passes:
    the challenge markers are read only once the keywords have failed. (A page
    whose offer is gone and which carries such a notice reads as a wall, and so
    INCONCLUSIVE, until the staleness rule archives it.)"""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="<noscript>Please enable JavaScript to view this site</noscript>"
                  "qwen3-coder on the free tier, no credit card"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


def listing_entry() -> Entry:
    """page_entry() with a Models column, for the tests of the family check."""
    e = page_entry()
    e.models = [m.model_copy() for m in api_entry().models]  # qwen3-coder
    return e


@respx.mock
async def test_a_family_the_page_does_not_name_flags_without_failing():
    """A listed family the page does not name flags the Models column while the
    keywords still pass: a note, not a FAIL, so a restyled page cannot archive a
    live service."""
    entry = listing_entry()
    entry.models.append(entry.models[0].model_copy(update={"family": "llama-4"}))
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder on the free tier, no credit card"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_MODELS
    assert "llama-4" in result.detail and "qwen3-coder" not in result.detail


@respx.mock
async def test_a_family_the_page_spells_with_spaces_is_evidenced():
    """A family is compared with separators and case removed: vendors write
    "Llama 4" where the registry writes llama-4."""
    entry = listing_entry()
    entry.models.append(entry.models[0].model_copy(update={"family": "llama-4"}))
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder and Llama 4 on the free tier, no credit card"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS



@respx.mock
async def test_a_mixture_of_experts_named_without_its_active_parameters_is_evidenced():
    """A page that drops a mixture-of-experts family's active-parameter suffix
    (qwen3.5-122b for qwen3.5-122b-a10b) still names it; a different active count
    (-a6b) is a different model."""
    entry = listing_entry()
    entry.probe.keywords = ["free tier", "no credit card"]
    entry.models = [entry.models[0].model_copy(update={"family": "qwen3.5-122b-a10b"})]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3.5-122b €1.00 €4.20 Included, no credit card, free tier"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3.5-122b-a6b €1.00 €4.20 Included, no credit card, free tier"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_MODELS

@respx.mock
async def test_a_family_folded_into_a_shared_suffix_is_evidenced():
    """A family's parts may be split by a shared phrase ("Claude Sonnet & Opus 4.6"
    names claude-opus-4.6) as long as they sit close together — see
    test_family_parts_scattered_over_the_page_are_not_evidence."""
    entry = listing_entry()
    entry.models = [entry.models[0].model_copy(update={"family": "claude-opus-4.6"})]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder, free tier, no credit card. "
                  "Agent model: Claude Sonnet &amp; Opus 4.6, gpt-oss-120b"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@pytest.mark.parametrize(("family", "published"), [
    ("qwen-vl-plus", "Qwen3-VL-Plus"),
    ("qwen-turbo", "qwen-doc-turbo"),
])
@respx.mock
async def test_a_different_compound_model_name_does_not_evidence_a_family(family, published):
    entry = listing_entry()
    entry.models = [ModelFamily(family=family)]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text=f"qwen3-coder, free tier, no credit card. Model ID: {published}."))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_MODELS
    assert family in result.detail


@pytest.mark.parametrize("published", ["Qwen-VL-Plus", "Qwen-<b>VL</b>-Plus"])
@respx.mock
async def test_an_exact_compound_model_name_keeps_its_word_and_markup_separators(published):
    entry = listing_entry()
    entry.models = [ModelFamily(family="qwen-vl-plus")]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text=f"qwen3-coder, free tier, no credit card. Model ID: {published}."))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_family_parts_scattered_over_the_page_are_not_evidence():
    entry = listing_entry()
    entry.models = [entry.models[0].model_copy(update={"family": "claude-opus-4.6"})]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder, free tier, no credit card. Claude models are on the Pro plan."
                  + " filler" * 40 + " Opus is a trademark." + " filler" * 40 + " version 4.6"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_MODELS and "claude-opus-4.6" in result.detail


@respx.mock
async def test_an_older_version_on_the_page_does_not_name_a_newer_family():
    """A family's version must not match inside a different version: "Opus 4.5"
    does not name opus-5, or the check would wave through the drift it exists to
    catch."""
    entry = listing_entry()
    entry.models = [entry.models[0].model_copy(update={"family": "opus-5"})]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder, free tier, no credit card. "
                  "Paid plans add Opus 4.5 and Opus 4.6."))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_MODELS and "opus-5" in result.detail


@respx.mock
async def test_a_version_ending_a_sentence_still_names_its_family():
    """The word boundary allows a family followed by punctuation."""
    entry = listing_entry()
    entry.models = [entry.models[0].model_copy(update={"family": "minimax-2.1"})]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder, free tier, no credit card. "
                  "Open weight models such as DeepSeek v3.2 and MiniMax 2.1."))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_version_the_vendor_prefixes_with_a_letter_still_names_its_family():
    """A dotted version may carry a letter prefix or drop one: "DeepSeek 3.2" names
    deepseek-v3.2 and "MiniMax M2.1" names minimax-2.1, so a retyped caption does
    not unname live families."""
    entry = listing_entry()
    entry.models = [entry.models[0].model_copy(update={"family": f})
                    for f in ("deepseek-v3.2", "minimax-2.1")]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder, free tier, no credit card. Users on the Free Tier "
                  "have access to open weight models such as DeepSeek 3.2, and MiniMax M2.1."))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_letter_never_carries_a_bare_version_number():
    """The letter prefix is allowed only on a dotted version: on a bare "5" it
    would let markup like `h5` after a "GLM" name glm-5."""
    entry = listing_entry()
    entry.models = [entry.models[0].model_copy(update={"family": "glm-5"})]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder, free tier, no credit card. "
                  "GLM models are sold by the token.<span class=h5></span>"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_MODELS and "glm-5" in result.detail


@respx.mock
async def test_a_family_explicitly_bound_to_page_data_is_evidenced():
    """An explicit machinery keyword keeps a reviewed client-rendered model
    checkable without accepting unrelated retired navigation state."""
    entry = listing_entry()
    entry.models = [ModelFamily(family="mercury-2")]
    entry.probe.machinery_keywords = ["vendor/mercury-2"]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text='qwen3-coder on the free tier, no credit card'
                  '<script>{"id":"vendor/mercury-2"}</script>'))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_dead_offer_outranks_an_unevidenced_family():
    """Both are true at once when a vendor pulls a tier and its models with it.
    The withdrawal is the bigger news and must not be downgraded to a flag."""
    entry = listing_entry()
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="free tier, no credit card, qwen3-coder — "
                  "update: the free API service has ended"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.FAIL and "offer withdrawn" in result.detail


@respx.mock
async def test_an_api_models_entry_is_not_family_checked_against_prose():
    """unevidenced_families skips api-models rows: _check_api_models already
    demands every family back from the catalog."""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free"}]}
    ))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, api_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


def config_entry(*ids: str, zero_price: bool = True) -> Entry:
    """An api-models entry that also publishes connection ids: `models[]` and
    `api.model_ids` are separate claims about the same catalog."""
    e = api_entry()
    e.api = ApiInfo(base_url="https://api.x.ai/v1", model_ids=list(ids))
    e.probe.require_zero_price = zero_price
    return e


LANE = {"data": [{"id": "qwen/qwen3-coder:free", "pricing": {"prompt": "0", "completion": "0"}}]}


def _lane(*extra: dict) -> dict:
    return {"data": LANE["data"] + list(extra)}


@respx.mock
async def test_a_config_id_the_catalog_dropped_flags_without_failing():
    """An `api.model_ids` id the catalog no longer serves is a STALE_IDS note, not
    a FAIL: the configs would hand out a dead id, but the offer is intact, and
    failures archive the row."""
    entry = config_entry("qwen/qwen3-coder:free", "openai/gpt-oss-20b:free")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(200, json=_lane()))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "openai/gpt-oss-20b:free" in result.detail
    assert "qwen/qwen3-coder:free" not in result.detail


@respx.mock
async def test_a_reversioned_config_id_is_reported_with_its_successor():
    """A missing id is reported with the catalog id that extends it (a re-dated
    -0731): a rename and a withdrawal want opposite edits."""
    entry = config_entry("deepseek-ai/deepseek-v4-flash")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane({"id": "deepseek-ai/deepseek-v4-flash-0731",
                         "pricing": {"prompt": "0", "completion": "0"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "carries deepseek-ai/deepseek-v4-flash-0731" in result.detail


@respx.mock
async def test_a_renamed_config_id_is_reported_though_no_prefix_matches():
    """A catalog id built from the same words in another order is named as the
    successor too: a vendor can move the version inside the name."""
    entry = config_entry("nvidia/nemotron-3-nano-30b-a3b")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane({"id": "nvidia/nemotron-nano-3-30b-a3b",
                         "pricing": {"prompt": "0", "completion": "0"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "carries nvidia/nemotron-nano-3-30b-a3b" in result.detail


@respx.mock
async def test_a_free_id_that_left_the_lane_does_not_name_its_metered_twin():
    """The metered twin of a `:free` id that left is not its successor: it neither
    extends the missing id nor carries the same words."""
    entry = config_entry("llama-3.1-8b-instruct:free")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane({"id": "llama-3.1-8b-instruct",
                         "pricing": {"prompt": "0.0000002", "completion": "0.0000006"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "carries" not in result.detail


@respx.mock
async def test_a_config_id_the_vendor_marks_unavailable_is_dead():
    """The same `available` flag `_check_api_models` reads for a family: a row
    the vendor says cannot be called is not a config line, whatever it costs."""
    entry = config_entry("qwen/qwen3-coder:free", "vendor/paused:free")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane({"id": "vendor/paused:free", "available": False,
                         "pricing": {"prompt": "0", "completion": "0"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS and "marked unavailable" in result.detail


@respx.mock
async def test_a_config_id_that_started_billing_is_dead_where_prices_are_read():
    """On a require_zero_price row a config id that starts billing is dead: the
    zero is the offer."""
    entry = config_entry("qwen/qwen3-coder:free", "vendor/nowpaid:free")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane({"id": "vendor/nowpaid:free",
                         "pricing": {"prompt": "0.000001", "completion": "0.000003"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS and "priced" in result.detail


@respx.mock
async def test_a_priced_config_id_is_kept_where_the_lane_is_a_quota():
    """Without require_zero_price (a free tier handed out as a quota over listed
    prices) a priced config id stays: reading the price would empty a healthy
    config."""
    entry = config_entry("vendor/metered", zero_price=False)
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane({"id": "vendor/metered",
                         "pricing": {"prompt": "0.000001", "completion": "0.000003"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_config_ids_are_never_read_off_a_page():
    """A page row's api.model_ids are never checked against its prose, where a
    missing id means nothing."""
    entry = page_entry()
    entry.api = ApiInfo(base_url="https://api.x.ai/v1", model_ids=["some/id-the-page-never-names"])
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder on the free tier, no credit card"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_family_matches_an_id_that_writes_its_dots_as_hyphens():
    """A catalog id is squashed like a page, dots included, so Kenari's
    glm-4-7-flash:free matches the family glm-4.7-flash."""
    entry = api_entry()
    entry.models = [ModelFamily(family="glm-4.7-flash"), ModelFamily(family="step-3.7-flash")]
    entry.probe.require_zero_price = True
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [
            {"id": "glm-4-7-flash:free", "pricing": {"free": True, "input": 1100000000}},
            {"id": "step-3-7-flash:free", "pricing": {"free": True, "input": 900000000}},
            {"id": "glm-5-3", "pricing": {"free": False, "input": 10000000000}}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_zero_token_price_beside_a_per_request_charge_is_not_free():
    """A zero token price beside a nonzero per-request or per-second charge is not
    free: Vercel prices speech-to-text by the second of audio, EmpirioLabs some
    models by the message."""
    entry = config_entry("qwen/qwen3-coder:free", "vendor/stt:free", "vendor/per-message:free")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane(
            {"id": "vendor/stt:free",
             "pricing": {"input": "0", "transcription_duration_cost_per_second": "0.000028"}},
            {"id": "vendor/per-message:free",
             "pricing": {"prompt": "0", "completion": "0", "request": "0.004"}},
            {"id": "vendor/annotated:free",
             "pricing": {"prompt": "0", "completion": "0", "varies_by_provider": True}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "vendor/stt:free priced" in result.detail
    assert "vendor/per-message:free priced" in result.detail
    # the boolean is an annotation, not a price: the row stays free, and unlisted
    assert "vendor/annotated:free" in result.detail.split("does not list")[1]


@respx.mock
async def test_the_vendors_own_free_flag_outranks_its_price_rows():
    """A catalog's own free flag outranks its prices: Kilo's isFree: false on a
    zero-priced row, Kenari's free: true beside a metered rate."""
    entry = config_entry("qwen/qwen3-coder:free")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane(
            {"id": "google/lyria-3-pro-preview:free", "isFree": False,
             "pricing": {"prompt": "0", "completion": "0"}},
            {"id": "step-3-7-flash:free",
             "pricing": {"free": True, "input": 1100000000, "output": 7700000000,
                         "currency": "IDR"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "step-3-7-flash:free" in result.detail
    assert "lyria" not in result.detail


@respx.mock
async def test_a_free_id_the_catalog_carries_and_the_config_does_not_is_reported():
    """A zero-priced id the catalog carries and api.model_ids lacks is reported,
    so a lane that grows is seen as well as one that shrinks."""
    entry = config_entry("qwen/qwen3-coder:free")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane({"id": "google/gemma-4:free",
                         "pricing": {"prompt": "0", "completion": "0"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "api.model_ids does not list" in result.detail
    assert "google/gemma-4:free" in result.detail
    assert "qwen/qwen3-coder:free" not in result.detail


@respx.mock
async def test_unmarked_free_candidates_need_review_without_admitting_paid_or_paused_rows():
    """A suffix cannot hide a new free coding route. Noncoding zero-priced
    candidates require an explicit exclusion rather than silent omission."""
    entry = config_entry("qwen/qwen3-coder:free")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane(
            {"id": "google/lyria-3-pro-preview", "pricing": {"prompt": "0", "completion": "0"}},
            {"id": "vendor/metered:free",
             "pricing": {"prompt": "0.000001", "completion": "0.000003"}},
            {"id": "vendor/paused:free", "available": False,
             "pricing": {"prompt": "0", "completion": "0"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert 'google/lyria-3-pro-preview' in result.detail
    assert 'vendor/metered:free' not in result.detail
    assert 'vendor/paused:free' not in result.detail


@respx.mock
async def test_where_no_marker_names_the_lane_every_zero_is_in_it():
    """With an empty free_marker (Vercel, Requesty) every zero-priced id is in the
    lane, and the price alone separates it from the metered rows."""
    entry = config_entry("qwen/qwen3-coder:free")
    entry.probe.free_marker = ""
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane(
            {"id": "minimax/minimax-m3-free", "pricing": {"input": "0", "output": "0"}},
            {"id": "vendor/metered", "pricing": {"input": "0.000015", "output": "0.000075"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "minimax/minimax-m3-free" in result.detail
    assert "vendor/metered" not in result.detail


@respx.mock
async def test_an_ignored_id_is_seen_and_not_reported():
    """An id in api.ignored_ids (a zero someone judged and left out, the reason in
    api.note) is not reported, so the report shows only ids nobody has judged."""
    entry = config_entry("qwen/qwen3-coder:free")
    entry.api.ignored_ids = ["spacexai/grok-stt:free"]
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane({"id": "spacexai/grok-stt:free",
                         "pricing": {"prompt": "0", "completion": "0"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_rename_that_changed_words_shows_both_halves_in_one_verdict():
    """A rename _successor_hint cannot see (a version bumped inside the name) shows
    as a dead id and an unlisted one in the same verdict, so a reviewer reads them
    together."""
    entry = config_entry("qwen/qwen3-coder:free", "meta/llama-4-maverick:free")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane({"id": "meta/llama-4.1-maverick:free",
                         "pricing": {"prompt": "0", "completion": "0"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "no longer answers for: meta/llama-4-maverick:free" in result.detail
    assert "carries" not in result.detail
    assert "api.model_ids does not list" in result.detail
    assert "meta/llama-4.1-maverick:free" in result.detail


@pytest.mark.parametrize(('published_price', 'expected'), [
    ('0', ProbeStatus.STALE_IDS),
    ('0.01', ProbeStatus.INCONCLUSIVE),
])
@respx.mock
async def test_catalog_arrival_does_not_skip_quota_or_verify_a_paid_configured_id(published_price, expected):
    url = 'https://api.x.ai/v1/models'
    quota_url = 'https://x.ai/quotas'
    published = 'qwen/qwen3-coder:free'
    replacement = 'qwen/qwen3-coder-preview:free'
    entry = Entry.model_validate({
        **BASE, 'free_part': 'models', 'models': [{'family': 'qwen3-coder'}],
        'api': {'base_url': 'https://api.x.ai/v1', 'key_url': 'https://x.ai/keys',
                'auth': 'api-key', 'model_ids': [published]},
        'probe': {'type': 'api-models', 'endpoint': url, 'require_zero_price': True},
        'quotas': [{'amount': 10, 'unit': 'requests', 'period': 'day', 'scope': 'account',
                    'source': quota_url, 'quote': 'Free accounts receive 10 requests per day'}],
    })
    respx.get(url).respond(200, json={'data': [
        {'id': published, 'pricing': {'prompt': published_price, 'completion': published_price}},
        {'id': replacement, 'pricing': {'prompt': '0', 'completion': '0'}},
    ]})
    quota = respx.get(quota_url).respond(200, text='Free accounts receive 5 requests per day')
    today = date(2026, 1, 2)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, today=today)
    assert result.status is expected, result.detail
    assert quota.call_count == 1
    assert replacement in result.detail and 'quotas[0]' in result.detail
    apply_results([entry], {entry.id: result}, today)
    assert entry.last_verified == (today if published_price == '0' else BASE['last_verified'])
    assert entry.probe_failures == 0


@respx.mock
async def test_growth_is_not_read_where_prices_are_not():
    """Growth is not read on a row that neither reads prices nor names a lane:
    there a zero is not an offer, and the report would be the whole catalog."""
    entry = config_entry("qwen/qwen3-coder:free", zero_price=False)
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json=_lane({"id": "vendor/another:free",
                         "pricing": {"prompt": "0", "completion": "0"}})))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


def catalog_entry(*ids: str) -> Entry:
    """A page-keywords entry whose offer lives on a pricing page and whose ids
    live in a keyless catalog at another url (probe.catalog)."""
    e = page_entry()
    e.probe.catalog = "https://api.x.ai/v1/models"
    e.api = ApiInfo(base_url="https://api.x.ai/v1", model_ids=list(ids))
    return e


PAGE_OK = "qwen3-coder on the free tier, no credit card"


@respx.mock
async def test_page_keyword_for_a_callable_id_requires_the_whole_id():
    entry = catalog_entry("qwen3-coder")
    entry.probe.catalog = None
    route = respx.get(entry.probe.endpoint)
    async with httpx.AsyncClient() as client:
        for mid in ("qwen3-coder-pro", "qwen3-coder.1", "vendor/qwen3-coder", "qwen3-coder:paid",
                    "qwen3-coder_pro"):
            route.respond(200, html=PAGE_OK.replace("qwen3-coder", mid))
            result = await probe_entry(client, entry, attempts=1, backoff=0)
            assert result.status is ProbeStatus.FAIL and "missing keywords" in result.detail
            assert "machinery only" not in result.detail
        route.respond(200, html="No credit card on the free tier. Try qwen3-coder.")
        assert (await probe_entry(client, entry, attempts=1, backoff=0)).status is ProbeStatus.PASS

        entry.probe.machinery_keywords = [entry.probe.keywords.pop(0)]
        route.respond(200, html='Free tier, no credit card<script>"qwen3-coder_pro"</script>')
        result = await probe_entry(client, entry, attempts=1, backoff=0)
        assert result.status is ProbeStatus.FAIL and "missing keywords" in result.detail


@respx.mock
async def test_page_and_embedded_offer_keywords_require_whole_amounts():
    entry = page_entry()
    entry.probe.keywords = ["40 monthly credits"]
    entry.probe.machinery_keywords = ['"limit":25']
    route = respx.get(entry.probe.endpoint)
    async with httpx.AsyncClient() as client:
        for credits, limit, missing in [(140, 25, "40 monthly credits"), (40, 250, '"limit":25'), (40, 25, None)]:
            route.respond(200, html=f'<p>Free: {credits} monthly credits</p><script>{{"limit":{limit}}}</script>')
            result = await probe_entry(client, entry, attempts=1, backoff=0)
            if missing:
                assert result.status is ProbeStatus.FAIL and missing in result.detail
            else:
                assert result.status is ProbeStatus.PASS


@respx.mock(assert_all_called=False)
async def test_keyed_api_requires_one_explicit_free_list(respx_mock):
    raw = catalog_entry('qwen3-coder').model_dump()
    raw.update(free_part='models', models=[{'family': 'qwen3-coder'}])
    raw['api']['openai_compatible'] = True
    label = 'Available through the API at no charge.'
    raw['probe'].update(catalog=None, authenticated_models=True, model_plan={'list_after': label})
    entry = Entry.model_validate(raw)
    pricing = respx_mock.get(entry.probe.endpoint)
    respx_mock.get(entry.api.base_url + '/models').respond(401, json={'error': {'message': 'Missing API key'}})
    offered = f'<p>{label}</p><ul><li><code>qwen3-coder</code></li></ul>'
    paid = offered.replace(label, 'Paid models')
    async with httpx.AsyncClient() as client:
        for html, valid in [(offered, True), (offered.replace('qwen3-coder', 'other') + paid, False),
                            (offered.replace('qwen3-coder', 'qwen3-coder-pro'), False),
                            (f'<div title="{offered}"></div>', False),
                            (f'<script>{offered}</script>', False),
                            (offered * 2, False), ('<template>' + offered + '</template>', False),
                            (offered.replace('</code>', '</code> (paid)'), False)]:
            pricing.respond(200, html=f'<p>{PAGE_OK}</p>{html}')
            result = await probe_entry(client, entry, attempts=1, backoff=0)
            assert (result.status is ProbeStatus.PASS) == valid, (html, result)


@pytest.mark.parametrize('status,body,expected', [
    (401, {'error': {'message': 'Missing API key'}}, ProbeStatus.PASS),
    (401, '<h1>Proxy login</h1>', ProbeStatus.INCONCLUSIVE),
    (402, '<h1>Site not available</h1>', ProbeStatus.INCONCLUSIVE),
    (200, {'data': [{'id': 'other'}]}, ProbeStatus.INCONCLUSIVE),
])
@respx.mock(assert_all_called=False)
async def test_live_pricing_cannot_verify_an_unreachable_keyed_catalog(status, body, expected, respx_mock):
    raw = catalog_entry('qwen3-coder').model_dump()
    raw['free_part'] = 'models'
    raw['provisional'] = True
    raw['first_seen'] = date(2026, 7, 1)
    raw['last_verified'] = date(2026, 7, 10)
    raw['api']['openai_compatible'] = True
    raw['probe'].update(catalog=None, authenticated_models=True, model_plan={
        'headers': ['Model ID', 'Price'], 'name_column': 'Model ID',
        'plan_column': 'Price', 'included_value': 'Free'})
    entry = Entry.model_validate(raw)
    docs = (f'<p>{PAGE_OK}</p><table><tr><th>Model ID</th><th>Price</th></tr>'
            '<tr><td>qwen3-coder</td><td>Free</td></tr></table>')
    respx_mock.get(entry.probe.endpoint).respond(200, html=docs)
    route = respx_mock.get(entry.api.base_url + '/models')
    route.respond(status, **({'json': body} if isinstance(body, dict) else {'html': body}))
    today = date(2026, 7, 19)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0, today=today)
    assert result.status is expected, result.detail
    assert route.call_count == 1 and 'authorization' not in route.calls.last.request.headers
    apply_results([entry], {entry.id: result}, today)
    assert entry.last_verified == (today if expected is ProbeStatus.PASS else raw['last_verified'])
    assert entry.provisional is (expected is ProbeStatus.INCONCLUSIVE)
    assert entry.probe_failures == 0


@pytest.mark.parametrize('eligible,catalog,expected', [
    ('org/alpha:FREE', None, ProbeStatus.PASS),
    ('org/alpha:free', None, ProbeStatus.INCONCLUSIVE),
    ('other/alpha:FREE', None, ProbeStatus.INCONCLUSIVE),
    # Both sources name a configured ID. Only a common ID can verify the lane.
    ('other/alpha:FREE', 'org/alpha:FREE', ProbeStatus.INCONCLUSIVE),
    ('other/alpha:FREE', 'other/alpha:FREE', ProbeStatus.STALE_IDS),
])
@respx.mock
async def test_keyed_model_id_table_keeps_the_exact_free_route(eligible, catalog, expected, respx_mock):
    mid = 'org/alpha:FREE'
    raw = catalog_entry(mid).model_dump()
    raw['free_part'] = 'models'
    raw['api']['openai_compatible'] = True
    raw['probe'].update(catalog=None, authenticated_models=True, model_plan={
        'headers': ['Model ID', 'Access'], 'name_column': 'Model ID',
        'plan_column': 'Access', 'included_value': 'Free'})
    entry = Entry.model_validate(raw)
    page = f'<p>{PAGE_OK}</p><table><tr><th>Model ID</th><th>Access</th></tr>' \
           f'<tr><td>{eligible}</td><td>Free</td></tr><tr><td>org/alpha</td><td>Paid</td></tr></table>'
    respx_mock.get(entry.probe.endpoint).respond(200, html=page)
    route = respx_mock.get(entry.api.base_url + '/models')
    if catalog is None:
        route.respond(401, json={'error': 'Missing key'})
    else:
        entry.api.model_ids.append(eligible)
        route.respond(200, json={'data': [{'id': catalog}]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is expected, result.detail
    if eligible != mid and catalog is None:
        assert mid in result.detail and eligible in result.detail


@pytest.mark.parametrize('free_part,available,expected', [
    (FreePart.MODELS, [], ProbeStatus.INCONCLUSIVE),
    (FreePart.MODELS, None, ProbeStatus.INCONCLUSIVE),
    (FreePart.MODELS, ['qwen/qwen3-coder'], ProbeStatus.STALE_IDS),
    (FreePart.MODELS, ['qwen/qwen3-coder', 'qwen/qwen3-coder-legacy'], ProbeStatus.PASS),
    (FreePart.SUM, [], ProbeStatus.STALE_IDS),
])
@respx.mock
async def test_page_catalog_gap_does_not_verify_named_free_access(free_part, available, expected):
    entry = catalog_entry('qwen/qwen3-coder', 'qwen/qwen3-coder-legacy')
    entry.free_part = free_part
    entry.provisional = True
    entry.first_seen = date(2026, 7, 1)
    entry.last_verified = date(2026, 7, 10)
    if expected is ProbeStatus.INCONCLUSIVE:
        # A missing family must not turn this unavailable check into a pass
        # with a Models-column note and thereby earn verification fields.
        entry.models = [ModelFamily(family='glm-5')]
    source = respx.get('https://x.ai/pricing').respond(200, text=PAGE_OK)
    catalog = respx.get('https://api.x.ai/v1/models').respond(
        200, json={'data': ([{'id': mid} for mid in available] + [{'id': 'other/paid'}]
                          if available is not None else [])})
    today = date(2026, 7, 19)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0, today=today)
    assert result.status is expected
    assert source.call_count == catalog.call_count == 1
    apply_results([entry], {entry.id: result}, today)
    if expected is ProbeStatus.INCONCLUSIVE:
        assert entry.last_verified == date(2026, 7, 10)
        assert entry.provisional and entry.probe_failures == 0
        assert 'api.model_ids' in for_a_human(result.detail)
    else:
        assert entry.last_verified == today
        assert not entry.provisional and entry.probe_failures == 0


@pytest.mark.parametrize('models,configured,expected,field', [
    ([{'id': 'other'}], ['published'], ProbeStatus.INCONCLUSIVE, 'not in the catalog'),
    ([{'id': 'published'}], ['published'], ProbeStatus.PASS, ''),
    ([{'id': 'published', 'supported_parameters': ['tools', 'extra', 'tool_choice']}],
     ['published'], ProbeStatus.PASS, ''),
    ([{'id': 'published', 'supported_parameters': ['tool_choice', 'parallel_tool_calls']},
      {'id': 'peer'}], ['published'], ProbeStatus.INCONCLUSIVE, 'supported_parameters'),
    ([{'id': 'published', 'supported_parameters': 'tools,tool_choice'}],
     ['published'], ProbeStatus.INCONCLUSIVE, 'supported_parameters'),
    ([{'id': 'published', 'access_tier': 'premium'}], ['published'],
     ProbeStatus.INCONCLUSIVE, 'access_tier'),
    ([{'id': 'published', 'requires_training_optin': True}, {'id': 'other'}], ['published'],
     ProbeStatus.INCONCLUSIVE, 'requires_training_optin'),
    ([{'id': 'published', 'requires_data_sale_optin': True}], ['published'],
     ProbeStatus.INCONCLUSIVE, 'requires_data_sale_optin'),
    ([{'id': 'published', 'requires_training_optin': 0}], ['published'],
     ProbeStatus.INCONCLUSIVE, 'requires_training_optin'),
    ([{'id': 'published', 'cost': False}], ['published'], ProbeStatus.INCONCLUSIVE, 'cost'),
    ([{'id': 'published', 'cost': 0.01}], ['published'], ProbeStatus.INCONCLUSIVE, 'cost'),
    ([{'id': 'published', 'requires_data_sale_optin': None}], ['published'],
     ProbeStatus.INCONCLUSIVE, 'requires_data_sale_optin'),
    ([{'id': 'published', 'chat_only': True}], ['published'],
     ProbeStatus.INCONCLUSIVE, 'chat_only'),
    ([{'id': 'published'}, {'id': 'published', 'access_tier': 'pro'}], ['published'],
     ProbeStatus.INCONCLUSIVE, 'access_tier'),
    ([{'id': 'published'}, {'id': 'published', 'available': False}], ['published'],
     ProbeStatus.INCONCLUSIVE, 'unavailable'),
    ([{'id': 'published'}, {'id': 'published', 'endpoints': ['responses']}], ['published'],
     ProbeStatus.INCONCLUSIVE, 'responses'),
    ([{'id': 'published', 'access_tier': 'premium'}, {'id': 'peer'}], ['published', 'peer'],
     ProbeStatus.STALE_IDS, 'access_tier'),
])
@respx.mock
async def test_page_catalog_requires_exact_access_metadata(models, configured, expected, field):
    entry = catalog_entry(*configured)
    entry.free_part = FreePart.MODELS
    entry.provisional = True
    entry.first_seen = date(2026, 7, 1)
    entry.last_verified = date(2026, 7, 10)
    requirements = {'cost': 0, 'access_tier': 'standard', 'supported_parameters': ['tools', 'tool_choice'],
                    'requires_training_optin': False,
                    'requires_data_sale_optin': False, 'chat_only': False}
    entry.probe = type(entry.probe).model_validate(
        {**entry.probe.model_dump(), 'catalog_requirements': requirements})
    page = respx.get('https://x.ai/pricing').respond(200, text=PAGE_OK)
    catalog = respx.get('https://api.x.ai/v1/models').respond(
        200, json={'data': [{**requirements, **model} for model in models]})
    today = date(2026, 7, 19)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0, today=today)
    assert result.status is expected
    assert page.call_count == catalog.call_count == 1
    assert field in result.detail
    apply_results([entry], {entry.id: result}, today)
    supported = expected is not ProbeStatus.INCONCLUSIVE
    assert entry.last_verified == (today if supported else date(2026, 7, 10))
    assert entry.provisional is not supported
    assert entry.probe_failures == 0


@respx.mock
async def test_page_catalog_reports_new_matching_routes_without_verifying_a_missing_id():
    entry = catalog_entry('listed')
    entry.free_part = FreePart.MODELS
    entry.probe = type(entry.probe).model_validate({
        **entry.probe.model_dump(), 'discover_catalog_matches': True,
        'catalog_requirements': {'tools.enabled': True, 'routes': {'pool': 'free', 'live': True}},
    })
    entry.api.ignored_ids = ['reviewed']
    live = {'tools': {'enabled': True}, 'routes': [{'pool': 'free', 'live': True}]}
    split = {'routes': [{'pool': 'free', 'live': False}, {'pool': 'paid', 'live': True}]}
    items = [dict(live, id=mid) for mid in ('new', 'reviewed', 'conflict', 'down')]
    items.extend([dict(split, id='conflict'), dict(live, id='down', available=False),
                  dict(live, id='wrong-tools', tools={'enabled': 1}), dict(live, id='split', **split)])
    respx.get(entry.probe.endpoint).respond(200, text=PAGE_OK)
    catalog = respx.get(entry.probe.catalog)
    async with httpx.AsyncClient() as client:
        for listed, expected in [(split, ProbeStatus.INCONCLUSIVE), (live, ProbeStatus.STALE_IDS)]:
            catalog.respond(200, json={'data': [{'id': 'listed', **live, **listed}, *items]})
            result = await probe_entry(client, entry, attempts=1, backoff=0)
            assert result.status is expected
            assert for_a_human(result.detail).endswith('): new')
    assert catalog.call_count == 2


@pytest.mark.parametrize("models", [[], [{"id": "paid", "cost": 1}], [{"id": "new", "cost": 0}]])
@respx.mock
async def test_discovery_without_a_configured_route_cannot_earn_verification(models):
    entry = catalog_entry()
    entry.free_part = FreePart.MODELS
    entry.api.no_ids = "The shared pool is offline."
    entry.probe = type(entry.probe).model_validate({
        **entry.probe.model_dump(), "discover_catalog_matches": True, "catalog_requirements": {"cost": 0},
    })
    respx.get(entry.probe.endpoint).respond(200, text=PAGE_OK)
    respx.get(entry.probe.catalog).respond(200, json={"data": models})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert result.detail
    if models and models[0]["cost"] == 0:
        assert for_a_human(result.detail).endswith("): new")


@pytest.mark.parametrize('routes,expected', [
    (None, ProbeStatus.INCONCLUSIVE),
    ([], ProbeStatus.INCONCLUSIVE),
    ([{'access_tier': 'standard', 'paused': 0, 'chat_only': False}], ProbeStatus.INCONCLUSIVE),
    ([{'access_tier': 'standard', 'paused': True, 'chat_only': False},
      {'access_tier': 'premium', 'paused': False, 'chat_only': False}], ProbeStatus.INCONCLUSIVE),
    ([{'access_tier': 'standard', 'paused': False, 'chat_only': True}], ProbeStatus.INCONCLUSIVE),
    ([{'access_tier': 'premium', 'paused': False, 'chat_only': False},
      {'access_tier': 'standard', 'paused': False, 'chat_only': False}], ProbeStatus.PASS),
])
@respx.mock
async def test_page_catalog_requires_one_route_to_meet_all_conditions(routes, expected):
    entry = catalog_entry('published')
    entry.free_part = FreePart.MODELS
    entry.provisional = True
    entry.last_verified = date(2026, 7, 10)
    entry.probe = type(entry.probe).model_validate({**entry.probe.model_dump(), 'catalog_requirements': {
        'access_tier': 'standard', 'routes': {'access_tier': 'standard', 'paused': False, 'chat_only': False},
    }})
    model = {'id': 'published', 'access_tier': 'standard'}
    if routes is not None:
        model['routes'] = routes
    page = respx.get('https://x.ai/pricing').respond(200, text=PAGE_OK)
    catalog = respx.get('https://api.x.ai/v1/models').respond(200, json={'data': [model]})
    today = date(2026, 7, 19)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0, today=today)
    assert result.status is expected
    assert page.call_count == catalog.call_count == 1
    if expected is ProbeStatus.INCONCLUSIVE:
        assert 'catalog requirements: routes' in result.detail
    apply_results([entry], {entry.id: result}, today)
    assert entry.last_verified == (today if expected is ProbeStatus.PASS else date(2026, 7, 10))
    assert entry.provisional is (expected is ProbeStatus.INCONCLUSIVE)
    assert entry.probe_failures == 0


@pytest.mark.parametrize('model,price,expected', [
    ('other/paid', '1', ProbeStatus.INCONCLUSIVE),
    ('qwen/qwen3-coder:free', '1', ProbeStatus.FAIL),
    ('qwen/qwen3-coder:free', '0', ProbeStatus.PASS),
])
@respx.mock
async def test_keyed_free_catalog_distinguishes_missing_id_from_changed_price(model, price, expected):
    entry = config_entry('qwen/qwen3-coder:free')
    entry.free_part = FreePart.MODELS
    source = respx.get(entry.probe.endpoint).respond(
        200, json={'data': [{'id': model, 'pricing': {'prompt': price, 'completion': price}}]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is expected
    assert source.call_count == 1
    apply_results([entry], {entry.id: result}, date(2026, 7, 19))
    assert entry.probe_failures == (1 if expected is ProbeStatus.FAIL else 0)


@respx.mock
async def test_a_page_row_checks_its_ids_against_the_catalog_it_names():
    entry = catalog_entry("qwen/qwen3-coder", "qwen/qwen3-coder-legacy")
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=PAGE_OK))
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder"}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "qwen/qwen3-coder-legacy is not in the catalog" in result.detail
    assert "qwen/qwen3-coder " not in result.detail


@respx.mock
async def test_a_page_row_whose_catalog_answers_for_every_id_passes():
    entry = catalog_entry("qwen/qwen3-coder")
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=PAGE_OK))
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder"}, {"id": "other/paid"}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_catalog_that_wraps_its_rows_in_models_is_read():
    """A catalog without `data` is read from `models` (Opper answers
    `{"models": [...]}`); read as `data` alone it would look empty."""
    entry = catalog_entry("gemini/gemma-4-31b", "gemini/gemma-3-27b")
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=PAGE_OK))
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"models": [{"id": "gemini/gemma-4-31b"}, {"id": "other/paid"}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "gemini/gemma-3-27b is not in the catalog" in result.detail
    assert "gemini/gemma-4-31b " not in result.detail


@respx.mock
async def test_a_catalog_that_stops_answering_is_said_out_loud():
    """A catalog that does not answer is a STALE_IDS note naming the failure: the
    page still verifies the row, and an id check that silently did not run would
    read as one that passed."""
    entry = catalog_entry("qwen/qwen3-coder")
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=PAGE_OK))
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        401, json={"error": "unauthorized"}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "could not be checked" in result.detail and "401" in result.detail


@respx.mock
async def test_a_dead_offer_outranks_a_catalog_check():
    """The catalog is a second question about the ids; the first question is
    the page, and a page that no longer carries the offer fails the row before
    the catalog is fetched at all."""
    entry = catalog_entry("qwen/qwen3-coder")
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text="pricing: pay as you go"))
    route = respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(200, json={"data": []}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert not route.called


@respx.mock
async def test_a_flagged_column_still_carries_what_the_catalog_says_about_the_ids():
    """A flagged Models column does not end the read: the catalog's note on the ids
    follows it after " | ", since a vendor often drops a family from its page and
    its catalog at once."""
    entry = catalog_entry("qwen/qwen3-coder", "vendor/llama-4-70b")
    entry.models = [ModelFamily(family="qwen3-coder"), ModelFamily(family="llama-4")]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=PAGE_OK))
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder"}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_MODELS
    assert result.detail == ("listed families the page does not name: llama-4 | "
                             "api.model_ids the catalog no longer answers for: "
                             "vendor/llama-4-70b is not in the catalog")


@respx.mock
async def test_a_flagged_column_with_sound_ids_reads_as_it_did():
    entry = catalog_entry("qwen/qwen3-coder")
    entry.models = [ModelFamily(family="qwen3-coder"), ModelFamily(family="llama-4")]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=PAGE_OK))
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder"}]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result == ProbeResult(ProbeStatus.STALE_MODELS,
                                 "listed families the page does not name: llama-4")


@pytest.mark.parametrize(('offer', 'model_status', 'model_text', 'verdict', 'finding'), [
    ('Free plan includes 3 monthly credits', 200, 'Default cloud completion uses Mellum.',
     ProbeStatus.PASS, ''),
    ('Free plan includes 3 monthly credits', 200, 'Cloud completion uses another model.',
     ProbeStatus.STALE_MODELS, 'listed families the page does not name: mellum'),
    ('Free plan includes 3 monthly credits', 404, 'Not found',
     ProbeStatus.STALE_MODELS, 'model inventory: model source could not be checked'),
    ('Cloud completion now requires a subscription', 200, 'Default cloud completion uses Mellum.',
     ProbeStatus.FAIL, 'missing keywords'),
])
@respx.mock
async def test_prose_model_source_is_independent_of_free_plan(
        offer, model_status, model_text, verdict, finding):
    entry = Entry.model_validate({
        'id': 'example', 'name': 'Example', 'category': 'agent-cli',
        'url': 'https://x.ai', 'offering': 'Emulated IDE completion', 'card_required': False,
        'free_part': 'models', 'models': [{'family': 'mellum'}],
        'first_seen': '2026-07-01', 'last_verified': '2026-07-01',
        'probe': {'type': 'page-keywords', 'endpoint': 'https://x.ai/pricing',
                  'keywords': ['Free plan includes 3 monthly credits'],
                  'model_name_source': 'https://x.ai/completion'},
    })
    respx.get('https://x.ai/pricing').mock(return_value=httpx.Response(200, text=offer))
    identity = respx.get('https://x.ai/completion').mock(
        return_value=httpx.Response(model_status, text=model_text))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is verdict
    assert finding in result.detail
    assert identity.called is (verdict is not ProbeStatus.FAIL)


def test_the_half_of_a_line_for_a_human_is_what_follows_the_models_half():
    """The fix prompt tells the model to leave everything after the family
    verdict alone; this is that part, so a row the model repaired can still
    carry it to the pull request."""
    ids = ("api.model_ids the catalog no longer answers for: a is not in the catalog | "
           "zero-priced ids in the catalog that api.model_ids does not list "
           "(add them, or record them in api.ignored_ids): b")
    assert for_a_human(f"missing families: x | no longer free: y | {ids}") == ids
    assert for_a_human("listed families the page does not name: x | keyless lane "
                       "rate-limited: m answered HTTP 429") == ("keyless lane rate-limited: "
                                                                "m answered HTTP 429")
    assert for_a_human("missing families: x | no longer free: y") == ""
    assert for_a_human("") == ""
    # the row's word on training is restated by a person reading the data page
    moved = "data_use quote is no longer on https://x.ai/privacy — read what the vendor says now"
    assert for_a_human(f"listed families the page does not name: x | {moved}") == moved
    # and so are the Codex route and the border, which only a person can re-read
    for note in ("codex route gone: POST https://x.ai/v1/responses answered HTTP 404",
                 "codex route could not be checked: POST https://x.ai/v1/responses timed out",
                 "border: https://x.ai/terms no longer names Chad — re-read the terms",
                 "border could not be checked against https://x.ai/terms: HTTP 503",
                 "quotas[0]: quota condition no longer on its source",
                 "api.model_access.model: minimum balance source quote missing or changed"):
        assert for_a_human(f"listed families the page does not name: x | {note}") == note, note


@respx.mock
async def test_a_failed_family_still_reports_the_ids_beside_it():
    """A failing api-models row still reports what its catalog says about the ids:
    the catalog is already in hand, and a human is about to edit the row. A page
    row does not — see test_a_dead_offer_outranks_a_catalog_check."""
    entry = config_entry("qwen/qwen3-coder:free", "vendor/gone")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(200, json={"data": [
        {"id": "qwen/qwen3-coder:free", "pricing": {"prompt": "0.0000003", "completion": "0.0000012"}},
        {"id": "vendor/arrived:free", "pricing": {"prompt": "0", "completion": "0"}},
    ]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "no longer free" in result.detail
    assert "vendor/gone is not in the catalog" in result.detail
    # Both directions, as on a passing row: a lane that swapped one id for
    # another is a dead id and an unlisted one, and the repair needs both.
    assert "vendor/arrived:free" in result.detail


@respx.mock
async def test_a_failed_row_whose_ids_are_intact_says_only_what_failed():
    """The other half of the same rule: the offer check's own words are the
    report, and nothing is appended where there is nothing to append."""
    entry = config_entry("vendor/still-free:free")
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(200, json={"data": [
        {"id": "qwen/qwen3-coder:free", "pricing": {"prompt": "0.0000003", "completion": "0.0000012"}},
        {"id": "vendor/still-free:free", "pricing": {"prompt": "0", "completion": "0"}},
    ]}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "api.model_ids" not in result.detail


@respx.mock
async def test_a_dry_run_counts_its_failures_so_a_shell_chain_can_stop(tmp_path):
    """_amain returns the number of FAILs, which main() turns into a dry run's exit
    code, so a shell `&&` chain stops on a failing row."""
    good = api_entry()
    bad = page_entry()
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free"}]}))
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text="pay as you go"))
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [good, bad])
    failed = await _amain(reg, tmp_path / "failures", dry_run=True)
    assert failed == 1


@pytest.mark.parametrize('dry_run', [False, True])
@respx.mock
async def test_selected_verification_never_requests_or_changes_other_rows(tmp_path, dry_run, monkeypatch):
    from freetier_radar import prober
    stamp = date(2026, 11, 23)
    monkeypatch.setattr(prober, "utc_today", lambda: stamp)
    selected, untouched = page_entry(), api_entry()
    untouched.probe_failures = 2
    registry = tmp_path / 'registry.yaml'
    save_registry(registry, [selected, untouched])
    before = registry.read_bytes()
    request = respx.get(selected.probe.endpoint).respond(
        200, text='qwen3-coder free tier no credit card')
    assert await _amain(registry, tmp_path / 'failures', dry_run=dry_run, ids=['pagey']) == 0
    assert request.call_count == 1
    after = load_registry(registry)
    assert after[1].model_dump() == untouched.model_dump()
    if dry_run:
        assert registry.read_bytes() == before
    else:
        assert after[0].last_verified == stamp


@respx.mock
async def test_unknown_selected_provider_fails_before_any_request_or_write(tmp_path):
    registry = tmp_path / 'registry.yaml'
    save_registry(registry, [page_entry()])
    before = registry.read_bytes()
    with pytest.raises(ValueError, match='unknown provider'):
        await _amain(registry, tmp_path / 'failures', ids=['typo'])
    assert registry.read_bytes() == before
    assert not (tmp_path / 'failures').exists()


def test_stale_ids_verifies_the_entry_like_a_pass():
    """STALE_IDS verifies and promotes the row like a PASS and is still flagged:
    the offer was confirmed, and freezing last_verified would archive a live row
    by staleness."""
    e = config_entry("vendor/gone")
    e.provisional = True
    flagged = apply_results([e], {"x": ProbeResult(
        ProbeStatus.STALE_IDS, "api.model_ids the catalog no longer answers for: vendor/gone")},
        date(2026, 7, 19))
    assert e.last_verified == date(2026, 7, 19) and e.probe_failures == 0
    assert e.provisional is False
    assert [(x.id, r.status) for x, r in flagged] == [("x", ProbeStatus.STALE_IDS)]


def test_stale_models_verifies_the_entry_like_a_pass():
    e = listing_entry()
    e.provisional = True
    flagged = apply_results([e], {"pagey": ProbeResult(
        ProbeStatus.STALE_MODELS, "listed families the page does not name: llama-4")},
        date(2026, 7, 19))
    assert e.last_verified == date(2026, 7, 19) and e.probe_failures == 0
    assert e.provisional is False
    assert [(x.id, r.status) for x, r in flagged] == [("pagey", ProbeStatus.STALE_MODELS)]


@respx.mock
async def test_challenge_wording_in_a_models_response_is_inconclusive():
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, text="<html>Checking your browser before accessing api.x.ai</html>"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, api_entry(), backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE and "checking your browser" in result.detail


@respx.mock
async def test_blocked_is_inconclusive_without_retry():
    route = respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(403))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE and "403" in result.detail
    assert route.call_count == 1


@respx.mock
async def test_page_gone_is_fail():
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL and "404" in result.detail


@respx.mock
async def test_transient_5xx_retries_then_passes():
    route = respx.get("https://x.ai/pricing")
    route.side_effect = [
        httpx.Response(503),
        httpx.Response(200, text="qwen3-coder on the free tier, no credit card"),
    ]
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS
    assert route.call_count == 2


@respx.mock
async def test_unreachable_after_retries_is_inconclusive():
    route = respx.get("https://x.ai/pricing")
    route.side_effect = httpx.ConnectError("boom")
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), attempts=2, backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE and "unreachable" in result.detail
    assert route.call_count == 2


@respx.mock
async def test_the_pause_before_a_try_grows_with_the_tries_made(monkeypatch):
    """Every call the probe makes waits the same way: nothing before the first
    try, then the backoff times the tries already made — and a 5xx that never
    clears is named in the verdict."""
    import freetier_radar.prober as prober
    pauses: list[float] = []

    async def pause(seconds: float) -> None:
        pauses.append(seconds)
    monkeypatch.setattr(prober.asyncio, "sleep", pause)
    route = respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(503))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), attempts=3, backoff=2)
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert result.detail == "unreachable after 3 attempts: HTTP 503"
    assert route.call_count == 3 and pauses == [2, 4]


def test_apply_results():
    ok, failing, blocked = api_entry(), page_entry(), page_entry()
    blocked.id = "blocked"
    entries = [ok, failing, blocked]
    today = date(2026, 7, 19)
    flagged = apply_results(entries, {
        "x": ProbeResult(ProbeStatus.PASS),
        "pagey": ProbeResult(ProbeStatus.FAIL, "missing keywords"),
        "blocked": ProbeResult(ProbeStatus.INCONCLUSIVE, "blocked: HTTP 403"),
    }, today)
    assert ok.last_verified == today and ok.probe_failures == 0
    assert failing.probe_failures == 1 and failing.last_verified == date(2026, 1, 1)
    assert blocked.probe_failures == 0 and blocked.last_verified == date(2026, 1, 1)
    assert [e.id for e, _ in flagged] == ["pagey", "blocked"]
    assert [r.status for _, r in flagged] == [ProbeStatus.FAIL, ProbeStatus.INCONCLUSIVE]


def test_fully_superseded_entry_passes_but_needs_attention():
    """A supersede mark never archives — but it must not sit there either, or the
    README keeps rendering "—" where the free models belong."""
    e = api_entry()
    e.models[0].superseded_by = "qwen4-coder"
    assert is_model_stale(e)
    flagged = apply_results([e], {"x": ProbeResult(ProbeStatus.PASS)}, date(2026, 7, 19))
    assert e.last_verified == date(2026, 7, 19) and e.probe_failures == 0  # still live
    assert [(x.id, r.status) for x, r in flagged] == [("x", ProbeStatus.STALE_MODELS)]


def test_partly_superseded_entry_is_left_alone():
    e = api_entry()
    e.models.append(e.models[0].model_copy(update={"family": "qwen4-coder"}))
    e.models[0].superseded_by = "qwen4-coder"
    assert not is_model_stale(e)
    assert apply_results([e], {"x": ProbeResult(ProbeStatus.PASS)}, date(2026, 7, 19)) == []


def test_a_retired_entry_is_left_alone():
    """A row past retired_on is already archived: a failing probe is neither
    counted nor flagged, or the scout would repair a probe for a product that is
    gone."""
    e = api_entry()
    e.retired_on = date(2026, 7, 30)
    assert apply_results([e], {"x": ProbeResult(ProbeStatus.FAIL, "page gone: HTTP 410")},
                         date(2026, 8, 3)) == []
    assert e.probe_failures == 0 and e.last_verified == date(2026, 1, 1)


def test_a_delisted_entry_is_left_alone():
    e = Entry.model_validate({**api_entry().model_dump(),
                              "delisted": {"on": date(2026, 7, 30), "reason": "taken off"}})
    assert apply_results([e], {"x": ProbeResult(ProbeStatus.PASS)}, date(2026, 8, 3)) == []
    assert e.probe_failures == 0 and e.last_verified == date(2026, 1, 1)


@respx.mock
async def test_a_row_archived_for_good_is_not_probed_at_all(tmp_path, capsys):
    """A retired or delisted row is not requested at all: no answer could change
    it, and a delisted row's probe may point at a blocklisted service. respx fails
    the test on any route it was not told about."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder free tier no credit card"))
    retired = api_entry().model_copy(update={"id": "retired", "retired_on": date(2026, 1, 2)})
    delisted = Entry.model_validate({**api_entry().model_dump(), "id": "delisted",
                                     "delisted": {"on": date(2026, 1, 2), "reason": "taken off"}})
    registry = tmp_path / "registry.yaml"
    save_registry(registry, [page_entry(), retired, delisted])

    assert await _amain(registry, tmp_path / "failures", dry_run=True) == 0
    assert "probed 1 entries, 0 need attention" in capsys.readouterr().out


@respx.mock
async def test_catalog_uses_the_day_the_probe_started_across_utc_midnight(monkeypatch):
    from freetier_radar import prober

    retirement = date(2026, 8, 30)
    monkeypatch.setattr(prober, "utc_today", lambda: retirement)
    entry = api_entry()
    entry = entry.model_copy(update={
        "models": [], "retired_on": retirement,
        "probe": entry.probe.model_copy(update={"require_zero_price": True}),
    })
    catalog = respx.get(entry.probe.endpoint)
    catalog.respond(json={"data": [{"id": "qwen3-coder:free",
                                     "pricing": {"prompt": "1", "completion": "1"}}]})
    yesterday = retirement - timedelta(days=1)
    async with httpx.AsyncClient() as http:
        priced = await probe_entry(http, entry, today=yesterday)
        assert priced == ProbeResult(ProbeStatus.FAIL, "no available free model ids in response")

        catalog.respond(json={"data": [{"id": "qwen3-coder:free",
                                         "pricing": {"prompt": "0", "completion": "0"}}]})
        assert (await probe_entry(http, entry, today=yesterday)).status is ProbeStatus.PASS


def test_an_announced_retirement_still_in_the_future_is_probed_normally():
    e = api_entry()
    e.retired_on = date(2026, 8, 30)
    flagged = apply_results([e], {"x": ProbeResult(ProbeStatus.FAIL, "missing families")},
                            date(2026, 8, 3))
    assert [x.id for x, _ in flagged] == ["x"] and e.probe_failures == 1


def test_pass_promotes_provisional_after_settling():
    e = api_entry()  # first_seen 2026-01-01
    e.provisional = True
    apply_results([e], {"x": ProbeResult(ProbeStatus.PASS)}, date(2026, 1, 10))
    assert e.provisional is True  # too young to promote
    apply_results([e], {"x": ProbeResult(ProbeStatus.FAIL, "gone")}, date(2026, 2, 1))
    assert e.provisional is True  # only PASS promotes
    apply_results([e], {"x": ProbeResult(ProbeStatus.PASS)}, date(2026, 1, 15))
    assert e.provisional is False


@respx.mock
async def test_the_summary_line_names_what_needs_attention(tmp_path, capsys):
    """The run's log names each flagged row and its reason: failures.json stays on
    the runner, and a probe that fails only from CI cannot be reproduced locally."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="nothing the entry claims is on this page"))
    registry = tmp_path / "registry.yaml"
    save_registry(registry, [page_entry()])

    await _amain(registry, tmp_path / "failures", dry_run=True)

    out = capsys.readouterr().out
    assert "probed 1 entries, 1 need attention" in out
    assert "pagey" in out and "qwen3-coder" in out


@respx.mock
async def test_a_clean_run_says_so_without_a_trailing_list(tmp_path, capsys):
    """A run with nothing flagged ends at the count, with no empty list after it."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder free tier no credit card"))
    registry = tmp_path / "registry.yaml"
    save_registry(registry, [page_entry()])

    await _amain(registry, tmp_path / "failures", dry_run=True)

    assert "probed 1 entries, 0 need attention\n" in capsys.readouterr().out


def anthropic_entry() -> Entry:
    return Entry.model_validate({
        **BASE,
        "id": "anth",
        "api": {"base_url": "https://x.ai/v1", "anthropic_base_url": "https://x.ai/anthropic"},
        "probe": {
            "type": "page-keywords",
            "endpoint": "https://x.ai/pricing",
            "keywords": ["qwen3-coder"],
        },
    })


@respx.mock
async def test_an_anthropic_route_is_called_with_a_model_the_row_publishes():
    """The Anthropic route is called with the row's first id, and only a row with
    no ids uses a placeholder: a vendor that checks the model before the key
    (Fireworks) answers an unknown model 404, which reads as a route that is gone."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text="qwen3-coder"))

    def answer(request: httpx.Request) -> httpx.Response:
        if json.loads(request.content)["model"] == "qwen3-coder-30b":
            return httpx.Response(401, json={"error": {"message": "You must provide an API key."}})
        return httpx.Response(404, json={"error": {"message": "Model not found", "param": "model"}})
    route = respx.post("https://x.ai/anthropic/v1/messages").mock(side_effect=answer)
    data = anthropic_entry().model_dump()
    data["api"]["model_ids"] = ["qwen3-coder-30b"]
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, Entry.model_validate(data), backoff=0)
    assert result.status is ProbeStatus.PASS
    assert json.loads(route.calls.last.request.content)["model"] == "qwen3-coder-30b"


@respx.mock
async def test_a_published_anthropic_route_that_answers_is_a_pass():
    """A 401 to the keyless POST passes: it shows the route exists, which is all
    this check asks."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text="qwen3-coder"))
    route = respx.post("https://x.ai/anthropic/v1/messages").mock(
        return_value=httpx.Response(401, json={"type": "error", "error": {"type": "authentication_error"}}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, anthropic_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS
    assert route.called


@respx.mock
async def test_an_anthropic_route_that_is_gone_is_a_note_not_a_failure():
    """A gone Anthropic route is a STALE_IDS note, like a dead id: the page still
    evidences the offer, so the row stays verified."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text="qwen3-coder"))
    respx.post("https://x.ai/anthropic/v1/messages").mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, anthropic_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "anthropic route gone" in result.detail and "HTTP 404" in result.detail


@respx.mock
async def test_an_anthropic_route_is_asked_again_after_a_5xx():
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text="qwen3-coder"))
    route = respx.post("https://x.ai/anthropic/v1/messages").mock(
        side_effect=[httpx.Response(503), httpx.Response(404)])
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, anthropic_entry(), backoff=0)
    assert "anthropic route gone" in result.detail and route.call_count == 2


@respx.mock
async def test_an_anthropic_route_whose_5xx_never_clears_says_which():
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text="qwen3-coder"))
    route = respx.post("https://x.ai/anthropic/v1/messages").mock(return_value=httpx.Response(503))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, anthropic_entry(), backoff=0, attempts=2)
    assert result.status is ProbeStatus.STALE_IDS and route.call_count == 2
    assert result.detail == ("anthropic route could not be checked: "
                             "POST https://x.ai/anthropic/v1/messages HTTP 503")


@respx.mock
async def test_an_anthropic_route_that_cannot_be_checked_is_said_so():
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text="qwen3-coder"))
    respx.post("https://x.ai/anthropic/v1/messages").mock(side_effect=httpx.ConnectError("boom"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, anthropic_entry(), backoff=0, attempts=2)
    assert result.status is ProbeStatus.STALE_IDS
    assert "could not be checked" in result.detail


def keyless_entry() -> Entry:
    return Entry.model_validate({
        **BASE,
        "id": "keyless",
        "models": [{"family": "gpt-oss", "tier": "strong"}],
        "api": {"base_url": "https://open.x.ai/v1", "auth": "none",
                "model_ids": ["gpt-oss-120b", "qwen3-coder-30b"]},
        "probe": {"type": "api-models", "endpoint": "https://open.x.ai/v1/models"},
    })


KEYLESS_CATALOG = {"data": [{"id": "gpt-oss-120b"}, {"id": "qwen3-coder-30b"}]}


def completion(model: str) -> dict:
    """A working lane's whole answer to the one-token call, as vLLM returns it: one
    choice cut at the token limit, reasoning begun and no content yet."""
    return {"id": "chatcmpl-1", "object": "chat.completion", "created": 1790000000,
            "model": model,
            "choices": [{"index": 0, "finish_reason": "length",
                         "message": {"role": "assistant", "content": None, "reasoning": "The"}}],
            "usage": {"prompt_tokens": 53, "completion_tokens": 1, "total_tokens": 54}}


def no_codex_route(base: str = "https://open.x.ai/v1") -> respx.Route:
    """A lane with no Responses route, the usual case: a lane without an account
    that answers a chat call is then asked the request Codex CLI sends (see
    test_codex.py)."""
    return respx.post(f"{base}/responses").mock(return_value=httpx.Response(404))


@pytest.mark.parametrize("parameters, changed, issue", [
    (["max_tokens"], False, ""),
    (["max_completion_tokens"], True, "documented output parameter changed"),
    ([], False, "max_tokens unavailable"),
])
@respx.mock
async def test_keyless_checks_follow_the_documented_token_range(parameters, changed, issue):
    from freetier_radar.models import _row_payload

    row = keyless_entry().model_dump(exclude_none=True)
    mid = row["api"]["model_ids"][0]
    url = "https://open.x.ai/limits"
    quote = ("max_tokens and max_completion_tokens accept 8 to 1024 and must agree when both are sent. "
             "The default is 256 when neither is sent.")
    row["api"].update(refuses_bearer=True, opencode_output_tokens={mid: 256},
                      opencode_output_sources={mid: {"source": url, "quote": quote}})
    entry = Entry.model_validate(row)
    respx.get(url).respond(200, text=quote.replace("8 to", "9 to") if changed else quote)
    catalog = [{"id": mid, "supported_parameters": parameters}, KEYLESS_CATALOG["data"][1]]
    respx.get(entry.probe.endpoint).respond(200, json={"data": catalog})
    no_codex_route()

    def answer(request):
        if json.loads(request.content)["max_tokens"] != 8:
            return httpx.Response(400, json={"error": "unusable token budget"})
        return _refuses_a_bearer(401)(request)

    calls = respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=answer)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is (ProbeStatus.STALE_IDS if issue else ProbeStatus.PASS), result.detail
    assert [json.loads(call.request.content)["max_tokens"] for call in calls.calls] == [8, 8]
    if issue:
        assert issue in result.detail
    else:
        saved = _row_payload(entry)
        assert "opencode_output_tokens" not in saved["api"]
        assert Entry.model_validate(saved) == entry
        source = saved["api"]["opencode_output_sources"][mid]
        source["quote"] = quote.replace("8 to 1024", "18 to 2048").replace("256", "512")
        updated = Entry.model_validate(saved).api
        assert updated.opencode_output_tokens == {mid: 512}
        assert updated.opencode_output_sources[mid].paired_limits == (18, 512)
        source["quote"] = quote.replace("256", "2048")
        with pytest.raises(ValueError, match="within the quoted range"):
            Entry.model_validate(saved)


@respx.mock
async def test_a_keyless_lane_that_answers_is_a_pass():
    """The catalog saying a model exists is not the lane letting anyone call it,
    so a row published as keyless is called, keylessly, on its first id."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()
    call = respx.post("https://open.x.ai/v1/chat/completions").mock(
        return_value=httpx.Response(200, json=completion("gpt-oss-120b")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS
    # The README's call first, bare; then the same id with the bearer token a
    # proxy sends (see the refuses_bearer tests below).
    assert call.call_count == 2
    sent = call.calls[0].request
    assert "authorization" not in sent.headers
    assert json.loads(sent.content)["model"] == "gpt-oss-120b"
    assert call.calls[1].request.headers["authorization"] == "Bearer none"



@respx.mock
async def test_every_keyless_call_asks_something_no_cache_has_answered_before():
    """Every keyless call sends a new prompt: a caching host (Pollinations' old
    one) would answer a repeated prompt from its cache after its backend died."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()
    call = respx.post("https://open.x.ai/v1/chat/completions").mock(
        return_value=httpx.Response(200, json=completion("gpt-oss-120b")))
    async with httpx.AsyncClient() as client:
        await probe_entry(client, keyless_entry(), backoff=0)
        await probe_entry(client, keyless_entry(), backoff=0)
    prompts = [json.loads(c.request.content)["messages"][0]["content"] for c in call.calls]
    assert len(prompts) == 4
    assert len(set(prompts)) == len(prompts)
    assert all(json.loads(c.request.content)["max_tokens"] == 1 for c in call.calls)

def _refuses_a_bearer(status_with_bearer: int):
    def answer(request: httpx.Request) -> httpx.Response:
        if "authorization" in request.headers:
            return httpx.Response(status_with_bearer, json={"error": "invalid token"})
        return httpx.Response(200, json=completion(json.loads(request.content)["model"]))
    return answer


@respx.mock
async def test_a_keyless_lane_that_refuses_a_bearer_token_is_a_note_for_the_proxy_config():
    """A keyless lane that answers bare but refuses LiteLLM's "Bearer none" stays
    verified, with a note to set api.refuses_bearer; the field is then re-measured
    every run, both ways."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()
    route = respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=_refuses_a_bearer(403))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert result.detail == ("keyless call to gpt-oss-120b with a bearer token answered HTTP 403 — "
                             "LiteLLM sends one on every call, so set api.refuses_bearer: true to "
                             "leave the lane out of its config")

    marked = keyless_entry()
    marked.api.refuses_bearer = True
    async with httpx.AsyncClient() as client:
        assert (await probe_entry(client, marked, backoff=0)).status is ProbeStatus.PASS

    route.mock(return_value=httpx.Response(200, json=completion("gpt-oss-120b")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, marked, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert result.detail == ("keyless call to gpt-oss-120b with a bearer token answered HTTP 200 — "
                             "drop api.refuses_bearer, and the LiteLLM config takes the lane back")

    # A rate limit on the second call says nothing about the header either way.
    route.mock(side_effect=_refuses_a_bearer(429))
    async with httpx.AsyncClient() as client:
        assert (await probe_entry(client, keyless_entry(), backoff=0)).status is ProbeStatus.PASS


@respx.mock
@pytest.mark.parametrize("control_status,control_body,expected", [
    (200, completion("gpt-oss-120b"), ProbeStatus.STALE_IDS),
    (429, {"error": "rate limited"}, ProbeStatus.PASS),
    (200, {"error": "payment required"}, ProbeStatus.PASS),
    (502, {"error": "upstream unavailable"}, ProbeStatus.PASS),
])
async def test_a_bearer_payment_refusal_needs_a_fresh_bare_completion(
        control_status, control_body, expected):
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()
    calls = []

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if "authorization" in request.headers:
            return httpx.Response(402, json={})
        if len(calls) == 1:
            return httpx.Response(200, json=completion("gpt-oss-120b"))
        return httpx.Response(control_status, json=control_body)

    respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=answer)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is expected
    assert len(calls) == 3
    prompts = [json.loads(call.content)["messages"][0]["content"] for call in calls]
    assert len(set(prompts)) == 3
    if expected is ProbeStatus.STALE_IDS:
        assert "HTTP 402" in result.detail
        assert "api.refuses_bearer: true" in result.detail
    else:
        assert "refuses_bearer" not in result.detail


@respx.mock
async def test_a_2xx_without_a_completion_is_not_the_lane_answering():
    """A gateway can refuse with a 200, so only a completion is an answer: a 200
    without one sends the check on to the next id like any other non-answer."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))

    def first_id_errs(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        if model == "gpt-oss-120b":
            return httpx.Response(200, json={"error": {"message": "Free models need a signed-in account"}})
        return httpx.Response(200, json=completion(model))
    route = respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=first_id_errs)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "gpt-oss-120b answered HTTP 200 without a completion" in result.detail
    assert "Free models need a signed-in account" in result.detail
    assert "qwen3-coder-30b answered HTTP 200" in result.detail

    # No id answering with one is a lane that did not answer: said, never passed,
    # and never failed either — a 200 is no key being asked for.
    route.mock(return_value=httpx.Response(200, text="<html><title>Sign in</title></html>"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert result.detail.startswith("keyless call to gpt-oss-120b answered HTTP 200 without a completion")


# HTTP 200 bodies that are not an answer; the lane serves each one on every call.
NOT_A_COMPLETION = [
    # OpenRouter (and Kilo, in its format) sends the 200 before the first token,
    # so a provider error arrives in the body.
    {"error": {"code": 502, "message": "Provider returned error",
               "metadata": {"error_type": "provider_unavailable"}}},
    # An error after the call began sits on the choice, beside any message so far.
    {"choices": [{"message": {"role": "assistant", "content": ""}, "finish_reason": "error",
                  "error": {"code": 502, "message": "Provider disconnected mid-stream",
                            "metadata": {"error_type": "provider_unavailable"}}}]},
    # An error field fails the body however complete the rest of it looks.
    {"id": "gen-1", "object": "chat.completion", "model": "gpt-oss-120b",
     "error": {"code": 429, "message": "Rate limit exceeded",
               "metadata": {"error_type": "rate_limit_exceeded"}},
     "choices": [{"index": 0, "message": {"role": "assistant", "content": ""}, "finish_reason": None}]},
    ["pong"],  # JSON, and not an object at all
    {"object": "chat.completion", "choices": []},  # nothing chosen
    {"object": "chat.completion", "choices": [None]},  # a choice that is not one
    {"object": "chat.completion", "choices": [{"index": 0, "finish_reason": "stop"}]},  # no message
]


@respx.mock
async def test_a_200_is_an_answer_only_as_a_choice_holding_a_message_and_no_error():
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    for body in NOT_A_COMPLETION:
        respx.post("https://open.x.ai/v1/chat/completions").mock(return_value=httpx.Response(200, json=body))
        async with httpx.AsyncClient() as client:
            result = await probe_entry(client, keyless_entry(), backoff=0)
        assert result.status is ProbeStatus.STALE_IDS, body
        assert "gpt-oss-120b answered HTTP 200 without a completion" in result.detail, body


def keyless_lane(first_id: str) -> tuple[Entry, dict]:
    """keyless_entry with `first_id` first, and the catalog that lists it
    beside the ids that keep the row's gpt-oss family evidenced."""
    entry = keyless_entry()
    entry.api.model_ids = [first_id, "qwen3-coder-30b"]
    return entry, {"data": [{"id": first_id}, *KEYLESS_CATALOG["data"]]}


# (id asked, model the completion names) — every pair a note, and why.
ANSWERED_AS_ANOTHER = [
    ("open/deepseek-v4-flash-0731", "synth-2.5-preview"),  # Lucidity's open/* routes
    ("glm-4.5-air-free", "minimax-m2.5-free"),  # Septor's -free aliases
    ("zai-org/GLM-5.2-FP8", "zai-org/GLM-5.3"),  # Sail's legacy GLM-5.2 id
    ("openai/gpt-oss-120b", "openai/gpt-oss-20b"),  # the smaller sibling under the bigger name
    ("glm-5-free", "glm-5.3"),  # a numeric prefix must not hide a new generation
    ("glm-5-free", "glm-5.3beta"),
    ("qwen/qwen3-free", "qwen/qwen3.8"),
    ("vendor/model-1.23-free", "model-12.3"),  # equal flattened digits are different versions
    ("mistral/mistral-large-4", "mistral/mistral-large-4.1"),
    ("vendor/model-5-v1", "model-5-v1.3"),
]


@respx.mock
async def test_an_id_answered_as_another_model_is_a_note():
    """An id answered by a model it does not name is a note naming both: the
    README's curl still gets an answer, but from a model the Models column and
    the configs do not list."""
    for asked, served in ANSWERED_AS_ANOTHER:
        entry, catalog = keyless_lane(asked)
        respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=catalog))
        no_codex_route()
        respx.post("https://open.x.ai/v1/chat/completions").mock(
            return_value=httpx.Response(200, json=completion(served)))
        async with httpx.AsyncClient() as client:
            result = await probe_entry(client, entry, backoff=0)
        assert result.status is ProbeStatus.STALE_IDS, (asked, served)
        assert f"keyless call to {asked} answered as {served}" in result.detail

    # The id that answered after the README's did not is read the same way.
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))

    def second_id_swapped(request: httpx.Request) -> httpx.Response:
        if json.loads(request.content)["model"] == "gpt-oss-120b":
            return httpx.Response(404, json={"error": {"message": "model not found"}})
        return httpx.Response(200, json=completion("minimax-m2.5-free"))
    respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=second_id_swapped)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "qwen3-coder-30b answered HTTP 200" in result.detail
    assert "keyless call to qwen3-coder-30b answered as minimax-m2.5-free" in result.detail


@pytest.mark.parametrize("asked,served", [
    ("qwen3.8:27b", "qwen3.8:8b"),
    ("qwen:3.8", "qwen:3.9"),
])
@respx.mock
async def test_meaningful_model_tags_cannot_clear_another_models_notice(asked, served):
    entry, catalog = keyless_lane(asked)
    entry.api.notice = noticed_keyless_entry(date(2026, 9, 17)).api.notice
    respx.get("https://open.x.ai/v1/models").respond(200, json=catalog)
    no_codex_route()
    respx.post("https://open.x.ai/v1/chat/completions").respond(200, json=completion(served))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0, today=date(2026, 9, 21))
    assert result.status is ProbeStatus.STALE_IDS
    assert f"{asked} answered as {served}" in result.detail
    assert "take down api.notice" not in result.detail


# (id asked, model the completion names) — every pair the model asked, and why.
ANSWERED_AS_ITSELF = [
    ("nvidia/Qwen3.8-27B-NVFP4", "qwen38"),  # LLM Tech's served name
    ("nvidia/Qwen3.8-27B-NVFP4", "qwen3827b"),  # a compact size spelling
    ("glm-5-free", "glm-5.0"),  # an omitted zero minor version
    ("qwen/qwen3.8.0-27b", "qwen380"),  # the compressed version retains its zero
    ("meta/llama-3.2-11b-vision-instruct", "meta/llama-3_2-11b-vision-instruct"),
    ("qwen/qwen3.8-27b", "qwen3-8-27b"),
    ("openai/gpt-4", "openai/gpt-4-0314"),  # a numeric dated revision
    ("codestral-2508", "codestral-250801"),  # a shortened date spelling
    ("qwen3.8:27b:free", "qwen3.8:27b"),  # only the price tag is removed
    ("qwen/qwen3.8-27b", "Qwen/Qwen3.8-27B"),  # an upper-case spelling
    ("nvidia/nemotron-3-super-120b-a12b:free", "nvidia/nemotron-3-super-120b-a12b"),  # the :free variant tag
    ("deepseek/deepseek-v4-flash", "deepseek/deepseek-v4-flash-0731"),  # a dated revision
    ("codestral-latest", "codestral-2508"),  # an alias for the newest revision, answered under its date
    ("qwen/qwen3.8-flash-free", "qwen3.8-flash-0701"),  # a -free alias names a price, not a model
    ("kilo-auto/free", "inclusionai/ling-3.0-flash-vl:free"),  # Kilo's router
    ("openrouter/free", "nvidia/nemotron-3-super-120b-a12b:free"),  # the router OpenRouter and Kilo list
    ("auto:free", "qwen/qwen3.7-flash:free"),  # BazaarLink's router
]


@respx.mock
async def test_a_model_answering_under_its_own_spelling_or_a_router_s_pick_is_the_model_asked():
    """A vendor's own spelling of the model asked, and a router's pick, are the
    model asked, not another one (each case is named in ANSWERED_AS_ITSELF)."""
    for asked, served in ANSWERED_AS_ITSELF:
        entry, catalog = keyless_lane(asked)
        respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=catalog))
        no_codex_route()
        respx.post("https://open.x.ai/v1/chat/completions").mock(
            return_value=httpx.Response(200, json=completion(served)))
        async with httpx.AsyncClient() as client:
            result = await probe_entry(client, entry, backoff=0)
        assert result.status is ProbeStatus.PASS, (asked, served, result.detail)


@respx.mock
async def test_a_completion_that_names_no_model_is_taken_at_its_word():
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    unnamed = {k: v for k, v in completion("gpt-oss-120b").items() if k != "model"}
    no_codex_route()
    respx.post("https://open.x.ai/v1/chat/completions").mock(return_value=httpx.Response(200, json=unnamed))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_a_bearer_call_answered_without_a_completion_says_nothing_about_the_header():
    """Taking the bearer token back into the LiteLLM config needs a lane that
    answers with it, and a 200 carrying an error is not that."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))

    def answer(request: httpx.Request) -> httpx.Response:
        if "authorization" in request.headers:
            return httpx.Response(200, json={"error": {"message": "Your authentication token is invalid"}})
        return httpx.Response(200, json=completion(json.loads(request.content)["model"]))
    no_codex_route()
    respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=answer)
    marked = keyless_entry()
    marked.api.refuses_bearer = True
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, marked, backoff=0)
    assert result.status is ProbeStatus.PASS


def _answer_by_model(statuses: dict[str, int]):
    def answer(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        status = statuses[model]
        return httpx.Response(status, json=completion(model) if status < 300 else {})
    return answer


@respx.mock
async def test_a_first_id_that_is_rate_limited_while_another_answers_is_a_note_naming_it():
    """A first id rate-limited while a later one answers is a note naming the id
    to put first: a rate limit does not end the offer, but it breaks the README's
    command."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    call = respx.post("https://open.x.ai/v1/chat/completions").mock(
        side_effect=_answer_by_model({"gpt-oss-120b": 429, "qwen3-coder-30b": 200}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "gpt-oss-120b answered HTTP 429" in result.detail
    assert "qwen3-coder-30b answered HTTP 200" in result.detail
    assert call.call_count == 3 + 1  # the first id asked three times, then the next once


@respx.mock
async def test_the_next_id_is_asked_only_after_the_pause_the_probe_takes_between_tries(monkeypatch):
    """The ids after the first wait the probe's pause between tries: a lane that
    serves one anonymous request a second (LLM7) would refuse the next id for the
    rate, not for itself."""
    import freetier_radar.prober as prober
    pauses: list[float] = []

    async def pause(seconds: float) -> None:
        pauses.append(seconds)
    monkeypatch.setattr(prober.asyncio, "sleep", pause)
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post("https://open.x.ai/v1/chat/completions").mock(
        side_effect=_answer_by_model({"gpt-oss-120b": 404, "qwen3-coder-30b": 200}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=1.5)
    assert result.status is ProbeStatus.STALE_IDS and "qwen3-coder-30b answered HTTP 200" in result.detail
    assert pauses == [1.5]


@respx.mock
async def test_a_keyless_call_is_asked_again_after_a_5xx():
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()
    call = respx.post("https://open.x.ai/v1/chat/completions").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json=completion("gpt-oss-120b")),
                     httpx.Response(200, json=completion("gpt-oss-120b"))])
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS
    assert [(json.loads(c.request.content)["model"], "authorization" in c.request.headers)
            for c in call.calls] == [("gpt-oss-120b", False)] * 2 + [("gpt-oss-120b", True)]


OVERLOADED = {"id": "gen-1", "error": {"code": 503, "message": "Upstream error from Nvidia: Service "
                                                               "temporarily overloaded"}}


@respx.mock
async def test_a_5xx_a_200_carries_in_its_body_is_asked_again_like_any_5xx():
    """OpenRouter's format, which Kilo answers in, sends the status line before
    the first token, so an upstream's 503 arrives inside a 200 (Kilo's
    kilo-auto/free, 2026-09-29): asked again as a 503 would be, and named in
    full if it never clears."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()
    call = respx.post("https://open.x.ai/v1/chat/completions").mock(
        side_effect=[httpx.Response(200, json=OVERLOADED), httpx.Response(200, json=completion("gpt-oss-120b")),
                     httpx.Response(200, json=completion("gpt-oss-120b"))])
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS, result.detail
    assert [json.loads(c.request.content)["model"] for c in call.calls] == ["gpt-oss-120b"] * 3


@respx.mock
async def test_a_4xx_a_200_carries_in_its_body_is_an_answer():
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    call = respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=[
        httpx.Response(200, json={"error": {"code": 400, "message": "No such model"}}),
        httpx.Response(200, json=completion("qwen3-coder-30b"))])
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert "qwen3-coder-30b answered HTTP 200" in result.detail
    assert [json.loads(c.request.content)["model"] for c in call.calls] == ["gpt-oss-120b", "qwen3-coder-30b"]


@respx.mock
async def test_a_network_error_with_no_message_is_named_by_its_kind():
    """httpx raises a read timeout with an empty message; the note names the
    timeout rather than ending on a colon (VLM Run's 27B, cold for 109 s,
    2026-09-29)."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()

    def answer(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        if model == "gpt-oss-120b":
            raise httpx.ReadTimeout("")
        return httpx.Response(200, json=completion(model))
    respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=answer)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0, attempts=2)
    assert "keyless call to gpt-oss-120b answered network error: ReadTimeout while" in result.detail


@respx.mock
async def test_a_first_id_rate_limited_for_a_moment_is_asked_again_before_another_is_named():
    """The README's id is asked again after a 429, as after a 5xx, before another
    id is named: a momentary rate limit would otherwise reorder the row from run
    to run."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()
    call = respx.post("https://open.x.ai/v1/chat/completions").mock(
        side_effect=[httpx.Response(429, json={}), httpx.Response(200, json=completion("gpt-oss-120b")),
                     httpx.Response(200, json=completion("gpt-oss-120b"))])
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS
    # asked twice bare, then once with the bearer token a proxy sends
    assert [(json.loads(c.request.content)["model"], "authorization" in c.request.headers)
            for c in call.calls] == [("gpt-oss-120b", False)] * 2 + [("gpt-oss-120b", True)]


@respx.mock
@pytest.mark.parametrize('retry_after', ['60', 'Sun, 01 Nov 2026 23:59:59 GMT', 'later', '-1', '0.5'])
@pytest.mark.parametrize('status', [429, 503])
async def test_a_retry_after_stops_inference_before_trying_another_model(retry_after, status):
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    call = respx.post("https://open.x.ai/v1/chat/completions").mock(
        return_value=httpx.Response(status, headers={"Retry-After": retry_after}, json={}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert str(status) in result.detail and retry_after in result.detail
    assert [json.loads(c.request.content)["model"] for c in call.calls] == ["gpt-oss-120b"]


@respx.mock
@pytest.mark.parametrize('amount,kind,eligibility,expected', [
    ('100', 'free', 'verified', ProbeStatus.PASS),
    ('1000', 'free', 'verified', ProbeStatus.FAIL),
    ('100', 'paid', 'verified', ProbeStatus.FAIL),
    ('100', 'free', 'paid', ProbeStatus.FAIL),
])
async def test_sarvam_current_signup_grant_keeps_amount_and_eligibility(
        registry_entry, amount, kind, eligibility, expected):
    # https://docs.sarvam.ai/api/getting-started/pricing.md, checked 2026-11-01:
    # the current grant still exists after rewording.
    registered = registry_entry('sarvam')
    entry = registered.model_copy(update={'api': None, 'quotas': [], 'border': None, 'data_use': None})
    body = (f'Sarvam offers **₹{amount} worth of {kind} credits** '
            f'for every {eligibility} user on signup.')
    respx.get(entry.probe.endpoint).mock(return_value=httpx.Response(200, text=body))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is expected


@respx.mock
@pytest.mark.parametrize('status', [429, 503])
async def test_a_bearer_control_retry_after_prevents_the_next_protocol_request(status):
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    def answer(request):
        if 'authorization' in request.headers:
            return httpx.Response(status, headers={'Retry-After': '3600'}, json={})
        return httpx.Response(200, json=completion('gpt-oss-120b'))
    chat=respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=answer)
    responses=respx.post("https://open.x.ai/v1/responses").mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        result=await probe_entry(client,keyless_entry(),backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert chat.call_count == 2
    assert responses.call_count == 0


@respx.mock
@pytest.mark.parametrize('status', [429, 503])
async def test_a_stream_retry_after_is_inconclusive_instead_of_a_client_change(status):
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post("https://open.x.ai/v1/chat/completions").mock(return_value=httpx.Response(200,json=completion('gpt-oss-120b')))
    responses=respx.post("https://open.x.ai/v1/responses").mock(return_value=httpx.Response(status,headers={'Retry-After':'3600'}))
    entry=keyless_entry()
    entry.api.codex=CodexRoute(base_url='https://open.x.ai/v1')
    async with httpx.AsyncClient() as client:
        result=await probe_entry(client,entry,backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert responses.call_count == 1


@respx.mock
@pytest.mark.parametrize('kind', ['response.failed', 'response.incomplete'])
async def test_a_broken_200_stream_preserves_its_retry_after_before_retrying(kind):
    respx.get('https://open.x.ai/v1/models').mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post('https://open.x.ai/v1/chat/completions').mock(
        return_value=httpx.Response(200, json=completion('gpt-oss-120b')))
    stream = 'data: ' + json.dumps({'type': kind, 'response': {'status': 'failed'}}) + '\n\n'
    calls = respx.post('https://open.x.ai/v1/responses').mock(return_value=httpx.Response(
        200, headers={'Retry-After': '120', 'Content-Type': 'text/event-stream'}, text=stream))
    entry = keyless_entry()
    entry.api.codex = CodexRoute(base_url='https://open.x.ai/v1')
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert '120' in result.detail
    assert calls.call_count == 1


@respx.mock
@pytest.mark.parametrize('retry_after', ['0', '1'])
@pytest.mark.parametrize('status', [429, 503])
async def test_a_short_retry_after_is_waited_out_before_the_next_request(monkeypatch, retry_after, status):
    import freetier_radar.prober as prober
    events = []
    async def pause(seconds):
        events.append(('sleep', seconds))
    monkeypatch.setattr(prober.asyncio, 'sleep', pause)
    respx.get('https://open.x.ai/v1/models').mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()
    def answer(request):
        events.append(('request', 'authorization' in request.headers))
        if len(events) == 1:
            return httpx.Response(status, headers={'Retry-After': retry_after}, json={})
        return httpx.Response(200, json=completion('gpt-oss-120b'))
    respx.post('https://open.x.ai/v1/chat/completions').mock(side_effect=answer)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=2)
    assert result.status is ProbeStatus.PASS
    assert events[:3] == [('request', False), ('sleep', 2), ('request', False)]


@respx.mock
@pytest.mark.parametrize('status', [429, 503])
async def test_an_anthropic_retry_after_stops_the_following_keyed_client_check(status):
    respx.get('https://open.x.ai/v1/models').mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    entry = keyless_entry()
    entry.api.auth = 'bearer'
    entry.api.anthropic_base_url = 'https://open.x.ai/anthropic'
    entry.api.codex = CodexRoute(base_url='https://open.x.ai/v1')
    messages = respx.post('https://open.x.ai/anthropic/v1/messages').mock(
        return_value=httpx.Response(status, headers={'Retry-After': '3600'}))
    responses = respx.post('https://open.x.ai/v1/responses').mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert messages.call_count == 1 and responses.call_count == 0


@respx.mock
async def test_a_lane_rate_limited_on_every_id_is_a_note_and_not_a_failure():
    """Every id answering 429 is a lane rate-limited from where the run stands: a
    note on a row that stays verified, never a failure towards archiving it."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    call = respx.post("https://open.x.ai/v1/chat/completions").mock(
        return_value=httpx.Response(429, json={}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "rate-limited" in result.detail
    assert "gpt-oss-120b, qwen3-coder-30b" in result.detail
    assert call.call_count == 3 + 1


@respx.mock
async def test_a_keyless_note_rides_with_every_other_note_the_read_finds():
    """A keyless lane's note is not dropped when another part of the read has a
    note of its own — here a gone Anthropic route: the verdict carries both."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post("https://open.x.ai/v1/chat/completions").mock(return_value=httpx.Response(429, json={}))
    respx.post("https://open.x.ai/anthropic/v1/messages").mock(return_value=httpx.Response(404))
    entry = keyless_entry()
    entry.api.anthropic_base_url = "https://open.x.ai/anthropic"
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "anthropic route gone" in result.detail and "rate-limited" in result.detail


@respx.mock
async def test_a_refused_first_id_beside_one_that_answers_is_a_note_not_a_failure():
    """A key asked for on one id while another answers keyless is a row that
    lists a metered id first, not a lane that closed."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post("https://open.x.ai/v1/chat/completions").mock(
        side_effect=_answer_by_model({"gpt-oss-120b": 401, "qwen3-coder-30b": 200}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "qwen3-coder-30b answered HTTP 200" in result.detail


@respx.mock
async def test_a_keyless_lane_that_wants_a_session_header_is_called_with_one():
    """A row that names api.session_header is called with a fresh UUID in it."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    call = respx.post("https://open.x.ai/v1/chat/completions").mock(
        return_value=httpx.Response(200, json=completion("gpt-oss-120b")))
    entry = keyless_entry()
    entry.api.session_header = "x-open-session"
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS
    sent = call.calls[0].request
    assert "authorization" not in sent.headers
    uuid.UUID(sent.headers["x-open-session"])


@respx.mock
async def test_a_keyless_lane_that_asks_for_a_key_fails():
    """A 401 or 403 with no id answering fails a keyless row: for such a row the
    missing key is the offer, and the README's zero-signup curl is built on it."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    for status, body in ((401, {"error": "missing api key"}),
                         (403, {"message": "Forbidden: Authentication Failed"})):
        respx.post("https://open.x.ai/v1/chat/completions").mock(
            return_value=httpx.Response(status, json=body))
        async with httpx.AsyncClient() as client:
            result = await probe_entry(client, keyless_entry(), backoff=0)
        assert result.status is ProbeStatus.FAIL
        assert f"HTTP {status}" in result.detail


def noticed_keyless_entry(since: date) -> Entry:
    data = keyless_entry().model_dump()
    data["api"]["notice"] = {"since": since, "text": "Every client but the vendor's own is refused.",
                             "url": "https://github.com/x/x/issues/1"}
    return Entry.model_validate(data)


@respx.mock
async def test_a_refusal_the_list_has_put_a_notice_on_is_a_note_while_the_notice_holds():
    """While api.notice holds, a refusal is a note naming the notice and its end,
    and the row stays verified: the maintainer chose to wait for the vendor's
    word, and three FAILs would overrule that by calendar."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post("https://open.x.ai/v1/chat/completions").mock(return_value=httpx.Response(
        403, json={"type": "error", "error": {"type": "FreeTierError"}}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, noticed_keyless_entry(date(2026, 9, 17)), backoff=0,
                                   today=date(2026, 10, 17))
    assert result.status is ProbeStatus.STALE_IDS
    assert "keyless lane refused" in result.detail and "HTTP 403" in result.detail
    assert "api.notice of 2026-09-17 holds the row through 2026-10-17" in result.detail
    entry = noticed_keyless_entry(date(2026, 9, 17))
    flagged = apply_results([entry], {"keyless": result}, date(2026, 10, 17))
    assert entry.probe_failures == 0 and entry.last_verified == date(2026, 10, 17)
    assert [(x.id, r.status) for x, r in flagged] == [("keyless", ProbeStatus.STALE_IDS)]


@respx.mock
async def test_a_notice_past_its_hold_lets_the_refusal_count_again():
    """Past NOTICE_HOLD_DAYS the refusal fails the row as it would without the
    notice, and says the notice has stopped holding."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post("https://open.x.ai/v1/chat/completions").mock(return_value=httpx.Response(403, json={}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, noticed_keyless_entry(date(2026, 9, 17)), backoff=0,
                                   today=date(2026, 10, 18))
    assert result.status is ProbeStatus.FAIL
    assert "api.notice of 2026-09-17 stopped holding after 2026-10-17" in result.detail


@respx.mock
async def test_an_alternate_chat_completion_cannot_clear_the_refused_models_notice():
    """gateway.vlm.run/v1/openai/chat/completions, checked 2026-11-06:
    the agent model needs a key while an ordinary-chat model answers.
    That does not repair the advertised agent path."""
    entry = noticed_keyless_entry(date(2026, 9, 17))
    original_ids = list(entry.api.model_ids)
    respx.get("https://open.x.ai/v1/models").mock(
        return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post("https://open.x.ai/v1/chat/completions").mock(
        side_effect=_answer_by_model({"gpt-oss-120b": 403, "qwen3-coder-30b": 200}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0, today=date(2026, 9, 21))
    assert result.status is ProbeStatus.STALE_IDS
    assert "gpt-oss-120b answered HTTP 403" in result.detail
    assert "qwen3-coder-30b answered HTTP 200" in result.detail
    assert "take down api.notice" not in result.detail
    assert "so put" not in result.detail
    assert entry.api.model_ids == original_ids
    assert entry.api.notice is not None


@respx.mock
@pytest.mark.parametrize("public_key", [None, "published-trial-key"])
async def test_a_swapped_response_cannot_clear_the_requested_models_notice(public_key):
    entry = noticed_keyless_entry(date(2026, 9, 17))
    if public_key:
        data = entry.model_dump()
        data["api"].update(auth="key", public_key=public_key,
                           key_url="https://open.x.ai/free-key")
        entry = Entry.model_validate(data)
        respx.get("https://open.x.ai/free-key").mock(
            return_value=httpx.Response(200, text=public_key))
    respx.get("https://open.x.ai/v1/models").mock(
        return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()
    respx.post("https://open.x.ai/v1/chat/completions").mock(
        return_value=httpx.Response(200, json=completion("gpt-oss-20b")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0, today=date(2026, 9, 21))
    assert result.status is ProbeStatus.STALE_IDS
    assert "gpt-oss-120b answered as gpt-oss-20b" in result.detail
    assert "take down api.notice" not in result.detail
    assert "api.notice of 2026-09-17 still needs review for gpt-oss-120b" in result.detail
    assert entry.api.notice is not None


@respx.mock
@pytest.mark.parametrize("swap", [None, "bearer", "control", "X-Served-Model", "X-Fallback-Model", "unused"])
async def test_a_chat_reply_prompts_review_without_clearing_a_client_notice(swap):
    """A short completion cannot resolve an agent failure or mask a substitution."""
    asked, other = "gpt-oss-120b", "gpt-oss-20b"
    entry = noticed_keyless_entry(date(2026, 9, 17))
    entry.api.refuses_bearer = swap == "bearer"
    first = httpx.Response(200, json=completion(asked))
    second = httpx.Response(200, json=completion(other if swap == "bearer" else asked))
    if swap in {"unused", "X-Fallback-Model"}:
        first.headers.update({"X-Original-Model": asked, "X-Fallback-Model": other,
                              "X-Fallback-Used": "false" if swap == "unused" else "true"})
    if swap == "X-Served-Model":
        first.headers.update({"X-Original-Model": asked, "X-Served-Model": other, "X-Health-Reroute": "true"})
    replies = [first, second]
    if swap == "control":
        replies[1:] = [httpx.Response(402), httpx.Response(200, json=completion(other))]
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    no_codex_route()
    respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=replies)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0, today=date(2026, 9, 21))
    assert result.status is ProbeStatus.STALE_IDS
    assert "take down api.notice" not in result.detail
    assert "api.notice of 2026-09-17 still needs review for gpt-oss-120b" in result.detail
    assert "api.refuses_bearer" not in result.detail
    if swap and swap != "unused":
        assert other in result.detail
    else:
        assert other not in result.detail
        assert "gpt-oss-120b answered HTTP 200" in result.detail


@respx.mock
async def test_a_bot_wall_on_the_keyless_call_is_not_a_refusal():
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post("https://open.x.ai/v1/chat/completions").mock(return_value=httpx.Response(
        403, text="<html><title>Just a moment...</title>Enable JavaScript and cookies to continue</html>"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE


@respx.mock
async def test_a_keyless_call_refused_for_its_model_id_is_a_note():
    """A 4xx that is neither a refusal nor a rate limit is about the request, not
    the lane (vLLM answers 404 for an id that rotated out): a note naming the id."""
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post("https://open.x.ai/v1/chat/completions").mock(return_value=httpx.Response(
        404, json={"error": {"message": "The model `gpt-oss-120b` does not exist."}}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "gpt-oss-120b" in result.detail and "HTTP 404" in result.detail


@respx.mock
async def test_a_keyless_lane_that_cannot_be_checked_is_said_so():
    respx.get("https://open.x.ai/v1/models").mock(return_value=httpx.Response(200, json=KEYLESS_CATALOG))
    respx.post("https://open.x.ai/v1/chat/completions").mock(side_effect=httpx.ConnectError("boom"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, keyless_entry(), backoff=0, attempts=2)
    assert result.status is ProbeStatus.STALE_IDS
    assert "could not be checked" in result.detail


def follow_entry() -> Entry:
    return Entry.model_validate({
        **BASE,
        "id": "indexed",
        "models": [{"family": "qwen3.8-27b"}],
        "probe": {"type": "page-keywords", "endpoint": "https://x.ai/api/doc-index",
                  "keywords": ["200 credits a day"],
                  "follow": {"field": "Data.TargetPrefix", "suffix": "/dist/limits.md"}},
    })


DOC_INDEX = {"Code": 200, "Data": {"TargetPrefix": "https://docs.x.ai/docdata/2026-9-10"}}


@respx.mock
async def test_a_probe_that_follows_an_index_reads_the_page_the_index_names():
    """A probe with `follow` reads the page its index names: ModelScope's docs live
    under a dated release path, and an old release's path keeps answering."""
    respx.get("https://x.ai/api/doc-index").mock(return_value=httpx.Response(200, json=DOC_INDEX))
    page = respx.get("https://docs.x.ai/docdata/2026-9-10/dist/limits.md").mock(
        return_value=httpx.Response(200, text="Sign in for 200 credits a day on Qwen3.8-27B."))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, follow_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS
    assert page.called


@respx.mock
async def test_an_index_that_names_no_page_is_inconclusive():
    """An index that stopped naming the page says where the docs are no more
    than a timeout does: the offer may be exactly where it was."""
    respx.get("https://x.ai/api/doc-index").mock(return_value=httpx.Response(
        200, json={"Code": 200, "Data": {}}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, follow_entry(), backoff=0)
    assert result.status is ProbeStatus.INCONCLUSIVE
    assert "Data.TargetPrefix" in result.detail


@respx.mock
async def test_a_page_the_index_names_that_is_gone_fails_as_a_page_would():
    respx.get("https://x.ai/api/doc-index").mock(return_value=httpx.Response(200, json=DOC_INDEX))
    respx.get("https://docs.x.ai/docdata/2026-9-10/dist/limits.md").mock(
        return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, follow_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "page gone" in result.detail and "/dist/limits.md" in result.detail


def public_key_entry(key_url: str = "https://trial.x.ai/docs") -> Entry:
    return Entry.model_validate({
        **BASE,
        "id": "trial",
        "models": [{"family": "qwen3.8-27b", "tier": "strong"}],
        "api": {"base_url": "https://api.trial.x.ai/v1", "key_url": key_url,
                "model_ids": ["qwen-27b"], "public_key": "lt-trial-abc"},
        "probe": {"type": "page-keywords", "endpoint": "https://trial.x.ai/docs",
                  "keywords": ["2M tokens per day per address"]},
    })


TRIAL_DOCS = ("<p>Shared trial key <code>lt-trial-abc</code>: 2M tokens per day per address "
              "on Qwen3.8-27B.</p>")


@respx.mock
async def test_a_lane_the_vendor_prints_a_key_for_is_called_with_that_key():
    """A lane the vendor prints a shared key for is called the way a reader is
    told to: with that key as a bearer token, one token, on the first id. The
    key's page is the page the probe reads, so it is read once."""
    docs = respx.get("https://trial.x.ai/docs").mock(
        return_value=httpx.Response(200, text=TRIAL_DOCS))
    no_codex_route("https://api.trial.x.ai/v1")
    call = respx.post("https://api.trial.x.ai/v1/chat/completions").mock(
        return_value=httpx.Response(200, json=completion("qwen-27b")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, public_key_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS
    assert docs.call_count == 1
    sent = call.calls.last.request
    assert sent.headers["authorization"] == "Bearer lt-trial-abc"
    assert json.loads(sent.content)["model"] == "qwen-27b"


@respx.mock
async def test_a_public_key_the_lane_refuses_fails_the_row():
    """A lane that refuses the printed key fails the row, as a keyless refusal
    does: the offer ended, or the key was replaced and a person must copy the new
    one."""
    respx.get("https://trial.x.ai/docs").mock(return_value=httpx.Response(200, text=TRIAL_DOCS))
    respx.post("https://api.trial.x.ai/v1/chat/completions").mock(return_value=httpx.Response(
        401, json={"error": {"message": "Invalid API key"}}))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, public_key_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "public-key lane refused" in result.detail and "HTTP 401" in result.detail


@respx.mock
async def test_a_public_key_the_vendor_no_longer_prints_is_a_note():
    """A key that still works after the vendor's page stopped printing it is a
    note: the vendor may revoke it, or has replaced it."""
    respx.get("https://trial.x.ai/docs").mock(return_value=httpx.Response(
        200, text="<p>Shared trial key <code>lt-trial-new</code>: 2M tokens per day per address "
                  "on Qwen3.8-27B.</p>"))
    no_codex_route("https://api.trial.x.ai/v1")
    respx.post("https://api.trial.x.ai/v1/chat/completions").mock(
        return_value=httpx.Response(200, json=completion("qwen-27b")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, public_key_entry(), backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert "api.public_key is no longer printed on https://trial.x.ai/docs" in result.detail


@respx.mock
async def test_a_public_key_is_read_back_off_its_own_page_when_the_probe_reads_another():
    respx.get("https://trial.x.ai/docs").mock(return_value=httpx.Response(200, text=TRIAL_DOCS))
    keys = respx.get("https://trial.x.ai/keys").mock(return_value=httpx.Response(
        200, text="<pre>Authorization: Bearer lt-trial-abc</pre>"))
    no_codex_route("https://api.trial.x.ai/v1")
    respx.post("https://api.trial.x.ai/v1/chat/completions").mock(
        return_value=httpx.Response(200, json=completion("qwen-27b")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, public_key_entry("https://trial.x.ai/keys"), backoff=0)
    assert result.status is ProbeStatus.PASS
    assert keys.called


@respx.mock
async def test_a_public_key_whose_page_cannot_be_read_is_said_so():
    respx.get("https://trial.x.ai/docs").mock(return_value=httpx.Response(200, text=TRIAL_DOCS))
    respx.get("https://trial.x.ai/keys").mock(return_value=httpx.Response(503))
    no_codex_route("https://api.trial.x.ai/v1")
    respx.post("https://api.trial.x.ai/v1/chat/completions").mock(
        return_value=httpx.Response(200, json=completion("qwen-27b")))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, public_key_entry("https://trial.x.ai/keys"),
                                   backoff=0, attempts=2)
    assert result.status is ProbeStatus.STALE_IDS
    assert "api.public_key could not be checked against https://trial.x.ai/keys" in result.detail


@respx.mock
async def test_a_row_that_needs_a_key_is_never_called_without_one():
    respx.get("https://api.x.ai/v1/models").mock(return_value=httpx.Response(
        200, json={"data": [{"id": "qwen/qwen3-coder:free", "pricing": {"prompt": "0", "completion": "0"}}]}))
    call = respx.post(url__regex=r".*").mock(return_value=httpx.Response(401))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, config_entry("qwen/qwen3-coder:free"), backoff=0)
    assert result.status is ProbeStatus.PASS
    assert not call.called


@respx.mock
async def test_a_row_without_an_anthropic_route_never_posts_anywhere():
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text="qwen3-coder free tier no credit card"))
    route = respx.post(url__regex=r".*").mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), backoff=0)
    assert result.status is ProbeStatus.PASS
    assert not route.called


@respx.mock
async def test_a_keyword_that_lives_only_in_the_page_machinery_no_longer_passes():
    """Keywords are read against the rendered page: an id inside a <script> (an
    OpenAPI enum, a response sample) outlives the offer it anchored."""
    entry = page_entry()
    entry.probe.keywords = ["free plan limits", "llama-3.3-70b-versatile"]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=(
        '<h1>Free Plan Limits</h1><table><tr><td>qwen/qwen3.8-27b</td></tr></table>'
        '<script>{"enum":["llama-3.3-70b-versatile","qwen/qwen3.8-27b"]}</script>'
    )))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "llama-3.3-70b-versatile" in result.detail


@pytest.mark.parametrize("manifest", [
    '<template data-mint="manifest">{"offer":"qwen3-coder on the free tier, no credit card"}</template>',
    '<template><template>qwen3-coder</template>free tier, no credit card</template>',
    '<TEMPLATE data-mint="manifest">qwen3-coder on the free tier, no credit card',
])
@respx.mock
async def test_inert_template_manifest_cannot_keep_a_removed_offer_verified(manifest):
    # Cline's free-model docs use <template data-mint="manifest"> for page
    # state, checked 2026-11-10. HTML templates are inert:
    # https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template
    respx.get("https://x.ai/pricing").respond(200, text='<h1>Current plans</h1>' + manifest)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, page_entry(), backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert "qwen3-coder (in the page's machinery only)" in result.detail


@respx.mock
async def test_a_keyword_the_vendor_only_serves_as_page_data_is_declared():
    """A keyword deliberately read in the page's data rather than its prose is
    declared in probe.machinery_keywords and matched against the raw bytes."""
    entry = page_entry()
    entry.probe.keywords = ["free tier"]
    entry.probe.machinery_keywords = ['"name":"hobby","price":"0"']
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=(
        '<p>Free tier</p><script>{"name":"hobby","price":"0"}</script>'
    )))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.PASS


@pytest.mark.parametrize('attributes,expected', [
    ('type="application/ld+json"', ProbeStatus.PASS),
    ('TYPE=" APPLICATION/LD+JSON "', ProbeStatus.PASS),
    ('data-type="application/ld+json"', ProbeStatus.FAIL),
    ('''title=' type="application/ld+json"' ''', ProbeStatus.FAIL),
])
@respx.mock
async def test_json_ld_is_the_page_speaking_and_stays_readable(attributes, expected):
    """JSON-LD survives the script stripping: structured data is the vendor
    answering a question, and a page can carry part of its evidence nowhere else
    (Freebuff's FAQ answers)."""
    entry = page_entry()
    entry.probe.keywords = ["25 free requests per day"]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=(
        '<p>Pricing</p><script ' + attributes + '>'
        '{"@type":"Question","acceptedAnswer":{"text":"25 free requests per day"}}</script>'
    )))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is expected


@respx.mock
async def test_a_missing_keyword_says_whether_the_bytes_had_it_at_all():
    """A missing keyword says whether the raw bytes carried it, and the failure
    gives the page's size: the runner keeps no copy of the page, and these tell a
    served shell from our own stripping."""
    entry = page_entry()
    entry.probe.keywords = ["free tier", "qwen3-coder"]
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(200, text=(
        '<p>nothing on offer</p><script>{"model":"qwen3-coder"}</script>'
    )))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.FAIL
    assert result.detail == ("missing keywords: free tier, "
                             "qwen3-coder (in the page's machinery only) — 63 bytes read")


@respx.mock
async def test_a_row_s_word_on_training_is_read_back_off_its_page():
    """`data_use.quote` is read back off `data_use.url`, typography flattened as
    freetier-quotes does; a quote that is gone, or a page that cannot be read, is
    a note on a row that stays verified."""
    respx.get("https://x.ai/pricing").mock(return_value=httpx.Response(
        200, text="qwen3-coder on the free tier, no credit card"))
    privacy = respx.get("https://x.ai/privacy").mock(return_value=httpx.Response(
        200, text="<p>We <b>never</b> train on your prompts’ content.</p>"))
    entry = page_entry()
    entry.data_use = DataUse(trains="no", quote="We never train on your prompts' content",
                             url="https://x.ai/privacy")
    async with httpx.AsyncClient() as client:
        assert (await probe_entry(client, entry, backoff=0)).status is ProbeStatus.PASS

    privacy.mock(return_value=httpx.Response(200, text="<p>We may use your content.</p>"))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert result.detail == ("data_use quote is no longer on https://x.ai/privacy — read what "
                             "the vendor says now about training on what users send")

    privacy.mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, backoff=0, attempts=1)
    assert result.status is ProbeStatus.STALE_IDS
    assert result.detail == "data_use could not be checked against https://x.ai/privacy: answered HTTP 404"


@pytest.mark.parametrize(("action", "passes"), [
    ("<button>Claim <span>complimentary signup credits</span></button>", True),
    ('<a href="/claim">Claim complimentary signup credits</a>', True),
    ("<p>Claim complimentary signup credits</p>", False),
    ("<button disabled>Claim complimentary signup credits</button>", False),
    ('<div aria-hidden="true"><button>Claim complimentary signup credits</button></div>', False),
    ("<template><a href='/claim'>Claim complimentary signup credits</a></template>", False),
    ("<button>Learn about Claim complimentary signup credits</button>", False),
])
@respx.mock
async def test_offer_keywords_can_require_a_current_signup_action(action, passes):
    page = "https://x.ai/pricing"
    label = "Claim complimentary signup credits"
    entry = Entry.model_validate({**BASE, "probe": {"type": "page-keywords", "endpoint": page,
                                "keywords": [label], "keywords_in_actions": True}})
    respx.get(page).respond(200, html="<p>The help page calls the button ‘" + label + "’.</p>" + action)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1)
    assert (result.status is ProbeStatus.PASS) == passes


@pytest.mark.parametrize("capabilities,expected", [({"tools":True}, ProbeStatus.PASS),
            ({"tools":False}, ProbeStatus.INCONCLUSIVE), ({"tools":1}, ProbeStatus.INCONCLUSIVE),
            ([], ProbeStatus.INCONCLUSIVE), ({}, ProbeStatus.INCONCLUSIVE)])
@respx.mock
async def test_catalog_binds_the_models_nested_tool_support(capabilities, expected):
    entry = catalog_entry("current")
    entry.free_part = FreePart.MODELS
    entry.probe.catalog_requirements = {"chat_capabilities.tools":True}
    respx.get("https://x.ai/pricing").respond(200, text=PAGE_OK)
    respx.get("https://api.x.ai/v1/models").respond(200, json={"data":[
        {"id":"current","chat_capabilities":capabilities},
        {"id":"other","chat_capabilities":{"tools":True}}]})
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1)
    assert result.status is expected, result.detail


@pytest.mark.parametrize("other", ["", " and GLM 5.3"])
async def test_free_page_requires_separate_evidence_for_a_shorter_family(other):
    entry = Entry.model_validate({
        **BASE, "free_part": "models",
        "models": [{"family": "glm-5.3"}, {"family": "glm-5.3-flash"}],
        "probe": {"type": "page-keywords", "endpoint": "https://x.ai/trial", "keywords": ["Free plan for developers"]},
    })
    body = f"<p>Free plan for developers includes GLM-5.3-Flash{other}.</p>"
    async with httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, text=body))) as client:
        result = await probe_entry(client, entry, attempts=1)
    assert result.status is (ProbeStatus.PASS if other else ProbeStatus.STALE_MODELS)
    if not other:
        assert result.detail.endswith(": glm-5.3")


@pytest.mark.parametrize('row,verified', [
    ('"model":"free","input":0,"output":0', True),
    ('"model":"free","input":0,"output":1', False),
    ('"id":"paid","model":"free","input":0,"output":0', False),
    ('"id":"free","input":0,"output":1,"output":0', False),
])
@respx.mock
async def test_price_catalog_requires_a_unique_free_route(row, verified):
    entry = catalog_entry("free")
    entry.free_part = FreePart.MODELS
    entry.probe.catalog_requirements = {"input": 0, "output": 0}
    respx.get("https://x.ai/pricing").respond(200, text=PAGE_OK)
    respx.get("https://api.x.ai/v1/models").respond(200, text='{"models":[{' + row + '}]}')
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is (ProbeStatus.PASS if verified else ProbeStatus.INCONCLUSIVE)
