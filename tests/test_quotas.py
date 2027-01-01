import httpx
import json
from datetime import timedelta
import pytest
import respx
from freetier_radar.models import Entry, utc_today
from freetier_radar.prober import ProbeStatus, probe_entry

BASE = {'id':'vendor','name':'Vendor','url':'https://vendor.example','category':'api-free-tier',
        'offering':'A recurring free quota','first_seen':'2026-09-01','last_verified':'2026-10-05',
        'probe':{'type':'page-keywords','endpoint':'https://vendor.example/pricing',
                 'keywords':['Recurring free quota for chat']}}
QUOTA = {'amount':200,'unit':'requests','period':'hour','scope':'ip',
         'source':'https://vendor.example/limits','quote':'200 requests per hour per IP'}


def quota_text(quota):
    from freetier_radar.quotas import quota_summary
    return quota_summary(Entry.model_validate({**BASE, 'quotas': [quota]}))


@pytest.mark.parametrize('published', [200, 150, '1,200', '1200', '0.200', '1\u202f200'])
@respx.mock
async def test_quota_amount_from_quote_round_trips_and_rechecks(published):
    from freetier_radar.models import _row_payload
    from freetier_radar.quotas import quota_summary, structured_quotas

    entry = Entry.model_validate({**BASE, 'quotas': [
        {**QUOTA, 'amount_from_quote': True, 'amount': 200},
    ]})
    row = _row_payload(entry)
    assert 'amount' not in row['quotas'][0]
    entry = Entry.model_validate(row)
    assert '200 requests/hour' in quota_summary(entry)
    quota = structured_quotas(entry)[0]
    assert quota['amount'] == 200
    assert 'amount_from_quote' not in quota

    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    respx.get(QUOTA['source']).respond(200, text=f'{published} requests per hour per IP')
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is (ProbeStatus.PASS if published == 200 else ProbeStatus.STALE_IDS)


