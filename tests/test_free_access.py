from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from pydantic import ValidationError

from freetier_radar.models import Entry, load_registry, save_registry
from freetier_radar.render import (
    build_context, build_index, build_litellm_config, build_models_index,
    build_opencode_config, build_provider_page, build_site_context,
)
from pathlib import Path

DAY = date(2026, 10, 1)
PAID = {"initial_payment_usd": 5, "until": "2026-10-06T23:59:00+03:00",
        "source": "https://vendor.example/promo"}
BALANCE_QUOTE = "Calls are free when your main balance is at least $10."
BALANCE = {"minimum_balance_usd": 10, "balance_quote": BALANCE_QUOTE, "source": PAID["source"]}


def entry(**changes):
    data = {"id": "gateway", "name": "Gateway", "url": "https://vendor.example",
            "category": "aggregator", "offering": "A free model gateway",
            "free_part": "models", "models": [{"family": "steady"}, {"family": "preview"}],
            "api": {"base_url": "https://vendor.example/v1", "model_ids": ["steady", "preview"],
                    "model_access": {"preview": PAID}},
            "probe": {"type": "api-models", "endpoint": "https://vendor.example/v1/models",
                      "require_zero_price": True},
            "first_seen": DAY, "last_verified": DAY, **changes}
    return Entry.model_validate(data)


def test_payment_and_deadline_survive_the_registry_and_reach_consumers(tmp_path):
    """Dropping access metadata would silently advertise paid-unlock access as unfunded."""
    path = tmp_path / "registry.yaml"
    save_registry(path, [entry()])
    row = load_registry(path)[0]
    data = build_index([row], DAY)
    assert data["entries"][0]["api"].get("model_access") == {"preview": PAID}
    for text in (build_provider_page(row, [], DAY), build_models_index([row], DAY)):
        assert "$5" in text and "2026-10-06" in text
    models = build_opencode_config([row], DAY)["provider"]["gateway"]["models"]
    assert "$5" in models["preview"]["name"] and "2026-10-06" in models["preview"]["name"]
    assert "$5" not in models["steady"]["name"]


def test_access_labels_preserve_the_exact_deadline_precision():
    for until, label in [
        ('2026-10-06T23:59:00+03:00', '2026-10-06 23:59+03:00'),
        ('2026-10-06T23:59:37+03:00', '2026-10-06 23:59:37+03:00'),
        ('2026-10-06T23:59:37.125000+03:00', '2026-10-06 23:59:37.125000+03:00'),
        ('2026-10-06', '2026-10-06 UTC'),
    ]:
        row = entry(api={'base_url': 'https://vendor.example/v1',
                         'model_ids': ['steady', 'preview'],
                         'model_access': {'preview': {**PAID, 'until': until}}})
        page = build_provider_page(row, [], DAY)
        assert f'free until {label}' in page
        preview = build_opencode_config([row], DAY)['provider']['gateway']['models']['preview']
        assert f'until {label})' in preview['name']
        assert build_index([row], DAY)['entries'][0]['api']['model_access']['preview']['until'] == until


@pytest.mark.parametrize("access", [
    {**PAID, "initial_payment_usd": 0},
    {**PAID, "initial_payment_usd": -1},
    {**PAID, "initial_payment_quote": "Purchase at least $10 of credits."},
    {**PAID, "initial_payment_quote": "Purchase $5 or $10 of credits."},
    {**PAID, "initial_payment_quote": "Purchase $5 ... of credits."},
    {**PAID, "initial_payment_quote": "Credit adjustment of -$5."},
    {**PAID, "until": "2026-10-06T23:59:00"},
    {**PAID, "source": "http://vendor.example/promo"},
    {**BALANCE, "balance_quote": "Calls are free when your balance is at least $20."},
    {**BALANCE, "balance_quote": ""},
    {"source": PAID["source"], "until_date_quote": "Free until Oct 6, 2026 9 AM UTC"},
    {"source": PAID["source"], "until_time_quote": "Free until 6 October 2026, 24:01 (TRT)"},
    {"source": PAID["source"], "until_time_quote": "Free until 6 October 2026, 23:59 (XYZ)"},
    {"source": PAID["source"], "until_time_quote": "March 31, 2027 13:00 PM (KST)"},
    {"source": PAID["source"], "until_time_quote": "This API will shut down on 10/6/2026 at 1:00 AM PST (08:00 UTC)."},
    {"source": PAID["source"], "until_year": 2026, "until": '2026-10-06'},
    {"source": PAID["source"], "until_date_quote": "Through Oct 6 UTC."},
    {"source": PAID["source"], "until_year": 2026, "until_date_quote": "Through Oct 6 PST."},
    {"source": PAID["source"], "until_year": 2026, "until_date_quote": "Free through the end of May or June."},
    {"source": PAID["source"], "until_year": 9999, "until_date_quote": "Free through the end of December."},
    {"source": PAID["source"], "until_year": 2026, "until_date_quote": "Free through Monday, October 6."},
    {"source": PAID["source"], "until_year": 2026, "until_date_quote": "Free through Tuesday, October 6 at noon."},
    {"source": PAID["source"], "until_year": 2026, "until_date_quote": "Free through Tuesday, October 6, 2026."},
    {"source": PAID["source"], "until_date_quote": "Free through Monday, October 6, 2026."},
    {"source": PAID["source"], "until_date_quote": "Free through October 6, 2026 at noon."},
    {"source": PAID["source"], "until_date_quote": "Free through October 6, 2026 or October 7, 2026."},
    {"source": PAID["source"], "until": "2026-10-07", "until_date_quote": "Free until Oct 6, 2026 (UTC)"},
    {"source": PAID["source"], "balance_quote": "Free above both $10 and $20"},
])
def test_invalid_access_conditions_cannot_be_published(access):
    with pytest.raises(ValidationError):
        entry(api={"base_url": "https://vendor.example/v1", "model_ids": ["steady", "preview"],
                   "model_access": {"preview": access}})


