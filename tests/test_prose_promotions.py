import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
import respx
import yaml
from pydantic import ValidationError

from freetier_radar import review
from freetier_radar.archive_review import collect
from freetier_radar.history import EventType, load_history
from freetier_radar.models import Entry, expire_entries, is_archived, load_registry, save_registry
from freetier_radar.prober import ProbeStatus, probe_entry
from freetier_radar.render import build_index, build_model_page, build_provider_page, model_pages, render_repository
from freetier_radar.scout import probe_check_sync

DAY = date(2026, 11, 9)
SOURCE = 'https://vendor.example/models'
QUOTE = 'Preview Medium is included in the Free plan. High and Max need a paid plan.'
DEADLINE = 'Preview Medium is free until December 4, 2026 at 18:00 UTC.'
END = datetime(2026, 12, 4, 18, tzinfo=timezone.utc)
REMAINING = 'The Free plan includes 50 tasks every month.'


def entry(*, steady=False, remaining=True, deadline=DEADLINE, until=None):
    access = {'source': SOURCE, 'quote': QUOTE, 'deadline_quote': deadline}
    if until is not None:
        access['until'] = until
    return Entry.model_validate({
        'id': 'tool', 'name': 'Tool', 'url': 'https://vendor.example', 'category': 'agent-cli',
        'offering': 'A coding agent with a Free plan', 'free_part': 'models',
        'models': [{'family': 'preview-medium'}, *([{'family': 'steady'}] if steady else [])],
        'model_access': {'preview-medium': access},
        'remaining_free': {'source': 'https://vendor.example/pricing', 'quote': REMAINING,
                           'free_part': 'unnamed'} if remaining else None,
        'limits': 'Shared account limits apply to the Free plan.',
        'probe': {'type': 'page-keywords', 'endpoint': SOURCE, 'keywords': [REMAINING]},
        'first_seen': DAY, 'last_verified': DAY,
    })


def test_prose_promotion_uses_the_shared_labels_and_its_own_model_page():
    row = entry(steady=True)
    page = build_provider_page(row, [], DAY)
    assert row.api is None and row.client_lane is None
    assert '2026-12-04' in page and '18:00' in page
    assert 'preview-medium' in model_pages([row], [], DAY)
    data = build_index([row], DAY)
    assert '2026-12-04' in data['entries'][0]['access_labels']['models']['preview-medium']
    assert not data['entries'][0]['access_labels']['models']['steady']


def test_early_withdrawal_keeps_the_planned_deadline_as_history():
    row = entry(remaining=False)
    gone = Entry.model_validate({**row.model_dump(exclude_none=True),
                                 'delisted': {'on': DAY, 'reason': 'the free preview ended early'}})
    for record in (row, gone):
        page = build_provider_page(record, [], DAY)
        label = 'until' if record is row else 'original deadline'
        assert f'{label} {END.date()}' in page


def test_prose_promotion_expires_at_the_writer_clock_and_preserves_the_free_plan(tmp_path):
    path = tmp_path / 'registry.yaml'
    original = entry().model_copy(update={'offering': 'Code with Preview Medium for free', 'limits': QUOTE})
    save_registry(path, [original])
    before = END - timedelta(seconds=1)
    render_repository(path, Path('templates'), tmp_path, now=before)
    assert [m.family for m in load_registry(path)[0].models] == ['preview-medium']
    page_path = tmp_path / 'providers/tool.md'
    assert QUOTE in page_path.read_text()
    render_repository(path, Path('templates'), tmp_path, now=END)
    row = load_registry(path)[0]
    assert row.models == [] and row.free_part.value == 'unnamed'
    assert row.expired_models == ['preview-medium']
    assert row.model_access['preview-medium'].until == END
    assert row.probe.endpoint == row.remaining_free.source
    assert row.retired_on is None
    assert row.api is None and row.client_lane is None
    assert (tmp_path / 'models/preview-medium.md').is_file()
    published_index = json.loads((tmp_path / 'index.json').read_text())
    (published_model,) = published_index['models']
    assert published_model['family'] == 'preview-medium' and not published_model['rows']
    assert not published_index['entries'][0]['models']
    current = page_path.read_text().split('## Evidence', 1)[0]
    assert QUOTE not in current and original.offering not in current
    assert REMAINING in current