def test_quota_quotes_follow_one_edit_only_within_the_same_source(tmp_path):
    from freetier_radar.models import load_registry, save_registry

    quota = {**QUOTA, 'value_phrase': QUOTA['quote']}
    pair = '10 requests per minute and 400 requests per day'
    entry = Entry.model_validate({**BASE, 'quotas': [
        quota, {**quota, 'source': 'https://vendor.example/other'},
        {**QUOTA, 'amount': 10, 'period': 'minute', 'quote': pair, 'value_phrase': '10 requests per minute'},
        {**QUOTA, 'amount': 400, 'period': 'day', 'quote': pair, 'value_phrase': '400 requests per day'},
    ]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    text = path.read_text()
    assert text.count(QUOTA['quote']) == 2
    assert text.count(pair) == 1
    path.write_text(text.replace('200 requests', '300 requests', 1))
    first, second, *shared = load_registry(path)[0].quotas
    assert first.amount == 300 and first.value_phrase == first.quote
    assert second == entry.quotas[1]
    assert shared == entry.quotas[2:]


def test_normalization_keeps_one_source_for_an_unambiguous_amount():
    from freetier_radar.models import _row_payload
    from freetier_radar.quotas import structured_quotas

    entry = Entry.model_validate({**BASE, 'quotas': [QUOTA, {
        **QUOTA, 'amount': None, 'reviewed_on': '2026-10-01', 'quote': 'Up to 200 requests on paid plans',
    }]})
    row = _row_payload(entry)
    fixed, unknown = row['quotas']
    assert 'amount' not in fixed and fixed['amount_from_quote']
    assert 'amount_from_quote' not in unknown
    fixed['quote'] = '1,200 requests per hour per IP'
    assert [q['amount'] for q in structured_quotas(Entry.model_validate(row))] == [1200, None]


@pytest.mark.parametrize('description', ['1200 requests per hour per IP', '200 requests per hour per IP'])
def test_catalog_quota_needs_the_entire_number_and_a_unique_model(description):
    from freetier_radar.quotas import UsageQuota, quota_changes

    quota = UsageQuota(**QUOTA, read='catalog', model_ids=['alpha'])
    model = {'id': 'alpha', 'description': description}
    assert bool(quota_changes(json.dumps({'data': [model]}), quota)) == description.startswith('1200')
    conflict = {'id': 'alpha', 'description': '10 requests per hour'}
    assert quota_changes(json.dumps({'data': [conflict, model]}), quota)


def test_quota_selector_must_not_take_a_suffix_from_another_amount():
    from freetier_radar.quotas import UsageQuota

    with pytest.raises(ValueError, match='value_phrase'):
        UsageQuota(**{**QUOTA, 'quote': '200 tokens or 1,200 requests per hour per IP',
                      'value_phrase': QUOTA['quote']})


@pytest.mark.parametrize(('free_cell', 'expected'), [
    ('25 Credits / day', ProbeStatus.PASS),
    ('125 Credits / day', ProbeStatus.STALE_IDS),
    ('25 Credits / month', ProbeStatus.STALE_IDS),
])
@respx.mock
async def test_quota_amount_from_exact_plan_cell(free_cell, expected):
    from freetier_radar.models import _row_payload
    from freetier_radar.quotas import quota_summary

    entry = Entry.model_validate({**BASE, 'quotas': [{
        'amount_from_quote': True, 'unit': 'credits', 'period': 'day', 'scope': 'account',
        'source': QUOTA['source'], 'quote': 'Daily check-in', 'read': 'table',
        'table': {'headers': ['Plan', 'Free', 'Pro'], 'column': 'Free',
                  'rows': ['Daily check-in'], 'cell_part': '25 Credits / day'},
    }]})
    row = _row_payload(entry)
    assert 'amount' not in row['quotas'][0]
    assert '25 credits/day' in quota_summary(Entry.model_validate(row))

    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    respx.get(QUOTA['source']).respond(200, text=f'''<table>
      <tr><th>Plan</th><th>Free</th><th>Pro</th></tr>
      <tr><td>Daily check-in</td><td>{free_cell}</td><td>25 Credits / day</td></tr>
    </table>''')
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is expected


@pytest.mark.parametrize(('overrides', 'expected'), [
    ({'amount': 150}, 'does not match'),
    ({'quote': '200 requests per hour with 50 queued'}, 'one positive amount'),
    ({'quote': 'requests per hour'}, 'one positive amount'),
    ({'quote': '0 requests per hour'}, 'one positive amount'),
    ({'read': 'constant'}, 'page or catalog'),
    ({'read': 'table'}, 'exact table cell'),
])
def test_derived_quota_rejects_unreliable_number_evidence(overrides, expected):
    from freetier_radar.quotas import UsageQuota

    quota = {k: v for k, v in QUOTA.items() if k != 'amount'}
    with pytest.raises(ValueError, match=expected):
        UsageQuota.model_validate({**quota, 'amount_from_quote': True, **overrides})


@pytest.mark.parametrize('cell,period', [
    ('10/min, 10/hr, 10/day', 'week'),
    ('10/min, 10/min, 10/day', 'day'),
])
def test_table_rates_need_one_matching_period(cell, period):
    from freetier_radar.quotas import UsageQuota

    with pytest.raises(ValueError, match='request rates'):
        UsageQuota(unit='requests', period=period, scope='ip', source=QUOTA['source'],
                   quote='Requests per IP', read='table', amount_from_quote=True,
                   table=dict(headers=['Tier', 'Rate limit'], column='Rate limit',
                              rows=['Anonymous'], cell_part=cell))


@pytest.mark.parametrize('published', ['10/min', '110/min', '10/min, 20/min'])
@respx.mock
async def test_combined_rates_use_the_exact_plan_cell(published, tmp_path):
    from freetier_radar.models import load_registry, save_registry

    cell = '10/min, 30/hr, 1,000/day'
    table = {'headers': ['Tier', 'Rate limit'], 'column': 'Rate limit',
             'rows': ['Anonymous'], 'cell_part': cell}
    quotas = [dict(unit='requests', period=period, scope='ip', source=QUOTA['source'],
                   quote='Requests per IP', read='table', amount_from_quote=True, table=table)
              for period in ('minute', 'hour', 'day')]
    entry = Entry.model_validate({**BASE, 'quotas': quotas})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    assert path.read_text().count(cell) == 1
    saved, = load_registry(path)
    assert [q.amount for q in saved.quotas] == [10, 30, 1000]
    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    respx.get(QUOTA['source']).respond(200, text=(
        f'Requests per IP: {cell}\n| Tier | Rate limit |\n|---|---|\n'
        f'| Anonymous | {cell.replace("10/min", published)} |\n| Paid | {cell} |'))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, saved, attempts=1, backoff=0)
    assert result.status is (ProbeStatus.PASS if published == '10/min' else ProbeStatus.STALE_IDS)


@pytest.mark.parametrize("window", [60, 90])
@respx.mock
async def test_table_rate_checks_the_entire_window(window):
    from freetier_radar.models import _row_payload

    quota = {'amount_from_quote': True, 'unit': 'requests', 'period': 'minute', 'scope': 'account',
             'source': QUOTA['source'], 'quote': 'Requests per minute', 'read': 'table',
             'table': {'headers': ['Rate', 'Value'], 'column': 'Value', 'rows': ['Requests per minute'],
                       'cell_part': '20, on a 60-second sliding window'}}
    entry = Entry.model_validate({**BASE, 'quotas': [quota]})
    assert entry.quotas[0].amount == 20
    assert 'amount' not in _row_payload(entry)['quotas'][0]
    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    respx.get(QUOTA['source']).respond(200, text=f'''<table>
      <tr><th>Rate</th><th>Value</th></tr>
      <tr><td>Requests per minute</td><td>20, on a {window}-second sliding window</td></tr>
    </table>''')
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is (ProbeStatus.PASS if window == 60 else ProbeStatus.STALE_IDS)
    with pytest.raises(ValueError):
        Entry.model_validate({**BASE, 'quotas': [{**quota, 'period': 'hour'}]})


@pytest.mark.parametrize('published_window', ['two', 'three'])
@respx.mock
async def test_quota_window_comes_from_the_checked_interval(published_window):
    from freetier_radar.models import _row_payload
    from freetier_radar.quotas import quota_summary, structured_quotas

    entry = Entry.model_validate({**BASE, 'quotas': [{
        **QUOTA, 'amount': None, 'amount_from_quote': True,
        'period': 'second', 'window_from_quote': True, 'rolling': True,
        'quote': 'one request every two seconds',
    }]})
    row = _row_payload(entry)
    assert not {'window', 'amount', 'period_quote', 'value_phrase'} & row['quotas'][0].keys()
    entry = Entry.model_validate(row)
    assert '1 request/rolling 2 seconds' in quota_summary(entry)
    quota = structured_quotas(entry)[0]
    assert quota['window'] == 2
    assert 'window_from_quote' not in quota

    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    respx.get(QUOTA['source']).respond(200, text=f'one request every {published_window} seconds')
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is (ProbeStatus.PASS if published_window == 'two' else ProbeStatus.STALE_IDS)


@pytest.mark.parametrize(('overrides', 'expected'), [
    ({'window': 4}, 'does not match'),
    ({'period': 'hour'}, 'positive whole interval'),
    ({'period_quote': '2 to 4 seconds'}, 'positive whole interval'),
    ({'period_quote': '0 seconds'}, 'positive whole interval'),
    ({'period_quote': ''}, 'positive whole interval'),
    ({'period_quote': '1 second'}, 'must occur in the quota quote'),
])
def test_derived_quota_rejects_unreliable_interval_evidence(overrides, expected):
    from freetier_radar.quotas import UsageQuota

    quota = {**QUOTA, 'amount': 4, 'period': 'second', 'window_from_quote': True,
             'quote': '4 requests every 2 seconds', 'value_phrase': '4 requests',
             'period_quote': '2 seconds'}
    with pytest.raises(ValueError, match=expected):
        UsageQuota.model_validate({**quota, **overrides})


@pytest.mark.parametrize('changed', [None, 0, 1, 2])
@respx.mock
async def test_concurrency_counts_follow_the_http_source(changed):
    # https://simplellm.eu/docs/limits.md and https://iteracompute.com/free/,
    # checked 2026-11-10. Cline limits sessions in its Cloud agents guide
    # https://docs.cline.bot/usage/cloud-agents, checked 2026-11-24.
    period = 'Monthly tokens and concurrency are shared across account keys.'
    cases = [
        ('Only one free-model request may run at a time per account.', 'requests', 1, 'one', 'two'),
        ('Free, Starter and Pro each allow one queued or running request per account.', 'requests', 1, 'one', 'two'),
        ('You can have up to 10 cloud agent sessions running at once', 'sessions', 10, '10', '9'),
    ]
    quotas, published = [], [period]
    for i, (quote, unit, amount, old, new) in enumerate(cases):
        quotas.append({**QUOTA, 'amount': amount, 'unit': unit, 'period': 'concurrent', 'scope': 'account',
                       'quote': quote, 'value_phrase': quote, 'period_quote': period if unit == 'requests' else ''})
        published.append(quote.replace(old, new) if i == changed else quote)
    entry = Entry.model_validate({**BASE, 'quotas': quotas})
    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    source = respx.get(QUOTA['source']).respond(200, text=' '.join(published))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is (ProbeStatus.PASS if changed is None else ProbeStatus.STALE_IDS)
    for i in range(len(cases)):
        assert (f'quotas[{i}]' in result.detail) == (i == changed)
    assert source.call_count == 1


@respx.mock
async def test_short_request_allowance_comes_from_the_published_count():
    quote = 'The website and public trial key share three short requests.'
    quota = {**QUOTA, 'amount': None, 'amount_from_quote': True, 'period': None,
             'quote': quote, 'value_phrase': 'three short requests', 'reviewed_on': utc_today()}
    entry = Entry.model_validate({**BASE, 'quotas': [quota]})
    assert entry.quotas[0].amount == 3
    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    respx.get(QUOTA['source']).respond(200, text=quote.replace('three', 'two'))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS and 'quotas[0]' in result.detail


def test_spelled_count_does_not_cross_an_unrelated_model_description():
    from freetier_radar.quotas import UsageQuota
    with pytest.raises(ValueError, match='not a number'):
        UsageQuota.model_validate({**QUOTA, 'amount': 1,
                                  'quote': 'One model supports free requests per hour.'})


@pytest.mark.parametrize('changed', [False, True])
@respx.mock
async def test_indonesian_daily_and_minute_quotas_use_the_http_source(changed):
    entry = Entry.model_validate({**BASE, 'quotas': [
        {**QUOTA, 'amount': 50, 'period': 'day', 'quote': '50 request/hari per akun'},
        {**QUOTA, 'amount': 5, 'period': 'minute', 'quote': '5 req/menit'},
    ]})
    respx.get(BASE['probe']['endpoint']).respond(200, text='Recurring free quota for chat')
    respx.get(QUOTA['source']).respond(200, text=(
        '40 request/hari per akun; 5 req/menit' if changed else
        '50 request/hari per akun; 5 req/menit'))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is (ProbeStatus.STALE_IDS if changed else ProbeStatus.PASS)


@pytest.mark.parametrize('period,quote', [('day', '50 request/menit'),
                                         ('minute', '50 request/hari'),
                                         ('day', '50 request/harimau'),
                                         ('minute', '50 request/menitkan')])
def test_indonesian_period_words_do_not_match_the_wrong_window(period, quote):
    from freetier_radar.quotas import UsageQuota
    with pytest.raises(ValueError, match='unit and period need evidence'):
        UsageQuota.model_validate({**QUOTA, 'amount': 50, 'period': period, 'quote': quote})


@pytest.fixture(scope='module')
def trae_script_entry(registry_entry):
    original = registry_entry('trae')
    return original.model_copy(update={'quotas': original.quotas[1:], 'data_use': None, 'border': None})


@pytest.mark.parametrize(('change', 'changed'), [
    ('current', False), ('paid-only-changed', False), ('formatted', False),
    ('advanced-only-on-paid', True),
    ('completion', True), ('tasks', True), ('price', True),
    ('duplicate', True), ('missing-free', True), ('boolean', True),
    ('missing-script', True), ('duplicate-script', True), ('invalid-json', True),
    ('duplicate-price', True),
    ('inert-script', True), ('inert-copy', False),
    ('expired-review', True),
])
@respx.mock
async def test_trae_free_quota_stays_bound_to_its_zero_price_sku(trae_script_entry, change, changed):
    # TRAE serves these same Free-SKU values in regional page variants whose
    # numeric comparison is not rendered (https://www.trae.ai/pricing, 2026-11-01).
    entry = trae_script_entry.model_copy(deep=True)
    free = {'display_price': '$0', 'id': '1', 'name': 'Free', 'product_extra': {'subscription_extra': {
        'quota': {'advanced_model_request_limit': 1000, 'auto_completion_limit': 5000,
                  'solo_agent_parallel_limit': 2}}}}
    paid = {'display_price': '$20', 'id': '2', 'name': 'ProMonthly', 'product_extra': {'subscription_extra': {
        'quota': {'auto_completion_limit': 5000, 'solo_agent_parallel_limit': 2}}}}
    quota = free['product_extra']['subscription_extra']['quota']
    if change == 'advanced-only-on-paid':
        paid['product_extra']['subscription_extra']['quota']['advanced_model_request_limit'] = quota.pop('advanced_model_request_limit')
    if change == 'completion': quota['auto_completion_limit'] = 4000
    if change == 'tasks': quota['solo_agent_parallel_limit'] = 1
    if change == 'boolean': quota['solo_agent_parallel_limit'] = True
    if change == 'price': free['display_price'] = '$5'
    if change == 'paid-only-changed': paid['product_extra']['subscription_extra']['quota'] = {'auto_completion_limit': -1, 'solo_agent_parallel_limit': 20}
    products = [free, paid]
    if change == 'duplicate': products.append(free)
    if change == 'missing-free': products = [paid]
    payload = json.dumps({'loaderData': {'__header-footer-layout/pricing/page': {'productList': {'products': products}}}},
                         separators=(',', ': ' if change == 'formatted' else ':'))
    if change == 'invalid-json': payload = '{'
    if change == 'duplicate-price':
        payload = payload.replace('"display_price":"$0"', '"display_price":"$5","display_price":"$0"')
    script = '<script type="application/json" id="__MODERN_ROUTER_DATA__">' + payload + '</script>'
    if change == 'missing-script': script = ''
    if change == 'duplicate-script': script += script
    if change == 'inert-script': script = '<template>' + script + '</template>'
    if change == 'inert-copy': script += '<template>' + script + '</template>'
    page = '<p>Free $0 Start for free Auto mode only Limited usage Limited Autocomplete</p>' + script
    respx.get(entry.probe.endpoint).respond(200, text=page)
    # Check the saved source fixture at its review date; calendar expiry is a
    # separate HTTP control, so later runs still exercise SKU/price changes.
    review_day = max(q.reviewed_on for q in entry.quotas)
    probe_day = review_day + timedelta(days=7 if change == 'expired-review' else 0)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0, today=probe_day)
    assert result.status is (ProbeStatus.STALE_IDS if changed else ProbeStatus.PASS), result.detail
    if change == 'expired-review':
        assert 'fresh dated review' in result.detail
    if change in ('advanced-only-on-paid', 'formatted'):
        from freetier_radar.quotes import check_entries
        from freetier_radar.scout import probe_check_sync
        with httpx.Client() as client:
            assert bool(probe_check_sync(entry, client, today=probe_day)) == changed
        async with httpx.AsyncClient() as client:
            missing, unread = await check_entries([entry], client, today=probe_day)
        assert not unread
        assert [m.quote for m in missing] == (['"advanced_model_request_limit":1000'] if changed else [])


