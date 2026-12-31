"""Reusable private evidence for a review; vendor and independent judgments stay explicit."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import uuid
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from . import git
from .yaml_data import load_yaml
from .indexnow import index_at
from .layout import (ATOM_FEED, CODEX_DIR, CONFIGS_DIR, ENV_EXAMPLE, LITELLM_YAML, OPENCODE_JSON,
                     SITE_PAGE, TEXT_LIST, node_for, workflow_paths_match)
from .models import Entry
from .prober import CONCURRENCY, TIMEOUT, UA, _ask, page_response_ok, probe_document
from .quotes import (catalog_urls, checked_quotes, remaining_free_finding,
                     row_urls, unresolved_documents)
from .render import PAGES_URL, REPO_URL

PUSH_BASE_FLAG = '--push-base'
WORKFLOW_POLL_SECONDS = 15
WORKFLOW_WAIT_SECONDS = 900
CLIENT_TIMEOUT_SECONDS = 120
PAGES_WORKFLOW = 'pages build and deployment'
RUN_FIELDS = 'databaseId,name,status,conclusion,headSha,url,attempt'
PRODUCER_WORKFLOWS = {'verification': ('update.yml', 'verification'),
                      'expiry': ('expire.yml', 'expire model promotions')}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


class Bundle:
    """Raw evidence and phase results, kept outside tracked/published files."""

    def __init__(self, out: Path, repo: Path):
        self.out, self.repo = out.resolve(), repo.resolve()
        if self.out.is_file() or '.git' in self.out.parts:
            raise ValueError('evidence must be a private directory')
        if git.run(self.repo, 'rev-parse', '--git-dir').returncode == 0 and self.out.is_relative_to(self.repo):
            relative = self.out.relative_to(self.repo).as_posix()
            if relative == '.' or git.run(self.repo, 'check-ignore', '--no-index', '-q', relative + '/').returncode:
                raise ValueError('evidence inside the repository must be git-ignored')
        self.out.mkdir(parents=True, exist_ok=True)
        self.files = self.load('manifest', {}).get('files', {})

    def load(self, name: str, default=None):
        path = self.out / (name + '.json')
        expected = getattr(self, 'files', {}).get(name + '.json')
        if hasattr(self, 'files') and name != 'manifest' and path.exists() and not expected:
            raise ValueError('unregistered evidence: ' + name)
        if expected and path.exists() and digest(path.read_bytes()) != expected:
            raise ValueError('changed evidence: ' + name)
        return json.loads(path.read_text()) if path.exists() else default

    def write(self, name: str, body: bytes) -> str:
        path = (self.out / name).resolve()
        if not path.is_relative_to(self.out) or path == self.out:
            raise ValueError('evidence path escapes its directory')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        self.files[name] = digest(body)
        return name

    def save(self, name: str, value: dict) -> dict:
        self.write(name + '.json', (json.dumps(value, indent=2) + '\n').encode())
        (self.out / 'manifest.json').write_text(json.dumps({'files': self.files}, indent=2) + '\n')
        return value


def lock_bundle(bundle: Bundle):
    """Hold an OS lock until the CLI exits; interrupted runs leave no stale lock."""
    lock = (bundle.out / '.lock').open('a+b')
    try:
        if os.name == 'nt':
            import msvcrt
            lock.write(b'0')
            lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        lock.close()
        raise ValueError('another review phase is using this evidence directory') from exc
    return lock


def integrity(bundle: Bundle) -> list[str]:
    problems = []
    for name, expected in bundle.files.items():
        path = (bundle.out / name).resolve()
        if not path.is_relative_to(bundle.out) or not path.is_file() or digest(path.read_bytes()) != expected:
            problems.append('missing or changed evidence: ' + name)
    return problems


def revision(repo: Path, ref: str) -> str:
    result = git.run(repo, 'rev-parse', '--verify', '--end-of-options', ref + '^{commit}')
    if result.returncode:
        raise ValueError('cannot resolve commit: ' + ref)
    return result.stdout.strip()


def blob(repo: Path, sha: str, path: str) -> bytes:
    result = subprocess.run(['git', '-C', str(repo), 'show', f'{sha}:{path}'], capture_output=True)
    if result.returncode:
        raise ValueError('cannot read committed file: ' + path)
    return result.stdout


def prepare(repo: Path, base: str, head: str, bundle: Bundle, verification_run: int | None = None,
            push_base: str | None = None) -> dict:
    if verification_run is not None and push_base is not None:
        raise ValueError('a verification run supplies its own push evidence')
    base, sha = revision(repo, base), revision(repo, head)
    push_base = revision(repo, push_base) if push_base is not None else base
    if any(git.run(repo, 'merge-base', '--is-ancestor', left, right).returncode
           for left, right in ((base, push_base), (push_base, sha))):
        raise ValueError('push base must be between the review base and head')
    previous = bundle.load('scope')
    if previous and (previous.get('base'), previous.get('sha'), previous.get('verification_run'),
                     previous.get('push_base', previous.get('base'))) != (base, sha, verification_run, push_base):
        raise ValueError('different commits require a new evidence directory')
    before, after = index_at(base, repo=repo), index_at(sha, repo=repo)
    if before is None or after is None:
        raise ValueError('both commits must contain a readable index.json')
    paths = git.changed_paths(repo, base, sha)
    deleted_paths = git.changed_paths(repo, base, sha, deleted=True)
    result = git.run(repo, 'diff', '--binary', base, sha)
    if result.returncode:
        raise ValueError('cannot read the complete diff')
    bundle.write('diff.patch', result.stdout.encode())
    push_paths = paths
    if push_base != base:
        push_paths = git.changed_paths(repo, push_base, sha)
        result = git.run(repo, 'diff', '--binary', push_base, sha)
        if result.returncode:
            raise ValueError('cannot read the push diff')
    bundle.write('push.diff.patch', result.stdout.encode())
    for ref, label in ((base, 'before'), (sha, 'after')):
        for path in ('registry.yaml', 'index.json'):
            body = blob(repo, ref, path)
            bundle.write(label + '/' + path, body)
    def changed(previous, current, field):
        old = {v[field]: v for v in previous}
        new = {v[field]: v for v in current}
        return sorted(k for k in old.keys() | new.keys() if old.get(k) != new.get(k))
    def changed_pages(folder, key, field):
        def semantic_change(path):
            old, new = (git.show(repo, ref, path) or '' for ref in (base, sha))
            from .page_dates import content_hash
            return content_hash(old) != content_hash(new)
        return {v[field] for v in [*before.get(key, []), *after.get(key, [])]
                if (path := f'{folder}/{v[field]}.md') in paths and semantic_change(path)}
    from .quality import vendor_scope
    facts = vendor_scope(repo, base, sha)
    rows = facts['rows']
    families = sorted(set(changed(before.get('models', []), after.get('models', []), 'family')) |
                      changed_pages('models', 'models', 'family'))
    eligibility = facts['eligibility']
    required = {PAGES_WORKFLOW}
    indexnow_dispatch = False
    for filename in ('ci.yml', 'indexnow.yml', 'conformance.yml'):
        content = git.show(repo, sha, '.github/workflows/' + filename)
        workflow = load_yaml(content) if content else None
        if not workflow:
            continue
        triggers = workflow.get('on', workflow.get(True, {}))
        if filename == 'indexnow.yml':
            indexnow_dispatch = isinstance(triggers, dict) and 'workflow_dispatch' in triggers
        if not isinstance(triggers, dict) or 'push' not in triggers:
            continue
        push = triggers['push'] or {}
        if 'paths-ignore' in push:
            raise ValueError('negative workflow paths need explicit review')
        if workflow_paths_match(push_paths, push.get('paths', [])):
            required.add(workflow['name'])
    if verification_run is not None:
        slug = REPO_URL.removeprefix('https://github.com/')
        run = json.loads(gh('run', 'view', str(verification_run), '--repo', slug, '--json', RUN_FIELDS))
        for filename, subject in PRODUCER_WORKFLOWS.values():
            body = git.show(repo, sha, '.github/workflows/' + filename)
            workflow = load_yaml(body) if body else None
            if workflow and run['name'] == workflow['name']:
                break
        else:
            raise ValueError('verification run must be a configured verification or expiry writer')
        run = producer_receipt(bundle, slug, sha, run, workflow['name'], subject)
        bundle.save('verification-run', run)
        required.discard(load_yaml(blob(repo, sha, '.github/workflows/ci.yml'))['name'])
        indexnow = load_yaml(blob(repo, sha, '.github/workflows/indexnow.yml'))
        if indexnow_dispatch:
            required.add(indexnow['name'])
        else:
            # Older writers ran IndexNow inline.
            required.discard(indexnow['name'])
        required.add(workflow['name'])
    def archived_ids(index):
        return {entry['id'] for entry in index.get('entries', []) if entry.get('archived')}
    scope = {'base': base, 'sha': sha, 'paths': paths, 'deleted_paths': deleted_paths, 'rows': rows,
             'retained_archives': sorted(set(rows) & archived_ids(before) & archived_ids(after)),
             'eligibility': eligibility, 'withdrawals': facts['withdrawals'],
             'push_base': push_base, 'push_paths': push_paths,
             'families': families,
             'workflows': sorted(required), 'indexnow_dispatch': indexnow_dispatch,
             'verification_run': verification_run, 'prepared_at': now()}
    if previous and any(previous.get(key) != scope[key] for key in ('paths', 'rows', 'families', 'workflows')):
        raise ValueError('changed coverage requires a new evidence directory')
    return bundle.save('scope', scope)


async def fetch(client: httpx.AsyncClient, url: str, bundle: Bundle, *,
                expected: bytes | None = None, expected_status: int = 200, backoff: float = 2,
                page: bool = False, follow_redirects: bool = True) -> dict:
    attempts = []
    prefix = 'http/' + digest(url.encode())[:20] + '-' + uuid.uuid4().hex[:8]
    async def send():
        try:
            response = await client.get(url, follow_redirects=follow_redirects)
        except httpx.HTTPError as exc:
            attempts.append({'at': now(), 'error': str(exc) or type(exc).__name__})
            raise
        file = bundle.write(prefix + '-' + str(len(attempts)) + '.raw', response.content)
        attempts.append({'at': now(), 'status': response.status_code, 'file': file,
                         'sha256': digest(response.content),
                         'content_type': response.headers.get('content-type', ''),
                         'retry_after': response.headers.get('retry-after'),
                         'final_url': str(response.url)})
        return response
    response, error = await _ask(send, 3, backoff)
    if page and expected is None and response is not None:
        from .page_reader import recover_page
        response = await recover_page(client, response)
        for i, attempt in enumerate(response.extensions.get('page_read_attempts', [])[1:]):
            record = {k: v for k, v in attempt.items() if k != 'body'}
            if 'body' in attempt:
                record['file'] = bundle.write(prefix + '-recovery-' + str(i) + '.raw', attempt['body'])
            attempts.append(record)
    passed = response is not None and response.status_code == expected_status
    if page and response is not None:
        passed = passed and page_response_ok(response)
    if expected is not None:
        passed = passed and response.content == expected
    return {'url': url, 'passed': passed, 'attempts': attempts, 'error': error,
            'content_type': response.headers.get('content-type', '') if response is not None else '',
            'final_url': str(response.url) if response is not None else '',
            'file': next((a['file'] for a in reversed(attempts) if response is not None
                          and a.get('sha256') == digest(response.content)), None),
            'expected_status': expected_status,
            'expected_sha256': digest(expected) if expected is not None else None}


def scoped(bundle: Bundle) -> dict:
    scope = bundle.load('scope')
    if not scope or scope.get('passed') is False or any(
            len(scope.get(key, '')) != 40 or any(c not in '0123456789abcdef' for c in scope[key])
            for key in ('sha', 'base')):
        raise ValueError('run prepare first')
    return scope


async def sources(bundle: Bundle, extra: list[str]) -> dict:
    scope = scoped(bundle)
    today = datetime.fromisoformat(now()).date()
    entries = [Entry.model_validate(e) for e in load_yaml(blob(bundle.repo, scope['sha'], 'registry.yaml'))['entries']
               if e['id'] in scope['rows']]
    from .quotas import SourceDocument, resolved_quota_entry, source_index_urls
    urls, by_row, probe_urls, documents = set(extra), {}, {}, {}
    row_indices = {e.id: source_index_urls(e) for e in entries}
    catalogs_read = set().union(*(catalog_urls(e) for e in entries))
    async with httpx.AsyncClient(headers=UA, timeout=TIMEOUT) as client:
        sem = asyncio.Semaphore(CONCURRENCY)
        async def one(url):
            async with sem:
                return await fetch(client, url, bundle, page=url not in catalogs_read)
        index_urls = set().union(*row_indices.values())
        checks = list(await asyncio.gather(*(one(u) for u in sorted(index_urls))))
        followed = [dict(a, url=a.get('final_url', r['url'])) for r in checks for a in r['attempts']]
        indices = {r['url']: httpx.Response(200, content=(bundle.out / r['file']).read_bytes())
                   if r['passed'] else None for r in checks}
        entries = [resolved_quota_entry(e, indices) for e in entries]
        catalogs_read.update(url for entry in entries for url in catalog_urls(entry))
        for entry in entries:
            page = probe_document(entry.probe, indices)
            probe_urls[entry.id] = page
            selected = row_urls(entry, page)
            documents[entry.id] = selected
            by_row[entry.id] = list(dict.fromkeys([*selected, *sorted(row_indices[entry.id])]))
            urls.update(by_row[entry.id])
        if 'src/freetier_radar/intelligence-index.json' in scope['paths']:
            urls.add(json.loads(blob(bundle.repo, scope['sha'], 'src/freetier_radar/intelligence-index.json'))['source'])
        checks.extend(await asyncio.gather(*(one(u) for u in sorted(urls - index_urls))))
        # The module is structured price data. Keep both direct responses in
        # the release bundle while the ordinary document/quote reads stay strict.
        from .module_prices import module_tariff_finding
        tariff_findings, price_reads = {}, {}
        async def read_price(url):
            if url not in price_reads:
                price_reads[url] = await fetch(client, url, bundle, follow_redirects=False)
            receipt = price_reads[url]
            if receipt['passed']:
                return httpx.Response(200, content=(bundle.out / receipt['file']).read_bytes(),
                                      headers={'content-type': receipt['content_type']},
                                      request=httpx.Request('GET', receipt['final_url']))
            return None
        for entry in entries:
            if label := entry.probe.module_price_model:
                async def read_for_row(url):
                    if url not in by_row[entry.id]:
                        by_row[entry.id].append(url)
                    return await read_price(url)
                tariff_findings[entry.id] = await module_tariff_finding(entry.url, label, read_for_row)
        checks.extend(price_reads.values())
    raw_bodies = {r['url']: (bundle.out / r['file']).read_text(errors='replace')
                  for r in checks if r['passed']}
    quote_urls = set().union(*documents.values())
    bodies = {url: SourceDocument(body) for url, body in raw_bodies.items() if url in quote_urls}
    quotes, catalogs, quotas, model_checks, recovery_checks = [], [], [], [], []
    for entry in entries:
        from .prober import (MissingOfferAction, border_changes, check_content, join_free_list, stale_ids,
                             model_inventory_findings)
        from .models import ArchiveRule, ProbeType, archive_rule
        def response(url):
            body = raw_bodies.get(url)
            return (httpx.Response(200, text=body, request=httpx.Request('GET', url))
                    if body is not None else None)
        inventory_url = probe_urls[entry.id]
        current = response(inventory_url)
        continuing = entry.continuing_prose_offer
        findings = []
        if finding := tariff_findings.get(entry.id):
            findings.append(finding)
        if continuing and (finding := remaining_free_finding(continuing, raw_bodies.get(continuing.source))):
            findings.append(finding)
        if current is None:
            findings.append('model inventory: model source could not be checked' if continuing
                            else 'current probe source unreadable; eligibility not established')
        else:
            if entry.probe.free_list:
                listed = response(entry.probe.free_list)
                if listed is None:
                    findings.append('current free list unreadable; eligibility not established')
                    current = None
                else:
                    current, failure = join_free_list(current, listed, entry.probe.lane, today=today)
                    if failure:
                        findings.append(failure)
            if current is not None:
                if continuing is None:
                    content = check_content(current, entry, today=today)
                    recovery = (entry.probe.keywords_in_actions and entry.id in scope.get('retained_archives', [])
                                and archive_rule(entry, today) in {ArchiveRule.FAILED, ArchiveRule.STALE})
                    if recovery and (content is None or isinstance(content, MissingOfferAction)):
                        recovery_checks.append({'row': entry.id, 'source': inventory_url, 'found': content is None,
                                                'finding': content or 'offer action present; verification must review restoration'})
                        if content is None:
                            findings.append(recovery_checks[-1]['finding'])
                    elif content:
                        findings.append(content)
                model_source = entry.probe.model_inventory_source
                models_page = response(model_source) if model_source else current
                if models_page is None and entry.probe.model_name_source:
                    findings.append('model inventory: model source could not be checked')
                inventory = model_inventory_findings(models_page, entry, today)
                if inventory.missing:
                    findings.append('listed families not evidenced: ' + ', '.join(inventory.missing))
                findings.extend(inventory.notes)
                catalog = current if entry.probe.type is ProbeType.API_MODELS else response(entry.probe.catalog) if entry.probe.catalog else None
                if entry.probe.catalog and catalog is None:
                    findings.append('current model catalog unreadable')
                if catalog is not None and (ids := stale_ids(catalog, entry)):
                    findings.append(ids)
        from .quotes import model_binding_changes, model_exclusion_changes
        findings.extend(model_binding_changes(entry, raw_bodies))
        findings.extend(model_exclusion_changes(entry, raw_bodies))
        from .client_limits import model_limit_changes
        findings.extend(model_limit_changes(entry, raw_bodies))
        if entry.border and entry.border.read not in ('none', 'dns'):
            body = raw_bodies.get(entry.border.source)
            if body is None:
                findings.append('border source unreadable; current region eligibility not established')
            elif changed := border_changes(body, entry.border):
                findings.append(changed)
        probe_source = inventory_url or entry.probe.endpoint
        record = {'row': entry.id, 'source': continuing.source if continuing else probe_source,
                  'notes': findings, 'passed': not findings,
                  'scope': 'Current offer, family and catalog-ID checks; page names still require scoped free-plan judgment.'}
        if continuing:
            record['inventory_source'] = probe_source
        model_checks.append(record)
        document_urls = documents[entry.id]
        unresolved = unresolved_documents(entry, probe_urls[entry.id])
        quote_pages = {u: bodies[u] for u in document_urls if u in bodies and u not in unresolved}
        for field, quote, found, unavailable in checked_quotes(entry, quote_pages,
                                                              len(quote_pages) != len(document_urls)):
            quotes.append({'row': entry.id, 'field': field, 'quote': quote,
                           'found': found, 'unverified': unavailable})
        if entry.page_catalog:
            from .page_catalog import check_page_catalog
            body = raw_bodies.get(entry.page_catalog.source)
            notes = check_page_catalog(body, entry.page_catalog, raw_bodies) if body is not None else ['source unreadable']
            catalogs.append({'row': entry.id, 'source': entry.page_catalog.source, 'notes': notes,
                             'passed': not notes})
        from .quotas import active_quotas, quota_changes, quota_review_changes
        for i, quota in active_quotas(entry):
            notes = quota_changes(bodies.get(quota.source), quota)
            notes.extend(quota_review_changes(quota, today))
            quotas.append({'row': entry.id, 'field': f'quotas[{i}]', 'source': quota.source,
                           'notes': notes, 'passed': not notes})
    # CONTRIBUTING preserves a delisted row's last published offer. Keep its
    # diverging historical checks visible without asserting current eligibility.
    from .models import is_archived_for_good
    historical_ids = {entry.id for entry in entries if is_archived_for_good(entry, today)}
    current_urls = set(extra) | {url for row, selected in by_row.items()
                                if row not in historical_ids for url in selected}
    historical_urls = {url for row, selected in by_row.items()
                       if row in historical_ids for url in selected} - current_urls
    historical_checks = {}
    current = {}
    for name, records in (('quotes', quotes), ('quotas', quotas),
                          ('page_catalogs', catalogs), ('model_checks', model_checks)):
        historical_checks[name] = [record for record in records if record['row'] in historical_ids]
        current[name] = [record for record in records if record['row'] not in historical_ids]
    quotes, quotas = current['quotes'], current['quotas']
    catalogs, model_checks = current['page_catalogs'], current['model_checks']
    historical_checks['sources'] = [record for record in checks if record['url'] in historical_urls]
    from .review_leads import answered_sites, collect_leads
    content_types = {r['url']: r.get('content_type', '') for r in checks if r['passed']}
    base_urls = {r['url']: r.get('final_url', r['url']) for r in checks if r['passed']}
    known = answered_sites(bundle.repo, scope['sha'], today)
    # A requested URL already has a source receipt, including any failed read.
    # A successful redirect also accounts for its exact destination.
    known.update(r['url'] for r in checks)
    known.update(base_urls.values())
    leads = collect_leads(raw_bodies, known, content_types=content_types, base_urls=base_urls)
    return bundle.save('sources', {'sha': scope['sha'], 'read_at': now(), 'by_row': by_row,
                                  'lead_inventory': leads,
                                  'checks': checks, 'quotes': quotes, 'followed': followed,
                                  'page_catalogs': catalogs,
                                  'quotas': quotas,
                                  'model_checks': model_checks,
                                  'recovery_checks': recovery_checks,
                                  'historical_rows': sorted(historical_ids),
                                  'historical_checks': historical_checks,
                                  'passed': all(r['passed'] for r in checks if r['url'] not in historical_urls)
                                            and all(q['found'] for q in quotes)
                                            and all(c['passed'] for c in catalogs)
                                            and all(q['passed'] for q in quotas)
                                            and all(m['passed'] for m in model_checks),
                                  'judgment': 'Current source/quote/catalog checks; historical checks remain separate. Vendor eligibility and dated withdrawal evidence still need review.'})


def produced_run(repo: Path, sha: str, run: dict, log: str, name: str,
                 subject: str = 'verification') -> dict:
    """A main writer's trigger SHA differs from the commit it creates."""
    candidates = re.findall(r'\[main ([0-9a-f]{7,40})\] chore: '+re.escape(subject)+r'(?:\s|$)', log)
    matched = any(revision(repo, candidate) == sha for candidate in candidates)
    ancestor = git.run(repo, 'merge-base', '--is-ancestor', run['headSha'], sha).returncode == 0
    if run['name'] != name or run['status'] != 'completed' or run['conclusion'] not in {'success', 'failure'} or not matched or not ancestor:
        raise ValueError('completed verification run and its full log must identify the exact produced commit')
    return {**run, 'producedSha': sha}