@pytest.mark.parametrize('legacy_time_quote', [False, True])
def test_prose_promotion_uses_probe_source_until_the_writer_retires_it(tmp_path, legacy_time_quote):
    path = tmp_path / 'registry.yaml'
    original = entry()
    expected = {'quote': QUOTE, 'deadline_quote': DEADLINE}
    if legacy_time_quote:
        expected['until_time_quote'] = DEADLINE
        data = original.model_dump(exclude_none=True)
        data['model_access']['preview-medium']['until_time_quote'] = DEADLINE
        original = Entry.model_validate(data)
    save_registry(path, [original])
    (active,) = yaml.safe_load(path.read_text())['entries']
    assert active['model_access']['preview-medium'] == expected
    (restored,) = load_registry(path)
    assert restored.model_access == original.model_access
    (ended,) = expire_entries([restored], END)
    save_registry(path, [ended])
    (archived_promotion,) = yaml.safe_load(path.read_text())['entries']
    assert 'endpoint' not in archived_promotion['probe']
    assert 'keywords' not in archived_promotion['probe']
    assert 'limits' not in archived_promotion
    assert archived_promotion['model_access']['preview-medium'] == {**expected, 'source': SOURCE}
    assert load_registry(path) == [ended]


def test_prose_deadline_rejects_a_conflicting_manual_value():
    with pytest.raises(ValidationError, match='until does not match deadline_quote'):
        entry(until=END + timedelta(days=1))
    with pytest.raises(ValidationError, match='until does not match deadline_quote'):
        entry(deadline='Free through the end of December!', until=date(2026, 12, 1))


async def test_one_announcement_supplies_the_family_and_inclusive_month_end(tmp_path):
    data = entry().model_dump(mode='json')
    quote = 'Preview Medium is FREE through the end of February!'
    access = {'quote': quote, 'until_year': 2028}
    data['model_access']['preview-medium'] = access
    path = tmp_path / 'registry.yaml'
    save_registry(path, [Entry.model_validate(data)])
    assert yaml.safe_load(path.read_text())['entries'][0]['model_access']['preview-medium'] == access
    (row,) = load_registry(path)
    end = datetime(2028, 3, 1, tzinfo=timezone.utc)
    assert row.model_access['preview-medium'].ends_at == end
    assert build_index([row], DAY)['entries'][0]['model_access']['preview-medium']['deadline_quote'] == quote
    assert expire_entries([row], end)[0].free_part.value == 'unnamed'

    moved = quote.replace('February', 'January')
    transport = httpx.MockTransport(lambda _: httpx.Response(200, text=f'{REMAINING} {moved}'))
    async with httpx.AsyncClient(transport=transport) as client:
        result = await probe_entry(client, row, attempts=1, today=DAY)
    assert result.status is ProbeStatus.STALE_IDS
    assert result.detail.count('source quote missing or changed') == 1
    with pytest.raises(ValidationError, match='until does not match'):
        Entry.model_validate({**data, 'model_access': {'preview-medium': dict(access, until='2028-02-28')}})


@pytest.mark.parametrize(('deadline', 'until'), [
    ('Preview Medium is free through December 4, 2026 (UTC).', None),
    ('Preview Medium will be removed on December 4, 2026 (UTC).', date(2026, 12, 4)),
])
def test_prose_date_preserves_inclusive_utc_expiry(tmp_path, deadline, until):
    row = entry(deadline=deadline, until=until)
    path = tmp_path / 'registry.yaml'
    save_registry(path, [row])
    (record,) = yaml.safe_load(path.read_text())['entries']
    assert ('until' in record['model_access']['preview-medium']) is (until is not None)
    (restored,) = load_registry(path)
    end = datetime(2026, 12, 5, tzinfo=timezone.utc)
    assert restored.model_access['preview-medium'].ends_at == end
    assert expire_entries([restored], end - timedelta(seconds=1)) == [restored]
    assert expire_entries([restored], end)[0].expired_models == ['preview-medium']


def test_prose_removal_day_without_an_hour_needs_an_explicit_deadline():
    with pytest.raises(ValidationError, match='free-until deadline'):
        entry(deadline='Preview Medium will be removed on December 4, 2026 (UTC).')