def test_script_quota_requires_a_review_and_its_explicit_reader():
    from freetier_radar.quotas import UsageQuota
    from pydantic import ValidationError
    q = {**QUOTA, 'read': 'script-field', 'script_field': {
        'script_id': 'plans', 'collection': 'products', 'where': {'name': 'Free'}, 'field': 'cap'}}
    with pytest.raises(ValidationError, match='dated unit/period review'):
        UsageQuota.model_validate(q)
    q['reviewed_on'] = '2026-11-01'
    assert UsageQuota.model_validate(q).read == 'script-field'
    q['read'] = 'page'
    with pytest.raises(ValidationError, match='requires read=script-field'):
        UsageQuota.model_validate(q)


@respx.mock
async def test_json_quota_unit_and_period_review_expires_after_a_week():
    from datetime import date
    from freetier_radar.quotas import quota_moved
    q = {**QUOTA, 'read': 'script-field', 'reviewed_on': '2026-11-01', 'script_field': {
        'script_id': 'plans', 'collection': 'products', 'where': {'name': 'Free'}, 'field': 'cap'}}
    body = '<p>200 requests per hour per IP</p><script type="application/json" id="plans">{"products":[{"name":"Free","cap":200}]}</script>'
    entry = Entry.model_validate({**BASE, 'quotas': [q]})
    respx.get(q['source']).respond(200, text=body)
    async with httpx.AsyncClient() as client:
        assert await quota_moved(client, entry, None, 1, 0, date(2026, 11, 7)) == []
        assert 'fresh dated review' in ' '.join(await quota_moved(client, entry, None, 1, 0, date(2026, 11, 8)))


@pytest.mark.parametrize(('free_cli', 'free_ide', 'paid_cli', 'changed'), [
    (3, 3, 5, False),
    (4, 3, 5, True),
    (3, 4, 9, False),
])
@respx.mock
async def test_review_quota_tracks_the_free_cli_cell_at_http_boundary(free_cli, free_ide, paid_cli, changed):
    # CodeRabbit's Free CLI and IDE allowances are distinct cells (2026-10-31):
    # https://docs.coderabbit.ai/management/plans
    q = {**QUOTA, 'amount': 3, 'unit': 'reviews', 'scope': 'person', 'rolling': True,
         'read': 'table', 'quote': 'Reviews per developer per hour',
         'table': {'headers': ['Plan', 'PR', 'IDE', 'CLI'], 'column': 'CLI', 'rows': ['Free']}}
    e = Entry.model_validate({**BASE, 'quotas': [q]})
    respx.get(e.probe.endpoint).respond(200, text='Recurring free quota for chat')
    body = ('<h2>Reviews per developer per hour</h2>'
            '<table><tr><th>Plan</th><th>PR</th><th>IDE</th><th>CLI</th></tr>'
            f'<tr><td>Free</td><td>1</td><td>{free_ide}</td><td>{free_cli}</td></tr>'
            f'<tr><td>Paid</td><td>5</td><td>5</td><td>{paid_cli}</td></tr></table>')
    respx.get(q['source']).respond(200, text=body)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, e, attempts=1, backoff=0)
    assert result.status is (ProbeStatus.STALE_IDS if changed else ProbeStatus.PASS)


@pytest.mark.parametrize('table', [
    '<table><tr><th>MODEL ID</th><th>RPM</th></tr><tr><td>coding-model</td><td>30</td></tr></table>',
    '\n| MODEL ID | RPM |\n|---|---|\n| coding-model | 30 |\n',
])
@respx.mock
async def test_an_inert_table_cannot_confirm_a_current_quota(table):
    q = {**QUOTA, 'amount': 30, 'period': 'minute', 'read': 'table', 'quote': 'Free Plan Limits',
         'table': {'headers': ['MODEL ID', 'RPM'], 'column': 'RPM', 'rows': ['coding-model']}}
    e = Entry.model_validate({**BASE, 'quotas': [q]})
    respx.get(e.probe.endpoint).respond(200, text='Recurring free quota for chat')
    respx.get(q['source']).respond(200, text='<p>Free Plan Limits</p><template>' + table + '</template>')
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, e, attempts=1, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert 'quota table coding-model' in result.detail


@respx.mock
async def test_an_unreadable_table_does_not_hide_a_separate_valid_quota_table():
    q = {**QUOTA, 'amount': 30, 'period': 'minute', 'read': 'table', 'quote': 'Free Plan Limits',
         'table': {'headers': ['MODEL ID', 'RPM'], 'column': 'RPM', 'rows': ['coding-model']}}
    entry = Entry.model_validate({**BASE, 'quotas': [q]})
    body = ('<p>Free Plan Limits</p><table><tr><th colspan>Unrelated</th></tr></table>'
            '<table><tr><th colspan="2">Current rates</th></tr>'
            '<tr><th>MODEL ID</th><th>RPM</th></tr>'
            '<tr><th scope="colgroup" colspan="2">Chat</th></tr>'
            '<tr><td>coding-model</td><td>30</td></tr></table>')
    respx.get(entry.probe.endpoint).respond(200, text='Recurring free quota for chat')
    respx.get(q['source']).respond(200, text=body)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is ProbeStatus.PASS


@respx.mock
async def test_table_cannot_relabel_an_earlier_paid_value_as_free():
    binding = {'headers': ['Model', 'Free', 'Paid'], 'column': 'Free', 'rows': ['chat']}
    q = {**QUOTA, 'quote': '200 requests per hour', 'read': 'table', 'table': binding}
    entry = Entry.model_validate({**BASE, 'quotas': [q]})
    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    respx.get(q['source']).respond(200, html=(
        '<p>200 requests per hour</p><table><tr><th>Model</th><th>Paid</th><th>Free</th></tr>'
        '<tr><td>chat</td><td>200</td><td>10</td></tr>'
        '<tr><th>Model</th><th>Free</th><th>Paid</th></tr></table>'))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS and 'quota table' in result.detail


@pytest.mark.parametrize('span', ['0', '-1', 'not-a-number', '1000000000'])
@respx.mock
async def test_invalid_table_spans_cannot_shift_the_bound_quota_columns(span):
    q = {**QUOTA, 'amount': 30, 'period': 'minute', 'read': 'table', 'quote': 'Free Plan Limits',
         'table': {'headers': ['MODEL ID', 'RPM'], 'column': 'RPM', 'rows': ['coding-model']}}
    entry = Entry.model_validate({**BASE, 'quotas': [q]})
    body = ('<p>Free Plan Limits</p><table><tr>'
            f'<th colspan="{span}">Different plan</th><th>MODEL ID</th><th>RPM</th></tr>'
            '<tr><td>coding-model</td><td>30</td></tr></table>')
    respx.get(entry.probe.endpoint).respond(200, text='Recurring free quota for chat')
    respx.get(q['source']).respond(200, text=body)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, entry, attempts=1, backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert 'quota table coding-model' in result.detail


@pytest.mark.parametrize('changed', [False, True])
@respx.mock
async def test_requests_per_second_table_tracks_the_exact_http_cell(changed):
    q = {**QUOTA, 'amount': 2, 'period': 'second', 'read': 'table', 'quote': 'Free Plan Limits',
         'table': {'headers': ['Model', 'RPS'], 'column': 'RPS', 'rows': ['coding-model']}}
    e = Entry.model_validate({**BASE, 'quotas': [q]})
    respx.get(e.probe.endpoint).respond(200, text='Recurring free quota for chat')
    source = respx.get(q['source']).respond(200, text=(
        '<p>Free Plan Limits</p><table><tr><th>Model</th><th>RPS</th></tr>'
        f'<tr><td>coding-model</td><td>{1 if changed else 2}</td></tr>'
        '<tr><td>paid-model</td><td>2</td></tr></table>'))
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, e, attempts=1, backoff=0)
    assert result.status is (ProbeStatus.STALE_IDS if changed else ProbeStatus.PASS)
    assert source.call_count == 1