def producer_receipt(bundle: Bundle, repo: str, sha: str, run: dict, name: str, subject: str) -> dict:
    filename, log = workflow_log(bundle, repo, run)
    try:
        receipt = produced_run(bundle.repo, sha, run, log, name, subject)
    except ValueError as error:
        if run['status'] != 'completed':
            raise
        # A nonempty archive can stop before the commit line (expiry run 47424648172,
        # checked 2026-12-04). Recover the same attempt from its job endpoints.
        directory = filename.removesuffix('.log')
        try:
            recovered = _attempt_job_logs(bundle, repo, run, directory)
        except (RuntimeError, ValueError, KeyError, TypeError) as fallback_error:
            raise error from fallback_error
        bundle.write(directory + '.aggregate.log', log.encode())
        receipt = produced_run(bundle.repo, sha, run, recovered, name, subject)
        bundle.write(filename, recovered.encode())
    return {**receipt, 'log': filename}


def latest_runs(runs: list[dict], sha: str) -> dict[str, dict]:
    chosen = {}
    for run in runs:
        if run.get('headSha') != sha and run.get('producedSha') != sha:
            continue
        name = run['name']
        rank = (run.get('databaseId', 0), run.get('attempt', 0))
        if name not in chosen or rank > (chosen[name].get('databaseId', 0), chosen[name].get('attempt', 0)):
            chosen[name] = run
    return chosen