@respx.mock
async def test_editing_continuing_free_evidence_rechecks_the_new_source_after_expiry(tmp_path):
    path = tmp_path / 'registry.yaml'
    (ended,) = expire_entries([entry()], END)
    save_registry(path, [ended])
    data = yaml.safe_load(path.read_text())
    source = 'https://vendor.example/current-pricing'
    quote = 'The Free plan includes 75 tasks every month.'
    data['entries'][0]['remaining_free'].update(source=source, quote=quote)
    path.write_text(yaml.safe_dump(data))
    stale = respx.get(ended.remaining_free.source).respond(200, text=REMAINING)
    current = respx.get(source).respond(200, text=quote)

    (row,) = load_registry(path)
    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, row, attempts=1, backoff=0, today=END.date())

    assert current.call_count == 1
    assert stale.call_count == 0
    assert result.status == ProbeStatus.PASS
    assert quote in row.limits and REMAINING not in row.limits
    assert row.model_access == ended.model_access


def test_expiry_keeps_the_offer_with_a_free_model_awaiting_qualification(tmp_path):
    after = END
    before = after - timedelta(days=1)
    data = entry(remaining=False).model_dump(mode='json')
    data['newcomers'] = [{'family': 'next-model', 'on': before.date(), 'source': SOURCE}]
    path = tmp_path / 'registry.yaml'
    original = Entry.model_validate(data)
    save_registry(path, [original])
    render_repository(path, Path('templates'), tmp_path, now=before)
    render_repository(path, Path('templates'), tmp_path, now=after)

    (row,) = load_registry(path)
    assert not is_archived(row, after.date())
    assert row.free_part.value == 'models' and not row.models
    assert [model.family for model in row.newcomers] == ['next-model']
    assert row.expired_models == ['preview-medium']
    assert row.probe == original.probe
    events = load_history(tmp_path / 'history.jsonl')
    assert [event.event for event in events] == [EventType.ADDED, EventType.MODELS]


def test_model_specific_deadline_does_not_leak_onto_an_unaffected_peer_page():
    row = entry(steady=True)
    peer = build_model_page('steady', [row], [], DAY)
    assert '2026-12-04' not in peer
    assert '18:00' not in peer
    assert 'Shared account limits apply to the Free plan.' in peer
    promoted = build_model_page('preview-medium', [row], [], DAY)
    assert '2026-12-04' in promoted and '18:00' in promoted


def test_partial_expiry_evidence_shows_the_continuing_plan_and_model_inventory():
    original = entry(steady=True)
    original.probe.keywords = [QUOTE]
    (row,) = expire_entries([original], END)
    before = build_provider_page(original, [], DAY).split('## Evidence', 1)[1]
    after = build_provider_page(row, [], END.date()).split('## Evidence', 1)[1]

    assert QUOTE in before
    assert QUOTE not in after
    assert f'<{row.remaining_free.source}>' in after
    assert f'<{row.probe.endpoint}>' in after


def test_pending_page_model_keeps_its_numeric_quota_canonical_before_promotion():
    data = entry(steady=True).model_dump(mode='json')
    data['newcomers'] = [{'family': 'next-model', 'on': DAY.isoformat(), 'source': SOURCE}]
    data['quotas'] = [{'amount': 100, 'unit': 'requests', 'period': 'day', 'scope': 'unspecified',
                       'source': SOURCE, 'quote': 'Next Model has 100 requests per day.',
                       'families': ['next-model'], 'label': 'Next Model', 'reviewed_on': DAY.isoformat()}]
    row = Entry.model_validate(data)
    assert 'next-model' not in {model.family for model in row.models}
    page = build_provider_page(row, [], DAY)
    assert page.count('100 requests/day') == 1
    assert '100 requests' not in page.split('## Free models', 1)[1].split('## Limits', 1)[0]
    assert build_index([row], DAY)['entries'][0]['quotas'][0]['families'] == ['next-model']
    data['quotas'][0]['families'] = ['unrecorded-model']
    with pytest.raises(ValidationError):
        Entry.model_validate(data)


@pytest.mark.parametrize('shared', [False, True])
def test_expired_family_quota_stays_out_of_current_limits_and_machine_data(shared):
    data = entry(steady=shared).model_dump(mode='json')
    data['quotas'] = [{'amount': 20, 'unit': 'requests', 'period': 'day', 'scope': 'account-model',
                       'source': SOURCE, 'quote': 'Preview Medium allows 20 requests per day.',
                       'families': ['preview-medium'], 'label': 'Preview Medium quota'}]
    if shared:
        data['quotas'].append({'amount': 50, 'unit': 'tasks', 'period': 'month', 'scope': 'account',
                               'source': 'https://vendor.example/pricing', 'quote': REMAINING})
    row = Entry.model_validate(data)
    if shared:
        assert '20 requests' not in build_model_page('steady', [row], [], DAY)
    ended = expire_entries([row], END)[0]
    if shared:
        assert [m.family for m in ended.models] == ['steady']
        assert ended.free_part.value == 'models' and ended.retired_on is None
    published = build_index([ended], END.date())['entries'][0]
    assert [q['amount'] for q in published['quotas']] == ([50] if shared else [])
    assert '20 requests' not in build_provider_page(ended, [], END.date())
    assert ended.quotas[0].amount == 20


