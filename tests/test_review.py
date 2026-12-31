"""Review evidence must refer to the requested tree, retain failures and stay private."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
import respx

from freetier_radar import review


@pytest.mark.parametrize('selected_cache', [False, True])
def test_workflow_logs_do_not_need_a_writable_default_gh_cache(tmp_path, monkeypatch, selected_cache):
    binary = tmp_path / 'gh'
    binary.write_text(f'#!{sys.executable}\n' + '''import os
from pathlib import Path
cache = Path(os.environ.get('XDG_CACHE_HOME', '/proc/freetier-gh-cache'))
cache.mkdir(parents=True, exist_ok=True)
(cache / 'workflow.zip').write_bytes(b'complete log archive')
print('complete workflow log')
''')
    binary.chmod(0o755)
    monkeypatch.setenv('PATH', str(tmp_path) + os.pathsep + os.environ['PATH'])
    monkeypatch.delenv('XDG_CACHE_HOME', raising=False)
    selected = tmp_path / 'selected-cache'
    if selected_cache:
        monkeypatch.setenv('XDG_CACHE_HOME', str(selected))
    assert review.gh('run', 'view', '1', '--log') == 'complete workflow log\n'
    if selected_cache:
        assert (selected / 'workflow.zip').read_bytes() == b'complete log archive'


def repo_at(tmp_path):
    repo = tmp_path / 'repo'
    repo.mkdir()
    subprocess.run(['git', 'init', '-q', str(repo)], check=True)
    for key, value in (('user.name', 'a reviewer'), ('user.email', 't@example.com')):
        subprocess.run(['git', '-C', str(repo), 'config', key, value], check=True)
    (repo / '.gitignore').write_text('.evidence/\n')
    before = {'entries': [{'id': 'vendor', 'models': [{'family': 'alpha', 'tier': 'strong'}]}],
              'models': [{'family': 'alpha', 'tier': 'strong', 'page': 'https://site.example/models/alpha/'}]}
    for index in (before, {**before, 'entries': [{'id': 'vendor', 'models': [
            {'family': 'alpha', 'tier': 'strong'}, {'family': 'beta', 'tier': 'strong'}]}],
            'models': [*before['models'], {'family': 'beta', 'tier': 'strong',
                                         'page': 'https://site.example/models/beta/'}]}):
        (repo / 'index.json').write_text(json.dumps(index))
        (repo / 'registry.yaml').write_text('entries: []\n')
        subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: fixture'], check=True)
    return repo


def test_scope_resolves_refs_and_retains_whole_diff_without_reading_the_worktree(tmp_path, history_repo):
    repo = history_repo
    (repo / 'index.json').write_text('corrupt uncommitted text')
    bundle = review.Bundle(repo / '.evidence', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    assert len(scope['sha']) == 40
    assert scope['rows'] == ['vendor']
    assert scope['families'] == ['beta']
    assert 'corrupt uncommitted' not in (bundle.out / 'diff.patch').read_text()
    assert json.loads((bundle.out / 'scope.json').read_text())['sha'] == scope['sha']


@pytest.mark.parametrize('bare', [False, True])
@respx.mock
async def test_source_review_reuses_current_decisions_and_their_canonical_deadlines(tmp_path, monkeypatch, bare, history_repo):
    from datetime import date, timedelta
    from freetier_radar import models

    repo = history_repo
    today = date(2026, 11, 12)
    monkeypatch.setattr(review, 'now', lambda: f'{today.isoformat()}T12:00:00+00:00')
    monkeypatch.setattr(models, 'WATCH_RECHECK_DAYS', 2)
    monkeypatch.setattr(models, 'SOURCE_RECHECK_DAYS', 4)
    targets = []
    for filename, key, limit in [('watchlist.yaml', 'watched', models.WATCH_RECHECK_DAYS),
                                 ('sources.yaml', 'read', models.SOURCE_RECHECK_DAYS)]:
        rows = []
        for state, age in [('current', limit), ('expired', limit+1), ('future', -1)]:
            host = f'{key}-{state}.example'
            url = f'https://{host}'
            targets.append((url, state))
            rows.append({'name': host, 'checked_on': str(today-timedelta(days=age)),
                         'reason': 'No free offer', 'reopen_if': 'A free offer is published',
                         **({'domains': [host]} if key == 'watched' else {'url': url})})
        (repo / filename).write_text(json.dumps(rows if bare else {key: rows}))
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: fixture decisions'], check=True)
    # Uncommitted decisions must not replace the exact reviewed tree.
    (repo / 'watchlist.yaml').write_text('watched: []\n')
    (repo / 'sources.yaml').write_text('read: []\n')
    bundle = review.Bundle(repo / '.evidence/deadlines', repo)
    review.prepare(repo, 'HEAD', 'HEAD', bundle)
    source = 'https://directory.example/list'
    respx.get(source).respond(200, text=''.join(f'<a href="{url}">Offer</a>' for url, _ in targets))
    result = await review.sources(bundle, [source])
    assert result['passed']
    assert len(respx.calls) == 1
    assert {r['url'] for r in result['lead_inventory']} == {url for url, state in targets if state != 'current'}


@respx.mock
async def test_source_review_keeps_an_offer_current_when_the_read_crosses_retirement(history_repo, monkeypatch):
    from datetime import date, timedelta

    source = 'https://vendor.example/pricing'
    retirement = date(2026, 11, 13)
    last_day = retirement - timedelta(days=1)
    (history_repo / 'registry.yaml').write_text(json.dumps({'entries': [{
        'id': 'vendor', 'name': 'Vendor', 'category': 'api-free-tier', 'url': source,
        'offering': 'Recurring coding allowance', 'first_seen': '2026-11-01',
        'last_verified': str(last_day), 'retired_on': str(retirement),
        'probe': {'type': 'page-keywords', 'endpoint': source, 'keywords': ['Free coding allowance for everyone']},
    }]}))
    subprocess.run(['git', '-C', str(history_repo), 'commit', '-qam', 'feat: dated offer'], check=True)
    bundle = review.Bundle(history_repo / '.evidence/midnight', history_repo)
    review.prepare(history_repo, 'HEAD~1', 'HEAD', bundle)
    clock = f'{last_day}T23:59:59+00:00'
    monkeypatch.setattr(review, 'now', lambda: clock)
    monkeypatch.setattr(review, 'utc_today', lambda: date.fromisoformat(clock[:10]), raising=False)

    def after_midnight(_request):
        nonlocal clock
        clock = f'{retirement}T00:00:01+00:00'
        return httpx.Response(200, text='Only paid access is shown.')

    respx.get(source).mock(side_effect=after_midnight)
    started_before_retirement = await review.sources(bundle, [])
    assert started_before_retirement['historical_rows'] == []
    assert not started_before_retirement['passed']
    assert [row['row'] for row in started_before_retirement['model_checks']] == ['vendor']

    started_after_retirement = await review.sources(bundle, [])
    assert started_after_retirement['passed']
    assert started_after_retirement['historical_rows'] == ['vendor']
    assert [row['row'] for row in started_after_retirement['historical_checks']['model_checks']] == ['vendor']


@pytest.fixture(scope='module')
def source_history_repo(tmp_path_factory):
    """Read-only history; source responses and evidence remain per case."""
    return repo_at(tmp_path_factory.mktemp('source-history'))


@pytest.fixture
def history_repo(tmp_path, source_history_repo):
    """Reuse committed history; each test keeps its own worktree, refs and evidence."""
    return shutil.copytree(source_history_repo, tmp_path / 'repo')


@pytest.fixture(scope='module')
def quota_transport_repo(tmp_path_factory, source_history_repo):
    from freetier_radar.models import utc_today

    repo = shutil.copytree(source_history_repo, tmp_path_factory.mktemp('quota-transport') / 'repo')
    rows = []
    today = str(utc_today())
    for ident in ('direct', 'followed'):
        quota = {'amount': 5, 'unit': 'requests', 'period': 'minute', 'scope': 'account-model',
                 'source': 'https://vendor.example/quota-catalog', 'quote': 'Free tier L0',
                 'read': 'catalog-field', 'model_ids': ['coding'],
                 'catalog_field': {'collection': 'tiers', 'where': {'id': 'L0'}, 'field': 'rpm'}}
        if ident == 'followed':
            quota.update(source='https://vendor.example/docs-index',
                         follow={'field': 'release', 'suffix': '/quota-catalog'})
        row = {'id': ident, 'name': ident, 'category': 'api-free-tier',
                     'url': 'https://vendor.example', 'offering': 'A recurring free allowance',
                     'first_seen': today, 'last_verified': today,
                     'probe': {'type': 'page-keywords', 'endpoint': 'https://vendor.example/pricing',
                               'keywords': ['A recurring free allowance for coding']}, 'quotas': [quota]}
        if ident == 'followed':
            row['probe'].update(endpoint=quota['source'], follow={'field': 'release', 'suffix': '/offer'})
            ended = 'https://vendor.example/ended-limits'
            row['api'] = {'base_url': 'https://vendor.example/v1', 'model_ids': ['coding'],
                          'ignored_ids': ['ended'], 'model_access': {
                              'ended': {'until': '2026-10-01', 'source': ended}}}
            row['quotas'].insert(0, {**quota, 'source': ended, 'model_ids': ['ended'], 'follow': None})
        rows.append(row)
    (repo / 'registry.yaml').write_text(json.dumps({'entries': rows}))
    subprocess.run(['git', '-C', str(repo), 'add', 'registry.yaml'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: quota transports'], check=True)
    return repo


@pytest.fixture(scope='module')
def client_config_repo(tmp_path_factory, source_history_repo):
    repo = shutil.copytree(source_history_repo, tmp_path_factory.mktemp('client-config') / 'repo')
    configs = {client: [{'id': ident, 'models': [{'id': 'alpha'}]} for ident in ('vendor', 'peer')]
               for client in ('opencode', 'codex')}
    (repo / 'index.html').write_text('<script type="application/json" id="client-configs">' +
                                    json.dumps(configs) + '</script>')
    subprocess.run(['git', '-C', str(repo), 'add', 'index.html'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: client config baseline'], check=True)
    return repo


@pytest.mark.parametrize('change', ['listing', 'one-client', 'client-ui', 'unrelated-render'])
def test_browser_client_content_tracks_actual_config_changes(tmp_path, client_config_repo, change):
    from freetier_radar.review_browser import browser_plan

    repo = shutil.copytree(client_config_repo, tmp_path / 'repo')
    if change == 'one-client':
        html = (repo / 'index.html').read_text().replace('"alpha"', '"beta"', 1)
        (repo / 'index.html').write_text(html)
    elif change == 'client-ui':
        template = repo / 'templates/index.html.j2'
        template.parent.mkdir()
        template.write_text('Changed client selection interface\n')
        (repo / 'index.html').write_text((repo / 'index.html').read_text() + '<button>Changed client control</button>')
    elif change == 'unrelated-render':
        render = repo / 'src/freetier_radar/render.py'
        render.parent.mkdir(parents=True, exist_ok=True)
        render.write_text('BROWSE_COMPARE_LIMIT = 3\n')
        (repo / 'browse.html').write_text('<p>Compare offers</p>')
    else:
        (repo / 'index.html').write_text((repo / 'index.html').read_text() + '<p>New verification date</p>')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: reviewed change'], check=True)
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    plan = browser_plan(bundle)
    coverage = plan['coverage']
    for client in ('opencode', 'codex'):
        updated = change == 'one-client' and client == 'opencode'
        expected = 'client-content' if updated else 'shared-layout'
        assert coverage['1440/light/config/' + client] == expected
        assert plan['client_content_rows'][client] == (['vendor'] if updated else [])
    assert any(key.startswith('375/light/config/') and value == 'shared-layout'
               for key, value in coverage.items())


@pytest.mark.parametrize('consumer', ['probe', 'scout', 'quotes', 'review'])
@respx.mock
async def test_catalog_quota_sources_keep_original_transport(quota_transport_repo, tmp_path, monkeypatch, consumer):
    import curl_cffi
    from types import SimpleNamespace
    from freetier_radar.models import load_registry
    from freetier_radar.prober import ProbeStatus, probe_entry
    from freetier_radar.quotes import check_entries

    calls = []
    def alternate(url, **kwargs):
        calls.append(url)
        return SimpleNamespace(status_code=200, url=url, headers={'content-type': 'application/json'},
                               content=json.dumps({'data': [{'id': 'coding', 'description': 'Free tier L0',
                                   'tiers': [{'id': 'L0', 'rpm': 5}]}]}).encode())
    monkeypatch.setattr(curl_cffi, 'get', alternate)
    respx.get('https://vendor.example/pricing').respond(200, text='A recurring free allowance for coding')
    index = respx.get('https://vendor.example/docs-index').mock(side_effect=[
        httpx.Response(200, json={'release': 'https://vendor.example/current'}),
        httpx.Response(200, json={'release': 'https://vendor.example/next'}),
    ])
    offer = respx.get('https://vendor.example/current/offer').respond(200, text='A recurring free allowance for coding')
    for url in ('https://vendor.example/quota-catalog', 'https://vendor.example/current/quota-catalog'):
        respx.get(url).respond(403, text='<html>Checking your browser</html>',
                               headers={'content-type': 'text/html'})
    entries = load_registry(quota_transport_repo / 'registry.yaml')
    expected = {'direct': 'quotas[0]', 'followed': 'quotas[1]'}
    async with httpx.AsyncClient() as client:
        if consumer == 'probe':
            for entry in entries:
                result = await probe_entry(client, entry, attempts=1, backoff=0)
                assert result.status is ProbeStatus.STALE_IDS
                assert f'{expected[entry.id]}: could not be checked' in result.detail
                assert 'HTTP 403' in result.detail
        elif consumer == 'scout':
            from freetier_radar.scout import probe_check_sync
            with httpx.Client() as sync:
                for entry in entries:
                    assert f'{expected[entry.id]}: source unreadable' in probe_check_sync(entry, sync)
        elif consumer == 'quotes':
            missing, unread = await check_entries(entries, client)
            assert len(missing) == 2 and all(m.unverified for m in missing)
            assert {m.entry_id: m.field for m in missing} == {row: f'{field}.quote' for row, field in expected.items()}
            assert set(unread) == {'direct', 'followed'}
        else:
            bundle = review.Bundle(tmp_path / 'evidence', quota_transport_repo)
            review.prepare(quota_transport_repo, 'HEAD~1', 'HEAD', bundle)
            result = await review.sources(bundle, [])
            assert not result['passed']
            assert sum(not check['passed'] for check in result['checks']) == 2
            assert {q['row']: q['field'] for q in result['quotas']} == expected
            assert 'https://vendor.example/ended-limits' not in result['by_row']['followed']
    assert calls == []
    assert index.call_count == offer.call_count == 1


@pytest.fixture(scope='module')
def product_scope_repo(tmp_path_factory, source_history_repo):
    """Committed decisions shared read-only; HTTP and evidence stay per case."""
    repo = shutil.copytree(source_history_repo, tmp_path_factory.mktemp('product-scope') / 'repo')
    # These decisions are identical on both sides: only the source read is new.
    (repo / 'registry.yaml').write_text(json.dumps({'entries': [
        {'id': 'copilot', 'url': 'https://github.com/features/copilot',
         'source_urls': ['https://docs.github.com/en/copilot/get-started/plans']},
        {'id': 'cline', 'url': 'https://cline.bot',
         'source_urls': ['https://github.com/cline/cline']},
        {'id': 'extension', 'url': 'https://marketplace.visualstudio.com/items?itemName=known.extension',
         'source_urls': []},
    ]}))
    (repo / 'watchlist.yaml').write_text(json.dumps({'watched': [
        {'domains': ['figma.com'], 'name': 'Figma Make', 'checked_on': review.now()[:10],
         'reason': 'No bundled API quota', 'reopen_if': 'A bundled API quota is published'},
    ]}))
    (repo / 'blocklist.yaml').write_text(json.dumps([{'domain': 'blocked.example'}]))
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: fixture decisions'], check=True)
    (repo / 'marker').write_text('Source review\n')
    subprocess.run(['git', '-C', str(repo), 'add', 'marker'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: fixture review'], check=True)
    return repo


@pytest.mark.parametrize('source,target,expected', [
    ('https://directory.example/list', 'https://docs.github.com/en/github-models', True),
    ('https://directory.example/list', 'https://developers.figma.com/docs/figma-mcp-server/', True),
    ('https://directory.example/list', 'https://github.com/cline/mcp-marketplace', True),
    ('https://www.figma.com/make', 'https://developers.figma.com/docs/figma-mcp-server/', True),
    ('https://github.com/cline/cline', 'https://github.com/cline/mcp-marketplace', True),
    ('https://directory.example/list', 'https://docs.github.com/en/copilot/get-started/plans', False),
    ('https://directory.example/list', 'https://www.cline.bot/', False),
    ('https://directory.example/list', 'https://api.blocked.example/v1', False),
    ('https://directory.example/list', 'https://directory.example/privacy', False),
    ('https://directory.example/list', 'https://marketplace.visualstudio.com/items?itemName=other.extension', True),
    ('https://marketplace.visualstudio.com/items?itemName=known.extension',
     'https://marketplace.visualstudio.com/items?itemName=other.extension', True),
    ('https://directory.example/list', 'https://marketplace.visualstudio.com/items?itemName=known.extension', False),
    ('https://vendor.example/first', 'https://vendor.example/pricing?product=second', True),
])
@respx.mock
async def test_source_collection_keeps_product_and_repository_scope(product_scope_repo, tmp_path, source, target, expected):
    repo = product_scope_repo
    bundle = review.Bundle(tmp_path / 'evidence', repo)
    assert review.prepare(repo, 'HEAD~1', 'HEAD', bundle)['rows'] == []
    body = f'<a href="{target}">Read the linked product</a>'
    respx.get(source).respond(200, text=body)
    result = await review.sources(bundle, [source])
    assert result['passed'] is True
    assert len(respx.calls) == 1
    assert (bundle.out / result['checks'][0]['file']).read_text() == body
    assert [(r['url'], r['sources']) for r in result['lead_inventory']] == (
        [(target, [source])] if expected else [])


@pytest.mark.parametrize('path', [
    '/haimaker-ai-alternative',
    '/comparison/other-provider',
    '/comparisons/other-provider',
    '/coding-tool-vs-another-tool',
    '/en/coding-tool-vs-another-tool/',
    '/comparison/coding-tool-vs-another-tool',
])
@respx.mock
async def test_source_collection_retains_unanswered_same_site_provider_comparisons(source_history_repo, tmp_path, path):
    repo = source_history_repo
    bundle = review.Bundle(tmp_path / 'evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    source = 'https://vendor.example/models'
    respx.get(source).respond(200, text=f'<a href="{path}">Other provider</a>')
    result = await review.sources(bundle, [source])
    assert result['passed'] is True
    assert [(r['url'], r['sources'], r['kind']) for r in result['lead_inventory']] == [
        ('https://vendor.example'+path, [source], 'comparison')]
    assert len(respx.calls) == 1
    assert path in (bundle.out / result['checks'][0]['file']).read_text()


@pytest.mark.parametrize('body,path', [
    ('<a href="/blog/free-other-cli-alternative-vendor">Other CLI</a>',
     '/blog/free-other-cli-alternative-vendor'),
    ('<a href="/blog/free-alternative-to-other">Other tool</a>',
     '/blog/free-alternative-to-other'),
    ('<a href="/alternatives">European AI alternatives directory</a>', '/alternatives'),
    ('<a href="/compare">Model comparisons directory</a>', '/compare'),
    ('<a href="/library/roundup"><span>Alternatives to Other tool</span></a>',
     '/library/roundup'),
    ('[Model comparisons directory](/library/models)', '/library/models'),
    ('[European AI alternatives directory][catalog]\n\n[catalog]: /library/providers',
     '/library/providers'),
    ('<a href="/plans">Compare plans</a><a href="/integrations/vscode">VS Code</a>'
     '<a href="/compare/main...release">Compare revisions</a>', None),
])
@respx.mock
async def test_source_collection_retains_prose_comparisons_and_source_directories(source_history_repo, tmp_path, body, path):
    repo = source_history_repo
    bundle = review.Bundle(tmp_path / 'evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    source = 'https://vendor.example/models'
    respx.get(source).respond(200, text=body)
    result = await review.sources(bundle, [source])
    assert result['passed'] is True
    assert [(r['url'], r['sources'], r['kind']) for r in result['lead_inventory']] == (
        [('https://vendor.example'+path, [source], 'comparison')] if path else [
            ('https://vendor.example/integrations/vscode', [source], 'link')])
    assert len(respx.calls) == 1
    assert (bundle.out / result['checks'][0]['file']).read_text() == body


@pytest.mark.parametrize('literal', [
    '<script>\ncategories: {\n[CAT_NECESSARY]: {\n}\n</script>',
    '<style>\n[CAT_NECESSARY]: {\n}\n</style>',
    '<pre><code>\n[CAT_NECESSARY]: {\n}</code></pre>',
    '<div data-example="[Model comparisons directory](/fake)">Example</div>',
])
@respx.mock
async def test_source_collection_does_not_parse_html_literals_as_markdown_links(source_history_repo, tmp_path, literal):
    repo = source_history_repo
    bundle = review.Bundle(tmp_path / 'evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    source = 'https://vendor.example/tool-a-vs-tool-b/'
    body = literal+'\n\n<a href="/privacy">Privacy</a>\n\n'+(
        '[Model comparisons directory][models]\n\n[models]: /library')
    respx.get(source).respond(200, text=body)
    result = await review.sources(bundle, [source])
    assert result['passed'] is True
    assert [(r['url'], r['kind']) for r in result['lead_inventory']] == [
        ('https://vendor.example/library', 'comparison')]
    assert len(respx.calls) == 1
    assert (bundle.out / result['checks'][0]['file']).read_text() == body


@pytest.mark.parametrize('preamble', ['', '<!doctype html>', '\ufeff<!-- document -->'])
@pytest.mark.parametrize('indent', ['', '    '])
@respx.mock
async def test_source_collection_does_not_parse_document_javascript_as_markdown(source_history_repo, tmp_path, preamble, indent):
    repo = source_history_repo
    bundle = review.Bundle(tmp_path / 'evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    source = 'https://vendor.example/offer'
    # https://one.google.com/offer/freetrial, checked 2026-11-04: a JavaScript regexp
    # after a blank line resembles a Markdown link despite remaining in script.
    body = (preamble + '<html><head><script>first();\n\n' + indent +
            'a.href.replace(/([?&](continue|followup)=)[^&]*/g, "$1");\n'
            '</script></head><body><a href="/real-directory">'
            'Model comparisons directory</a></body></html>')
    respx.get(source).respond(200, text=body, headers={'Content-Type': 'text/html; charset=utf-8'})
    result = await review.sources(bundle, [source])
    assert result['passed'] is True
    assert len(respx.calls) == 1
    assert (bundle.out / result['checks'][0]['file']).read_text() == body
    assert [(r['url'], r['sources'], r['kind']) for r in result['lead_inventory']] == [
        ('https://vendor.example/real-directory', [source], 'comparison')]


@pytest.mark.parametrize('source,mime,body,expected', [
    ('https://vendor.example/catalog', 'application/json', json.dumps({
        'description': '[Model comparisons directory](/fake)',
        'markup': "<a href='/not-a-link'>Model comparisons directory</a>",
        'source': 'https://unknown.example/free',
    }), [('https://unknown.example/free', 'link')]),
    ('https://vendor.example/settings.js', 'application/javascript',
     'a.href.replace(/([?&](continue|followup)=)/g, ""); '
     'const endpoint="https://unknown.example/free";', [('https://unknown.example/free', 'link')]),
    ('https://vendor.example/settings.ts', 'text/plain',
     'a.href.replace(/([?&](continue|followup)=)/g, ""); '
     'const endpoint="https://unknown.example/free";', [('https://unknown.example/free', 'link')]),
    ('https://vendor.example/llms.txt', 'text/plain',
     '[Model comparisons directory](/real-directory)',
     [('https://vendor.example/real-directory', 'comparison')]),
    ('https://vendor.example/page.md', 'text/markdown',
     '[Model comparisons directory](/real-directory)',
     [('https://vendor.example/real-directory', 'comparison')]),
    ('https://vendor.example/settings.ts', 'text/html',
     '<a href="/real-directory">Model comparisons directory</a>',
     [('https://vendor.example/real-directory', 'comparison')]),
    ('https://vendor.example/data', 'application/octet-stream',
     '[Model comparisons directory](/fake) https://unknown.example/free',
     [('https://unknown.example/free', 'link')]),
    ('https://vendor.example/page.md', 'text/markdown',
     '<html><body>HTML example</body></html>\n\n'
     '[Model comparisons directory](/real-directory)',
     [('https://vendor.example/real-directory', 'comparison')]),
])
@respx.mock
async def test_source_collection_respects_the_response_format(source_history_repo, tmp_path, source, mime, body, expected):
    repo = source_history_repo
    bundle = review.Bundle(tmp_path / 'evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    respx.get(source).respond(200, text=body, headers={'Content-Type': mime})
    result = await review.sources(bundle, [source])
    assert result['passed'] is True
    assert len(respx.calls) == 1
    assert (bundle.out / result['checks'][0]['file']).read_text() == body
    assert [(r['url'], r['kind']) for r in result['lead_inventory']] == expected


@pytest.mark.parametrize('base,href,expected', [
    (None, 'new-product', 'https://directory.example/guide/new-product'),
    ('https://catalog.example/base/', 'new-product', 'https://catalog.example/base/new-product'),
    ('../catalog/', 'new-product', 'https://directory.example/catalog/new-product'),
    ('javascript:invalid', 'new-product', None),
    ('javascript:invalid', 'https://unknown.example/free', 'https://unknown.example/free'),
])
@respx.mock
async def test_source_links_use_the_document_base_and_keep_requested_provenance(source_history_repo, tmp_path, base, href, expected):
    repo = source_history_repo
    bundle = review.Bundle(tmp_path / 'evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    source = 'https://directory.example/start'
    base_tag = f'<base href="{base}"><base href="https://ignored.example/">' if base else ''
    body = f'<!doctype html><html><head>{base_tag}</head><body><a href="{href}">Read</a></body></html>'
    respx.get(source).respond(302, headers={'Location': 'https://directory.example/guide/'})
    respx.get('https://directory.example/guide/').respond(200, text=body, headers={'Content-Type': 'text/html'})
    result = await review.sources(bundle, [source])
    assert result['passed'] is True
    assert len(respx.calls) == 2
    assert (bundle.out / result['checks'][0]['file']).read_text() == body
    assert [(r['url'], r['sources']) for r in result['lead_inventory']] == (
        [(expected, [source])] if expected else [])


@respx.mock
async def test_source_collection_reuses_receipts_and_merges_url_aliases(source_history_repo, tmp_path):
    repo = source_history_repo
    bundle = review.Bundle(tmp_path / 'evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    source = 'https://directory.example/offer'
    docs = 'https://directory.example/docs'
    final_docs = 'https://directory.example/help/'
    unavailable = 'https://directory.example/unavailable'
    product = 'https://directory.example/separate-product'
    alias = 'https://www.directory.example/separate-product/'
    query = product + '?plan=free'
    repository = 'https://github.com/example/another-repo'
    comparison = 'https://directory.example/tools'
    respx.get(source).respond(200, html=(
        '<main><nav>'
        f'<a href="{docs}">Documentation</a><a href="{final_docs}">Help</a>'
        f'<a href="{unavailable}">Unavailable source</a><a href="{product}">Product</a>'
        f'<a href="{query}">Free plan</a><a href="{repository}">Repository</a>'
        f'<a href="{comparison}">Model comparisons directory</a>'
        '</nav></main>'
    ))
    respx.get(docs).respond(302, headers={'Location': final_docs})
    respx.get(final_docs).respond(200, html=f'<main><a href="{alias}">Product</a></main>')
    respx.get(unavailable).respond(404)
    respx.get(comparison).respond(200, html='<main>Model comparisons directory</main>')

    result = await review.sources(bundle, [source, docs, unavailable, comparison])
    assert len(respx.calls) == 5
    assert not result['passed']
    assert next(check for check in result['checks'] if check['url'] == unavailable)['attempts'][-1]['status'] == 404
    leads = {row['url']: row for row in result['lead_inventory']}
    assert set(leads) == {product, query, repository, comparison}
    assert leads[product]['aliases'] == [alias]
    assert leads[product]['sources'] == [docs, source]
    assert leads[comparison]['kind'] == 'comparison'


@pytest.mark.parametrize('path,rows,families', [
    ('providers/vendor.md', ['vendor'], []),
    ('models/beta.md', [], ['beta']),
    ('providers/index.md', [], []),
])
def test_rendered_page_changes_reach_review_coverage_without_registry_changes(push_repo, path, rows, families):
    repo, _, _ = push_repo
    before_index = (repo / 'index.json').read_bytes()
    page = repo / path
    page.parent.mkdir(exist_ok=True)
    page.write_text('# Updated presentation\n')
    subprocess.run(['git', '-C', str(repo), 'add', path], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'fix: update page'], check=True)
    bundle = review.Bundle(repo / '.evidence/pages', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    assert (repo / 'index.json').read_bytes() == before_index
    assert scope['rows'] == rows
    assert scope['families'] == families
    from freetier_radar.review_browser import browser_plan
    plan = browser_plan(bundle)
    assert [row['id'] for row in plan['rows']] == rows


@pytest.mark.parametrize('change,rows', [
    ('date', []), ('copy', ['vendor']), ('heading', ['vendor']),
])
@pytest.mark.parametrize('standing', [
    ' and re-verified twice a week; the full list is linked below.',
    '. No probe reads this row any more.',
    '. A probe still reads it and can bring it back.',
])
def test_provider_generation_date_keeps_byte_checks_without_expanding_vendor_facts(push_repo, change, rows, standing):
    repo, _, _ = push_repo
    page = repo / 'providers/vendor.md'
    page.parent.mkdir()
    original = '# Vendor\n\nFree usage.\n\nGenerated from `registry.yaml` on 2026-10-10'+standing+'\n'
    page.write_text(original)
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: fixture'], check=True)
    current = original.replace('2026-10-10', '2026-10-11')
    if change == 'copy':
        current = current.replace('Free usage.', 'New allowance.')
    elif change == 'heading':
        current = current.replace('# Vendor', '# Vendor current offer')
    page.write_text(current)
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: fixture'], check=True)
    bundle = review.Bundle(repo / '.evidence', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    assert scope['paths'] == ['providers/vendor.md']
    assert scope['rows'] == rows
    assert '2026-10-11' in (bundle.out / 'diff.patch').read_text()


@pytest.mark.parametrize('change', ['metadata', 'page', 'registry'])
def test_only_substantive_registry_and_page_changes_expand_vendor_scope(push_repo, change):
    from test_models import sample_entry

    repo, _, _ = push_repo
    registry = repo / 'registry.yaml'
    row = sample_entry()
    row['id'] = 'vendor'
    limits = {'context_tokens': 32768, 'output_tokens': 16384, 'source': row['probe']['endpoint']}
    row['api'] = {'base_url': 'https://openrouter.ai/api/v1', 'model_ids': ['qwen3-coder:free'],
                  'model_limits': {'qwen3-coder:free': limits}}
    registry.write_text(json.dumps({'entries': [row]}, default=str))
    page = repo / 'providers/vendor.md'
    page.parent.mkdir(exist_ok=True)
    page.write_text('---\ntitle: Vendor\nlast_modified_at: 2026-10-10\n---\n# Vendor\n\nLimit: 10 requests/day\n')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: baseline'], check=True)
    data = json.loads((repo / 'index.json').read_text())
    data['entries'][0]['search'] = {'name': data['entries'][0].get('name', 'Vendor')}
    (repo / 'index.json').write_text(json.dumps(data))
    page.write_text(page.read_text().replace('last_modified_at: 2026-10-10',
                                           'last_modified_at: 2026-10-24'))
    del limits['source']
    if change == 'page':
        page.write_text(page.read_text().replace('10 requests/day', '20 requests/day'))
    if change == 'registry':
        limits['output_tokens'] = 8192
    registry.write_text(json.dumps({'entries': [row]}, default=str))
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'fix: reconcile content'], check=True)
    bundle = review.Bundle(repo / '.evidence', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    assert scope['rows'] == ([] if change == 'metadata' else ['vendor'])
    assert scope['eligibility'] == ({} if change == 'metadata' else {'vendor': ['alpha', 'beta']})
    assert scope['paths'] == ['index.json', 'providers/vendor.md', 'registry.yaml']


@pytest.fixture(scope='module')
def push_history_repo(tmp_path_factory, source_history_repo):
    repo = shutil.copytree(source_history_repo, tmp_path_factory.mktemp('push-history') / 'repo')
    base = review.revision(repo, 'HEAD~1')
    workflows = repo / '.github/workflows'; workflows.mkdir(parents=True)
    for name, paths in (('ci', None), ('indexnow', ['index.json']),
                        ('conformance', ['configs/litellm.yaml'])):
        import yaml
        (workflows / (name + '.yml')).write_text(yaml.safe_dump({
            'name': name, 'on': {'push': {'paths': paths} if paths else {}}}))
    (repo / 'configs').mkdir()
    (repo / 'configs/litellm.yaml').write_text('model_list: []\n')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: publish fixture'], check=True)
    push_base = review.revision(repo, 'HEAD')
    (repo / '.maintenance.txt').write_text('review-only change\n')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: maintain fixture'], check=True)
    return repo, base, push_base


@pytest.fixture
def push_repo(tmp_path, push_history_repo):
    source, base, push_base = push_history_repo
    return shutil.copytree(source, tmp_path / 'repo'), base, push_base


def test_scope_uses_final_push_paths_without_losing_review_coverage(push_repo):
    repo, base, push_base = push_repo
    whole = review.prepare(repo, base, 'HEAD', review.Bundle(repo / '.evidence/whole', repo))
    scope = review.prepare(repo, base, 'HEAD', review.Bundle(repo / '.evidence/push', repo),
                           push_base=push_base)
    assert whole['workflows'] == ['ci', 'conformance', 'indexnow', 'pages build and deployment']
    assert scope['workflows'] == ['ci', 'pages build and deployment']
    assert scope['push_base'] == push_base
    assert scope['push_paths'] == ['.maintenance.txt']
    for key in ('base', 'sha', 'paths', 'rows', 'families'):
        assert scope[key] == whole[key]


def test_scope_accounts_for_old_and_new_paths_when_a_file_moves(push_repo):
    repo, _, _ = push_repo
    old, new = 'configs/litellm.yaml', 'docs/litellm-example.yaml'
    (repo / new).parent.mkdir()
    (repo / old).rename(repo / new)
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: move fixture config'], check=True)

    scope = review.prepare(repo, 'HEAD~1', 'HEAD', review.Bundle(repo / '.evidence/move', repo))
    assert scope['paths'] == [old, new]
    assert scope['deleted_paths'] == [old]
    assert 'conformance' in scope['workflows']


def test_scope_cannot_rebind_push_base_in_existing_evidence(push_repo):
    repo, base, push_base = push_repo
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, base, 'HEAD', bundle, push_base=push_base)
    with pytest.raises(ValueError, match='different commits'):
        review.prepare(repo, base, 'HEAD', bundle, push_base=base)


def test_push_base_must_be_between_review_base_and_head(push_repo):
    repo, base, push_base = push_repo
    with pytest.raises(ValueError, match='push base must'):
        review.prepare(repo, push_base, 'HEAD', review.Bundle(repo / '.evidence', repo), push_base=base)


def test_bot_verification_cannot_rebind_its_push_base(tmp_path, history_repo):
    repo = history_repo
    with pytest.raises(ValueError, match='verification run'):
        review.prepare(repo, 'HEAD~1', 'HEAD', review.Bundle(repo / '.evidence', repo),
                       verification_run=123, push_base='HEAD~1')


def test_evidence_cannot_overwrite_a_tracked_file_or_a_publishable_directory(tmp_path, history_repo):
    repo = history_repo
    for path in (repo, repo / 'public-evidence', repo / 'index.json', repo / '.git' / 'notes'):
        with pytest.raises(ValueError):
            review.Bundle(path, repo)
    review.Bundle(repo / '.evidence', repo)


def test_manifest_detects_changed_and_missing_raw_evidence(tmp_path):
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    bundle.write('body.raw', b'original')
    bundle.save('phase', {'passed': True})
    assert review.integrity(bundle) == []
    (bundle.out / 'body.raw').write_bytes(b'changed')
    assert any('body.raw' in x for x in review.integrity(bundle))
    (bundle.out / 'body.raw').unlink()
    assert any('body.raw' in x for x in review.integrity(bundle))


@pytest.mark.parametrize('runs, want', [
    ([], 'waiting'),
    ([{'name': 'ci', 'headSha': 'wrong', 'status': 'completed', 'conclusion': 'success'}], 'waiting'),
    ([{'name': 'ci', 'headSha': 'a' * 40, 'status': 'completed', 'conclusion': 'failure'}], 'failed'),
    ([{'name': 'ci', 'headSha': 'a' * 40, 'status': 'completed', 'conclusion': 'success'}], 'passed'),
])
def test_workflows_cannot_pass_on_a_missing_wrong_or_failed_run(runs, want):
    assert review.workflow_state(runs, 'a' * 40, {'ci'}) == want


def test_workflow_rerun_uses_the_newest_attempt_and_not_an_older_green_run():
    old = {'databaseId': 1, 'name': 'ci', 'headSha': 'a' * 40,
           'status': 'completed', 'conclusion': 'success'}
    new = {**old, 'databaseId': 2, 'status': 'in_progress', 'conclusion': ''}
    assert review.workflow_state([old, new], 'a' * 40, {'ci'}) == 'waiting'


@pytest.mark.parametrize('exact_pages', [True, False])
def test_workflow_search_recovers_missing_names_without_borrowing_another_commit(tmp_path, monkeypatch, exact_pages):
    sha = 'a' * 40
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    bundle.save('scope', {'sha': sha, 'base': 'b' * 40,
                          'workflows': ['ci', review.PAGES_WORKFLOW]})
    ci = {'name': 'ci', 'headSha': sha, 'status': 'completed', 'conclusion': 'success',
          'databaseId': 1, 'attempt': 1}
    pages = {**ci, 'name': review.PAGES_WORKFLOW, 'databaseId': 2,
             'headSha': sha if exact_pages else 'b' * 40}
    recent = [pages, {**ci, 'attempt': 2}, {**ci, 'databaseId': 3, 'headSha': 'c' * 40}]

    def github(*args):
        if args[:2] == ('run', 'list'):
            return json.dumps([ci] if '--commit' in args else recent)
        if args[:2] == ('run', 'view'):
            return f'full log for {args[2]} attempt {args[args.index("--attempt") + 1]}'
        assert args[:2] == ('pr', 'list')
        return '[]'

    monkeypatch.setattr(review, 'gh', github)
    result = review.wait_workflows(bundle, timeout=0)
    assert result['state'] == ('passed' if exact_pages else 'waiting')
    assert (bundle.out / 'workflows/1-2.log').read_text() == 'full log for 1 attempt 2'
    assert (bundle.out / 'workflows/2-1.log').exists() is exact_pages
    assert not (bundle.out / 'workflows/3-1.log').exists()


def test_failed_writer_still_collects_the_pages_deployment(tmp_path, monkeypatch):
    sha = 'a' * 40
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    bundle.save('scope', {'sha': sha, 'base': 'b' * 40, 'workflows': ['update', review.PAGES_WORKFLOW],
                          'verification_run': 1})
    writer = {'name': 'update', 'headSha': 'b' * 40, 'producedSha': sha, 'status': 'completed',
              'conclusion': 'failure', 'databaseId': 1, 'attempt': 1}
    bundle.save('verification-run', writer)
    pages = {**writer, 'name': review.PAGES_WORKFLOW, 'headSha': sha, 'databaseId': 2,
             'conclusion': 'success'}
    runs = iter(([], [pages]))

    def github(*args):
        if args[:2] == ('run', 'list'):
            return json.dumps(next(runs))
        if '--log' in args:
            return f'full log for {args[2]}'
        return json.dumps(writer) if args[:2] == ('run', 'view') else '[]'

    monkeypatch.setattr(review, 'gh', github)
    monkeypatch.setattr(review.time, 'sleep', lambda _: None)
    result = review.wait_workflows(bundle)
    assert result['state'] == 'failed' and result['passed'] is False
    assert (bundle.out / 'workflows/2-1.log').read_text() == 'full log for 2'


@pytest.mark.parametrize('message,passed', [
    ('recorded delivery at ' + 'a' * 40, True),
    ('a' * 40 + ' already reconciled', True),
    ('recorded delivery at ' + 'b' * 40, False),
    ('Pages build of ' + 'a' * 40 + ': superseded', False),
])
def test_indexnow_review_requires_the_exact_delivery_log(tmp_path, monkeypatch, message, passed):
    sha = 'a' * 40
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    monkeypatch.setattr(review, 'scoped', lambda bundle: {
        'sha': sha, 'workflows': ['indexnow'], 'indexnow_dispatch': True,
    })
    run = {'name': 'indexnow', 'headSha': sha, 'status': 'completed', 'conclusion': 'success',
           'databaseId': 1, 'attempt': 1}

    def github(command, subcommand, *args):
        if (command, subcommand) == ('run', 'list'):
            return json.dumps([run])
        if (command, subcommand) == ('run', 'view'):
            return 'ping\tdate\tindexnow: ' + message + '\n'
        assert (command, subcommand) == ('pr', 'list')
        return '[]'

    monkeypatch.setattr(review, 'gh', github)
    assert review.wait_workflows(bundle, timeout=0)['passed'] is passed


@pytest.mark.parametrize('fault', [None, 'missing job', 'wrong attempt', 'empty log', 'wrong delivery'])
def test_workflow_recovers_logs_for_the_selected_attempt(tmp_path, monkeypatch, fault):
    sha = 'a' * 40
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    bundle.save('scope', {'sha': sha, 'base': 'b' * 40, 'workflows': ['indexnow'],
                          'indexnow_dispatch': True})
    run = {'name': 'indexnow', 'headSha': sha, 'status': 'completed', 'conclusion': 'success',
           'databaseId': 7, 'attempt': 2}
    job = {'id': 8, 'status': 'completed', 'conclusion': 'success', 'run_id': 7,
           'run_attempt': 2, 'head_sha': sha, 'steps': [{'name': 'Send'}]}
    jobs = [{'total_count': 3, 'jobs': [job]},
            {'total_count': 3, 'jobs': [{**job, 'id': 9, 'steps': []},
                                        {**job, 'id': 10, 'conclusion': 'skipped', 'steps': []}]}]
    if fault == 'missing job':
        jobs.pop()
    if fault == 'wrong attempt':
        jobs[1]['jobs'][0]['run_attempt'] = 1
    destination = 'b' * 40 if fault == 'wrong delivery' else sha
    logs = {8: f'timestamp indexnow: recorded delivery at {destination}\n',
            9: '' if fault == 'empty log' else 'timestamp second job\n'}

    def github(*args):
        if args[:2] == ('run', 'list'):
            return json.dumps([run])
        if args[:2] == ('run', 'view'):
            assert args[-3:] == ('--attempt', '2', '--log')
            raise RuntimeError('gh failed: failed to get run log: unexpected EOF')
        if args[0] == 'api':
            if args[-1].endswith('/attempts/2/jobs?per_page=100'):
                assert '--paginate' in args and '--slurp' in args
                return json.dumps(jobs)
            return logs[int(args[-1].split('/')[-2])]
        assert args[:2] == ('pr', 'list')
        return '[]'

    monkeypatch.setattr(review, 'gh', github)
    if fault in {'missing job', 'wrong attempt', 'empty log'}:
        with pytest.raises(RuntimeError, match='exact-attempt job logs'):
            review.wait_workflows(bundle, timeout=0)
        assert bundle.load('workflows') is None
        return
    result = review.wait_workflows(bundle, timeout=0)
    assert result['passed'] is (fault is None)
    assert review.integrity(bundle) == []
    assert (bundle.out / 'workflows/7-2.log').read_text() == ''.join(logs.values())
    assert json.loads((bundle.out / 'workflows/7-2/jobs.json').read_text()) == jobs


@pytest.mark.parametrize('every,timeout', [(float('nan'), 900), (15, float('inf')),
                                           (0, 900), (15, -1)])
def test_invalid_workflow_wait_bounds_fail_before_network_access(monkeypatch, every, timeout):
    monkeypatch.setattr(review, 'scoped', lambda bundle: {'sha': 'a' * 40, 'workflows': ['ci']})
    monkeypatch.setattr(review, 'gh', lambda *args: pytest.fail('invalid bounds queried GitHub'))
    with pytest.raises(ValueError, match='poll interval|timeout'):
        review.wait_workflows(None, every=every, timeout=timeout)


@pytest.mark.parametrize('timeout', [0, 2])
def test_workflow_polling_does_not_sleep_past_its_deadline(tmp_path, monkeypatch, timeout):
    clock = [0.0]
    def advance(seconds):
        clock[0] += seconds
    monkeypatch.setattr(review.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(review.time, 'sleep', advance)
    monkeypatch.setattr(review, 'scoped', lambda bundle: {'sha': 'a' * 40, 'workflows': ['ci']})
    monkeypatch.setattr(review, 'gh', lambda *args: '[]')
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    result = review.wait_workflows(bundle, every=15, timeout=timeout)
    assert result['state'] == 'waiting' and result['passed'] is False
    assert clock[0] == timeout


@respx.mock
async def test_publication_retries_network_failures_but_preserves_a_wrong_body(tmp_path):
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    respx.get('https://site.example/index.json').mock(side_effect=[
        httpx.Response(503), httpx.Response(200, content=b'old tree')])
    async with httpx.AsyncClient() as client:
        result = await review.fetch(client, 'https://site.example/index.json', bundle,
                                    expected=b'new tree', backoff=0)
    assert result['passed'] is False
    assert [a['status'] for a in result['attempts']] == [503, 200]
    assert (bundle.out / result['attempts'][-1]['file']).read_bytes() == b'old tree'


@respx.mock
@pytest.mark.parametrize('page', [False, True])
async def test_review_retains_a_503_without_retrying_before_its_advertised_wait(tmp_path, page):
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    route = respx.get('https://vendor.example/pricing').respond(
        503, headers={'Retry-After': '120'}, text='Temporarily unavailable')
    async with httpx.AsyncClient() as client:
        result = await review.fetch(client, 'https://vendor.example/pricing', bundle, backoff=0, page=page)
    assert not result['passed']
    assert route.call_count == 1
    assert len(result['attempts']) == 1
    assert result['attempts'][0]['retry_after'] == '120'
    assert (bundle.out / result['file']).read_text() == 'Temporarily unavailable'


@respx.mock
async def test_publication_checks_excluded_readmes_on_github_and_served_assets_on_pages(tmp_path, monkeypatch):
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    sha = 'a' * 40
    paths = ['README.md', 'assets/README.md', 'configs/README.md',
             'assets/model-name.js', 'configs/codex/litellm.config.toml']
    bundle.save('scope', {'base': 'b' * 40, 'sha': sha, 'paths': paths,
                          'workflows': ['pages build and deployment']})
    bundle.save('workflows', {'sha': sha, 'passed': True, 'runs': [{
        'name': 'pages build and deployment', 'headSha': sha,
        'status': 'completed', 'conclusion': 'success'}]})
    monkeypatch.setattr(review, 'PAGES_URL', 'https://site.example')
    monkeypatch.setattr(review, 'REPO_URL', 'https://github.com/example/repo')
    monkeypatch.setattr(review, 'blob', lambda repo, ref, path: path.encode())
    raw = f'https://raw.githubusercontent.com/example/repo/{sha}/'
    respx.route(url__startswith=raw).mock(
        side_effect=lambda request: httpx.Response(200, content=str(request.url).removeprefix(raw).encode()))
    def served(request):
        path = str(request.url).removeprefix('https://site.example/')
        return httpx.Response(404 if path.endswith('README.md') else 200, content=path.encode())
    respx.route(url__startswith='https://site.example/').mock(side_effect=served)
    result = await review.publication(bundle)
    assert result['passed'], [c for c in result['checks'] if not c['passed']]
    checked = {(c['kind'], c['path']) for c in result['checks']}
    for path in paths[:3]:
        assert ('source', path) in checked
        assert ('served', path) not in checked
    for path in paths[3:]:
        assert ('source', path) in checked
        assert ('served', path) in checked

    # A later scout failure leaves the deployed bytes independently checkable.
    scope = bundle.load('scope')
    scope['workflows'].append('update')
    bundle.save('scope', scope)
    workflows = bundle.load('workflows')
    workflows.update(passed=False, state='failed')
    workflows['runs'].append({'name': 'update', 'headSha': sha,
                              'status': 'completed', 'conclusion': 'failure'})
    bundle.save('workflows', workflows)
    failed = await review.publication(bundle)
    assert not failed['passed'] and failed['bytes_passed'] and failed['checks']
    assert all(check['passed'] for check in failed['checks'])


@pytest.mark.parametrize('served_status', [404, 200])
@respx.mock
async def test_publication_checks_deleted_profiles_and_rejects_stale_served_files(tmp_path, push_repo, monkeypatch, served_status):
    repo, _, _ = push_repo
    profile = 'configs/codex/retired.config.toml'
    files = ['index.html', 'llms.txt', 'history.jsonl', 'configs/opencode.json',
             'configs/free-llm.env.example', 'feed.xml', profile]
    for path in files:
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(path)
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: publish profile'], check=True)
    base = review.revision(repo, 'HEAD')
    (repo / profile).unlink()
    subprocess.run(['git', '-C', str(repo), 'add', '-u'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: archive provider'], check=True)
    bundle = review.Bundle(repo / '.evidence/deleted', repo)
    scope = review.prepare(repo, base, 'HEAD', bundle)
    sha = scope['sha']
    bundle.save('workflows', {'sha': sha, 'passed': True, 'runs': [
        {'name': name, 'headSha': sha, 'status': 'completed', 'conclusion': 'success'}
        for name in scope['workflows']]})
    monkeypatch.setattr(review, 'PAGES_URL', 'https://site.example')
    monkeypatch.setattr(review, 'REPO_URL', 'https://github.com/example/repo')
    raw = f'https://raw.githubusercontent.com/example/repo/{sha}/'
    def response(request, prefix, deleted_status):
        path = str(request.url).removeprefix(prefix)
        return httpx.Response(deleted_status, content=b'old profile') if path == profile else httpx.Response(
            200, content=review.blob(repo, sha, path))
    respx.route(url__startswith=raw).mock(side_effect=lambda request: response(request, raw, 404))
    respx.route(url__startswith='https://site.example/').mock(
        side_effect=lambda request: response(request, 'https://site.example/', served_status))
    result = await review.publication(bundle)
    assert result['passed'] is (served_status == 404)
    deleted = [check for check in result['checks'] if check['path'] == profile]
    assert {check['kind'] for check in deleted} == {'source', 'served'}
    assert all(check['expected_status'] == 404 for check in deleted)
    assert next(check for check in deleted if check['kind'] == 'source')['passed']


@respx.mock
async def test_rate_limited_source_is_not_retried_or_treated_as_a_changed_quote(tmp_path):
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    respx.get('https://vendor.example/catalog').respond(429, headers={'Retry-After': '120'})
    async with httpx.AsyncClient() as client:
        result = await review.fetch(client, 'https://vendor.example/catalog', bundle, backoff=0)
    assert result['passed'] is False
    assert len(result['attempts']) == 1
    assert result['attempts'][0]['retry_after'] == '120'


def test_client_success_requires_the_fresh_answer_a_tool_and_no_error():
    good = [{'type': 'tool_use', 'part': {'type': 'tool', 'state': {'status': 'completed', 'output': 'fresh-marker'}}},
            {'type': 'text', 'part': {'type': 'text', 'text': 'fresh-marker'}},
            {'type': 'step_finish', 'part': {'type': 'step-finish', 'reason': 'stop'}}]
    assert review.client_result('opencode', 0, good, 'fresh-marker')['passed']
    for code, events in ((1, good), (0, good[:1]), (0, good[1:]), (0, good[:2]),
                         (0, good + [{'type': 'error'}])):
        assert not review.client_result('opencode', code, events, 'fresh-marker')['passed']
    assert not review.client_result('opencode', 0, good, 'different-marker')['passed']


@pytest.mark.parametrize('mode, help_stream', [
    ('--standalone', 'stdout'), ('--pure', 'stderr'), (None, 'stdout'),
])
def test_live_client_uses_the_binarys_isolated_run_mode(tmp_path, opencode_peer, mode, help_stream):
    binary = tmp_path / 'opencode'
    binary.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
mode = ''' + repr(mode) + '''
help_stream = ''' + repr(help_stream) + '''
if args == ['run', '--help']:
    print((mode or '') + '\\n--auto', file=getattr(sys, help_stream))
    sys.exit(0)
assert mode in args and '--auto' not in args
config = json.loads(Path(os.environ['OPENCODE_CONFIG']).read_text())
path = Path('audit-marker.txt').resolve()
if mode == '--standalone':
    assert config['permissions'] == [
        {'action': '*', 'resource': '*', 'effect': 'deny'},
        {'action': 'read', 'resource': path.name, 'effect': 'allow'},
    ]
else:
    assert config['permission'] == {'*': 'deny', 'read': {'*': 'deny', str(path): 'allow'}}
marker = path.read_text().strip()
''' + opencode_peer + '''for event in [
    {'type':'tool_use','part':{'type':'tool','state':{'status':'completed','output':marker}}},
    {'type':'text','part':{'type':'text','text':marker}},
    {'type':'step_finish','part':{'type':'step-finish','reason':'stop'}}
]:
    print(json.dumps(event))
''')
    binary.chmod(0o755)
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    result = review.live_client(bundle, 'opencode', str(binary), 'vendor', 'alpha')
    if mode is None:
        assert not result['passed']
        assert 'no supported isolated run mode' in result['launch_error']
        assert result['command'] == []
        return
    assert result['passed'], (bundle.out / result['evidence'] / 'stderr.log').read_text()


def test_live_client_records_the_selected_timeout_and_keeps_partial_output(tmp_path, opencode_peer, monkeypatch):
    def run(args, **kwargs):
        if '--help' in args:
            return subprocess.CompletedProcess(args, 0, b'--standalone', b'')
        assert kwargs['timeout'] == 345
        raise subprocess.TimeoutExpired(args, kwargs['timeout'], output=b'partial')

    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    monkeypatch.setattr(review.subprocess, 'run', run)
    result = review.live_client(bundle, 'opencode', 'opencode', 'vendor', 'alpha', timeout=345)
    assert not result['passed'] and result['timed_out']
    assert result['timeout_seconds'] == 345 and result['elapsed_seconds'] >= 0
    files = bundle.out / result['evidence']
    assert (files / 'stdout.jsonl').read_bytes() == b'partial'
    assert b'345-second timeout' in (files / 'stderr.log').read_bytes()


def test_report_keeps_missing_phases_and_failed_live_calls_visible(tmp_path):
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    bundle.save('scope', {'sha': 'a' * 40})
    bundle.save('client-opencode', {'passed': False, 'status': 429})
    result = review.report(bundle)
    assert not result['complete']
    assert 'publication' in result['missing']
    assert 'judgment' in result['missing']
    assert 'client-opencode' in result['failed']
    assert result['human_review_required']


def test_browser_plan_checks_each_changed_content_once_and_bounds_shared_controls(tmp_path, monkeypatch, history_repo):
    from freetier_radar import review_browser

    repo = history_repo
    bundle = review.Bundle(repo / '.evidence', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    rows = [{'id': f'vendor-{i}', 'name': f'Vendor {i}', 'models': [],
             'page': f'https://site.example/providers/vendor-{i}/'} for i in range(40)]
    scope['rows'] = [row['id'] for row in rows]
    bundle.save('scope', scope)
    index = {'entries': rows, 'models': [{'family': 'beta', 'tier': 'strong',
                                         'rows': [], 'page': 'https://site.example/models/beta/'}]}
    monkeypatch.setattr(review_browser, 'index_at', lambda *args, **kwargs: index)
    plan = review_browser.browser_plan(bundle)
    provider_cases = [case for case in plan['cases'] if '/provider/' in case]
    assert {case for case in provider_cases if case.startswith('1440/light/')} == {
        '1440/light/provider/' + row['id'] for row in rows}
    assert len(provider_cases) <= len(rows) + 12
    assert any(case.startswith('375/dark/provider/') for case in provider_cases)
    assert any(case.startswith('320/light/provider/') for case in provider_cases)


def test_browser_plan_keeps_page_checks_but_only_repeats_search_for_changed_discovery_facts(monkeypatch, history_repo):
    from freetier_radar import review_browser

    bundle = review.Bundle(history_repo / '.evidence', history_repo)
    scope = review.prepare(history_repo, 'HEAD~1', 'HEAD', bundle)
    models = [{'family': name, 'tier': None, 'rows': [name], 'page': f'https://site.example/models/{name}/'}
              for name in ('freshness', 'new-tier', 'changed-limit')]
    rows = [{'id': m['family'], 'name': m['family'], 'limits': 'ordinary limit',
             'last_verified': '2026-11-19', 'probe_failures': 0, 'provisional': True} for m in models]
    scope['families'] = [m['family'] for m in models]
    scope['rows'] = [r['id'] for r in rows]
    bundle.save('scope', scope)

    old = {'entries': rows, 'models': models}
    current = {'entries': [{**rows[0], 'last_verified': '2026-11-23', 'probe_failures': 1,
                            'provisional': False},
                           rows[1], {**rows[2], 'limits': 'documented lower limit'}],
               'models': [models[0], {**models[1], 'tier': 'strong'}, models[2]]}
    monkeypatch.setattr(review_browser, 'index_at',
                        lambda revision, **kwargs: current if revision == scope['sha'] else old)
    monkeypatch.setattr(review_browser, '_client_configs',
                        lambda *args: {'opencode': [{'id': 'freshness'}]})

    coverage = review_browser.browser_plan(bundle)['coverage']
    for family in scope['families']:
        assert coverage[f'1440/light/model/{family}'] == 'changed-content'
        for kind in ('search', 'browse'):
            case = f'1440/light/{kind}/{family}'
            assert (coverage.get(case) == 'changed-content') is (family != 'freshness')
    assert any(case.startswith('375/dark/search/') for case in coverage)


@pytest.mark.parametrize('path', ['CONTRIBUTING.md', 'src/freetier_radar/prober.py'])
def test_browser_plan_does_not_repeat_unchanged_ui_for_internal_changes(tmp_path, path, history_repo):
    from freetier_radar.review_browser import browser_plan

    repo = history_repo
    target = repo / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('Internal change\n')
    subprocess.run(['git', '-C', str(repo), 'add', path], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'fix: internal fixture'], check=True)
    bundle = review.Bundle(repo / '.evidence', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    assert scope['rows'] == scope['families'] == []
    assert browser_plan(bundle)['cases'] == []


def test_shared_layout_change_covers_provider_states_without_rechecking_all_content(tmp_path, monkeypatch, history_repo):
    from freetier_radar import review_browser

    repo = history_repo
    target = repo / '_layouts/default.html'
    target.parent.mkdir()
    target.write_text('<main>{{ content }}</main>\n')
    subprocess.run(['git', '-C', str(repo), 'add', '_layouts'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'fix: layout fixture'], check=True)
    bundle = review.Bundle(repo / '.evidence', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    rows = [{'id': f'vendor-{i}', 'name': f'Vendor {i}', 'models': [],
             'page': f'https://site.example/providers/vendor-{i}/'} for i in range(40)]
    rows.append({'id': 'folded', 'name': 'Folded', 'models': [], 'duplicate_of': 'vendor-0',
                 'page': 'https://site.example/providers/folded/'})
    monkeypatch.setattr(review_browser, 'index_at', lambda *args, **kwargs: {'entries': rows, 'models': []})
    plan = review_browser.browser_plan(bundle)
    assert scope['rows'] == []
    provider_cases = [case for case in plan['cases'] if '/provider/' in case]
    assert 0 < len(provider_cases) < len(rows)
    assert any(case.startswith('375/dark/provider/') for case in provider_cases)
    assert all(plan['coverage'][case] == 'shared-layout' for case in provider_cases)
    assert {case.rsplit('/', 1)[-1] for case in provider_cases} <= {row['id'] for row in plan['rows']}
    assert plan['folded_targets']['vendor-0']['name'] == 'Vendor 0'


def test_browser_plan_covers_changed_families_and_import_rejects_partial_or_wrong_runs(tmp_path, history_repo):
    repo = history_repo
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    from freetier_radar.review_browser import browser_plan, accept_browser
    plan = browser_plan(bundle)
    assert [m['family'] for m in plan['models']] == ['beta']
    assert plan['widths'] == [1440, 375, 320]
    assert plan['schemes'] == ['light', 'dark']
    result = {'sha': plan['sha'], 'passed': True, 'records': [], 'pageErrors': []}
    assert not accept_browser(bundle, result, plan)['passed']
    result['records'] = [{'id': id} for id in plan['cases']]
    assert accept_browser(bundle, result, plan)['passed']
    result['sha'] = 'wrong'
    assert not accept_browser(bundle, result, plan)['passed']
    result['sha'] = plan['sha']
    result['records'].append(result['records'][0])
    assert not accept_browser(bundle, result, plan)['passed']


@pytest.mark.skipif(shutil.which('node') is None, reason='needs node to run the browser check')
def test_browser_compares_visible_catalog_limits_with_the_committed_markdown(history_repo):
    from freetier_radar.review_browser import browser_script
    from test_page_catalog import catalog_data

    repo = history_repo
    index_path = repo / 'index.json'
    index = json.loads(index_path.read_text())
    row = index['entries'][0]
    row['page_catalog'] = catalog_data()
    row['limits'] = ("**Alpha**: unmetered offer.\n\n"
                     "Beta: 10 hours with the whole allowance. See the [plan](https://vendor.example/plan).")
    index_path.write_text(json.dumps(index))
    subprocess.run(['git', '-C', str(repo), 'add', 'index.json'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'test: catalog limits'], check=True)
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    bundle.save('scope', {**bundle.load('scope'), 'rows': [row['id']]})
    script = browser_script(bundle)
    plan = bundle.load('browser-plan')
    # Run the generated browser check on a Limits section followed by Evidence.
    check = script.split("if(JSON.stringify(headings)!==JSON.stringify(expected))", 1)[1]
    check = check[check.index('if(row.page_catalog) {'):check.index('if(row.archived) {')]
    harness = """
        const {row, plan} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        const plain = value => value.replace(/\\s+/g, ' ').trim();
        async function verify(paragraphs, hidden = false) {
          let node = {tagName:'P', innerText:'Beta: 10 hours with the whole allowance. See the plan.'};
          node = {tagName:'H2', nextElementSibling:node};
          for(const text of [...paragraphs].reverse()) {
            node = {tagName:'P', innerText:text, nextElementSibling:node, checkVisibility:()=>!hidden};
          }
          const body = {getByRole:()=>({evaluate:fn=>fn({nextElementSibling:node})})};
          CHECK
        }
        (async()=>{
          const alpha = 'Alpha: unmetered offer.';
          const beta = 'Beta: 10 hours with the whole allowance. See the plan.';
          await verify([alpha, beta]);
          for(const bad of [[alpha], [alpha, beta.replace('10','30')], [alpha, beta, beta]]) {
            await require('assert').rejects(verify(bad), /Provider catalog limits/);
          }
          await require('assert').rejects(verify([alpha, beta], true), /Provider catalog limits/);
        })().catch(error=>{console.error(error);process.exitCode=1;});
    """.replace('CHECK', check)
    result = subprocess.run(['node', '-e', harness], input=json.dumps({'row': row, 'plan': plan}),
                            text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr


@pytest.mark.skipif(shutil.which('node') is None, reason='needs node to run the browser check')
@pytest.mark.parametrize('count', [0, 1, 2])
def test_browser_model_count_accepts_rendered_pages_and_rejects_wrong_intro(count):
    from datetime import timedelta
    from freetier_radar.render import build_model_page
    from test_render import TODAY, make

    entries = [make(id=f'vendor-{i}', name=f'Vendor {i}',
                    models=[{'family': 'qwen3.8-27b'}]) for i in range(count)]
    if not count:
        entries = [make(models=[{'family': 'qwen3.8-27b'}], last_verified=TODAY - timedelta(days=90))]
    text = build_model_page('qwen3.8-27b', entries, [], TODAY).replace('**', '')
    script = (Path(__file__).resolve().parents[1] / 'templates/review-browser.js.j2').read_text()
    check = script.split('const text=await body.innerText();', 1)[1].split('await folds(body);', 1)[0]
    harness = """const {text,model}=JSON.parse(require('fs').readFileSync(0,'utf8'));
        const body={locator:()=>({count:async()=>model.rows.length})};
        (async()=>{ CHECK })().catch(e=>{console.error(e.message);process.exitCode=1;});""".replace('CHECK', check)
    model = {'family': 'qwen3.8-27b', 'rows': [f'vendor-{i}' for i in range(count)]}

    def run(value):
        return subprocess.run(['node', '-e', harness], input=json.dumps({'text': value, 'model': model}),
                              capture_output=True, text=True, timeout=30)

    result = run(text)
    assert result.returncode == 0, result.stderr
    if count:
        prefix = 'One row on the list' if count == 1 else f'{count} rows on the list'
        assert run(text.replace(prefix, 'Wrong count on the list')).returncode != 0


def test_report_rejects_present_but_unproven_phases(tmp_path):
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    bundle.save('scope', {'sha': 'a' * 40})
    for phase in ('sources', 'workflows', 'publication', 'browser'):
        bundle.save(phase, {'sha': 'a' * 40})
    assert not review.report(bundle)['complete']


def test_browser_import_rejects_a_complete_stale_plan(tmp_path, history_repo):
    repo = history_repo
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    from freetier_radar.review_browser import browser_plan, accept_browser
    plan = {**browser_plan(bundle), 'sha': 'b' * 40}
    result = {'sha': plan['sha'], 'passed': True,
              'records': [{'id': case} for case in plan['cases']]}
    assert not accept_browser(bundle, result, plan)['passed']


def test_client_requires_a_completed_turn_and_actual_marker_in_tool_output():
    events = [{'type': 'item.completed', 'item': {'type': 'command_execution',
              'exit_code': 0, 'aggregated_output': 'marker'}},
              {'type': 'item.completed', 'item': {'type': 'agent_message', 'text': 'marker'}}]
    assert not review.client_result('codex', 0, events, 'marker')['passed']
    assert review.client_result('codex', 0, events + [{'type': 'turn.completed'}], 'marker')['passed']
    events[0]['item']['aggregated_output'] = 'something else'
    assert not review.client_result('codex', 0, events + [{'type': 'turn.completed'}], 'marker')['passed']


@pytest.mark.parametrize('client', ['opencode', 'codex'])
@pytest.mark.parametrize(('answer', 'marker', 'passed'), [
    ('fresh-marker', 'fresh-marker', True),
    ('  fresh-marker\n', 'fresh-marker', True),
    ('The file contains fresh-marker', 'fresh-marker', False),
    ('fresh-marker but the read failed', 'fresh-marker', False),
    ('fresh-marker\nfresh-marker', 'fresh-marker', False),
    ('```\nfresh-marker\n```', 'fresh-marker', False),
    ('another-marker', 'fresh-marker', False),
    ('', '', False),
])
def test_client_cycle_requires_the_exact_nonempty_final_answer(client, answer, marker, passed):
    if client == 'opencode':
        events = [
            {'type': 'tool_use', 'part': {'type': 'tool', 'state': {'status': 'completed', 'output': marker}}},
            {'type': 'text', 'part': {'type': 'text', 'text': answer}},
            {'type': 'step_finish', 'part': {'type': 'step-finish', 'reason': 'stop'}},
        ]
    else:
        events = [
            {'type': 'item.completed', 'item': {'type': 'command_execution', 'exit_code': 0, 'aggregated_output': marker}},
            {'type': 'item.completed', 'item': {'type': 'agent_message', 'text': answer}},
            {'type': 'turn.completed'},
        ]
    result = review.client_result(client, 0, events, marker)
    assert result['fresh_marker_in_answer'] is passed
    assert result['passed'] is passed


@respx.mock
async def test_network_errors_are_retained_before_a_successful_retry(tmp_path):
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    respx.get('https://site.example/').mock(side_effect=[httpx.ConnectError('offline'),
                                                     httpx.Response(200, content=b'ok')])
    async with httpx.AsyncClient() as client:
        result = await review.fetch(client, 'https://site.example/', bundle, backoff=0)
    assert result['passed']
    assert len(result['attempts']) == 2
    assert result['attempts'][0]['error']


def test_real_prepare_cli_links_to_the_artifact_it_created(tmp_path, history_repo):
    import sys
    repo = history_repo
    out = repo / '.evidence'
    run = subprocess.run([sys.executable, '-c', 'from freetier_radar.review import main; main()',
                          '--root', str(repo), '--out', str(out), 'prepare', '--base', 'HEAD~1'],
                         capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    summary = json.loads(run.stdout)
    assert Path(summary['evidence']).is_file()
    assert summary['sha'] == json.loads((out / 'scope.json').read_text())['sha']


def test_prepare_cli_can_retry_a_failed_first_attempt_in_the_same_directory(tmp_path, history_repo):
    import sys
    repo = history_repo
    out = repo / '.evidence'
    command = [sys.executable, '-c', 'from freetier_radar.review import main; main()',
               '--root', str(repo), '--out', str(out), 'prepare', '--base']
    failed = subprocess.run([*command, 'missing-ref'], capture_output=True, text=True)
    assert failed.returncode == 1
    assert 'cannot resolve commit' in failed.stderr
    retry = subprocess.run([*command, 'HEAD~1'], capture_output=True, text=True)
    assert retry.returncode == 0, retry.stderr
    assert json.loads(retry.stdout)['sha'] == review.revision(repo, 'HEAD')


def test_failed_prepare_preserves_its_existing_commit_binding_and_invalidates_the_phase(tmp_path, history_repo):
    import sys
    repo = history_repo
    bundle = review.Bundle(repo / '.evidence', repo)
    original = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    command = [sys.executable, '-c', 'from freetier_radar.review import main; main()',
               '--root', str(repo), '--out', str(bundle.out), 'prepare', '--base']
    failed = subprocess.run([*command, 'HEAD'], capture_output=True, text=True)
    assert failed.returncode == 1
    current = review.Bundle(bundle.out, repo)
    scope = current.load('scope')
    assert (scope['base'], scope['sha']) == (original['base'], original['sha'])
    assert scope['passed'] is False
    with pytest.raises(ValueError, match='run prepare first'):
        review.scoped(current)
    retry = subprocess.run([*command, 'HEAD~1'], capture_output=True, text=True)
    assert retry.returncode == 0, retry.stderr
    assert review.scoped(review.Bundle(bundle.out, repo))['base'] == original['base']


def test_prepare_error_does_not_reregister_a_tampered_scope_as_valid_evidence(tmp_path, history_repo):
    import sys
    repo = history_repo
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    (bundle.out / 'scope.json').write_text('corrupt scope')
    run = subprocess.run([sys.executable, '-c', 'from freetier_radar.review import main; main()',
                          '--root', str(repo), '--out', str(bundle.out), 'prepare', '--base', 'HEAD~1'],
                         capture_output=True, text=True)
    assert run.returncode == 1
    assert 'changed evidence: scope' in run.stderr
    assert 'Traceback' not in run.stderr
    current = review.Bundle(bundle.out, repo)
    assert current.load('prepare-error')['passed'] is False
    assert (bundle.out / 'scope.json').read_text() == 'corrupt scope'
    assert review.integrity(current)


def test_bundle_lock_rejects_parallel_writers_and_releases_after_close(tmp_path):
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    first = review.lock_bundle(bundle)
    try:
        with pytest.raises(ValueError, match='another review phase'):
            review.lock_bundle(bundle)
    finally:
        first.close()
    second = review.lock_bundle(bundle)
    second.close()


def test_existing_unregistered_phase_cannot_be_used_as_evidence(tmp_path):
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    (bundle.out / 'sources.json').write_text('{"passed": true}')
    with pytest.raises(ValueError, match='unregistered evidence'):
        bundle.load('sources')


def test_failed_cli_replaces_an_older_green_phase_with_a_persisted_error(tmp_path, history_repo):
    import sys
    repo = history_repo
    bundle = review.Bundle(repo / '.evidence', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    bundle.save('browser', {'sha': scope['sha'], 'passed': True})
    result_file = tmp_path / 'result.json'
    result_file.write_text('{}')
    run = subprocess.run([sys.executable, '-c', 'from freetier_radar.review import main; main()',
                          '--root', str(repo), '--out', str(bundle.out), 'browser', '--result', str(result_file)],
                         capture_output=True, text=True)
    assert run.returncode == 1
    saved = review.Bundle(bundle.out, repo).load('browser')
    assert saved['passed'] is False
    assert 'generate the browser plan first' in saved['error']


def test_prepare_cannot_reuse_green_evidence_for_a_wider_scope_at_the_same_head(tmp_path, history_repo):
    repo = history_repo
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD', 'HEAD', bundle)
    with pytest.raises(ValueError, match='different commits'):
        review.prepare(repo, 'HEAD~1', 'HEAD', bundle)


def test_browser_rejects_malformed_json_objects_instead_of_raising_attribute_error(tmp_path, history_repo):
    repo = history_repo
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    from freetier_radar.review_browser import browser_plan, accept_browser
    plan = browser_plan(bundle)
    for result in ([], {'records': [None]}, {'records': 'wrong'}, {'records': [{'id': {}}]},
                   {'records': [{'id': 'readme', 'image_url': True}]}):
        with pytest.raises(ValueError):
            accept_browser(bundle, result, plan)


def test_report_requires_byte_checks_for_every_loaded_github_image(tmp_path, history_repo):
    repo = history_repo
    bundle = review.Bundle(repo / '.evidence', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    for phase in ('sources','workflows','publication','browser'):
        bundle.save(phase, {'sha': scope['sha'], 'passed': True})
    from freetier_radar.quality import CRITERIA
    proof = bundle.write('judgment/test.txt', b'Independent fixture findings')
    bundle.save('judgment', {'sha': scope['sha'], 'base': scope['base'], 'passed': True,
                            'paths': sorted(scope['paths']), 'decision': 'approve',
                            'model_eligibility': [{'row': row, 'families': families,
                                'plan': 'Free', 'payment': 'No payment', 'regions': 'All countries',
                                'limits': 'Unpublished', 'deadline': 'None', 'conflicts': 'None in fixture',
                                'conflict_status': 'none',
                                'checked_at': '2026-10-13T00:00:00+00:00',
                                'sources': ['https://vendor.example'], 'evidence': [proof]}
                                for row, families in scope['eligibility'].items()],
                            'criteria': {name: {'verdict': 'pass', 'finding': 'Reviewed ' + name,
                                                'evidence': [proof]} for name in CRITERIA}})
    bundle.save('browser-execution', {'sha': scope['sha'], 'records': [
        {'image_url': 'https://github.com/image.svg', 'image_path': 'assets/image.svg'}]})
    assert not review.report(bundle)['complete']
    bundle.save('publication', {'sha': scope['sha'], 'passed': True, 'checks': [
        {'url': 'https://github.com/image.svg', 'path': 'assets/image.svg', 'kind': 'github-image', 'passed': True}]})
    assert review.report(bundle)['complete']
    bundle.save('judgment', {'sha': scope['sha'], 'passed': True})
    report = review.report(bundle)
    assert not report['complete']
    assert any('independent review' in p for p in report['integrity_problems'])


def test_verification_log_must_prove_the_exact_produced_commit(tmp_path, history_repo):
    repo = history_repo
    sha = review.revision(repo, 'HEAD')
    run = {'name': 'update', 'status': 'completed', 'conclusion': 'success',
           'headSha': review.revision(repo, 'HEAD~1'), 'databaseId': 3, 'attempt': 1}
    log = 'step timestamp [main '+sha[:7]+'] chore: verification 2026-10-02'
    verified = review.produced_run(repo, sha, run, log, 'update')
    assert verified['headSha'] != sha
    assert verified['producedSha'] == sha
    failed = review.produced_run(repo, sha, {**run, 'conclusion': 'failure'}, log, 'update')
    assert review.workflow_state([failed], sha, {'update'}) == 'failed'
    for wrong_run, wrong_log in (({**run, 'status': 'in_progress'}, log),
                                 ({**run, 'name': 'ci'}, log), (run, 'dry run'),
                                 (run, log.replace(sha[:7], run['headSha'][:7])),
                                 (run, log.replace('verification ', 'verification-other '))):
        with pytest.raises(ValueError):
            review.produced_run(repo, sha, wrong_run, wrong_log, 'update')
    assert review.workflow_state([verified], sha, {'update'}) == 'passed'


@pytest.mark.parametrize('filename,name,subject', [
    ('update.yml', 'update', 'verification'),
    ('expire.yml', 'expire promotions', 'expire model promotions'),
])
@pytest.mark.parametrize('dispatched', [False, True])
def test_prepare_accepts_only_the_matching_main_writer_receipt(tmp_path, monkeypatch,
                                                              filename, name, subject, history_repo,
                                                              dispatched):
    import yaml
    repo = history_repo
    workflows = repo / '.github/workflows'
    workflows.mkdir(parents=True)
    for file, workflow_name in [('update.yml', 'update'), ('expire.yml', 'expire promotions'),
                                ('ci.yml', 'ci'), ('indexnow.yml', 'indexnow')]:
        triggers = {'push': {}} if file in {'ci.yml', 'indexnow.yml'} else {}
        if file == 'indexnow.yml' and dispatched:
            triggers['workflow_dispatch'] = {}
        (workflows / file).write_text(yaml.safe_dump({'name': workflow_name, 'on': triggers}))
    env = {**os.environ, 'GIT_AUTHOR_NAME': 'a reviewer', 'GIT_AUTHOR_EMAIL': 't@example.com',
           'GIT_COMMITTER_NAME': 'a reviewer', 'GIT_COMMITTER_EMAIL': 't@example.com'}
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True, env=env)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: fixture'], check=True, env=env)
    sha = review.revision(repo, 'HEAD')
    run = {'name': name, 'status': 'completed', 'conclusion': 'success',
           'headSha': review.revision(repo, 'HEAD~1'), 'databaseId': 3, 'attempt': 1}
    log = 'step timestamp [main '+sha[:7]+'] chore: '+subject+' 2026-10-11'
    monkeypatch.setattr(review, 'gh', lambda *args: log if '--log' in args else json.dumps(run))
    bundle = review.Bundle(repo / '.evidence/good', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle, verification_run=3)
    expected = {'pages build and deployment', name}
    if dispatched:
        expected.add('indexnow')
    assert set(scope['workflows']) == expected
    assert bundle.load('verification-run')['producedSha'] == sha
    assert log in (bundle.out / 'workflows/3-1.log').read_text()

    partial = 'Set up job: Checkout and install dependencies'
    jobs = [{'id': 42, 'run_id': run['databaseId'], 'run_attempt': run['attempt'],
             'head_sha': run['headSha'], 'status': 'completed', 'conclusion': 'success', 'steps': []}]

    def gh_with_partial_archive(*args):
        if '--log' in args:
            return partial
        if args[0] == 'run':
            return json.dumps(run)
        if '/attempts/1/jobs' in args[-1]:
            return json.dumps([{'total_count': len(jobs), 'jobs': jobs}])
        assert args[-1].endswith('/jobs/42/logs')
        return log

    monkeypatch.setattr(review, 'gh', gh_with_partial_archive)
    recovered = review.Bundle(repo / '.evidence/recovered', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', recovered, verification_run=3)
    assert recovered.load('verification-run')['producedSha'] == sha
    assert log in (recovered.out / 'workflows/3-1.log').read_text()
    assert (recovered.out / 'workflows/3-1.aggregate.log').read_text() == partial

    wrong_subject = 'verification' if filename == 'expire.yml' else 'expire model promotions'
    wrong_log = log.replace('chore: '+subject, 'chore: '+wrong_subject)
    monkeypatch.setattr(review, 'gh', lambda *args: wrong_log if '--log' in args else json.dumps(run))
    with pytest.raises(ValueError, match='exact produced commit'):
        review.prepare(repo, 'HEAD~1', 'HEAD', review.Bundle(repo / '.evidence/bad', repo),
                       verification_run=3)

def test_browser_plan_keeps_changed_archived_provider_pages(tmp_path, history_repo):
    repo = history_repo
    index = json.loads((repo / 'index.json').read_text())
    index['entries'][0]['archived'] = True
    (repo / 'index.json').write_text(json.dumps(index))
    env = {**os.environ, 'GIT_AUTHOR_NAME':'a reviewer','GIT_AUTHOR_EMAIL':'t@example.com',
           'GIT_COMMITTER_NAME':'a reviewer','GIT_COMMITTER_EMAIL':'t@example.com'}
    subprocess.run(['git','-C',str(repo),'add','.'],check=True,env=env)
    subprocess.run(['git','-C',str(repo),'commit','-qm','chore: fixture archive'],check=True,env=env)
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    from freetier_radar.review_browser import browser_plan
    plan = browser_plan(bundle)
    assert plan['rows'][0]['archived']
    assert '1440/light/provider/vendor' in plan['cases']
    assert 'vendor' in plan['representative_rows']


def test_scope_includes_registry_changes_not_exposed_in_the_public_index(tmp_path, history_repo):
    repo = history_repo
    (repo / 'registry.yaml').write_text('entries:\n  - id: vendor\n    probe:\n      endpoint: https://new.vendor.example/\n')
    env = {**os.environ, 'GIT_AUTHOR_NAME':'a reviewer','GIT_AUTHOR_EMAIL':'t@example.com',
           'GIT_COMMITTER_NAME':'a reviewer','GIT_COMMITTER_EMAIL':'t@example.com'}
    subprocess.run(['git','-C',str(repo),'add','.'],check=True,env=env)
    subprocess.run(['git','-C',str(repo),'commit','-qm','fix: fixture probe'],check=True,env=env)
    bundle = review.Bundle(repo / '.evidence', repo)
    scope = review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    assert scope['rows'] == ['vendor']

@respx.mock
@pytest.mark.parametrize('target_changed', [False, True])
async def test_sources_recheck_a_bound_model_card_beside_a_matching_identity_quote(tmp_path, target_changed, history_repo):
    from freetier_radar.models import Entry, save_registry
    repo=history_repo
    source='https://vendor.example/identity';target='https://maker.example/science-397b'
    entry=Entry.model_validate({
        'id':'vendor','name':'Vendor','url':'https://vendor.example','category':'aggregator',
        'offering':'Free chat models','free_part':'models','first_seen':'2026-09-01','last_verified':'2026-10-23',
        'models':[{'family':'science-397b'}],
        'api':{'base_url':'https://vendor.example/v1','model_ids':['science-free'],
               'model_bindings':{'science-free':{'family':'science-397b','source':source,
                                                'quote':'The science-free route','target':target}}},
        'probe':{'type':'api-models','endpoint':'https://vendor.example/models','require_zero_price':True}})
    save_registry(repo/'registry.yaml',[entry])
    subprocess.run(['git','-C',str(repo),'add','registry.yaml'],check=True)
    env={**os.environ,'GIT_AUTHOR_NAME':'a reviewer','GIT_AUTHOR_EMAIL':'t@example.com',
         'GIT_COMMITTER_NAME':'a reviewer','GIT_COMMITTER_EMAIL':'t@example.com'}
    subprocess.run(['git','-C',str(repo),'commit','-qm','fix: fixture identity'],check=True,env=env)
    bundle=review.Bundle(repo/'.evidence',repo);review.prepare(repo,'HEAD~1','HEAD',bundle)
    respx.get(entry.probe.endpoint).respond(200,json={'data':[{'id':'science-free','pricing':{'prompt':'0','completion':'0'}}]})
    respx.get(source).respond(200,text='<p>The science-free route</p><a href="'+
                              (target.replace('397b','35b') if target_changed else target)+'">Model card</a>')
    result=await review.sources(bundle,[])
    assert all(q['found'] for q in result['quotes'])
    assert result['passed'] is (not target_changed)
    assert any('model-card target' in note for record in result['model_checks'] for note in record['notes']) is target_changed


@respx.mock
@pytest.mark.parametrize('archived', [False, True])
async def test_sources_check_numeric_quota_binding_beside_a_matching_old_quote(tmp_path, archived, history_repo):
    from freetier_radar.models import Entry, save_registry
    repo = history_repo
    entry = Entry.model_validate({
        'id':'vendor','name':'Vendor','url':'https://vendor.example','category':'api-free-tier',
        'offering':'A free quota','first_seen':'2026-09-01','last_verified':'2026-10-05',
        'probe':{'type':'page-keywords','endpoint':'https://vendor.example/pricing',
                 'keywords':['Recurring free quota for chat']},
        'quotas':[{'amount':20,'unit':'requests','period':'minute','scope':'account',
                   'source':'https://vendor.example/limits','read':'constant',
                   'constant':'FREE_MODEL_RATE_LIMIT_RPM',
                   'quote':'Free models allow 20 requests per minute.'}]})
    if archived:
        from freetier_radar.models import Delisting
        entry.delisted = Delisting(on='2026-10-15', reason='free API allowance ended')
    save_registry(repo/'registry.yaml',[entry])
    subprocess.run(['git','-C',str(repo),'add','registry.yaml'],check=True)
    env = {**os.environ, 'GIT_AUTHOR_NAME':'a reviewer','GIT_AUTHOR_EMAIL':'t@example.com',
           'GIT_COMMITTER_NAME':'a reviewer','GIT_COMMITTER_EMAIL':'t@example.com'}
    subprocess.run(['git','-C',str(repo),'commit','-qm','fix: fixture quota'],check=True,env=env)
    bundle = review.Bundle(repo/'.evidence',repo)
    review.prepare(repo,'HEAD~1','HEAD',bundle)
    respx.get(entry.probe.endpoint).respond(200,text='Recurring free quota for chat')
    respx.get(entry.quotas[0].source).respond(200,text=
        '<p>Free models allow 20 requests per minute.</p><script>const FREE_MODEL_RATE_LIMIT_RPM=10;</script>')
    result = await review.sources(bundle, [])
    assert all(q['found'] for q in result['quotes'])
    assert result['passed'] is archived
    records = result['historical_checks']['quotas'] if archived else result['quotas']
    assert records[0]['notes'] == ['quota constant FREE_MODEL_RATE_LIMIT_RPM=10 (recorded 20)']
    if archived:
        assert not records[0]['passed']
        assert result['historical_rows'] == ['vendor']


@respx.mock
@pytest.mark.parametrize('age,unpublished', [(6, True), (7, True), (30, False)])
async def test_sources_require_a_current_review_of_unpublished_quota(tmp_path, monkeypatch, age, unpublished):
    from datetime import date, timedelta
    from test_render import make

    today = date(2026, 11, 9)
    source = 'https://vendor.example/limits'
    quote = 'Daily allowance shown in your dashboard' if unpublished else '50 requests per day'
    entry = make(quotas=[{'amount': None if unpublished else 50, 'unit': 'requests',
                         'period': 'day', 'scope': 'account', 'source': source,
                         'quote': quote, 'reviewed_on': today - timedelta(days=age)}])
    monkeypatch.setattr(review, 'now', lambda: today.isoformat() + 'T00:00:00+00:00')
    monkeypatch.setattr(review, 'blob', lambda *args: json.dumps({'entries': [entry.model_dump(mode='json')]}).encode())
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    bundle.save('scope', {'base': 'a' * 40, 'sha': 'b' * 40, 'rows': [entry.id], 'paths': []})
    respx.get(entry.probe.endpoint).respond(200, text='x-mini-2 free')
    respx.get(source).respond(200, text=quote)

    result = await review.sources(bundle, [])

    due = unpublished and age >= 7
    assert all(record['passed'] for record in result['checks'])
    assert all(record['found'] for record in result['quotes'])
    assert result['passed'] is (not due)
    assert result['quotas'][0]['notes'] == (['unresolved quota needs a fresh dated review'] if due else [])
    assert entry.quotas[0].amount == (None if unpublished else 50)
    assert entry.quotas[0].reviewed_on == today - timedelta(days=age)


@respx.mock
@pytest.mark.parametrize('reader,body,changed', [
    ('page', 'Free access is available in Japan.', False),
    ('page', 'Free access is available in France.', True),
    ('codes', '["JP"]', False),
    ('codes', '["JP", "FR"]', True),
    ('codes', '{"message": "No country list"}', True),
])
async def test_sources_recheck_recorded_regions_at_the_http_boundary(tmp_path, monkeypatch, reader, body, changed):
    from test_render import make

    source = 'https://vendor.example/regions'
    entry = make(border={'served': ['JP'], 'source': source, 'on': '2026-11-08', 'read': reader})
    monkeypatch.setattr(review, 'blob', lambda *args: json.dumps({'entries': [entry.model_dump(mode='json')]}).encode())
    bundle = review.Bundle(tmp_path / 'evidence', tmp_path)
    bundle.save('scope', {'base': 'a' * 40, 'sha': 'b' * 40, 'rows': [entry.id], 'paths': []})
    respx.get(entry.probe.endpoint).respond(200, text='x-mini-2 free')
    respx.get(source).respond(200, text=body)

    result = await review.sources(bundle, [])

    assert all(record['passed'] for record in result['checks'])
    assert result['passed'] is (not changed)
    assert bool(result['model_checks'][0]['notes']) is changed
    assert entry.border.served == ['JP']


@respx.mock
@pytest.mark.parametrize("role", ["historical", "shared", "extra"])
@pytest.mark.parametrize("archive", ["delisted", "retired"])
async def test_unread_historical_sources_stay_visible_without_certifying_current_use(tmp_path, monkeypatch, role, archive):
    import yaml
    from freetier_radar.models import _row_payload
    from test_render import make

    current = "https://current.example/pricing"
    past = "https://past.example/pricing"
    active = make(id="current", url="https://current.example", source_urls=[past] if role == "shared" else [current],
                  probe={"type": "page-keywords", "endpoint": current, "keywords": ["Recurring free quota for chat"]})
    historical = make(id="past", url="https://past.example", source_urls=[past],
                      probe={"type": "page-keywords", "endpoint": past, "keywords": ["Previous free quota for chat"]},
                      **({"delisted": {"on": "2026-10-15", "reason": "The old offer ended"}}
                         if archive == "delisted" else {"retired_on": "2026-10-15"}))
    monkeypatch.setattr(review, "blob", lambda *args: yaml.safe_dump({
        "entries": [_row_payload(active), _row_payload(historical)]}).encode())
    bundle = review.Bundle(tmp_path / "evidence", tmp_path)
    bundle.save("scope", {"base": "a" * 40, "sha": "b" * 40, "rows": ["current", "past"], "paths": []})
    respx.get(current).respond(200, text="Recurring free quota for chat")
    respx.get(past).respond(403, text="A blocked historical page is not current vendor evidence")
    result = await review.sources(bundle, [past] if role == "extra" else [])
    assert result["passed"] is (role == "historical")
    unread = next(r for r in result["checks"] if r["url"] == past)
    assert not unread["passed"] and unread["attempts"]
    if role == "historical":
        assert result["historical_checks"]["sources"] == [unread]
        assert not result["historical_checks"]["model_checks"][0]["passed"]
    else:
        assert unread not in result["historical_checks"].get("sources", [])
    assert all(r["passed"] for r in result["model_checks"])


def test_browse_strong_filter_uses_each_providers_measured_variants():
    from freetier_radar.review_browser import _strong_families

    held = {'family': 'flash-1214', 'aa_auto': False}
    rows = [
        {'id': 'measured', 'models': [{'family': 'flash-1214', 'tier': 'strong'}]},
        {'id': 'unconfirmed', 'models': [held]},
        {'id': 'other', 'models': [held, {'family': 'another', 'tier': 'frontier'}]},
        {'id': 'old', 'models': [{'family': 'predecessor', 'tier': 'strong', 'superseded_by': 'new'}]},
    ]
    assert _strong_families(rows) == {
        'measured': ['flash-1214'], 'unconfirmed': [], 'other': ['another'], 'old': [],
    }


def test_browser_batches_keep_full_coverage_and_do_not_accept_a_partial_run(tmp_path, history_repo):
    from freetier_radar.review_browser import accept_browser, browser_plan, browser_script
    repo = history_repo
    bundle = review.Bundle(repo/'.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    full = browser_plan(bundle)
    chosen = full['cases'][:2]
    script = browser_script(bundle, cases=chosen)
    assert 'selected_cases' in script
    assert bundle.load('browser-plan')['cases'] == full['cases']
    result = {'sha':full['sha'],'passed':True,'records':[{'id':case} for case in chosen]}
    assert not accept_browser(bundle, result, full)['passed']
    with pytest.raises(ValueError):
        browser_script(bundle, cases=['unknown'])


def test_browser_batching_preserves_every_assertion_from_the_full_script(tmp_path, history_repo):
    from freetier_radar.review_browser import browser_script
    repo = history_repo
    bundle = review.Bundle(repo/'.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    whole = browser_script(bundle)
    selected = browser_script(bundle, cases=bundle.load('browser-plan')['cases'][:1])
    assertions = lambda code: [line.strip() for line in code.splitlines() if 'throw Error' in line]
    assert assertions(whole) == assertions(selected)


@pytest.mark.parametrize('mode', ['no-strong', 'measured', 'measured-without-strong', 'unmeasured'])
def test_browser_readme_coverage_follows_the_actual_committed_render(tmp_path, mode, history_repo):
    from datetime import date
    from freetier_radar.models import Entry, save_registry
    from freetier_radar.render import render_readme
    from freetier_radar.review_browser import browser_plan, browser_script
    repo = history_repo
    row = Entry.model_validate({
        'id': 'vendor', 'name': 'Vendor', 'category': 'api-free-tier',
        'url': 'https://vendor.example', 'offering': 'Free models',
        'first_seen': '2026-07-19', 'last_verified': '2026-07-19',
        'models': [{'family': 'alpha', 'tier': None if mode in ('no-strong', 'measured-without-strong') else 'strong',
                    'aa_model': 'alpha' if mode.startswith('measured') else None}],
        'probe': {'type': 'page-keywords', 'endpoint': 'https://vendor.example/pricing',
                  'keywords': ['100 free requests per day']}})
    save_registry(repo / 'registry.yaml', [row])
    scores = {'read_on': '2026-07-19', 'source': 'https://artificialanalysis.ai/leaderboards/models',
              'top': {'slug': 'top', 'name': 'Top', 'index': 50}, 'median': 25,
              'families': {'alpha': {'slug': 'alpha', 'index': 40, 'estimated': False}}}
    render_readme(repo / 'registry.yaml', Path(__file__).resolve().parents[1] / 'templates',
                  repo / 'README.md', today=date(2026, 7, 19),
                  scores=scores if mode.startswith('measured') else None)
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'fix: render fixture'], check=True)
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    plan = browser_plan(bundle)
    assert plan['readme_model_list'] == mode.startswith('measured')
    assert len(plan['readme_images']) == (2 if mode.startswith('measured') else 1)
    assert [m['family'] for m in plan['readme_models']] == (['alpha'] if mode.startswith('measured') else [])
    assert any(alt.startswith('awesome-free-ai-coding') for alt in plan['readme_images'])
    assert [case for case in plan['cases'] if case.endswith('/readme')] == [
        f'{width}/light/readme' for width in plan['widths'][:2]
    ]
    assert sum('/readme-image/' in case for case in plan['cases']) == 4 * len(plan['readme_images'])
    script = browser_script(bundle)
    assert plan['readme_url'] == f"{plan['repository']}/tree/{plan['sha']}"
    assert 'await go(plan.readme_url);' in script
    assert ('await list.waitFor()' in script) == mode.startswith('measured')
    # A dirty worktree cannot hide the committed measured fold or invent one.
    (repo / 'README.md').write_text('uncommitted unrelated content')
    assert browser_plan(bundle)['readme_images'] == plan['readme_images']


def test_browser_plan_keeps_folded_targets_outside_the_changed_rows(tmp_path, history_repo):
    repo = history_repo
    index = json.loads((repo / 'index.json').read_text())
    index['entries'].append({'id': 'holder', 'name': 'Canonical service',
                             'page': 'https://example.com/providers/holder/', 'models': []})
    (repo / 'index.json').write_text(json.dumps(index))
    env = {**os.environ, 'GIT_AUTHOR_NAME': 'Fixture', 'GIT_AUTHOR_EMAIL': 'fixture@example.com',
           'GIT_COMMITTER_NAME': 'Fixture', 'GIT_COMMITTER_EMAIL': 'fixture@example.com'}
    subprocess.run(['git', '-C', str(repo), 'add', 'index.json'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: fixture holder'], check=True, env=env)
    index['entries'][0].update(duplicate_of='holder', archived=True)
    (repo / 'index.json').write_text(json.dumps(index))
    subprocess.run(['git', '-C', str(repo), 'add', 'index.json'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: fixture folded row'], check=True, env=env)
    from freetier_radar.review_browser import browser_plan
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    plan = browser_plan(bundle)
    assert plan['folded_targets']['holder']['name'] == 'Canonical service'
    assert 'holder' not in {row['id'] for row in plan['rows']}
    assert '1440/light/provider/vendor' in plan['cases']
    assert 'vendor' in plan['representative_rows']


@pytest.mark.skipif(shutil.which('node') is None, reason='needs node to run the browser check')
@pytest.mark.parametrize('damage', [None, 'heading', 'link'])
def test_browser_folded_contract_accepts_the_native_page_and_rejects_broken_navigation(damage):
    import re
    from freetier_radar.render import build_provider_page, provider_page_url
    from test_render import _mimo_rows, TODAY
    entries = _mimo_rows()
    text = build_provider_page(entries[1], [], TODAY, registry=entries)
    headings = re.findall(r'^## (.+)$', text, re.M)
    script = (Path(__file__).resolve().parents[1] / 'templates/review-browser.js.j2').read_text()
    check = script.split("const headings=(await body.locator('h2').allTextContents()).map(plain);", 1)[1].split('const required=', 1)[0]
    harness = '''const {text,headings,linkCount,target}=JSON.parse(require('fs').readFileSync(0,'utf8'));
    const row={id:'alias',duplicate_of:'holder'},plan={folded_targets:{holder:target}};
    const prefix='',records=[],plain=t=>t.replace(/\\s+/g,' ').trim();
    const body={locator:()=>({count:async()=>linkCount})};
    const record=async id=>records.push(id);
    (async()=>{for(const row of [{id:'alias',duplicate_of:'holder'}]){'''+check+'''}
    if(records.length!==1)throw Error('folded provider was not checked');
    })().catch(e=>{console.error(e.message);process.exit(1)});'''
    visible = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text.replace('**', ''))
    payload = {'text': visible, 'headings': headings, 'linkCount': 0 if damage == 'link' else text.count(']('+provider_page_url(entries[0].id)+')'),
               'target': {'name': entries[0].name, 'page': provider_page_url(entries[0].id)}}
    if damage == 'heading':
        payload['headings'] = ['What it offered', 'History']
    result = subprocess.run(['node', '-e', harness], input=json.dumps(payload), text=True, capture_output=True)
    assert (result.returncode == 0) == (damage is None), result.stderr


@pytest.mark.parametrize('changed', [False, True])
@respx.mock
async def test_sources_collect_and_recheck_client_limits_outside_source_urls(tmp_path, changed, history_repo):
    from freetier_radar.models import Entry, save_registry
    repo = history_repo
    source = 'https://vendor.example/client-guide'
    row = Entry.model_validate({
        'id': 'vendor', 'name': 'Vendor', 'url': 'https://vendor.example', 'category': 'trial',
        'offering': 'A starting credit', 'free_part': 'sum', 'models': [],
        'first_seen': '2026-09-01', 'last_verified': '2026-10-23',
        'api': {'base_url': 'https://vendor.example/v1', 'model_ids': ['alpha'],
                'no_family_ids': ['alpha'], 'model_limits': {'alpha': {
                    'context_tokens': 32768, 'output_tokens': 4096, 'source': source,
                    'read': 'opencode-config', 'source_provider': 'documented-provider'}}},
        'probe': {'type': 'page-keywords', 'endpoint': 'https://vendor.example/pricing',
                  'keywords': ['A free starting credit']},
    })
    save_registry(repo / 'registry.yaml', [row])
    subprocess.run(['git', '-C', str(repo), 'add', 'registry.yaml'], check=True)
    subprocess.run(['git', '-C', str(repo), 'commit', '-qm', 'chore: fixture limits'], check=True)
    bundle = review.Bundle(repo / '.evidence', repo)
    review.prepare(repo, 'HEAD~1', 'HEAD', bundle)
    respx.get(row.probe.endpoint).respond(200, text='<h1>A free starting credit</h1>')
    config = {'provider': {'documented-provider': {'models': {'alpha': {
        'limit': {'context': 32768, 'output': 2048 if changed else 4096}}}}}}
    read = respx.get(source).respond(200, text='<pre><code>' + json.dumps(config) + '</code></pre>')
    result = await review.sources(bundle, [])
    assert read.call_count == 1
    assert any(check['url'] == source and check['file'] for check in result['checks'])
    assert result['passed'] is not changed
    assert any('api.model_limits alpha:' in note
               for record in result['model_checks'] for note in record['notes']) is changed


@pytest.mark.parametrize('change', ['none', 'priced-output', 'asset-redirect', 'shell-redirect',
                                    'wrong-mime', 'two-modules', 'ordinary-empty'])
@pytest.mark.respx(assert_all_called=False)
async def test_sources_preserve_declared_price_table_and_its_raw_module(history_repo, change, respx_mock):
    home = 'https://vendor.example/prices'
    guide = 'https://vendor.example/guide'
    asset = 'https://vendor.example/assets/current.js'
    ordinary = 'https://vendor.example/other'
    offsite = 'https://other.example/file'
    row = {'id': 'vendor', 'name': 'Vendor', 'category': 'api-free-tier', 'url': home,
           'offering': 'Free text generation on the Free plan', 'source_urls': [guide],
           'first_seen': '2026-01-01', 'last_verified': '2026-12-01',
           'probe': {'type': 'page-keywords', 'endpoint': guide, 'keywords': ['Free text generation for both models'],
                     'module_price_model': 'Model A'}}
    (history_repo / 'registry.yaml').write_text(json.dumps({'entries': [row]}))
    subprocess.run(['git', '-C', str(history_repo), 'commit', '-qam', 'feat: priced model'], check=True)
    bundle = review.Bundle(history_repo / '.evidence/table', history_repo)
    review.prepare(history_repo, 'HEAD~1', 'HEAD', bundle)
    script = '<script type="module" src="/assets/current.js"></script>'
    shell = '<html><head>' + script * (2 if change == 'two-modules' else 1) + '</head><body id="root"></body></html>'
    output = 1 if change == 'priced-output' else 0
    data = f'const prices=[{{model:"Model A",standard:{{input:0,output:0}},free:{{input:0,output:{output}}}}}];'
    respx_mock.get(guide).respond(200, text='Free text generation for both models')
    respx_mock.get(ordinary).respond(200, html=shell)
    foreign = respx_mock.get(offsite).respond(200, text=data)
    if change == 'shell-redirect':
        respx_mock.get(home).respond(302, headers={'Location': offsite})
    else:
        respx_mock.get(home).respond(200, html=shell)
    if change == 'asset-redirect':
        respx_mock.get(asset).respond(302, headers={'Location': offsite})
    else:
        mime = 'text/html' if change == 'wrong-mime' else 'text/javascript'
        respx_mock.get(asset).respond(200, content=data.encode(), headers={'Content-Type': mime})
    result = await review.sources(bundle, [ordinary] if change == 'ordinary-empty' else [])
    assert not foreign.called
    assert result['passed'] == (change == 'none')
    if change not in ('two-modules', 'shell-redirect'):
        assert {home, asset, guide} <= set(result['by_row']['vendor'])
    if change in ('none', 'priced-output', 'wrong-mime'):
        receipts = {r['url']: (bundle.out / r['file']).read_bytes() for r in result['checks']}
        assert receipts[home] == shell.encode()
        assert receipts[asset] == data.encode()
    checks = result['model_checks']
    assert len(checks) == 1
    assert checks[0]['passed'] == (change in ('none', 'ordinary-empty'))


@pytest.mark.parametrize(("state", "published_archive", "passes"), [
    ("faq", True, True), ("faq", False, False), ("returned", True, False),
    ("returned", False, True), ("unreadable", True, False), ("changed terms", True, False),
    ("grant only", True, True), ("grant only", False, False), ("hidden grant", True, False),
    ("unrelated quota", True, False),
])
@respx.mock
async def test_review_preserves_an_archived_offers_missing_action_without_certifying_a_return(
        tmp_path, monkeypatch, state, published_archive, passes):
    from datetime import date
    from test_render import make
    from freetier_radar.quotas import UsageQuota
    from freetier_radar.models import ARCHIVE_AFTER_FAILURES, _row_payload

    page = "https://vendor.example/pricing"
    label = "Claim complimentary signup credits"
    row = make(id="vendor", url=page, source_urls=[page], last_verified=date.today(),
               probe_failures=ARCHIVE_AFTER_FAILURES if published_archive else 0,
               probe={"type":"page-keywords", "endpoint":page, "keywords":[label], "keywords_in_actions":True},
               quotas=[{"amount":20, "unit":"requests", "period":"day", "scope":"account", "source":page,
                        "quote":"Free accounts receive 20 requests per day"}])
    monkeypatch.setattr(review, "blob", lambda *args: json.dumps({"entries":[_row_payload(row)]}).encode())
    bundle = review.Bundle(tmp_path / "evidence", tmp_path)
    bundle.save("scope", {"base":"a"*40, "sha":"b"*40, "rows":["vendor"], "paths":[],
                          "retained_archives":["vendor"] if published_archive else []})
    body = "<p>The FAQ calls it “" + label + "”.</p>"
    if state == "returned":
        body += "<button>" + label + "</button>"
    if state != "changed terms":
        body += "<p>Free accounts receive 20 requests per day</p>"
    if state in ("grant only", "hidden grant", "unrelated quota"):
        body = "<p>Free accounts receive 20 requests per day</p>"
        if state != "unrelated quota":
            grant = "Trial credit at signup is currently unavailable"
            row.quotas.append(UsageQuota(
                unit="credits", period="one-time", scope="account", source=page, quote=grant,
                reviewed_on=date.today()))
            body += f"<p hidden>{grant}</p>" if state == "hidden grant" else f"<p>{grant}</p>"
    respx.get(page).respond(403 if state == "unreadable" else 200, html=body)
    result = await review.sources(bundle, [])
    assert result['passed'] == passes
    if published_archive and state in ("faq", "grant only"):
        assert result['recovery_checks'][0]['found'] is False
        assert not result['historical_checks']['sources']