def workflow_state(runs: list[dict], sha: str, required: set[str]) -> str:
    chosen = latest_runs(runs, sha)
    if any(r['status'] == 'completed' and r['conclusion'] not in ('success', '')
           for name, r in chosen.items() if name in required):
        return 'failed'
    if not required.issubset(chosen) or any(chosen[n]['status'] != 'completed' for n in required):
        return 'waiting'
    return 'passed' if all(chosen[n]['conclusion'] == 'success' for n in required) else 'failed'


def gh(*args: str) -> str:
    with ExitStack() as stack:
        env = dict(os.environ)
        if not env.get('XDG_CACHE_HOME'):
            env['XDG_CACHE_HOME'] = stack.enter_context(TemporaryDirectory(prefix='freetier-gh-cache-'))
        result = subprocess.run(['gh', *args], capture_output=True, text=True, env=env)
    if result.returncode:
        raise RuntimeError('gh failed: ' + result.stderr.strip())
    return result.stdout


def _attempt_job_logs(bundle: Bundle, repo: str, run: dict, directory: str) -> str:
    # GitHub REST Actions workflow jobs, checked 2026-12-03. The attempt's job
    # list and job-ID log endpoint keep rerun logs separate, including retries
    # that execute only part of the original run.
    run_id, attempt = run['databaseId'], run['attempt']
    actions = f'repos/{repo}/actions'
    endpoint = f'{actions}/runs/{run_id}/attempts/{attempt}/jobs?per_page=100'
    metadata = gh('api', '--paginate', '--slurp', endpoint)
    pages = json.loads(metadata)
    jobs = [job for page in pages for job in page['jobs']]
    ids = {job['id'] for job in jobs}
    if not ids or len(ids) != len(jobs) or any(page['total_count'] != len(jobs) for page in pages):
        raise ValueError('incomplete or duplicate job list')
    for job in jobs:
        if (job['run_id'], job['run_attempt'], job['head_sha'], job['status']) != (
                run_id, attempt, run['headSha'], 'completed'):
            raise ValueError('job does not belong to the selected completed attempt')

    logs = {}
    for job in jobs:
        if job['conclusion'] == 'skipped' and not job['steps']:
            continue
        job_id = job['id']
        body = gh('api', f'{actions}/jobs/{job_id}/logs')
        if not body.strip():
            raise ValueError(f'empty log for job {job_id}')
        logs[job_id] = body
    if not logs:
        raise ValueError('the attempt has no job logs')

    bundle.write(f'{directory}/jobs.json', metadata.encode())
    for job_id, body in logs.items():
        bundle.write(f'{directory}/job-{job_id}.log', body.encode())
    return ''.join(body if body.endswith('\n') else body + '\n' for body in logs.values())