@pytest.mark.parametrize('free,changed_deadline', [(True, False), (False, False), (True, True)])
async def test_prose_free_plan_and_deadline_quotes_are_rechecked_at_http_boundary(free, changed_deadline):
    row = entry()
    quote = QUOTE if free else 'Preview Medium needs a paid plan. High and Max need a paid plan.'
    deadline = DEADLINE.replace('December 4', 'November 30') if changed_deadline else DEADLINE
    body = f'{REMAINING} {quote} {deadline}<script>{QUOTE} {DEADLINE}</script>'
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body))
    async with httpx.AsyncClient(transport=transport) as client:
        result = await probe_entry(client, row, attempts=1, backoff=0, today=DAY)
    assert result.status is (ProbeStatus.PASS if free and not changed_deadline else ProbeStatus.STALE_IDS)
    if not free or changed_deadline:
        assert 'model_access' in result.detail


@pytest.mark.parametrize('notice,published', [
    ('The API is available through December 28, 2026.', True),
    ('The API is available through December 28, 2026.', False),
    ('本期活动时间截至 2026 年 12 月 28 日。', True),
])
async def test_shutdown_evidence_uses_its_own_current_page(notice, published):
    from freetier_radar.prober import for_a_human
    from freetier_radar.quotas import SourceDocument
    from freetier_radar.quotes import checked_quotes

    terms = 'https://vendor.example/wind-down'
    data = entry(remaining=False).model_dump(mode='json')
    data['available_through'] = {'source': terms, 'quote': notice}
    row = Entry.model_validate(data)
    assert row.retirement_date == date(2026, 12, 29)
    pages = {SOURCE: f'{REMAINING} {QUOTE} {DEADLINE} {notice}',
             terms: notice if published else f'Extended to January 5, 2027.<script>{notice}</script>'}
    hits = []

    def respond(request):
        hits.append(str(request.url))
        return httpx.Response(200, text=pages[str(request.url)])

    transport = httpx.MockTransport(respond)
    async with httpx.AsyncClient(transport=transport) as client:
        result = await probe_entry(client, row, attempts=1, today=DAY)
    assert result.status is (ProbeStatus.PASS if published else ProbeStatus.STALE_IDS)
    if not published:
        assert 'available_through' in for_a_human(result.detail)
    assert hits == [SOURCE, terms]
    hits.clear()
    with httpx.Client(transport=transport) as client:
        assert bool(probe_check_sync(row, client, today=DAY)) is not published
    assert hits == [SOURCE, terms]
    checks = checked_quotes(row, {url: SourceDocument(body) for url, body in pages.items()}, False)
    assert [field for field, _, found, _ in checks if not found] == (
        [] if published else ['available_through.quote'])