@pytest.mark.asyncio
async def test_initial_payment_quote_drives_the_registry_and_http_probe(tmp_path):
    from freetier_radar.prober import ProbeStatus, probe_entry
    from freetier_radar.quotes import row_quote_source, row_quotes

    source = 'https://vendor.example/pricing'
    anchor = 'A recurring pool of free requests'
    quote = 'We verify your card with a $15 hold.'
    row = entry(api=None, models=[], free_part='sum',
                access={'initial_payment_quote': quote, 'payment_kind': 'card verification'},
                probe={'type': 'page-keywords', 'endpoint': source, 'keywords': [anchor]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [row])
    stored = path.read_text()
    assert 'initial_payment_usd:' not in stored
    assert stored.count(source) == 1
    [row] = load_registry(path)
    field = 'access.initial_payment_quote'
    assert (field, quote) in row_quotes(row)
    assert row_quote_source(row, field) == source
    assert build_index([row], DAY)['entries'][0]['access']['initial_payment_usd'] == 15
    assert '$15 one-time card verification' in build_provider_page(row, [], DAY)

    async def probe(published, hidden=''):
        def serve(request):
            assert str(request.url) == source
            return httpx.Response(200, text=f'<p>{anchor}</p><p>{published}</p><script>{hidden}</script>')

        async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
            return await probe_entry(client, row, backoff=0, today=DAY)

    assert (await probe(quote)).status is ProbeStatus.PASS
    changed = quote.replace('$15', '$150')
    result = await probe(changed, hidden=quote)
    assert result.status is ProbeStatus.STALE_IDS
    assert result.detail == 'access: initial payment source quote missing or changed'
    path.write_text(stored.replace(quote, changed))
    [updated] = load_registry(path)
    assert build_index([updated], DAY)['entries'][0]['access']['initial_payment_usd'] == 150
    assert '$150 one-time card verification' in build_provider_page(updated, [], DAY)


def test_utc_calendar_deadline_keeps_its_date_and_expires_after_the_day(tmp_path):
    from freetier_radar.render import render_repository

    access = {"source": "https://vendor.example/promo", "until": "2026-11-30"}
    row = entry(first_seen=date(2026, 11, 8), last_verified=date(2026, 11, 8),
                api={"base_url": "https://vendor.example/v1",
                     "model_ids": ["steady", "preview"], "model_access": {"preview": access}})
    path = tmp_path / "registry.yaml"
    save_registry(path, [row])
    assert load_registry(path)[0].api.model_access["preview"].until == date(2026, 11, 30)
    before = datetime(2026, 11, 30, 23, 59, 59, tzinfo=timezone.utc)
    render_repository(path, Path("templates"), tmp_path, today=before.date(), now=before)
    current = load_registry(path)[0]
    assert current.api.model_ids == ["steady", "preview"]
    assert "free until 2026-11-30 UTC" in build_provider_page(current, [], before.date())
    assert "2026-12-01" not in build_provider_page(current, [], before.date())
    assert build_index([current], before.date())["entries"][0]["api"]["model_access"]["preview"] == access
    after = datetime(2026, 12, 1, tzinfo=timezone.utc)
    render_repository(path, Path("templates"), tmp_path, today=after.date(), now=after)
    current = load_registry(path)[0]
    assert current.api.model_ids == ["steady"]
    assert current.api.model_access["preview"].until == date(2026, 11, 30)
    assert "preview" not in build_opencode_config([current], after.date())["provider"]["gateway"]["models"]


@pytest.mark.asyncio
async def test_published_utc_deadline_drives_the_probe_and_expiry(tmp_path):
    from freetier_radar.models import expire_entries
    from freetier_radar.prober import ProbeStatus, probe_entry
    from freetier_radar.quotes import row_quote_source, row_quotes
    from freetier_radar.scout import probe_check_sync

    source = 'https://vendor.example/promo'
    quote = 'Free until Oct 6, 2026 (UTC)'
    anchor = 'Calls are billed at $0 during the promotion'
    row = entry(api={'base_url': 'https://vendor.example/v1', 'model_ids': ['steady', 'preview'],
                     'model_access': {'preview': {'until_date_quote': quote, 'balance_quote': BALANCE_QUOTE}}},
                probe={'type': 'page-keywords', 'endpoint': source, 'keywords': [anchor]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [row])
    stored = path.read_text()
    assert 'until:' not in stored and 'minimum_balance_usd:' not in stored
    assert stored.count(source) == 1
    [row] = load_registry(path)
    assert row.api.model_access['preview'].until == date(2026, 10, 6)
    assert row.api.model_access['preview'].minimum_balance_usd == 10
    field = 'api.model_access.preview.until_date_quote'
    assert (field, quote) in row_quotes(row)
    assert row_quote_source(row, field) == source

    async def check(current, deadline, expected, offer=anchor):
        def serve(request):
            assert str(request.url) == source
            return httpx.Response(200, text=f'{offer} steady preview {BALANCE_QUOTE} {deadline}')

        transport = httpx.MockTransport(serve)
        async with httpx.AsyncClient(transport=transport) as client:
            result = await probe_entry(client, current, attempts=1, today=DAY)
        assert result.status is expected, result.detail
        with httpx.Client(transport=transport) as client:
            rejection = probe_check_sync(current, client, today=DAY)
        assert rejection == (result.detail or None)

    await check(row, quote, ProbeStatus.PASS)
    moved = quote.replace('Oct 6', 'Oct 7')
    await check(row, moved, ProbeStatus.STALE_IDS)
    await check(row, quote, ProbeStatus.FAIL, offer='')
    cutoff = datetime(2026, 10, 7, tzinfo=timezone.utc)
    assert expire_entries([row], cutoff - timedelta(seconds=1))[0].api.model_ids == ['steady', 'preview']
    ended = expire_entries([row], cutoff)[0]
    assert ended.api.model_ids == ['steady']
    await check(ended, moved, ProbeStatus.PASS)
    assert (field, quote) not in row_quotes(ended)
    assert build_index([row], DAY)['entries'][0]['api']['model_access']['preview']['until'] == '2026-10-06'
    save_registry(path, [ended])
    assert load_registry(path)[0].api.model_access['preview'].source == source


@pytest.mark.asyncio
@pytest.mark.parametrize(('quote', 'year'), [
    ('Requests to preview are free through Tuesday, October 6, after which standard billing begins automatically.', 2026),
    ('The preview is free through Tuesday, October 6, 2026.', None),
    ('Through Oct 6 UTC.', 2026),
])
async def test_inclusive_announcement_binds_the_catalog_deadline(tmp_path, quote, year):
    from freetier_radar.models import expire_entries
    from freetier_radar.prober import ProbeStatus, probe_entry

    source = 'https://vendor.example/promo'
    condition = {'source': source, 'until_date_quote': quote}
    if year is not None:
        condition['until_year'] = year
    row = entry(api={'base_url': 'https://vendor.example/v1', 'model_ids': ['steady', 'preview'],
                     'model_access': {'preview': condition}})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [row])
    stored = path.read_text()
    assert 'until:' not in stored and stored.count(source) == 1
    assert ('until_year:' in stored) == (year is not None)
    [row] = load_registry(path)
    assert row.api.model_access['preview'].until == date(2026, 10, 6)
    assert 'free until 2026-10-06 UTC' in build_provider_page(row, [], DAY)

    async def probe(entry, announcement):
        def serve(request):
            if str(request.url) == source:
                return httpx.Response(200, text=f'<p>{announcement}</p>')
            assert request.url.path == '/v1/models'
            return httpx.Response(200, json={'data': [
                {'id': model_id, 'pricing': {'prompt': '0', 'completion': '0'}}
                for model_id in row.api.model_ids]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
            return await probe_entry(client, entry, backoff=0, today=DAY)

    assert (await probe(row, quote)).status is ProbeStatus.PASS
    changed = quote.replace('Tuesday, October 6', 'Wednesday, October 7').replace('Oct 6', 'Oct 7')
    result = await probe(row, changed)
    assert result.status is ProbeStatus.STALE_IDS
    assert result.detail == 'api.model_access.preview: deadline source quote missing or changed'
    cutoff = datetime(2026, 10, 7, tzinfo=timezone.utc)
    assert expire_entries([row], cutoff - timedelta(seconds=1))[0].api.model_ids == ['steady', 'preview']
    ended = expire_entries([row], cutoff)[0]
    assert 'preview' not in build_opencode_config([ended], cutoff.date())['provider']['gateway']['models']
    save_registry(path, [ended])
    assert load_registry(path)[0].api.model_access['preview'].source == source


def test_provisional_page_only_projects_a_review_date_if_an_offer_survives():
    row = entry(provisional=True, models=[{"family": "preview"}],
                api={"base_url": "https://vendor.example/v1", "model_ids": ["preview"],
                     "model_access": {"preview": PAID}})
    page = build_provider_page(row, [], DAY)
    assert "provisional" in page and "2026-10-06" in page
    assert "a regular row" not in page
    assert "a regular row" in build_provider_page(entry(provisional=True), [], DAY)


def test_shutdown_before_the_final_model_deadline_keeps_its_archive_reason():
    from freetier_radar.history import archive_reason
    from freetier_radar.models import expire_entries

    row = entry(models=[{"family": "preview"}],
                api={"base_url": "https://vendor.example/v1", "model_ids": ["preview"],
                     "model_access": {"preview": PAID}},
                shutdown_notice={"source": "https://vendor.example", "quote": "We are closing on October 4, 2026."})
    later = datetime(2026, 10, 7, tzinfo=timezone.utc)
    ended, = expire_entries([row], later)
    assert archive_reason(ended, later.date()) == "vendor-announced shutdown on 2026-10-04"


def test_utc_calendar_deadline_archives_a_sole_promotion_with_the_right_reason():
    from freetier_radar.history import archive_reason
    from freetier_radar.models import expire_entries

    row = entry(models=[{"family": "preview"}], api={
        "base_url": "https://vendor.example/v1", "model_ids": ["preview"],
        "model_access": {"preview": {"source": "https://vendor.example/promo", "until": "2026-11-30"}}})
    current = expire_entries([row], datetime(2026, 12, 1, tzinfo=timezone.utc))[0]
    assert current.retired_on == date(2026, 12, 1)
    assert archive_reason(current, date(2026, 12, 1)) == "documented free promotions ended on 2026-12-01"


def test_expired_api_quota_cannot_return_through_the_raw_machine_payload(tmp_path):
    from freetier_radar.render import render_repository
    row = entry(models=[{'family': 'preview'}], api={
        'model_ids': ['preview'], 'model_access': {'preview': {
            'source': 'https://vendor.example/promo', 'until': '2026-11-30'}}},
        remaining_free={'source': 'https://vendor.example/free', 'free_part': 'unnamed',
                        'quote': 'A recurring Free allowance remains available after the promotion.'},
        quotas=[{'amount': 20, 'unit': 'requests', 'period': 'day', 'scope': 'account-model',
                 'model_ids': ['preview'], 'source': 'https://vendor.example/promo',
                 'quote': 'Preview allows 20 requests per day.'}])
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    registry = tmp_path / "registry.yaml"
    save_registry(registry, [row])
    render_repository(registry, Path("templates"), tmp_path, now=now)
    ended = load_registry(registry)[0]
    assert ended.api.model_ids == [] and ended.api.no_ids == ""
    assert ended.probe.catalog == row.probe.endpoint
    assert ended.quotas[0].amount == 20
    assert build_index([ended], now.date())['entries'][0]['quotas'] == []


@pytest.mark.parametrize("until", ["2026-11-30T00:00:00", datetime(2026, 11, 30)])
def test_calendar_deadline_support_does_not_accept_naive_timestamps(until):
    with pytest.raises(ValidationError):
        entry(api={"model_ids": ["preview"], "model_access": {"preview": {
            "source": "https://vendor.example/promo", "until": until}}})


@pytest.mark.parametrize("until", ["2026-11-30T00:00:00+00:00", "2026-11-30T00:00:00+08:00"])
def test_exact_midnight_deadlines_keep_timestamp_precision(until):
    from freetier_radar.models import FreeAccess

    access = FreeAccess(source="https://vendor.example/promo", until=until)
    assert isinstance(access.until, datetime)
    assert access.model_dump(mode="json")["until"] == until.replace("+00:00", "Z")
    assert access.ends_at == datetime.fromisoformat(until)


def test_date_and_timestamp_deadlines_share_family_selection():
    from freetier_radar.models import family_access

    row = entry(models=[{"family": "preview"}], api={
        "model_ids": ["preview", "preview-free"], "model_access": {
            "preview": {"source": "https://vendor.example/promo", "until": "2026-11-30"},
            "preview-free": {"source": "https://vendor.example/promo", "until": "2026-11-30T23:00:00Z"}}})
    assert family_access(row, "preview").until == date(2026, 11, 30)


def test_upfront_payment_rows_follow_unfunded_rows_at_equal_rank():
    rows = [entry(id="a-paid", name="A Paid", access={"initial_payment_usd": 1,
                   "source": "https://vendor.example/pricing"}, api={"model_ids": ["steady"]}),
            entry(id="z-free", name="Z Free")]
    ctx = build_context(rows, DAY)
    assert [r["name"] for section in ctx["sections"] for r in section["rows"]] == ["Z Free", "A Paid"]


@pytest.mark.parametrize(("payment", "condition"), [
    (PAID, "top-up"),
    ({"prior_topup_required": True, "source": PAID["source"]}, "top-up"),
    (BALANCE, "requires a balance of at least $10"),
])
def test_paid_unlock_does_not_enter_an_automatic_free_fallback_pool(payment, condition):
    row = entry(models=[{"family": "steady", "tier": "strong", "aa_model": "steady"},
                        {"family": "preview", "tier": "strong", "aa_model": "preview"}],
                api={"base_url": "https://vendor.example/v1", "model_ids": ["steady", "preview"],
                     "model_access": {"preview": payment}})
    deployments = build_litellm_config([row], DAY)["model_list"]
    named = next(d for d in deployments if d["model_name"] == "gateway/preview")
    assert condition in named["model_info"]["access"]
    pool = [d["litellm_params"]["model"] for d in deployments if d["model_name"] == "free/strong"]
    assert pool == ["openai/steady"]


async def test_a_model_balance_keeps_its_source_and_the_provider_topup():
    from freetier_radar.models import id_access
    from freetier_radar.prober import ProbeStatus, probe_entry
    from freetier_radar.quotes import check_entries

    row = entry(access={"initial_payment_usd": 1.5, "source": "https://vendor.example/pricing"},
                probe={"type": "page-keywords", "endpoint": "https://vendor.example/pricing",
                       "keywords": ["one million free tokens"]},
                api={"base_url": "https://vendor.example/v1", "model_ids": ["steady", "preview"],
                     "model_access": {"preview": {**BALANCE, "until": "2027-01-31"}}})
    assert id_access(row, "preview").initial_payment_usd == 1.5
    assert id_access(row, "steady").minimum_balance_usd is None
    page = build_provider_page(row, [], DAY)
    assert "requires $1.5 one-time top-up" in page
    assert "`preview`: requires a balance of at least $10; free until 2027-01-31 UTC" in page
    models, limits = page.split("## Limits, in the vendor's words", 1)
    assert "$10" in models and "$10" not in limits.split("## Connect", 1)[0]

    current = BALANCE_QUOTE

    def respond(request):
        body = current if request.url.path == "/promo" else f"one million free tokens for steady and preview. {BALANCE_QUOTE}"
        return httpx.Response(200, text=body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        assert (await probe_entry(client, row, today=DAY)).status is ProbeStatus.PASS
        assert await check_entries([row], client, today=DAY) == ([], {})
        current = BALANCE_QUOTE.replace("$10", "$20") + f"<script>{BALANCE_QUOTE}</script>"
        verdict = await probe_entry(client, row, today=DAY)
        assert verdict.status is ProbeStatus.STALE_IDS and "minimum balance" in verdict.detail
        missing, unread = await check_entries([row], client, today=DAY)
        assert not unread and [(m.field, m.unverified) for m in missing] == [
            ("api.model_access.preview.balance_quote", False)]


@pytest.mark.parametrize("probe", [
    {"type": "api-models", "endpoint": "https://vendor.example/v1/models",
     "require_zero_price": True},
    {"type": "api-models", "endpoint": "https://vendor.example/v1/models"},
    {"type": "page-keywords", "endpoint": "https://vendor.example/pricing",
     "keywords": ["one million free tokens"]},
])
def test_real_render_expires_at_the_vendor_instant_and_preserves_evidence(tmp_path, probe):
    """A timed promotion must disappear from every generated callable surface, not just its label."""
    from freetier_radar.render import render_repository

    path = tmp_path / "registry.yaml"
    save_registry(path, [entry(probe=probe)])
    before = datetime(2026, 10, 6, 20, 58, 59, tzinfo=timezone.utc)
    render_repository(path, Path("templates"), tmp_path, today=before.date(), now=before)
    assert "preview" in build_opencode_config(load_registry(path), before.date())["provider"]["gateway"]["models"]
    after = datetime(2026, 10, 6, 20, 59, 0, tzinfo=timezone.utc)
    render_repository(path, Path("templates"), tmp_path, today=after.date(), now=after)
    row = load_registry(path)[0]
    assert row.api.model_ids == ["steady"]
    assert [m.family for m in row.models] == ["steady"]
    assert "preview" in row.api.ignored_ids
    assert row.api.model_access["preview"].until.isoformat() == "2026-10-06T23:59:00+03:00"
    assert "gateway/preview" not in (tmp_path / "configs/litellm.yaml").read_text()
    assert "preview" not in build_opencode_config([row], after.date())["provider"]["gateway"]["models"]
    assert '"event":"models"' in (tmp_path / "history.jsonl").read_text().replace(" ", "")


def test_expiry_keeps_a_family_with_another_live_id_and_ignores_broader_names():
    from freetier_radar.models import expire_entries, family_access
    row = entry(models=[{"family": "glm-5.3"}, {"family": "glm-5.3-flash"}], api={
        "base_url": "https://vendor.example/v1",
        "model_ids": ["glm-5.3", "glm-5.3-flash-free", "glm-5.3-flash-promo"],
        "model_access": {"glm-5.3-flash-promo": PAID}})
    assert family_access(row, "glm-5.3-flash") is None
    current = expire_entries([row], datetime(2026, 10, 7, tzinfo=timezone.utc))[0]
    assert [m.family for m in current.models] == ["glm-5.3", "glm-5.3-flash"]
    assert current.api.model_ids == ["glm-5.3", "glm-5.3-flash-free"]


def test_expired_only_lane_cannot_emit_empty_client_defaults(tmp_path):
    from freetier_radar.models import expire_entries
    from freetier_radar.render import build_claude_code_sh, codex_ready
    row = entry(models=[{"family": "preview"}], api={
        "base_url": "https://vendor.example/v1", "model_ids": ["preview"],
        "model_access": {"preview": PAID}, "anthropic_base_url": "https://vendor.example",
        "codex": {"base_url": "https://vendor.example/v1", "source": "https://vendor.example/codex",
                  "quote": "Configure Codex for this gateway"}})
    current = expire_entries([row], datetime(2026, 10, 7, tzinfo=timezone.utc))[0]
    assert "gateway" not in build_opencode_config([current], date(2026, 10, 7))["provider"]
    assert not codex_ready(current)
    assert 'claude-gateway()' not in build_claude_code_sh([current], date(2026, 10, 7))


def test_short_promotion_gets_a_discoverable_model_page_immediately():
    from freetier_radar.render import model_pages
    assert "preview" in model_pages([entry()], [], DAY)


def test_model_conditions_appear_once_next_to_the_callable_id():
    from freetier_radar.render import build_model_page
    row = entry(limits="Steady has a daily allowance shared with other free models. "
                      "Preview is available only after an initial payment, until the published deadline. "
                      "Paid usage draws from a prepaid balance. Requests above the free allowance "
                      "require paid fallback to be enabled; creating extra keys does not increase the allowance.")
    page = build_model_page("preview", [row], [], DAY)
    body = page.split("{% raw %}", 1)[1]
    assert body.count("$5") == 1
    assert body.count("2026-10-06 23:59+03:00") == 1
    assert "`preview`: requires $5" in body
    assert "<summary>Provider-wide limits</summary>" in body
    assert row.limits in body


def test_compact_list_labels_keep_payment_and_fee_with_full_details_on_the_page():
    from freetier_radar.models import access_words
    row = entry(api={"base_url": "https://vendor.example/v1", "model_ids": ["steady", "preview"],
                     "model_access": {"preview": {**PAID, "topup_fee_percent": 8}}})
    rendered = next(r for s in build_site_context([row], DAY)["sections"] for r in s["rows"])
    label = next(model["access"] for model in rendered["models"] if model["family"] == "preview")
    assert label == "requires $5 top-up + 8% fee; until 2026-10-06 23:59+03:00"
    assert build_index([row], DAY)["entries"][0]["access_labels"]["models"]["preview"] == label
    assert access_words(row.api.model_access["preview"]) == (
        "requires $5 one-time top-up + 8% fee; free until 2026-10-06 23:59+03:00")


def test_payment_is_disclosed_even_when_the_family_has_no_callable_id():
    from freetier_radar.render import build_model_page
    row = entry(access={"initial_payment_usd": 5, "source": PAID["source"]},
                api={"base_url": "https://vendor.example/v1", "model_ids": ["steady"]})
    page = build_model_page("preview", [row], [], DAY)
    assert "requires $5 one-time top-up" in page
    assert "Callable ids: the row lists none for this model" in page


def test_bars_reports_an_unlisted_dated_promotion_immediately_until_expiry():
    from freetier_radar.bars import waiting
    row = entry(models=[{"family": "steady"}])
    pending = waiting([row], {}, DAY)
    assert len(pending) == 1 and pending[0].model_id == "preview"
    assert pending[0].due_on == DAY
    deadline = row.api.model_access["preview"].ends_at
    assert [w.model_id for w in waiting([row], {}, deadline.date(),
                                        now=deadline - datetime.resolution)] == ["preview"]
    assert waiting([row], {}, deadline.date(), now=deadline) == []


def test_access_sources_are_reread_and_deduplicated():
    from freetier_radar.quotes import row_urls
    row = entry(source_urls=[PAID["source"]], access={"initial_payment_usd": 1,
                "source": "https://vendor.example/pricing"}, api={"model_ids": ["preview"],
                "model_access": {"preview": {"source": PAID["source"], "until": PAID["until"]}}})
    urls = row_urls(row)
    assert urls.count(PAID["source"]) == 1
    assert "https://vendor.example/pricing" in urls


def test_expire_only_command_is_a_noop_before_any_deadline(tmp_path):
    import subprocess
    import sys
    path = tmp_path / "registry.yaml"
    future = {**PAID, "until": "2099-10-06T23:59:00+03:00"}
    save_registry(path, [entry(api={"base_url": "https://vendor.example/v1",
                                  "model_ids": ["steady", "preview"], "model_access": {"preview": future}})])
    before = path.read_bytes()
    result = subprocess.run([sys.executable, "-m", "freetier_radar.render", "--registry", str(path),
                             "--out", str(tmp_path / "README.md"), "--expire-only"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert path.read_bytes() == before
    assert not (tmp_path / "README.md").exists()


def test_expiry_writer_archives_a_scheduled_shutdown_without_a_registry_edit(tmp_path):
    import json

    from freetier_radar.history import load_history
    from freetier_radar.render import render_repository

    deadline = date(2026, 10, 4)
    cutoff = datetime.combine(deadline, datetime.min.time(), timezone.utc)
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry(retired_on=deadline)])
    before = path.read_bytes()
    templates = Path('templates')
    config = tmp_path / 'configs/opencode.json'
    previous = cutoff - timedelta(seconds=1)
    render_repository(path, templates, tmp_path, now=previous)
    assert 'gateway' in json.loads(config.read_bytes())['provider']
    assert render_repository(path, templates, tmp_path, now=previous, expire_only=True) is None

    render_repository(path, templates, tmp_path, now=cutoff, expire_only=True)

    assert path.read_bytes() == before
    assert 'gateway' not in json.loads(config.read_bytes())['provider']
    assert (tmp_path / 'providers/gateway.md').is_file()
    events = load_history(tmp_path / 'history.jsonl')
    assert events[-1].id == 'gateway' and events[-1].event.value == 'archived'
    assert render_repository(path, templates, tmp_path, now=cutoff, expire_only=True) is None


@pytest.mark.parametrize('field,quote,cutoff_day,wording,reason', [
    ('available_through', 'The API is available through October 4, 2026.', 5,
     'last day of availability is', 'vendor announced availability through'),
    ('shutdown_notice', 'The site and API are shutting down on 4 October 2026.', 4,
     'announced a shutdown on', 'vendor-announced shutdown on'),
])
def test_availability_notice_drives_copy_sources_and_expiry(tmp_path, field, quote, cutoff_day, wording, reason):
    import json

    from freetier_radar.history import load_history
    from freetier_radar.quotes import row_quote_source, row_quotes, row_urls
    from freetier_radar.render import render_repository

    through = date(2026, 10, 4)
    source = 'https://vendor.example/wind-down'
    row = entry(**{field: {'source': source, 'quote': quote}})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [row])
    before = path.read_bytes()
    row = load_registry(path)[0]
    assert (f'{field}.quote', quote) in row_quotes(row)
    assert row_quote_source(row, f'{field}.quote') == source
    assert row_urls(row).count(source) == 1

    templates = Path('templates')
    page = tmp_path / 'providers/gateway.md'
    config = tmp_path / 'configs/opencode.json'
    index = tmp_path / 'index.json'
    cutoff = datetime(2026, 10, cutoff_day, tzinfo=timezone.utc)
    from freetier_radar.bars import _published_lanes
    from freetier_radar.yaml_data import load_yaml
    stored = load_yaml(path.read_text())['entries']
    assert _published_lanes(stored, cutoff - timedelta(seconds=1))
    assert not _published_lanes(stored, cutoff)
    from freetier_radar.bars import report
    day_before = (cutoff - timedelta(days=1)).date()
    unlisted = row.model_copy(update={'models': []})
    assert f'{cutoff.date()} gateway: `steady`, whole offer ends before qualification' in report([unlisted], {}, day_before)
    render_repository(path, templates, tmp_path, now=cutoff - timedelta(seconds=1))
    assert f'{wording} {through.isoformat()}' in page.read_text()
    assert page.read_text().count(source) == 1
    assert 'gateway' in json.loads(config.read_bytes())['provider']
    published = json.loads(index.read_bytes())['entries'][0]
    assert published['retired_on'] == cutoff.date().isoformat()
    assert published['source_urls'].count(source) == 1

    render_repository(path, templates, tmp_path, now=cutoff, expire_only=True)
    assert path.read_bytes() == before
    assert 'gateway' not in json.loads(config.read_bytes())['provider']
    assert '## Connect' not in page.read_text()
    event = load_history(tmp_path / 'history.jsonl')[-1]
    assert event.event.value == 'archived'
    assert event.detail == f'{reason} {through.isoformat()}'
    assert render_repository(path, templates, tmp_path, now=cutoff, expire_only=True) is None


def test_client_defaults_choose_an_unfunded_id_even_if_the_paid_id_is_first():
    from freetier_radar.render import build_codex_profile, build_claude_code_sh
    row = entry(api={"base_url": "https://vendor.example/v1", "model_ids": ["preview", "steady"],
                     "model_access": {"preview": PAID}, "anthropic_base_url": "https://vendor.example",
                     "codex": {"base_url": "https://vendor.example/v1", "source": "https://vendor.example/codex",
                               "quote": "Configure Codex for this gateway"}})
    assert 'model = "steady"' in build_codex_profile(row)
    assert 'ANTHROPIC_MODEL="steady"' in build_claude_code_sh([row], DAY)


@pytest.mark.parametrize("client_only", [False, True])
def test_expired_last_id_can_be_saved_and_loaded_without_losing_conditions(tmp_path, client_only):
    from freetier_radar.models import expire_entries
    lane = {"model_ids": ["preview"], "model_access": {"preview": PAID}}
    changes = {"models": [{"family": "preview"}]}
    if client_only:
        changes.update(api=None, client_lane=lane)
    else:
        lane.update(base_url="https://vendor.example/v1", codex={
            "base_url": "https://vendor.example/v1", "source": "https://vendor.example/codex",
            "quote": "Configure Codex for this gateway"})
        changes["api"] = lane
    current = expire_entries([entry(**changes)], datetime(2026, 10, 7, tzinfo=timezone.utc))
    path = tmp_path / "registry.yaml"
    save_registry(path, current)
    row = load_registry(path)[0]
    block = row.api or row.client_lane
    assert block.model_ids == [] and "preview" in block.ignored_ids
    assert block.model_access["preview"].initial_payment_usd == 5
    assert build_index([row], date(2026, 10, 7))["entries"][0]["archived"]
    assert row.first_seen == DAY and row.last_verified == DAY


async def test_expired_codex_lane_still_checks_the_catalog_without_calling_an_empty_model():
    import httpx
    import respx
    from freetier_radar.models import expire_entries
    from freetier_radar.prober import probe_entry, ProbeStatus
    row = entry(models=[{"family": "preview"}], api={
        "base_url": "https://vendor.example/v1", "model_ids": ["preview"],
        "model_access": {"preview": PAID}, "codex": {
            "base_url": "https://vendor.example/v1", "source": "https://vendor.example/codex",
            "quote": "Configure Codex for this gateway"}})
    current = expire_entries([row], datetime(2026, 10, 7, tzinfo=timezone.utc))[0]
    with respx.mock(assert_all_called=True) as routes:
        routes.get(current.probe.endpoint).respond(200, json={"data": [
            {"id": "preview", "pricing": {"prompt": "0.1", "completion": "0.2"}}]})
        async with httpx.AsyncClient() as client:
            result = await probe_entry(client, current, backoff=0)
    assert result.status is ProbeStatus.PASS


@pytest.mark.parametrize('payment_kind', ['top-up', 'card verification', 'charge'])
def test_model_deadline_does_not_erase_a_provider_payment_requirement(payment_kind):
    from freetier_radar.models import id_access, family_access, requires_payment
    row = entry(access={"initial_payment_usd": 1, "payment_kind": payment_kind,
                        "source": "https://vendor.example/pricing"}, api={
        "base_url": "https://vendor.example/v1", "model_ids": ["preview"],
        "model_access": {"preview": {"until": PAID["until"], "source": PAID["source"]}}})
    assert requires_payment(row) and requires_payment(row, "preview")
    assert id_access(row, "preview").payment_kind == payment_kind
    assert family_access(row, "preview").initial_payment_usd == 1


def test_delayed_expiry_records_the_vendor_deadline_day_instead_of_the_run_day():
    from freetier_radar.models import expire_entries
    row = entry(models=[{"family": "preview"}], api={
        "model_ids": ["preview"], "model_access": {"preview": PAID}})
    current = expire_entries([row], datetime(2026, 10, 8, tzinfo=timezone.utc))[0]
    assert current.retired_on == date(2026, 10, 6)


def test_scoped_payment_cannot_replace_or_hide_a_whole_offer_payment():
    with pytest.raises(ValidationError, match="whole-offer payment"):
        entry(access={"initial_payment_usd": 10, "source": "https://vendor.example/pricing"})


def test_model_name_list_and_monthly_digest_disclose_the_same_conditions():
    from freetier_radar.render import build_llms_txt
    from freetier_radar.announce import build_digest
    row = entry()
    llms = build_llms_txt([row], DAY)
    provider_line = next(x for x in llms.splitlines() if x.startswith('- [Gateway]'))
    model_line = next(x for x in llms.splitlines() if x.startswith('- [preview]'))
    _, digest = build_digest([row], [], DAY)
    for text in (provider_line, model_line, digest):
        assert '$5' in text and '2026-10-06 23:59+03:00' in text


def test_expiry_command_uses_one_instant_for_deadlines_history_and_pages(tmp_path, monkeypatch):
    import json
    import sys

    from freetier_radar import render
    from freetier_radar.history import archive_reason, load_history

    ended = datetime(2026, 10, 6, 23, 59, tzinfo=timezone.utc)
    later = ended + timedelta(minutes=2)

    def offer(ident, deadline):
        return entry(id=ident, models=[{"family": "preview"}],
                     api={"base_url": f"https://{ident}.example/v1", "model_ids": ["preview"],
                          "model_access": {"preview": {**PAID, "until": deadline.isoformat()}}})

    path = tmp_path / "registry.yaml"
    save_registry(path, [offer("gateway", ended), offer("other", later)])
    render.render_repository(path, Path("templates"), tmp_path, now=ended - timedelta(seconds=1))

    class DriftingClock(datetime):
        instants = iter((ended, later))

        @classmethod
        def now(cls, tz=None):
            return next(cls.instants).astimezone(tz)

    monkeypatch.setattr(render, "datetime", DriftingClock)
    monkeypatch.setattr(sys, "argv", ["freetier-render", "--registry", str(path), "--out",
                                    str(tmp_path / "README.md"), "--expire-only"])
    render.main()

    current, other = load_registry(path)
    assert current.retired_on == ended.date()
    assert archive_reason(current, ended.date()).startswith("documented free promotions ended")
    assert other.api.model_ids == ["preview"]
    assert (tmp_path / "models/preview.md").is_file()
    history = load_history(tmp_path / "history.jsonl")
    assert history[-1].id == "gateway" and history[-1].event.value == "archived"
    assert history[-1].ts == ended
    index = json.loads((tmp_path / "index.json").read_text())
    assert index["generated"] == ended.date().isoformat()
    config = json.loads((tmp_path / "configs/opencode.json").read_text())
    assert set(config["provider"]) == {"other"}


@pytest.mark.parametrize('quote, changed_quote, cutover', [
    ('March 31, 2027 11:00 PM (KST)', 'March 31, 2027 11:00 AM (KST)', '2027-03-31T23:00:00+09:00'),
    ('4 January 2027, 23:59 (TRT)', '14 January 2027, 23:59 (TRT)', '2027-01-04T23:59:00+03:00'),
    ('本期活动于 2026 年 12 月 31 日 23:59（北京时间）结束',
     '本期活动于 2026 年 12 月 30 日 23:59（北京时间）结束', '2026-12-31T23:59:00+08:00'),
    ('Preview is free until 6 October 2026, 24:00 (TRT)',
     'Preview is free until 7 October 2026, 24:00 (TRT)', '2026-10-07T00:00:00+03:00'),
    ('Preview is free until 6 October 2026, 23:59 (TRT)',
     'Preview is free until 7 October 2026, 23:59 (TRT)', '2026-10-06T23:59:00+03:00'),
    ('This API will be deprecated on 10/5/2026 and shut down on 10/6/2026 at 1:00 AM PDT (08:00 UTC).',
     'This API will be deprecated on 10/5/2026 and shut down on 10/7/2026 at 1:00 AM PDT (08:00 UTC).',
     '2026-10-06T08:00:00Z'),
])
@pytest.mark.asyncio
async def test_exact_promotion_quote_drives_the_catalog_probe_and_expiry(tmp_path, quote, changed_quote, cutover):
    from freetier_radar.models import expire_entries
    from freetier_radar.prober import ProbeStatus, probe_entry

    source = 'https://vendor.example/promo'
    row = entry(api={'base_url': 'https://vendor.example/v1', 'model_ids': ['steady', 'preview'],
                     'model_access': {'preview': {'until_time_quote': quote}},
                     'model_bindings': {'preview': {'family': 'preview', 'source': source,
                                                    'quote': 'Canonical ID preview'}}})
    registry = tmp_path / 'registry.yaml'
    save_registry(registry, [row])
    stored = registry.read_text()
    assert 'until:' not in stored and stored.count(source) == 1
    [row] = load_registry(registry)
    cutoff = datetime.fromisoformat(cutover)
    assert row.api.model_access['preview'].until == cutoff
    assert build_index([row], DAY)['entries'][0]['api']['model_access']['preview']['until'] == cutover

    async def probe(entry, source_text):
        def serve(request):
            if str(request.url) == source:
                return httpx.Response(200, text=f'<p>Canonical ID preview</p><p>{source_text}</p>')
            assert request.url.path == '/v1/models'
            return httpx.Response(200, json={'data': [
                {'id': model_id, 'pricing': {'prompt': '0', 'completion': '0'}}
                for model_id in entry.api.model_ids]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
            return await probe_entry(client, entry, backoff=0, today=DAY)

    assert (await probe(row, quote)).status is ProbeStatus.PASS
    drift = await probe(row, changed_quote)
    assert drift.status is ProbeStatus.STALE_IDS
    assert drift.detail == 'api.model_access.preview: deadline source quote missing or changed'
    assert expire_entries([row], cutoff - timedelta(seconds=1))[0].api.model_ids == ['steady', 'preview']
    ended = expire_entries([row], cutoff)[0]
    assert ended.api.model_ids == ['steady']
    assert (await probe(ended, '')).status is ProbeStatus.PASS
    save_registry(registry, [ended])
    assert load_registry(registry)[0].api.model_access['preview'].until == cutoff


@pytest.mark.asyncio
async def test_retained_grants_track_the_exact_ids_and_stay_out_of_automatic_selection(tmp_path):
    from freetier_radar.conformance import routed_pool_violations
    from freetier_radar.models import preferred_ids
    from freetier_radar.prober import ProbeStatus, probe_entry

    source = 'https://vendor.example/removed'
    terms = 'Previously issued grants remain valid until exhausted.'
    restricted = {'source': source, 'prior_grant_quote': terms, 'prior_grant_list': True}
    ids = ['preview', 'preview-2', 'steady']
    row = entry(models=[{'family': mid, 'tier': 'strong', 'aa_model': mid} for mid in ids],
                api={'base_url': 'https://vendor.example/v1', 'model_ids': ids,
                     'model_access': dict.fromkeys(ids[:2], restricted)},
                probe={'type': 'page-keywords', 'endpoint': 'https://vendor.example/plans',
                       'keywords': ['All plans include free requests']})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [row])
    assert path.read_text().count(terms) == 1
    [row] = load_registry(path)
    assert preferred_ids(row)[0] == 'steady'
    configs = build_litellm_config([row], DAY)['model_list']
    assert [m['litellm_params']['model'] for m in configs if m['model_name'] == 'free/strong'] == ['openai/steady']
    assert 'existing quota' in configs[0]['model_info']['access']
    assert build_provider_page(row, [], DAY).count(f'([conditions]({source}))') == 1
    wrong = {**configs[0], 'model_name': 'free/strong'}
    assert routed_pool_violations([row], {'model_list': [*configs, wrong]}) == [
        'free/strong: openai/preview requires an existing quota']
    assert 'existing quota' in build_opencode_config([row], DAY)['provider']['gateway']['models']['preview']['name']

    async def probe(items):
        def serve(request):
            if str(request.url) == source:
                return httpx.Response(200, text=f'<p>{terms}</p>{items}<script>preview steady</script>')
            return httpx.Response(200, text='All plans include free requests for preview, preview-2 and steady.')
        async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
            return await probe_entry(client, row, attempts=1, backoff=0, today=DAY)

    valid = '<span>preview</span><span>preview-2</span>'
    assert (await probe(valid)).status is ProbeStatus.PASS
    for items in ('<span>preview-2</span><i hidden>preview</i>', valid + '<span>steady</span>'):
        result = await probe(items)
        assert result.status is ProbeStatus.STALE_IDS
        assert 'grant' in result.detail