def workflow_log(bundle: Bundle, repo: str, run: dict) -> tuple[str, str]:
    """Keep the complete log of the selected attempt for both review entry points."""
    directory = f"workflows/{run['databaseId']}-{run['attempt']}"
    filename = directory + '.log'
    cached = bundle.out / filename
    if cached.is_file():
        body = cached.read_bytes()
        if digest(body) == bundle.files.get(filename):
            return filename, body.decode()
    try:
        log = gh('run', 'view', str(run['databaseId']), '--repo', repo,
                 '--attempt', str(run['attempt']), '--log')
        if not log.strip():
            raise RuntimeError('gh run view returned an empty log')
    except RuntimeError as error:
        try:
            log = _attempt_job_logs(bundle, repo, run, directory)
        except (RuntimeError, ValueError, KeyError, TypeError) as fallback_error:
            raise RuntimeError(f'{error}; exact-attempt job logs unavailable: {fallback_error}') from fallback_error
    return bundle.write(filename, log.encode()), log


def wait_workflows(bundle: Bundle, every: float = WORKFLOW_POLL_SECONDS,
                   timeout: float = WORKFLOW_WAIT_SECONDS) -> dict:
    if not math.isfinite(every) or every < 1 or not math.isfinite(timeout) or timeout < 0:
        raise ValueError('poll interval must be finite and at least one second; '
                         'timeout must be finite and nonnegative')
    scope = scoped(bundle)
    deadline, previous = time.monotonic() + timeout, None
    required = set(scope['workflows'])
    repo = REPO_URL.removeprefix('https://github.com/')
    list_runs = ('run', 'list', '--repo', repo, '--limit', '100', '--json', RUN_FIELDS)
    while True:
        runs = json.loads(gh(*list_runs, '--commit', scope['sha']))
        if scope.get('verification_run'):
            origin = bundle.load('verification-run')
            current = json.loads(gh('run', 'view', str(scope['verification_run']), '--repo', repo,
                                    '--json', RUN_FIELDS))
            if current['attempt'] != origin['attempt'] or current['status'] != 'completed' or current['conclusion'] != origin['conclusion']:
                raise ValueError('verification run changed; prepare its new attempt in a fresh evidence directory')
            runs.append(origin)
        chosen = latest_runs(runs, scope['sha'])
        if required - chosen.keys():
            # On 2026-12-02, gh run list --commit omitted runs present in the recent list.
            recent = [run for run in json.loads(gh(*list_runs)) if run.get('headSha') == scope['sha']]
            runs = recent + runs
            chosen = latest_runs(runs, scope['sha'])
        state = workflow_state(runs, scope['sha'], required)
        progress = {n: (chosen[n]['status'], chosen[n]['conclusion']) if n in chosen else ('missing', '')
                    for n in sorted(required)}
        if progress != previous:
            print(json.dumps({'phase': 'workflows', 'state': state, 'runs': progress}), flush=True)
            previous = progress
        remaining = deadline - time.monotonic()
        if all(status == 'completed' for status, _ in progress.values()) or remaining <= 0:
            break
        time.sleep(min(every, remaining))
    selected = [chosen[n] for n in sorted(required) if n in chosen]
    for run in selected:
        if run['status'] == 'completed':
            run['log'], _ = workflow_log(bundle, repo, run)
    if (scope.get('indexnow_dispatch') and 'indexnow' in required and
            workflow_state(selected, scope['sha'], {'indexnow'}) == 'passed'):
        # Dispatch records main when requested. A queued worker checks out main
        # again and may supersede that commit, so its trigger SHA alone cannot
        # prove what it actually notified.
        log = (bundle.out / chosen['indexnow']['log']).read_text(encoding='utf-8')
        sha = re.escape(scope['sha'])
        if not re.search(rf'(?m)indexnow: (?:recorded delivery at {sha}|{sha} already reconciled)\s*$', log):
            state = 'failed'
            print(json.dumps({'phase': 'workflows', 'state': state,
                              'reason': 'IndexNow log does not confirm the exact commit'}), flush=True)
    bundle.write('open-prs.json', gh('pr', 'list', '--repo', repo,
                                    '--state', 'open', '--json', 'number,title,author,headRefOid,url').encode())
    return bundle.save('workflows', {'sha': scope['sha'], 'required': sorted(required), 'runs': selected,
                                     'passed': state == 'passed', 'state': state})