@pytest.mark.parametrize(('models_status', 'models_body', 'pricing_status', 'pricing_body', 'expected'), [
    (200, 'Steady is available.', 200, REMAINING, ProbeStatus.PASS),
    (200, 'Current models are shown in your account.', 200, REMAINING, ProbeStatus.STALE_MODELS),
    (404, '', 200, REMAINING, ProbeStatus.STALE_IDS),
    (200, 'Steady is available.', 200, 'The Free plan now includes 10 tasks.', ProbeStatus.INCONCLUSIVE),
    (200, 'Steady is available. ' + QUOTE, 200, 'The Free plan now includes 10 tasks.',
     ProbeStatus.INCONCLUSIVE),
    (200, 'Steady is available.', 403, '', ProbeStatus.INCONCLUSIVE),
    (200, 'Steady is available.', 200, f'<script>{REMAINING}</script>', ProbeStatus.INCONCLUSIVE),
    (200, 'Steady is available.', 200, f'{REMAINING} We are discontinuing the free plan.',
     ProbeStatus.INCONCLUSIVE),
])
@respx.mock
async def test_partial_prose_expiry_rechecks_free_plan_and_model_page_independently(
        tmp_path, monkeypatch, models_status, models_body, pricing_status, pricing_body, expected):
    original = entry(steady=True)
    original.probe.keywords = [QUOTE]
    (row,) = expire_entries([original], END)
    inventory = respx.get(row.probe.endpoint).respond(models_status, text=models_body)
    pricing = respx.get(row.remaining_free.source).respond(pricing_status, text=pricing_body)

    async with httpx.AsyncClient() as client:
        result = await probe_entry(client, row, attempts=1, backoff=0, today=END.date())
    assert result.status is expected, result.detail
    assert inventory.call_count == pricing.call_count == 1
    if expected is ProbeStatus.STALE_MODELS:
        assert 'steady' in result.detail
    elif expected is ProbeStatus.STALE_IDS:
        assert 'model source could not be checked' in result.detail
    elif expected is ProbeStatus.INCONCLUSIVE:
        assert 'remaining free offer:' in result.detail

    registry = tmp_path / 'registry.yaml'
    save_registry(registry, [row])
    monkeypatch.setattr(review, 'blob', lambda *_: registry.read_bytes())
    monkeypatch.setattr(review, 'now', END.isoformat)
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    bundle.save('scope', {'base': 'a' * 40, 'sha': 'b' * 40, 'rows': [row.id], 'paths': []})
    reviewed = await review.sources(bundle, [])
    (check,) = reviewed['model_checks']
    assert reviewed['passed'] is (expected is ProbeStatus.PASS), check['notes']
    assert check['source'] == row.remaining_free.source
    assert check['inventory_source'] == row.probe.endpoint
    assert inventory.call_count == pricing.call_count == 2
    if expected is ProbeStatus.STALE_MODELS:
        assert any('steady' in note for note in check['notes'])
    elif expected is ProbeStatus.STALE_IDS:
        assert check['notes'] == ['model inventory: model source could not be checked']
    elif expected is ProbeStatus.INCONCLUSIVE:
        assert any(note.startswith('remaining free offer:') for note in check['notes'])
    if pricing_body == f'<script>{REMAINING}</script>':
        (quote,) = (q for q in reviewed['quotes'] if q['field'] == 'remaining_free.quote')
        assert not quote['found']

    with httpx.Client() as client:
        proposal_problem = probe_check_sync(row, client, today=END.date())
    assert (proposal_problem is None) is (expected is ProbeStatus.PASS), proposal_problem
    if expected is ProbeStatus.INCONCLUSIVE:
        assert 'remaining free offer:' in proposal_problem

    # A later archive still needs an independent review of its last offer.
    archived = row.model_copy(update={'retired_on': END.date()})
    archive_bundle = review.Bundle(tmp_path / 'archive-evidence', tmp_path)
    async with httpx.AsyncClient() as client:
        archive = await collect([archived], {}, END.date(), archive_bundle, client=client)
    (last_offer,) = archive['rows']
    assert last_offer['needs_manual_review']
    assert bool(last_offer['historical_probe_findings']) is (expected is ProbeStatus.INCONCLUSIVE)
    assert {source['url'] for source in archive['sources']} == {row.probe.endpoint, row.remaining_free.source}


def test_prose_access_cannot_duplicate_an_api_lane_or_name_an_unrecorded_family():
    data = entry().model_dump(mode='json')
    with pytest.raises(ValidationError):
        Entry.model_validate({**data, 'api': {'model_ids': ['preview-medium']}})
    with pytest.raises(ValidationError):
        Entry.model_validate({**data, 'models': []})


@pytest.mark.parametrize('published', [True, False])
async def test_separate_promotion_source_cannot_verify_or_retire_the_monthly_plan(published):
    data = entry().model_dump(mode='json')
    plan = data['remaining_free']['source']
    data['probe'].update(endpoint=plan, model_name_source=SOURCE)
    data['model_access']['preview-medium'].pop('source')
    row = Entry.model_validate(data)
    hits = []
    def respond(request):
        hits.append(str(request.url))
        if str(request.url) == plan:
            return httpx.Response(200, text=REMAINING)
        body = QUOTE + ' ' + DEADLINE if published else 'JavaScript is disabled.'
        return httpx.Response(200, text=body)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        result = await probe_entry(client, row, attempts=1, today=DAY)
    assert hits == [plan, SOURCE]
    assert result.status is (ProbeStatus.PASS if published else ProbeStatus.STALE_MODELS)
    if not published:
        assert 'model_access.preview-medium.quote' in result.detail
    assert expire_entries([row], END)[0].model_access['preview-medium'].source == SOURCE