@pytest.mark.parametrize('change', [{'unit': 'tokens'}, {'period': 'minute'}, {'window': 2}])
def test_requests_per_second_header_cannot_bind_a_different_unit_or_window(change):
    from freetier_radar.quotas import UsageQuota
    with pytest.raises(ValueError, match='must match the table column'):
        UsageQuota.model_validate({**QUOTA, 'amount': 2, 'period': 'second', 'read': 'table',
                                  'quote': 'Free Plan Limits, 2 seconds', **change,
                                  'table': {'headers': ['Model', 'RPS'], 'column': 'RPS',
                                            'rows': ['coding-model']}})


def test_single_review_quote_keeps_its_unit_and_amount():
    from freetier_radar.quotas import UsageQuota
    quota = UsageQuota.model_validate({**QUOTA, 'amount': 1, 'unit': 'reviews', 'scope': 'person',
                                      'quote': 'One review per developer per hour',
                                      'value_phrase': 'One review per developer per hour'})
    assert quota.amount == 1
    assert quota_text(quota) == '1 review/hour per person'


def test_conflicting_published_ceilings_are_distinct_from_an_unpublished_allowance():
    from freetier_radar.quotas import UsageQuota
    quota = UsageQuota.model_validate({**QUOTA, 'amount': None, 'period': 'concurrent',
                                      'state': 'disputed', 'scope': 'key', 'reviewed_on': '2026-10-28'})
    text = quota_text(quota)
    assert text == 'Concurrent requests per key (published sources disagree)'

@pytest.mark.parametrize('phrase', ['günde 500.000 token', 'günde 500 bin token'])
@pytest.mark.parametrize('changed', [False, True])
@respx.mock
async def test_turkish_thousand_quota_from_http_table(phrase, changed):
    q={**QUOTA,'amount':500_000,'unit':'tokens','period':'day','scope':'account-model',
       'read':'table','quote':'Daily free model allowance',
       'table':{'headers':['Model','Daily tokens'],'column':'Daily tokens','rows':['coding-model']}}
    e=Entry.model_validate({**BASE,'quotas':[q]})
    respx.get(e.probe.endpoint).respond(200,text='Recurring free quota for chat')
    cell=phrase.replace('500','400') if changed else phrase
    body=('<p>Daily free model allowance</p><table><tr><th>Model</th><th>Daily tokens</th></tr>'
          f'<tr><td>coding-model</td><td>{cell}</td></tr></table>')
    respx.get(q['source']).respond(200,text=body)
    async with httpx.AsyncClient() as client:
        result=await probe_entry(client,e,attempts=1,backoff=0)
    assert result.status is (ProbeStatus.STALE_IDS if changed else ProbeStatus.PASS)

@pytest.mark.parametrize(('phrase','amount'), [
    ('Her hesap için günde 500.000 token',500_000),
    ('Kişi başı günlük 1.500.000 token',1_500_000),
    ('kişi başı günde 500 bin token',500_000),
    ('günde 1.5 bin token',1_500),
])
def test_turkish_thousand_quote_keeps_its_numeric_amount(phrase, amount):
    from freetier_radar.quotas import UsageQuota
    q=UsageQuota.model_validate({**QUOTA,'amount':amount,'unit':'tokens','period':'day',
                                'quote':phrase,'value_phrase':phrase})
    assert q.amount==amount

@pytest.mark.parametrize(('phrase','amount'), [
    ('günde 500.000 token',500),
    ('500 billion tokens per day',500_000),
    ('500.000 tokens per day',500_000),
    ('günde 0.001 tokens',1),
])
def test_turkish_scaling_does_not_reinterpret_other_numbers(phrase, amount):
    from pydantic import ValidationError
    from freetier_radar.quotas import UsageQuota
    with pytest.raises(ValidationError):
        UsageQuota.model_validate({**QUOTA,'amount':amount,'unit':'tokens','period':'day',
                                   'quote':phrase,'value_phrase':phrase})

def test_turkish_context_preserves_fractional_prices():
    from freetier_radar.quotas import UsageQuota
    q=UsageQuota.model_validate({**QUOTA,'amount':0.001,'unit':'USD','period':'day',
                                'quote':'günde $0.001','value_phrase':'günde $0.001'})
    assert q.amount==0.001

