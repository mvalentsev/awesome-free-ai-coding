"""Hermetic HTTP and small shared repository fixtures."""
from pathlib import Path

import curl_cffi
import pytest

from freetier_radar import page_reader

@pytest.fixture(autouse=True)
def no_unmocked_profile_http(monkeypatch):
    def deny(*args, **kwargs):
        raise OSError('profile HTTP must be explicitly mocked in unit tests')
    monkeypatch.setattr(curl_cffi, 'get', deny)
    monkeypatch.setattr(page_reader, '_addresses', lambda host: ['1.1.1.1'])


@pytest.fixture(scope='session')
def _registry_rows():
    """Parse the committed registry once; expose it only through copying fixtures."""
    from freetier_radar.models import load_registry

    return tuple(load_registry(Path(__file__).resolve().parents[1] / 'registry.yaml'))


@pytest.fixture(scope='session')
def registry_entry(_registry_rows):
    """Each caller gets an isolated vendor row."""
    rows = {entry.id: entry for entry in _registry_rows}
    return lambda ident: rows[ident].model_copy(deep=True)


@pytest.fixture
def committed_registry(_registry_rows):
    """Each whole-registry check gets independent rows from the same parsed input."""
    return [entry.model_copy(deep=True) for entry in _registry_rows]


@pytest.fixture
def render_source(tmp_path):
    """A small registry covering variable output paths, independent of vendor churn."""
    from freetier_radar.models import save_registry
    from test_render import make

    source = tmp_path / 'source'
    source.mkdir()
    save_registry(source / 'registry.yaml', [
        make(id=name, name=name.upper(), models=[{'family': 'alpha'}],
             api={'base_url': f'https://{name}.example/v1', 'model_ids': ['alpha']})
        for name in ('a', 'b')])
    return source


@pytest.fixture
def opencode_peer(monkeypatch, request):
    """A committed keyless configuration and a tool request from the fake CLI."""
    import json
    import httpx
    from freetier_radar import review

    entry = {'id': 'vendor', 'name': 'Vendor', 'category': 'api-free-tier',
             'url': 'https://vendor.example', 'offering': 'Public chat lane',
             'free_part': 'models', 'models': [{'family': 'alpha'}],
             'api': {'base_url': 'https://vendor.example/v1', 'auth': 'none',
                     'openai_compatible': True, 'model_ids': ['alpha']},
             'probe': {'type': 'api-models', 'endpoint': 'https://vendor.example/v1/models'},
             'first_seen': '2026-09-01', 'last_verified': '2026-10-13'}
    registry = json.dumps({'entries': [entry]}).encode()
    monkeypatch.setattr(review, 'scoped', lambda bundle: {'sha': 'a' * 40})
    endpoint = entry['api']['base_url']
    config = json.dumps({'provider': {'vendor': {'options': {'baseURL': endpoint}, 'models': {'alpha': {}}}}}).encode()
    monkeypatch.setattr(review, 'blob', lambda repo, sha, path:
                        registry if path == 'registry.yaml' else config)

    def post(client, url, **kwargs):
        assert url == endpoint + '/chat/completions'
        return httpx.Response(200, json={'model': getattr(request, 'param', 'alpha')})

    monkeypatch.setattr(httpx.Client, 'post', post)
    return """
import os, urllib.request
config = json.loads(Path(os.environ['OPENCODE_CONFIG']).read_text())
endpoint = config['provider']['vendor']['options']['baseURL']
assert endpoint.startswith('http://127.0.0.1:')
with urllib.request.urlopen(endpoint + '/chat/completions', b'{"model":"alpha","tools":[{}]}') as r:
    assert r.status == 200
"""