async def publication(bundle: Bundle) -> dict:
    scope = scoped(bundle)
    workflows = bundle.load('workflows', {})
    runs = workflows.get('runs', [])
    if (workflows.get('sha') != scope['sha'] or
            workflow_state(runs, scope['sha'], {PAGES_WORKFLOW}) != 'passed'):
        raise ValueError('publication needs a successful Pages deployment for the exact commit')
    workflows_passed = (workflows.get('passed') is True and
                        workflow_state(runs, scope['sha'], set(scope['workflows'])) == 'passed')
    public = [p for p in scope['paths'] if Path(p).name == 'README.md' or
              ((node := node_for(p)) and node.published)]
    static = [SITE_PAGE, 'index.json', TEXT_LIST, 'registry.yaml', 'history.jsonl',
              OPENCODE_JSON, LITELLM_YAML, ENV_EXAMPLE, ATOM_FEED]
    static += [p for p in scope['paths'] if p.startswith(('assets/', CONFIGS_DIR + '/')) and p not in static
               and (node := node_for(p)) and node.published]
    previous = bundle.load('publication', {})
    cached = {r['url']: r for r in previous.get('checks', []) if r.get('kind') == 'source'}
    raw = REPO_URL.replace('github.com', 'raw.githubusercontent.com') + '/' + scope['sha'] + '/'
    async with httpx.AsyncClient(headers=UA, timeout=TIMEOUT) as client:
        sem = asyncio.Semaphore(CONCURRENCY)
        async def one(kind, path):
            deleted = path in scope.get('deleted_paths', [])
            expected = None if deleted else blob(bundle.repo, scope['sha'], path)
            url = (raw if kind == 'source' else PAGES_URL + '/') + path
            old = cached.get(url)
            if kind == 'source' and old and old['passed'] and old['attempts']:
                file = bundle.out / old['attempts'][-1]['file']
                if file.is_file() and file.read_bytes() == expected:
                    return old
            async with sem:
                result = await fetch(client, url, bundle, expected=expected,
                                     expected_status=404 if deleted else 200)
            return {**result, 'kind': kind, 'path': path}
        checks = await asyncio.gather(*(one('source', p) for p in public),
                                      *(one('served', p) for p in dict.fromkeys(static)))
        browser = bundle.load('browser-execution', {})
        if browser.get('sha') == scope['sha']:
            for image in {r['image_url']: r['image_path'] for r in browser.get('records', [])
                          if r.get('image_url')}.items():
                url, path = image
                result = await fetch(client, url, bundle, expected=blob(bundle.repo, scope['sha'], path))
                checks.append({**result, 'kind': 'github-image', 'path': path})
    bytes_passed = all(r['passed'] for r in checks)
    return bundle.save('publication', {'sha': scope['sha'], 'checks': checks,
                                      'bytes_passed': bytes_passed, 'passed': workflows_passed and bytes_passed,
                                      'checked_at': now()})