@pytest.mark.parametrize(('phrase','amount','scope'), [
    ('Her hesap günde 5 milyon token', 5_000_000, 'account'),
    ('kişi başı günde 10 milyon token', 10_000_000, 'person'),
])
@pytest.mark.parametrize('changed', [False, True])
@respx.mock
async def test_turkish_million_daily_tokens_bind_to_current_http_source(phrase, amount, scope, changed):
    # LLMTR's free MiniMax/Vast pages publish Turkish numeric caps (2026-10-22):
    # https://llmtr.com/models/minimax/minimax-m3.1-flash-free
    q={**QUOTA,'amount':amount,'unit':'tokens','period':'day','scope':scope,
       'quote':phrase,'value_phrase':phrase}
    e=Entry.model_validate({**BASE,'quotas':[q]})
    respx.get(e.probe.endpoint).respond(200,text='Recurring free quota for chat')
    body=phrase.replace(str(amount//1_000_000), '4') if changed else phrase
    respx.get(q['source']).respond(200,text=body)
    async with httpx.AsyncClient() as client:
        result=await probe_entry(client,e,attempts=1,backoff=0)
    assert result.status is (ProbeStatus.STALE_IDS if changed else ProbeStatus.PASS)
    if scope=='person':
        assert 'per person' in quota_text(e.quotas[0])
        assert 'per account' not in quota_text(e.quotas[0])

@respx.mock
async def test_a_live_offer_does_not_hide_a_changed_numeric_quota():
    e=Entry.model_validate({**BASE,'quotas':[QUOTA]})
    respx.get(e.probe.endpoint).respond(200,text='Recurring free quota for chat')
    respx.get(QUOTA['source']).respond(200,text='100 requests per hour per IP')
    async with httpx.AsyncClient() as client:
        result=await probe_entry(client,e,attempts=1,backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert 'quota' in result.detail and 'no longer' in result.detail

@pytest.mark.parametrize('change', [
    {'amount':True}, {'amount':float('nan')}, {'amount':300}, {'unit':'tokens'},
    {'period':'month'}, {'window':7}, {'read':'constant','constant':'x;alert(1)'},
    {'amount':None}, {'source':'file:///tmp/limits'},
])
def test_unbound_or_invalid_numeric_claims_are_refused(change):
    from pydantic import ValidationError
    from freetier_radar.quotas import UsageQuota
    with pytest.raises(ValidationError):
        UsageQuota.model_validate({**QUOTA,**change})

@respx.mock
async def test_unreadable_quota_is_a_review_note_without_archiving_the_live_offer():
    e=Entry.model_validate({**BASE,'quotas':[QUOTA]})
    respx.get(e.probe.endpoint).respond(200,text='Recurring free quota for chat')
    respx.get(QUOTA['source']).respond(503)
    async with httpx.AsyncClient() as client:
        result=await probe_entry(client,e,attempts=1,backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert 'could not be checked' in result.detail and '503' in result.detail

@respx.mock
async def test_another_models_old_cap_cannot_confirm_the_affected_model():
    e=Entry.model_validate({**BASE,
       'models':[{'family':'qwen3-coder'},{'family':'phi-4'}],
       'api':{'base_url':'https://api.vendor.example/v1','model_ids':['qwen/qwen3-coder:free','microsoft/phi-4:free']},
       'probe':{'type':'api-models','endpoint':'https://api.vendor.example/v1/models','require_zero_price':True},
       'quotas':[{**QUOTA,'source':'https://api.vendor.example/v1/models','scope':'account-model',
                  'read':'catalog','model_ids':['qwen/qwen3-coder:free']}]})
    respx.get(e.probe.endpoint).respond(200,json={'data':[
        {'id':'qwen/qwen3-coder:free','pricing':{'prompt':'0','completion':'0'},'description':'100 requests per hour per IP'},
        {'id':'microsoft/phi-4:free','pricing':{'prompt':'0','completion':'0'},'description':QUOTA['quote']}]})
    async with httpx.AsyncClient() as client:
        result=await probe_entry(client,e,attempts=1,backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert 'qwen/qwen3-coder:free: quota quote no longer' in result.detail


def test_a_changed_constant_is_detected_even_beside_an_old_quote():
    from freetier_radar.quotas import UsageQuota,quota_changes
    q=UsageQuota.model_validate({**QUOTA,'amount':20,'period':'minute','read':'constant',
                                'constant':'FREE_MODEL_RATE_LIMIT_RPM',
                                'quote':'Free models allow 20 requests per minute.'})
    notes=quota_changes('<p>Free models allow 20 requests per minute.</p><script>const FREE_MODEL_RATE_LIMIT_RPM=10;</script>',q)
    assert len(notes)==1 and '=10 (recorded 20)' in notes[0]

@respx.mock
async def test_an_unpublished_amount_expires_for_review_without_becoming_zero():
    from datetime import date
    from freetier_radar.quotas import UNKNOWN_RECHECK_DAYS,quota_summary
    q={**QUOTA,'amount':None,'quote':'Daily allowance shown in your dashboard',
       'period':'day','reviewed_on':'2026-10-01'}
    e=Entry.model_validate({**BASE,'quotas':[q]})
    respx.get(e.probe.endpoint).respond(200,text='Recurring free quota for chat')
    respx.get(q['source']).respond(200,text=q['quote'])
    async with httpx.AsyncClient() as client:
        fresh=await probe_entry(client,e,attempts=1,backoff=0,today=date(2026,10,1))
        due=await probe_entry(client,e,attempts=1,backoff=0,today=date(2026,10,1+UNKNOWN_RECHECK_DAYS))
        future=await probe_entry(client,e,attempts=1,backoff=0,today=date(2026,9,30))
    assert fresh.status is ProbeStatus.PASS
    assert due.status is ProbeStatus.STALE_IDS and 'fresh dated review' in due.detail
    assert future.status is ProbeStatus.STALE_IDS and 'fresh dated review' in future.detail
    assert 'amount not published' in quota_summary(e) and '0 requests' not in quota_summary(e)


def test_unpublished_windows_share_one_review_only_within_the_same_plan(tmp_path):
    from freetier_radar.models import load_registry, save_registry

    common = dict(source=QUOTA['source'], scope='account', unit='usage', reviewed_on='2026-10-01',
                  quote='Daily and weekly allowances')
    quotas = [dict(common, period=p) for p in ('day', 'week')]
    quotas.append(dict(common, period='day', label='Separate plan'))
    entry = Entry.model_validate({**BASE, 'quotas': quotas})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    assert load_registry(path) == [entry]
    path.write_text(path.read_text().replace('2026-10-01', '2026-10-02', 1))
    updated, = load_registry(path)
    assert [q.reviewed_on.day for q in updated.quotas] == [2, 2, 1]


def test_shared_short_paragraph_is_shown_once_in_the_existing_fold():
    from freetier_radar.render import _site_fold
    lead='200 requests/hour per IP'
    rest='Only free routes are available anonymously. '*12
    folded=_site_fold(lead+'\n\n'+rest)
    assert folded['teaser']==lead+' …'
    assert folded['text']==rest and lead not in folded['text']


def test_a_multi_number_quote_cannot_assign_a_daily_cap_to_a_minute():
    from pydantic import ValidationError
    from freetier_radar.quotas import UsageQuota
    q={'amount':100,'unit':'requests','period':'minute','scope':'account',
       'source':'https://vendor.example/limits',
       'quote':'5 requests per minute, 100 requests per day, and 1 million tokens per day'}
    with pytest.raises(ValidationError):
        UsageQuota.model_validate(q)
    with pytest.raises(ValidationError):
        UsageQuota.model_validate({**q,'value_phrase':'100 requests per day'})
    assert UsageQuota.model_validate({**q,'period':'day','value_phrase':'100 requests per day'}).amount==100


def test_machine_json_keeps_an_unpublished_amount_explicitly_null():
    from datetime import date
    from freetier_radar.render import build_index
    e=Entry.model_validate({**BASE,'quotas':[{**QUOTA,'amount':None,
        'quote':'Daily allowance shown in your dashboard','period':'day','reviewed_on':'2026-10-01'}]})
    row=build_index([e],date(2026,10,6))['entries'][0]
    assert 'amount' in row['quotas'][0] and row['quotas'][0]['amount'] is None


def test_a_hidden_allowance_does_not_invent_a_renewal_period():
    from freetier_radar.quotas import UsageQuota
    q=UsageQuota.model_validate({**QUOTA,'amount':None,'unit':'usage','period':None,
        'scope':'account','quote':'Limited Agent requests','reviewed_on':'2026-10-06'})
    text=quota_text(q)
    assert 'amount not published' in text and 'day' not in text and 'month' not in text
    assert 'period not published' in text


def test_concurrent_work_is_not_a_recurring_request_budget():
    from freetier_radar.quotas import UsageQuota
    q=UsageQuota.model_validate({**QUOTA,'amount':3,'unit':'tasks','period':'concurrent',
        'scope':'account','quote':'3 concurrent tasks'})
    assert quota_text(q)=='3 tasks at once per account'


@pytest.mark.parametrize('reset', ['Unused allowance does not carry over.', 'Unused allowance does not carry over'])
@pytest.mark.parametrize('model_bound', [False, True])
def test_model_scope_precedes_the_separate_reset_sentence(reset, model_bound):
    from freetier_radar.quotas import quota_summary
    quota = {**QUOTA, 'reset': reset, 'quote': QUOTA['quote'] + '. ' + reset}
    if model_bound:
        quota['model_ids'] = ['coding-model']
    entry = Entry.model_validate({**BASE, 'quotas': [quota],
        'api': {'base_url': 'https://api.vendor.example/v1', 'model_ids': ['coding-model']}})
    expected = '200 requests/hour per IP' + ('; for `coding-model`' if model_bound else '')
    assert quota_summary(entry) == expected + '. ' + reset
    assert entry.quotas[0].reset == reset


def test_explicit_unmetered_usage_stays_distinct_from_an_unpublished_amount():
    from freetier_radar.quotas import UsageQuota
    q=UsageQuota.model_validate({**QUOTA,'amount':None,'unit':'completions','period':None,
        'scope':'account','state':'unmetered','quote':'Unlimited Tab completions',
        'reviewed_on':'2026-10-06'})
    assert 'Unmetered completions' in quota_text(q) and 'not published' not in quota_text(q)


@respx.mock
@pytest.mark.parametrize('changed', ['cell', 'column', 'plan'])
async def test_free_table_limits_bind_the_plan_model_and_column_at_http_boundary(changed):
    q={**QUOTA,'amount':30,'period':'minute','read':'table','quote':'Free Plan Limits',
       'table':{'headers':['MODEL ID','RPM','RPD'],'column':'RPM','rows':['coding-model'],
                'active_tab':'Free Plan Limits','active_class':'selected'}}
    e=Entry.model_validate({**BASE,'quotas':[q]})
    headers=['MODEL ID','RPM','RPD'] if changed!='column' else ['MODEL ID','RPD','RPM']
    active='Free Plan Limits' if changed!='plan' else 'Paid Plan Limits'
    cells=['coding-model','30','100'] if changed!='cell' else ['coding-model','10','100']
    body='<table><thead><tr><th><button class="selected">'+active+'</button><button>Free Plan Limits</button></th></tr><tr>'
    body+=''.join('<th>'+h+'</th>' for h in headers)+'</tr></thead></table><table><tbody><tr>'
    body+=''.join('<td>'+v+'</td>' for v in cells)+'</tr><tr><td>other-model</td><td>30</td><td>100</td></tr></tbody></table>'
    respx.get(e.probe.endpoint).respond(200,text=BASE['probe']['keywords'][0])
    respx.get(q['source']).respond(200,text=body)
    async with httpx.AsyncClient() as client:
        result=await probe_entry(client,e,attempts=1,backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert 'table' in result.detail


@respx.mock
async def test_a_current_document_release_overrides_a_still_readable_old_allowance():
    from freetier_radar.quotes import check_entries
    q={**QUOTA,'source':'https://vendor.example/index',
       'follow':{'field':'Data.TargetPrefix','suffix':'/limits.md'}}
    e=Entry.model_validate({**BASE,'quotas':[q]})
    respx.get(e.probe.endpoint).respond(200,text=BASE['probe']['keywords'][0])
    respx.get(q['source']).respond(200,json={'Data':{'TargetPrefix':'https://vendor.example/new'}})
    respx.get('https://vendor.example/old/limits.md').respond(200,text=q['quote'])
    respx.get('https://vendor.example/new/limits.md').respond(200,text='100 requests per hour per IP')
    async with httpx.AsyncClient() as client:
        result=await probe_entry(client,e,attempts=1,backoff=0,today=e.last_verified)
        missing,_=await check_entries([e],client,today=e.last_verified)
    assert result.status is ProbeStatus.STALE_IDS
    assert any(m.field=='quotas[0].quote' for m in missing)


@respx.mock
async def test_catalog_rates_cannot_borrow_a_paid_tier_or_another_models_cap():
    q={**QUOTA,'amount':5,'period':'minute','read':'catalog-field','model_ids':['coding-model'],
       'quote':'"L0"','catalog_field':{'collection':'tiers','where':{'tier_id':'L0'},'field':'rpm'}}
    e=Entry.model_validate({**BASE,'probe':{**BASE['probe'],'catalog':q['source']},
                            'api':{'model_ids':['coding-model']},'quotas':[q]})
    respx.get(e.probe.endpoint).respond(200,text=BASE['probe']['keywords'][0])
    catalog=respx.get(q['source']).respond(200,json={'data':[
        {'id':'coding-model','tiers':[{'tier_id':'L0','rpm':0},{'tier_id':'L1','rpm':5}]},
        {'id':'other-model','tiers':[{'tier_id':'L0','rpm':5}]}]})
    async with httpx.AsyncClient() as client:
        result=await probe_entry(client,e,attempts=1,backoff=0)
    assert result.status is ProbeStatus.STALE_IDS
    assert 'coding-model' in result.detail and 'rpm' in result.detail
    assert catalog.call_count == 1


def test_ended_model_quota_retains_evidence_without_advertising_current_allowance(tmp_path):
    from freetier_radar.models import load_registry, save_registry
    from freetier_radar.yaml_data import load_yaml
    from freetier_radar.quotas import structured_quotas
    e=Entry.model_validate({**BASE,'api':{'base_url':'https://api.vendor.example/v1',
        'model_ids':['continuing-model'],'ignored_ids':['ended-model'],
        'model_access':{'ended-model':{'source':QUOTA['source'],'until':'2026-10-01T23:59:00Z'}}},
        'probe':{'type':'api-models','endpoint':QUOTA['source'],'require_zero_price':True},
        'quotas':[{**QUOTA,'read':'catalog','model_ids':['ended-model']}]})
    assert e.quotas[0].model_ids==['ended-model']
    assert structured_quotas(e)==[]
    path = tmp_path / 'registry.yaml'
    save_registry(path, [e])
    assert 'source' not in load_yaml(path.read_text())['entries'][0]['quotas'][0]
    assert load_registry(path) == [e]


def test_request_tier_keeps_the_payment_threshold_separate_from_both_caps(tmp_path):
    from freetier_radar.models import load_registry, save_registry

    tier = {**QUOTA, 'quote': '"min_paid_usd":5,"rpm":20,"rpd":800}',
            'condition': '$5 lifetime spend', 'condition_quote': '"min_paid_usd":5,',
            'amount': 20, 'period': 'minute', 'value_phrase': '"rpm":20'}
    with pytest.raises(ValueError, match='condition'):
        Entry.model_validate({**BASE, 'quotas': [{**tier, 'condition': '$20 lifetime spend'}]})
    day = {**tier, 'period': 'day', 'amount': 800, 'value_phrase': '"rpd":800'}
    entry = Entry.model_validate({**BASE, 'quotas': [tier, day]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    saved = path.read_text()
    assert saved.count('"rpm":20') == saved.count('"rpd":800') == saved.count('"min_paid_usd":5') == 1
    assert load_registry(path) == [entry]
    path.write_text(saved.replace('"rpm":20', '"rpm":30'))
    minute, daily = load_registry(path)[0].quotas
    assert minute.amount == 30 and daily.amount == 800
    assert minute.condition == daily.condition == tier['condition']


@pytest.mark.parametrize('quote, period, amount, phrase, evidence', [
    ('Regular account 20 requests per minute 500 requests per hour 2,500 requests per day 3',
     'day', 500, '500 requests per hour', 'per day'),
    ('60 requests/minute and 1,800 requests/hour per IP address.',
     'minute', 1800, '1,800 requests/hour', 'requests/minute'),
])
def test_request_rates_reject_a_neighboring_period(quote, period, amount, phrase, evidence):
    rate = {**QUOTA, 'quote': quote, 'period': period, 'amount': amount,
            'value_phrase': phrase, 'period_quote': evidence}
    with pytest.raises(ValueError, match='rate for its period'):
        quota_text(rate)


def test_daily_requests_exclude_the_model_version(tmp_path):
    from freetier_radar.models import load_registry, save_registry

    quote = 'Manta Mini 1.0: 50 RPD'
    rate = {**QUOTA, 'period': 'day', 'quote': quote, 'value_phrase': quote}
    with pytest.raises(ValueError):
        quota_text(dict(rate, amount=1))
    with pytest.raises(ValueError, match='labeled rate'):
        quota_text(dict(rate, amount=50, period='minute', period_quote='per minute'))
    entry = Entry.model_validate({**BASE, 'quotas': [dict(rate, amount=50)]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    saved = path.read_text()
    assert 'amount:' not in saved and saved.count(quote) == 1
    path.write_text(saved.replace('50 RPD', '1,500 RPD'))
    assert load_registry(path)[0].quotas[0].amount == 1500


@pytest.mark.parametrize('quote, period, amount', [
    ('60 requests/minute and 1,800 requests/hour per IP address.', 'hour', 1800),
    ('Free without one 60 requests a minute, 400 a day', 'day', 400),
    ('60 запросов в минуту и 100 запросов в сутки', 'day', 100),
])
def test_paired_request_rates_follow_one_quote(tmp_path, quote, period, amount):
    from freetier_radar.models import load_registry, save_registry

    rate = dict(unit='requests', scope='ip', amount_from_quote=True, source=QUOTA['source'], quote=quote)
    entry = Entry.model_validate({**BASE, 'quotas': [dict(rate, period=p) for p in ('minute', period)]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    saved = path.read_text()
    assert 'value_phrase:' not in saved and saved.count('60 ') == 1
    assert load_registry(path) == [entry]
    path.write_text(saved.replace('60 ', '65 '))
    assert [q.amount for q in load_registry(path)[0].quotas] == [65, amount]
    with pytest.raises(ValueError):
        quota_text(dict(rate, period=period, quote=quote + ' and 500 requests/hour'))
    with pytest.raises(ValueError):
        quota_text(dict(rate, period='minute', quote=quote.replace('60', '-60')))


@respx.mock
async def test_labeled_requests_and_tokens_share_the_plan_but_not_the_amount(tmp_path):
    from freetier_radar.models import load_registry, save_registry

    day = Entry.model_validate(BASE).last_verified + timedelta(days=1)
    quote = '- **Free**: 12 RPM, 40,000 TPM'
    common = dict(source=QUOTA['source'], scope='unspecified', quote=quote,
                  amount_from_quote=True, period='minute', reviewed_on=day)
    quotas = [dict(common, unit=unit) for unit in ('requests', 'tokens')]
    entry = Entry.model_validate({**BASE, 'quotas': quotas})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    saved = path.read_text()
    assert saved.count(quote) == 1 and 'value_phrase:' not in saved
    assert saved.count(day.isoformat()) == 1
    path.write_text(saved.replace('40,000 TPM', '30,000 TPM'))
    entry, = load_registry(path)
    assert [q.amount for q in entry.quotas] == [12, 30000]
    with pytest.raises(ValueError):
        quota_text(dict(quotas[0], period='day'))
    with pytest.raises(ValueError):
        quota_text(dict(quotas[0], value_phrase='40,000 TPM'))

    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    limits = respx.get(QUOTA['source'])
    async with httpx.AsyncClient() as client:
        for label, status in [('Free', ProbeStatus.PASS), ('Not Free', ProbeStatus.STALE_IDS)]:
            row = quote.replace('40,000', '30,000').replace('Free', label)
            limits.respond(200, json={'info': {'description': f'{row}\n- **Paid**: 12 RPM, 30,000 TPM'}})
            result = await probe_entry(client, entry, today=day, attempts=1, backoff=0)
            assert result.status is status


@respx.mock
async def test_daily_tokens_cannot_come_from_a_neighboring_plan(tmp_path):
    from freetier_radar.models import load_registry, save_registry

    quote = '120,000 tokens a day and 30 requests a minute per account'
    common = dict(source=QUOTA['source'], scope='account', quote=quote, amount_from_quote=True)
    daily = dict(common, unit='tokens', period='day')
    minute = dict(common, unit='requests', period='minute')
    entry = Entry.model_validate({**BASE, 'quotas': [daily, minute]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    assert 'value_phrase:' not in path.read_text()
    entry, = load_registry(path)
    assert [q.amount for q in entry.quotas] == [120000, 30]
    for mismatch in (dict(daily, unit='requests'), dict(minute, period='day'),
                     dict(minute, window=2), dict(daily, scope='ip')):
        with pytest.raises(ValueError):
            quota_text(mismatch)

    respx.get(entry.probe.endpoint).respond(200, text=entry.probe.keywords[0])
    limits = respx.get(QUOTA['source'])
    async with httpx.AsyncClient() as client:
        for amount, status in [('120,000', ProbeStatus.PASS), ('90,000', ProbeStatus.STALE_IDS)]:
            limits.respond(200, text=f'Free: {quote.replace("120,000", amount)}. Other: 120,000 tokens a day.')
            result = await probe_entry(client, entry, attempts=1, backoff=0)
            assert result.status is status


def test_quota_table_follows_the_active_model_but_keeps_vendor_labels(tmp_path):
    from freetier_radar.models import load_registry, save_registry

    model = 'chat-v1'
    quota = {**QUOTA, 'read': 'table', 'model_ids': [model],
             'table': {'headers': ['Model', 'RPH'], 'column': 'RPH', 'rows': [model]}}
    other = {**quota, 'table': {**quota['table'], 'rows': ['Vendor Chat']}}
    entry = Entry.model_validate({**BASE, 'api': {'model_ids': [model]}, 'quotas': [quota, other]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    path.write_text(path.read_text().replace(model, 'chat-v2', 1))
    edited, = load_registry(path)
    assert edited.quotas[0].table.rows == edited.quotas[0].model_ids == edited.api.model_ids == ['chat-v2']
    assert edited.quotas[1].table.rows == ['Vendor Chat']


def test_quota_model_reference_tracks_the_active_api_id_only(tmp_path):
    from freetier_radar.models import load_registry, save_registry

    entry = Entry.model_validate({**BASE,
        'api': {'base_url': 'https://api.vendor.example/v1',
                'model_ids': ['active-model'], 'ignored_ids': ['ended-model'],
                'model_access': {'ended-model': {'source': QUOTA['source'], 'until': '2026-10-01'}}},
        'probe': {'type': 'api-models', 'endpoint': QUOTA['source'], 'require_zero_price': True},
        'quotas': [{**QUOTA, 'read': 'catalog', 'model_ids': [mid]}
                   for mid in ('active-model', 'ended-model')]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    path.write_text(path.read_text().replace('active-model', 'new-model', 1))
    edited, = load_registry(path)
    assert edited.api.model_ids == edited.quotas[0].model_ids == ['new-model']
    assert edited.quotas[1] == entry.quotas[1]
    assert edited.api.model_access == entry.api.model_access


@pytest.mark.parametrize('unit, source_unit, amount, period', [
    ('AnyTokens', 'anyTokens', 100000, 'day'),
    ('queries', 'queries', 100, 'month'),
])
def test_billing_quota_cannot_be_relabelled_as_model_tokens(unit, source_unit, amount, period):
    from freetier_radar.quotas import UsageQuota, quota_changes, quota_value

    phrase = f"{amount:,} {source_unit} per calendar {period}"
    quote = f"The Free plan provides Customer with up to {phrase} at no charge."
    quota = UsageQuota(amount=amount, unit=unit, period=period, scope="account",
                       source="https://vendor.example/terms", quote=quote,
                       value_phrase=phrase)
    assert not quota_changes(f"<p>{quote}</p>", quota)
    assert quota_changes(f"<p>{quote.replace(source_unit, 'tokens')}</p>", quota)
    assert unit in quota_value(quota)


def test_multiple_source_bindings_for_the_same_labeled_allowance_print_it_once():
    from freetier_radar.quotas import quota_summary
    e=Entry.model_validate({**BASE,'quotas':[
        {**QUOTA,'label':'Published model caps','scope':'account-model','model_ids':['one']},
        {**QUOTA,'label':'Published model caps','scope':'account-model','model_ids':['two']} ]})
    text=quota_summary(e)
    assert text.count('200 requests/hour')==1
    assert '`one`' in text and '`two`' in text


def test_same_label_cannot_share_different_caps_between_models():
    from freetier_radar.quotas import quota_summary
    e=Entry.model_validate({**BASE,'quotas':[
        {**QUOTA,'label':'Free models','scope':'account-model','model_ids':['one']},
        {**QUOTA,'amount':100,'quote':'100 requests per hour per account per model',
         'label':'Free models','scope':'account-model','model_ids':['two']}]})
    paragraphs=quota_summary(e).split('\n\n')
    assert len(paragraphs)==2
    assert '200 requests/hour' in paragraphs[0] and '`one`' in paragraphs[0] and '`two`' not in paragraphs[0]
    assert '100 requests/hour' in paragraphs[1] and '`two`' in paragraphs[1] and '`one`' not in paragraphs[1]


@pytest.mark.parametrize('quote, expected', [
    ('$10 signup credit', '$10 once per account'),
    ('The account starts with up to $0.04', 'Up to $0.04 once per account'),
])
def test_one_time_grant_cannot_look_like_a_recurring_allowance(quote, expected):
    grant = dict(source=QUOTA['source'], unit='USD', period='one-time', scope='account',
                 quote=quote, amount_from_quote=True)
    assert quota_text(grant) == expected
    with pytest.raises(ValueError, match='unit and period'):
        quota_text({**grant, 'period': 'day'})


@pytest.mark.parametrize('amount,unit,expected', [
    (1, 'requests', '1 request/hour per IP'),
    (2, 'requests', '2 requests/hour per IP'),
    (0.5, 'requests', '0.5 requests/hour per IP'),
    (1, 'credits', '1 credit/hour per IP'),
    (2, 'credits', '2 credits/hour per IP'),
    (1, 'input tokens', '1 input token/hour per IP'),
    (2, 'input tokens', '2 input tokens/hour per IP'),
    (1, 'one-hour sessions', '1 one-hour session per hour per IP'),
    (2, 'one-hour sessions', '2 one-hour sessions per hour per IP'),
    (1, 'Hypercredits', '1 Hypercredit/hour per IP'),
    (1, 'USD', '$1/hour per IP'),
    (1, 'CUH', '1 CUH/hour per IP'),
])
def test_quota_display_inflects_counts_without_changing_the_recorded_unit(amount, unit, expected):
    from freetier_radar.quotas import UsageQuota
    quota = UsageQuota.model_validate({**QUOTA, 'amount': amount, 'unit': unit,
                                      'quote': f'{amount} {unit} per hour per IP'})
    assert quota_text(quota) == expected
    assert quota.model_dump()['unit'] == unit


def test_singular_quota_reaches_public_surfaces_from_the_same_canonical_record():
    from datetime import date
    from freetier_radar.render import build_index, build_provider_page, build_site_context
    entry = Entry.model_validate({**BASE, 'quotas':[
        {**QUOTA, 'amount':1, 'quote':'1 request per hour per IP'}]})
    today = date(2026, 10, 5)
    index = build_index([entry], today)['entries'][0]
    assert index['quotas'][0]['unit'] == 'requests'
    site = next(row for section in build_site_context([entry], today)['sections']
                for row in section['rows'] if row['id'] == entry.id)
    for text in (index['limits'], build_provider_page(entry, [], today),
                 str(site['limits'])):
        assert '1 request/hour per IP' in text
        assert '1 requests' not in text


@respx.mock
async def test_expired_catalog_quota_is_not_reported_as_a_current_missing_claim():
    from freetier_radar.quotes import check_entries
    e=Entry.model_validate({**BASE,'api':{'base_url':'https://api.vendor.example/v1',
        'model_ids':['continuing-model'],'ignored_ids':['ended-model'],
        'model_access':{'ended-model':{'source':QUOTA['source'],'until':'2026-10-01T23:59:00Z'}}},
        'probe':{'type':'api-models','endpoint':QUOTA['source'],'require_zero_price':True},
        'quotas':[{**QUOTA,'read':'catalog','model_ids':['ended-model']}]})
    respx.get(QUOTA['source']).respond(200,json={'data':[{'id':'continuing-model'}]})
    async with httpx.AsyncClient() as client:
        missing,_=await check_entries([e],client)
    assert missing==[]
    assert e.quotas[0].model_ids==['ended-model']


def test_table_edits_follow_the_same_source_and_column(tmp_path):
    from freetier_radar.models import load_registry, save_registry

    def quota(column, source):
        return {**QUOTA, 'source': source, 'quote': 'Free requests per hour', 'read': 'table',
                'condition': 'Trial only', 'condition_quote': 'Trial only',
                'table': {'headers': ['Tier', 'Hourly', 'Daily'], 'column': column,
                          'rows': ['Below 10'], 'where': {'Tier': 'Below 10'}}}

    first = BASE['probe']['endpoint']
    entry = Entry.model_validate({**BASE, 'quotas': [
        quota('Hourly', first), quota('Daily', first), quota('Hourly', QUOTA['source']),
        quota('Hourly', first)]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    assert load_registry(path) == [entry]
    text = path.read_text().replace('Hourly', 'Per hour', 1).replace('Tier', 'Plan', 1)
    assert text.count('Trial only') == 3
    path.write_text(text.replace('Below 10', 'Below 20', 1))
    edited, = load_registry(path)
    assert edited.quotas[0].table.column == 'Per hour'
    for q in edited.quotas[:2]:
        assert q.table.headers == ['Plan', 'Per hour', 'Daily']
        assert q.table.rows == ['Below 20']
        assert q.table.where == {'Plan': 'Below 20'}
    assert edited.quotas[2] == entry.quotas[2]


def test_page_quota_source_round_trip_keeps_independent_evidence(tmp_path):
    from freetier_radar.models import load_registry, save_registry
    from freetier_radar.yaml_data import load_yaml
    condition = 'with caching enabled'
    same_page = {**QUOTA, 'source': BASE['probe']['endpoint'],
                 'condition': condition, 'condition_quote': condition,
                 'reset': 'Resets at midnight UTC.'}
    entry = Entry.model_validate({**BASE, 'models': [{'family': 'glm-5.4'}],
                                  'quotas': [same_page, {**same_page, 'scope': 'account'},
                                             {**same_page, 'source': QUOTA['source']},
                                             {**same_page, 'families': ['glm-5.4']}],
                                  'probe': {**BASE['probe'], 'keywords': [QUOTA['quote']]}})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    same, _, external, _ = load_yaml(path.read_text())['entries'][0]['quotas']
    assert 'source' not in same
    assert external['source'] == QUOTA['source']
    assert load_registry(path) == [entry]
    path.write_text(path.read_text().replace('200 requests', '300 requests', 1)
                    .replace('midnight', 'noon', 1).replace(condition, 'with caching off', 1))
    edited, = load_registry(path)
    assert edited.probe.keywords == [edited.quotas[0].quote] == ['300 requests per hour per IP']
    for q in edited.quotas[:2]:
        assert q.reset == 'Resets at noon UTC.'
        assert q.condition == q.condition_quote == 'with caching off'
    assert edited.quotas[2:] == entry.quotas[2:]


@pytest.mark.parametrize("amount, phrase", [
    (100_000_000, "每日 1 亿 Token"),
    (1_000_000_000, "每日 10 亿 Token"),
])
def test_chinese_hundred_million_token_quotas_keep_their_scale(amount, phrase):
    from freetier_radar.quotas import UsageQuota

    quota = UsageQuota(
        amount=amount, unit="tokens", period="day", scope="account",
        source="https://www.qiniu.com/ai/free-models/conatus-2026", quote=phrase)
    assert quota.amount == amount


def test_daily_rate_can_share_the_unit_of_a_paired_minute_rate():
    rate = dict(amount_from_quote=True, unit='requests', period='day', scope='account',
                source=QUOTA['source'], quote='15 requests a minute, 400 a day', value_phrase='400 a day')
    assert '400 requests/day' in quota_text(rate)
    with pytest.raises(ValueError, match='unit and period'):
        quota_text({**rate, 'quote': '15 tokens a minute, 400 a day'})


def test_amount_and_interval_follow_one_edit_in_either_order():
    from freetier_radar.models import _row_payload
    from freetier_radar.quotas import quota_summary

    for quote, unit, period, updated, expected in [
        ('Every 5 hours $2', 'USD', 'hour', 'Every 3 hours $1.50', '$1.5/3 hours'),
        ('4M tokens in any 5 hours', 'tokens', 'hour',
         '2M tokens in any 6 hours', '2,000,000 tokens/rolling 6 hours'),
        ('AI Free 3 AI Credits per 30-days', 'credits', 'day',
         'AI Free 4 AI Credits per 14-days', '4 credits/14 days'),
        ('The Free beta shows 60,000 credits / 5 hours.', 'credits', 'hour',
         'The Free beta shows 75,000 credits / 6 hours.', '75,000 credits/6 hours'),
    ]:
        row = Entry.model_validate({**BASE, 'quotas': [{
            'source': QUOTA['source'], 'scope': 'account', 'unit': unit, 'period': period,
            'quote': quote, 'amount_from_quote': True, 'window_from_quote': True,
            'rolling': 'in any' in quote,
        }]})
        saved = _row_payload(row)
        assert set(saved['quotas'][0]).isdisjoint({'amount', 'window', 'value_phrase', 'period_quote'})
        saved['quotas'][0]['quote'] = updated
        assert expected in quota_summary(Entry.model_validate(saved))


@pytest.mark.parametrize('unit, quote, changed, cap, condition, wrong', [
    ('requests', 'the $5 starter pack raises that to 50 chat calls a day',
     'the $7 starter pack raises that to 63 chat calls a day',
     63, 'After the $7 starter pack', 'After the $50 starter pack'),
    ('tokens', '任意一笔大于 100 元且已到账的充值（多笔不累计）后提升至每日 10 亿 Token',
     '任意一笔大于 120 元且已到账的充值（多笔不累计）后提升至每日 12 亿 Token',
     1_200_000_000, 'After a single settled top-up above CNY 120',
     'After a single settled top-up above CNY 1000000000'),
], ids=['starter-pack', 'single-top-up'])
def test_paid_daily_upgrade_uses_one_quote_for_price_and_cap(tmp_path, unit, quote, changed,
                                                            cap, condition, wrong):
    from freetier_radar.models import load_registry, save_registry

    raw = {'unit': unit, 'period': 'day', 'scope': 'account', 'quote': quote, 'source': QUOTA['source'],
           'amount_from_quote': True}
    entry = Entry.model_validate({**BASE, 'quotas': [raw]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    saved = path.read_text()
    assert saved.count(quote) == 1
    assert 'condition' not in saved and 'value_phrase' not in saved
    assert load_registry(path) == [entry]
    path.write_text(saved.replace(quote, changed))
    updated = load_registry(path)[0].quotas[0]
    assert (updated.amount, updated.condition) == (cap, condition)
    with pytest.raises(ValueError, match='condition'):
        Entry.model_validate({**BASE, 'quotas': [{**raw, 'condition': wrong}]})
    with pytest.raises(ValueError, match='daily upgrade'):
        Entry.model_validate({**BASE, 'quotas': [{**raw, 'window': 2}]})


@respx.mock
async def test_script_amount_tracks_the_selected_plan_not_a_matching_neighbor(tmp_path):
    from datetime import date
    from freetier_radar.models import load_registry, save_registry
    from freetier_radar.quotas import quota_moved

    quote = '"limit":200'
    quota = {**QUOTA, 'read': 'script-field', 'reviewed_on': '2026-11-01', 'quote': quote,
             'source': BASE['probe']['endpoint'],
             'script_field': {'script_id': 'plans', 'collection': 'products',
                              'where': {'name': 'Free'}, 'field': 'limit'}}
    entry = Entry.model_validate({**BASE, 'quotas': [quota],
                                  'probe': {**BASE['probe'], 'machinery_keywords': [quote]}})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    text = path.read_text()
    assert text.count('200') == 1
    path.write_text(text.replace('200', '400'))
    row, = load_registry(path)
    assert row.quotas[0].amount == 400
    assert row.probe.machinery_keywords == ['"limit":400']
    body = ('<script type="application/json" id="plans">'
            '{"products":[{"name":"Free","limit":200},{"name":"Pro","limit":400}]}</script>')
    respx.get(quota['source']).respond(200, text=body)
    async with httpx.AsyncClient() as client:
        changes = await quota_moved(client, row, None, 1, 0, date(2026, 11, 2))
    assert 'JSON plan field' in ' '.join(changes)


def test_daily_account_caps_share_one_quote_and_cannot_swap_units():
    from freetier_radar.models import _row_payload

    def quota(unit):
        return dict(amount_from_quote=True, unit=unit, period='day', scope='account',
                    quote='Per day by e-mail 12,000 tokens 25 requests', period_quote='Per day')

    row = Entry.model_validate({**BASE, 'quotas': [quota('tokens'), quota('requests')]})
    saved = _row_payload(row)
    assert all('value_phrase' not in q for q in saved['quotas'])
    assert [q.amount for q in Entry.model_validate(saved).quotas] == [12000, 25]
    for change in ({'value_phrase': '25 requests'}, {'scope': 'key'}, {'unit': 'credits'}, {'window': 2}):
        with pytest.raises(ValueError, match='quota'):
            Entry.model_validate({**BASE, 'quotas': [{**quota('tokens'), **change}]})


def test_chinese_trial_tokens_use_ten_thousands_only_with_localized_units():
    from freetier_radar.quotas import _numbers
    from freetier_radar.models import _row_payload

    trial = dict(amount_from_quote=True, unit='tokens', period='one-time', scope='account-model',
                 quote='平台赠送的 50w token 免费推理额度', period_quote='在关闭后无法重新开启')
    row = Entry.model_validate({**BASE, 'quotas': [trial]})
    assert row.quotas[0].amount == 500000
    assert 'amount' not in _row_payload(row)['quotas'][0]
    assert _numbers('75w token 免费额度') == {750000}
    assert _numbers('50w token') == _numbers('50W power') == {50}


@respx.mock
async def test_top_up_request_pair_keeps_both_limits_with_the_payment_condition(tmp_path):
    from freetier_radar.models import load_registry, save_registry
    from freetier_radar.quotas import quota_summary

    quote = 'после пополнения баланса — 15 запросов/мин и 90 запросов/сутки'
    tier = dict(quote=quote, unit='requests', scope='account', amount_from_quote=True)
    entry = Entry.model_validate({**BASE, 'quotas': [dict(tier, period=p) for p in ('minute', 'day')]})
    path = tmp_path / 'registry.yaml'
    save_registry(path, [entry])
    assert path.read_text().count(quote) == 1
    restored = load_registry(path)[0]
    assert quota_summary(restored) == '15 requests/minute; 90 requests/day per account (After a top-up)'
    with pytest.raises(ValueError, match='request tier'):
        quota_text(dict(tier, period='hour'))
    with pytest.raises(ValueError, match='condition'):
        quota_text(dict(tier, period='day', condition='No payment needed'))
    terms = respx.get(entry.probe.endpoint)
    async with httpx.AsyncClient() as client:
        for published, expected in [(quote, ProbeStatus.PASS),
                                    (quote.replace('90', '80'), ProbeStatus.STALE_IDS),
                                    (quote.split(' — ')[1], ProbeStatus.STALE_IDS)]:
            terms.respond(200, text=entry.probe.keywords[0] + ' ' + published)
            result = await probe_entry(client, restored, attempts=1)
            assert result.status is expected
    assert terms.call_count == 3