def client_result(client: str, code: int, events: list[dict], marker: str) -> dict:
    if client == 'opencode':
        parts = [e.get('part', {}) for e in events]
        tools = [p for p in parts if p.get('type') == 'tool' and p.get('state', {}).get('status') == 'completed']
        outputs = [p.get('state', {}).get('output', '') for p in tools]
        answers = [p.get('text', '') for p in parts if p.get('type') == 'text']
        completed = any(p.get('type') == 'step-finish' and p.get('reason') == 'stop' for p in parts)
    else:
        items = [e.get('item', {}) for e in events if e.get('type') == 'item.completed']
        tools = [p for p in items if p.get('type') == 'command_execution' and p.get('exit_code') == 0]
        outputs = [p.get('aggregated_output', '') for p in tools]
        answers = [p.get('text', '') for p in items if p.get('type') == 'agent_message']
        completed = any(e.get('type') == 'turn.completed' for e in events)
    matched = bool(marker) and bool(answers) and answers[-1].strip() == marker
    error = any(e.get('type') in ('error', 'turn.failed') for e in events)
    read = any(marker in output for output in outputs)
    return {'passed': code == 0 and completed and read and matched and not error, 'exit': code,
            'completed_turn': completed, 'fresh_marker_in_tool_output': read,
            'completed_tools': len(tools), 'fresh_marker_in_answer': matched, 'error_event': error}


def opencode_run_flags(help_text: str) -> list[str]:
    """Select an isolated invocation without approving arbitrary tool calls."""
    for flag in ('--standalone', '--pure'):
        if flag in help_text.split():
            return [flag]
    raise ValueError('OpenCode advertises no supported isolated run mode')


def opencode_read_permissions(flags: list[str], marker: Path) -> dict:
    # https://opencode.ai/docs/permissions/ and OpenCode 2.7.0, checked 2026-12-30.
    # V2 rules need a resource even for a wildcard denial. V1 uses a permission map.
    if '--standalone' in flags:
        return {'permissions': [{'action': '*', 'resource': '*', 'effect': 'deny'},
                                {'action': 'read', 'resource': marker.name, 'effect': 'allow'}]}
    return {'permission': {'*': 'deny', 'read': {'*': 'deny', str(marker.resolve()): 'allow'}}}


def opencode_session_result(bundle: Bundle, prefix: str, binary: str, project: Path,
                            env: dict, events: list[dict], marker: str,
                            provider: str, model: str) -> dict:
    """Read the completed session without sending another provider request."""
    from .conformance import check_opencode_session_export
    sessions = {event.get('sessionID') for event in events}
    answers = [event.get('part', {}) for event in events if event.get('type') == 'text']
    if len(sessions) != 1 or not answers:
        return {'passed': False, 'error': 'No unique session and final answer to export'}
    session = next(iter(sessions))
    answer = answers[-1].get('messageID')
    if not isinstance(session, str) or not re.fullmatch(r'ses_[A-Za-z0-9_-]+', session):
        return {'passed': False, 'error': 'No supported session ID to export'}
    for name, args, seconds in (
            ('export-help', [binary, 'session', 'export', '--help'], 15),
            ('session-export', [binary, 'session', 'export', '--standalone', session], 30)):
        try:
            done = subprocess.run(args, cwd=project, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=seconds)
        except subprocess.TimeoutExpired as exc:
            done = subprocess.CompletedProcess(args, -1, exc.stdout or b'', exc.stderr or b'')
        bundle.write(prefix + name + ('.json' if name == 'session-export' else '.stdout'), done.stdout)
        bundle.write(prefix + name + '.stderr', done.stderr)
        if done.returncode or (name == 'export-help' and '--standalone' not in done.stdout.decode(errors='replace')):
            return {'passed': False, 'error': name + ' unavailable', 'exit': done.returncode}
    try:
        exported = json.loads(done.stdout)
    except (ValueError, UnicodeDecodeError):
        return {'passed': False, 'error': 'Session export is not readable JSON'}
    return check_opencode_session_export(exported, session, provider, model, project, marker, answer)


def live_client(bundle: Bundle, client: str, binary: str, provider: str, model: str, *,
                timeout: float = CLIENT_TIMEOUT_SECONDS) -> dict:
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('client timeout must be positive and finite')
    # A private evidence directory can still be inside a repository whose
    # instructions and project settings would follow the client into its prompt.
    with TemporaryDirectory(prefix=f'freetier-{client}-') as directory:
        return _live_client(bundle, client, binary, provider, model, Path(directory), timeout)


def _live_client(bundle: Bundle, client: str, binary: str, provider: str, model: str,
                 work: Path, timeout: float) -> dict:
    scope = scoped(bundle)
    rows = load_yaml(blob(bundle.repo, scope['sha'], 'registry.yaml'))['entries']
    entry = next((Entry.model_validate(e) for e in rows if e['id'] == provider), None)
    if entry is None or not entry.api or model not in entry.api.model_ids:
        raise ValueError('provider and model must be a committed public API lane')
    if entry.api.auth != 'none':
        raise ValueError('isolated live-client currently supports keyless lanes only')
    attempt = client + '-' + uuid.uuid4().hex
    home, project = work / 'home', work / 'project'
    home.mkdir(parents=True)
    project.mkdir()
    marker = 'review-' + uuid.uuid4().hex
    marker_file = project / 'audit-marker.txt'
    marker_file.write_text(marker + '\n')
    env = {'PATH': os.environ['PATH'], 'HOME': str(home), 'LANG': 'C.UTF-8'}
    method = 'the read tool' if client == 'opencode' else 'a tool or shell command'
    prompt = (f'Read {marker_file.name} using {method}, then reply with exactly its contents. '
              'Do not edit files or inspect any other paths.')
    prefix = 'client/' + attempt + '/'
    launch_error = None
    argv = []
    if client == 'opencode':
        config = work / Path(OPENCODE_JSON).name
        config.write_bytes(blob(bundle.repo, scope['sha'], OPENCODE_JSON))
        env.update(OPENCODE_CONFIG=str(config), XDG_CONFIG_HOME=str(home / 'config'),
                   XDG_DATA_HOME=str(home / 'data'), XDG_CACHE_HOME=str(home / 'cache'))
        try:
            help_result = subprocess.run([binary, 'run', '--help'], cwd=project, env=env,
                                         stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        except subprocess.TimeoutExpired as exc:
            help_result = subprocess.CompletedProcess([binary, 'run', '--help'], 1,
                                                      exc.stdout or b'', (exc.stderr or b'') + b'\nCLI help timeout')
        bundle.write(prefix + 'run-help.stdout', help_result.stdout)
        bundle.write(prefix + 'run-help.stderr', help_result.stderr)
        if help_result.returncode:
            launch_error = 'OpenCode run --help failed; no provider request sent'
        else:
            try:
                # OpenCode 1.19.0 emits successful help on stderr (measured 2026-10-15).
                flags = opencode_run_flags((help_result.stdout + help_result.stderr).decode(errors='replace'))
                argv = [binary, 'run', *flags, '--format', 'json', '-m', provider + '/' + model, prompt]
            except ValueError as exc:
                launch_error = str(exc)
    else:
        config = home / '.codex'; config.mkdir()
        profile = f'{provider}.config.toml'
        (config / profile).write_bytes(blob(bundle.repo, scope['sha'], f'{CODEX_DIR}/{profile}'))
        env['CODEX_HOME'] = str(config)
        argv = [binary, 'exec', '--json', '-p', provider, '-m', model, '--sandbox', 'read-only', '--skip-git-repo-check', prompt]
    trace = None
    timed_out = False
    elapsed = None
    if launch_error:
        code, stdout, stderr = 1, b'', launch_error.encode()
    else:
        with ExitStack() as stack:
            if client == 'opencode':
                from .conformance import opencode_output_budget, record_opencode_output_budget
                config_body = json.loads(config.read_text())
                configured = config_body['provider'].get(provider, {})
                if model not in configured.get('models', {}):
                    raise ValueError('provider and model must be in the committed OpenCode configuration')
                options = configured.get('options', {})
                if options.get('baseURL') != entry.api.base_url:
                    raise ValueError('committed OpenCode endpoint differs from the registry')
                local, trace = stack.enter_context(record_opencode_output_budget(
                    options['baseURL'], model, opencode_output_budget(entry, model),
                    paired_minimum=entry.api.paired_output_minimum(model),
                    router=model in entry.api.free_routers))
                bundle.write(prefix + 'committed-opencode.json', config.read_bytes())
                options['baseURL'] = local
                config_body.update(opencode_read_permissions(flags, marker_file))
                config.write_text(json.dumps(config_body, indent=2) + '\n')
            started = time.monotonic()
            try:
                done = subprocess.run(argv, cwd=project, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
                code, stdout, stderr = done.returncode, done.stdout, done.stderr
            except subprocess.TimeoutExpired as exc:
                timed_out = True
                code, stdout, stderr = -1, exc.stdout or b'', (exc.stderr or b'') + f'\n{timeout:g}-second timeout'.encode()
            elapsed = time.monotonic() - started
    bundle.write(prefix + 'stdout.jsonl', stdout)
    bundle.write(prefix + 'stderr.log', stderr)
    events = []
    for line in stdout.decode(errors='replace').splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    result = client_result(client, code, events, marker)
    result.update(stdout_completed_turn=result['completed_turn'], completion_source='stdout')
    if (client == 'opencode' and code == 0 and not result['completed_turn'] and not result['error_event']
            and result['fresh_marker_in_tool_output'] and result['fresh_marker_in_answer']):
        exported = opencode_session_result(bundle, prefix, binary, project, env, events, marker, provider, model)
        result['session_export'] = exported
        if exported.get('passed'):
            result.update(passed=True, completed_turn=True, completion_source='session-export')
    if trace is not None:
        bundle.save(prefix + 'output-budget', trace)
        result['output_budget'] = trace
        result['task_passed'] = result['passed']
        result['passed'] = result['task_passed'] and trace['passed']
    phase = 'client-' + attempt
    return bundle.save(phase, {**result, 'sha': scope['sha'], 'provider': provider, 'phase': phase,
                                          'timeout_seconds': timeout, 'elapsed_seconds': elapsed, 'timed_out': timed_out,
                                          'command': argv, 'launch_error': launch_error,
                                          'model': model, 'at': now(), 'evidence': prefix})


def report(bundle: Bundle) -> dict:
    required = ('scope', 'sources', 'workflows', 'publication', 'browser', 'judgment')
    names = [*required, *(p.stem for p in bundle.out.glob('client-*.json'))]
    phases = {name: bundle.load(name) for name in names if (bundle.out / (name + '.json')).exists()}
    missing = [p for p in required if p not in phases]
    sha = phases.get('scope', {}).get('sha')
    failed = [p for p, value in phases.items() if (p != 'scope' and value.get('passed') is not True) or
              (value.get('sha') != sha) or (p == 'scope' and value.get('passed') is False)]
    problems = integrity(bundle)
    if 'judgment' in phases:
        from .quality import check_judgment
        try:
            check_judgment(bundle, phases.get('scope', {}))
        except (ValueError, KeyError, TypeError) as exc:
            problems.append('independent review: ' + str(exc))
    browser = bundle.load('browser-execution', {})
    images = {(r['image_url'], r['image_path']) for r in browser.get('records', []) if r.get('image_url')}
    verified = {(r['url'], r['path']) for r in phases.get('publication', {}).get('checks', [])
                if r.get('kind') == 'github-image' and r.get('passed') is True}
    if images - verified:
        problems.append('loaded GitHub images need publication byte checks')
    return bundle.save('report', {'sha': sha, 'complete': not missing and not failed and not problems,
                                  'missing': missing, 'failed': failed, 'integrity_problems': problems,
                                  'human_review_required': True,
                                  'meaning': 'Evidence phases only; independent review and vendor judgments are not automated.',
                                  'phases': {p: {'passed': v.get('passed'), 'file': p + '.json'} for p, v in phases.items()}})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('.'))
    parser.add_argument('--out', type=Path, required=True, help='private, git-ignored evidence directory')
    sub = parser.add_subparsers(dest='phase', required=True)
    prepare_parser = sub.add_parser('prepare'); prepare_parser.add_argument('--base', required=True)
    prepare_parser.add_argument('--head', default='HEAD')
    prepare_parser.add_argument(PUSH_BASE_FLAG, help='commit immediately before the final human push; defaults to --base')
    prepare_parser.add_argument('--verification-run', type=int, help='completed verification or expiry run that produced this bot commit')
    source_parser = sub.add_parser('sources'); source_parser.add_argument('--url', action='append', default=[])
    publish_parser = sub.add_parser('publication')
    publish_parser.add_argument('--every', type=float, default=WORKFLOW_POLL_SECONDS)
    publish_parser.add_argument('--timeout', type=float, default=WORKFLOW_WAIT_SECONDS)
    browser_parser = sub.add_parser('browser'); browser_parser.add_argument('--result', type=Path)
    judgment_parser = sub.add_parser('judgment', help='record an independent review of this exact diff')
    judgment_parser.add_argument('--result', type=Path, required=True)
    client_parser = sub.add_parser('client'); client_parser.add_argument('--client', choices=('opencode', 'codex'), required=True)
    client_parser.add_argument('--binary', required=True); client_parser.add_argument('--provider', required=True)
    client_parser.add_argument('--model', required=True)
    client_parser.add_argument('--timeout', type=float, default=CLIENT_TIMEOUT_SECONDS,
                               help='seconds for the client task, including queue time (default: %(default)s)')
    sub.add_parser('report')
    args = parser.parse_args()
    bundle = None
    lock = None
    try:
        bundle = Bundle(args.out, args.root)
        lock = lock_bundle(bundle)
        bundle.files = bundle.load('manifest', {}).get('files', {})
        if args.phase == 'prepare':
            result = prepare(args.root, args.base, args.head, bundle, args.verification_run, args.push_base)
        elif args.phase == 'sources':
            result = asyncio.run(sources(bundle, args.url))
        elif args.phase == 'publication':
            result = wait_workflows(bundle, args.every, args.timeout)
            if workflow_state(result['runs'], result['sha'], {PAGES_WORKFLOW}) == 'passed':
                result = asyncio.run(publication(bundle))
            else:
                result = bundle.save('publication', {'sha': result['sha'], 'passed': False,
                                                     'error': 'required workflows did not pass'})
        elif args.phase == 'client':
            result = live_client(bundle, args.client, str(Path(args.binary).resolve()), args.provider, args.model,
                                 timeout=args.timeout)
        elif args.phase == 'browser':
            from .review_browser import accept_browser, browser_script
            scope = scoped(bundle)
            if args.result:
                result = accept_browser(bundle, json.loads(args.result.read_text()), bundle.load('browser-plan'))
            else:
                result = {'sha': scope['sha'], 'script': bundle.write('browser.js', browser_script(bundle).encode())}
                bundle.save('browser-script', result)
        elif args.phase == 'judgment':
            from .quality import accept_judgment
            result = accept_judgment(bundle, json.loads(args.result.read_text()))
        else:
            result = report(bundle)
        artifact = {'prepare': 'scope', 'browser': 'browser' if getattr(args, 'result', None) else 'browser-script'}.get(args.phase, args.phase)
        artifact = result.get('phase', artifact)
        print(json.dumps({'phase': args.phase, 'sha': result.get('sha'),
                          'passed': result.get('passed'), 'complete': result.get('complete'),
                          'evidence': str(bundle.out / (artifact + '.json'))}), flush=True)
        sys.exit(1 if result.get('passed') is False or result.get('complete') is False else 0)
    except (ValueError, RuntimeError, OSError, httpx.HTTPError) as exc:
        if bundle is not None and lock is not None:
            try:
                scope = bundle.load('scope', {})
            except (ValueError, OSError):
                scope = {}
            if not isinstance(scope, dict):
                scope = {}
            phase = args.phase
            previous = {}
            if args.phase == 'prepare':
                # Preserve a prepared bundle's immutable commit binding while
                # invalidating the failed phase. A first-attempt error is not
                # a scope and must not prevent a later preparation.
                phase = 'scope' if scope else 'prepare-error'
                previous = scope
            elif args.phase == 'client':
                phase = 'client-error-' + uuid.uuid4().hex
            bundle.save(phase, {**previous, 'phase': args.phase, 'sha': scope.get('sha'),
                               'passed': False, 'at': now(), 'error': str(exc)})
        parser.exit(1, 'review: ' + str(exc) + '\n')
    finally:
        if lock is not None:
            lock.close()
