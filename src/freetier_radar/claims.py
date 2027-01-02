"""What the hand-written files say about the code and the data, held to them.

The pages state every rule from its constant. CONTRIBUTING.md also generates
registered rule values; other handwritten assertions remain independently
checked. Each sentence that states a figure the code applies is
listed here with the constant it states, how often the files in SCHEDULED say
the list is checked is held to the verification schedule in models, and
`freetier-check` refuses the sentence — or the constant — the day
the two part. A claim whose sentence was reworded is reported too, since a
claim that matches nothing checks nothing.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable, get_args

import yaml

from .announce import MAX_AGE_DAYS, POSTS_PER_RUN
from .bars import BAR_DAYS
from .gate import EARNED
from .history import EventType
from .layout import BROWSE_PAGE, CI_WORKFLOW, CONFIGS_README, INDEXNOW_WORKFLOW, MAP, PROJECT_FILE, UV_ACTION, Kind
from .models import ApiInfo, ArchiveReview, CatalogCondition, Category, ClientLane, FreeAccess, RemainingFree, ModelBinding, ModelCards, ModelFamily, ModelLimits, ModelPlanTable, ModelTableExclusion, Newcomer, OPENCODE_OUTPUT_FIELD, OPENCODE_LEGACY_OUTPUT_FIELD, PageModel, Probe, ProseModelAccess, SessionEligibility, utc_today
from .page_dates import MODIFIED
from .models import (ANCHOR_PHRASE_WORDS, ARCHIVE_AFTER_DAYS, ARCHIVE_AFTER_FAILURES, AvailableThrough, CatalogRead, CodexRoute,
                     CODEX_LITELLM_PROFILE, Entry, NOTICE_HOLD_DAYS,
                     SOURCE_RECHECK_DAYS, TIMES_A_WEEK, WATCH_RECHECK_DAYS,
                     load_registry, probe_cron, probe_frequency)
from .prober import (CODEX_DONE, KEYLESS_IDS_TRIED, KEYLESS_MAX_TOKENS, KEYLESS_REFUSED,
                     PROVISIONAL_PROMOTE_DAYS, PROXY_BEARER, ROUTE_GONE, ProbeStatus, UA)
from .quotes import MIN_WORDS
from .render import (BROWSE_COMPARE_LIMIT, BROWSE_URL, CATEGORY_TITLES, CODEX_SINCE, FEED_URL, LITELLM_BRIDGE_SINCE,
                     MODEL_PAGE_ROWS, MODEL_ORDER_FIELDS, MODEL_SORT, PAGES_URL, REPO_URL,
                     QUICKSTART_USER_AGENT, README_BUDGET, README_MODELS, README_PICKS,
                     README_STARTERS, README_COMPARISON, _site_client_configs)
from .tiers import FRONTIER_WITHIN, INDEX_VERSION, LEADERBOARD_URL, STRONG_WITHIN
from .pictures import _chart_ticks, _style
from .validate import PROSE_LIMITS
# The render's own words for a figure (see words.py).
from .words import number as _word, ordinal as _ordinal, series as _series, weeks as _weeks
from .borders import INNOVATION_GRAPH_URL, SHARED
from .countries import country_name
from .models import MODEL_ID_COLUMN, REGISTERED_FREE, ModelPlanList
from .quotas import UNKNOWN_RECHECK_DAYS, QuotaTable, UsageQuota
from .quality import (CRITERIA, ELIGIBILITY_FIELDS, ELIGIBILITY_MAX_AGE_DAYS,
                      CONFLICT_STATES, WITHDRAWAL_VERDICTS)
from .review_leads import LEAD_VERDICTS

__all__ = ["Claim", "CLAIMS", "SCHEDULED", "check_claims", "render_claims", "generated_claim_files"]

_DURATION = r"\w+ weeks|a week|\d+ days?"
_FREQUENCY = "|".join(map(re.escape, TIMES_A_WEEK.values()))

@dataclass(frozen=True)
class Claim[Input]:
    """A sentence in a hand-written file, found by `pattern`, whose groups — or
    what `read` takes out of the match — state the values `truth` returns."""
    file: str
    pattern: str
    truth: Callable[[Input], tuple[str, ...]]
    source: str
    read: Callable[[re.Match], tuple[str, ...]] = re.Match.groups
    generated: bool = False


class RegistryClaim(Claim[list[Entry]]):
    """A claim checked against the registry snapshot used by validation."""


class _ClaimInputs:
    def __init__(self, root: Path, entries: list[Entry] | None = None):
        self.root = root
        self.entries = entries

    def truth(self, claim: Claim[Path] | RegistryClaim) -> tuple[str, ...]:
        if not isinstance(claim, RegistryClaim):
            return claim.truth(self.root)
        if self.entries is None:
            self.entries = load_registry(self.root / "registry.yaml")
        return claim.truth(self.entries)


def _no_row_sets(field: str) -> Callable[[list[Entry]], tuple[str, ...]]:
    """The truth of "No row sets the field today": "No" while no row sets
    `field`, else the ids of the rows that do."""
    def truth(entries: list[Entry]) -> tuple[str, ...]:
        rows = [e.id for e in entries if e.api and getattr(e.api, field)]
        return ("No",) if not rows else (", ".join(rows),)
    return truth


def _browser_coverage_purposes(root: Path) -> tuple[str, ...]:
    from .review_browser import COVERAGE_PURPOSES
    return tuple(purpose.rsplit('-', 1)[-1] for purpose in COVERAGE_PURPOSES)


def _internal_browser_policy(root: Path) -> tuple[str, ...]:
    from .review_browser import browser_scope
    internal = browser_scope(['CONTRIBUTING.md', 'src/freetier_radar/prober.py'])
    layout = browser_scope(['_layouts/default.html'])
    return ('no browser cases',) if internal == (False, False) and layout == (True, True) else ()


def _local_heading_links(root: Path) -> tuple[str, ...]:
    asset, license = root / 'assets/anchor.min.js', root / 'assets/anchorjs-LICENSE.txt'
    layout = root / '_layouts/default.html'
    if not all(path.is_file() for path in (asset, license, layout)):
        return ()
    for script in re.findall(r'<script\b[^>]*>', layout.read_text()):
        if 'src="{{ "/assets/anchor.min.js" | relative_url }}"' not in script:
            continue
        integrity = re.search(r'integrity="sha256-([^"]+)"', script)
        checksum = base64.b64encode(hashlib.sha256(asset.read_bytes()).digest()).decode()
        if integrity and integrity[1] == checksum and license.read_text().strip():
            return (asset.name, license.name)
    return ()


def _pending_quota_policy(root: Path) -> tuple[str, ...]:
    from .models import Entry
    row = Entry.model_validate({
        'id': 'claim', 'name': 'Claim', 'category': 'agent-cli',
        'url': 'https://vendor.example', 'offering': 'Free models', 'free_part': 'models',
        'first_seen': '2026-07-19', 'last_verified': '2026-07-19',
        'newcomers': [{'family': 'next-model', 'on': '2026-07-19', 'source': 'https://vendor.example/models'}],
        'quotas': [{'amount': 100, 'unit': 'requests', 'period': 'day', 'scope': 'account-model',
                    'families': ['next-model'], 'source': 'https://vendor.example/models',
                    'quote': 'Next Model allows 100 requests per day.'}],
        'probe': {'type': 'page-keywords', 'endpoint': 'https://vendor.example/models',
                  'keywords': ['Next Model allows 100 requests per day.']}})
    return ('pending',) if not row.models and row.quotas[0].families == [row.newcomers[0].family] else ()


def _keys(found: re.Match) -> tuple[str, ...]:
    """The keys of a JavaScript object literal, in the order written."""
    return tuple(re.findall(r'"([a-z-]+)":', found.group(1)))


def _python_floor(root: Path) -> str:
    requirement = tomllib.loads((root / PROJECT_FILE).read_text(encoding="utf-8"))["project"]["requires-python"]
    floor = re.fullmatch(r">=(3\.\d+)", requirement)
    if floor is None:
        raise ValueError(f"{PROJECT_FILE}: expected a Python minor-version floor, got {requirement!r}")
    return floor[1]


def _ci_pythons(root: Path) -> tuple[str, str]:
    """The package floor and the newest Python in the full CI schedule."""
    ci = yaml.safe_load((root / CI_WORKFLOW).read_text(encoding="utf-8"))
    step, = (s for s in ci["jobs"]["plan"]["steps"] if s.get("id") == "select")
    pythons = json.loads(step["env"]["PYTHONS"])
    return _python_floor(root), max(pythons, key=lambda v: int(v.split(".")[1]))


def _ci_versions(root: Path) -> list[str]:
    floor, newest = _ci_pythons(root)
    start, end = (int(version.split(".")[1]) for version in (floor, newest))
    if start > end:
        raise ValueError(f"{CI_WORKFLOW}: Python {newest} is below the package floor {floor}")
    return [f"3.{minor}" for minor in range(start, end + 1)]


def _uv_setup(root: Path) -> tuple[str, ...]:
    """Resolve the Python selected by each workflow that installs the project."""
    action = yaml.safe_load((root / UV_ACTION).read_text(encoding="utf-8"))
    step, = action["runs"]["steps"]
    if (not step["uses"].startswith("astral-sh/setup-uv@")
            or step["with"]["python-version"] != "${{ inputs.python-version }}"):
        return ()
    local = "./" + str(Path(UV_ACTION).parent)
    for workflow in (root / ".github/workflows").glob("*.yml"):
        jobs = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]
        for name, job in jobs.items():
            steps = job.get("steps", [])
            if not any(s.get("run", "").startswith("uv sync") for s in steps):
                continue
            expected = {"python-version": "${{ matrix.python }}"} if (
                workflow == root / CI_WORKFLOW and name == "test") else {}
            if [s.get("with", {}) for s in steps if s.get("uses") == local] != [expected]:
                return ()
    return UV_ACTION, PROJECT_FILE


def _ci_coverage(root: Path) -> tuple[str, ...]:
    from .ci import environments

    versions = _ci_versions(root)
    triggers = yaml.safe_load((root / CI_WORKFLOW).read_text(encoding="utf-8"))
    events = triggers.get("on", triggers.get(True, {}))
    if ("workflow_dispatch" not in events or "pull_request" not in events
            or events["pull_request"] or events.get("push") != {"branches": ["main"]}):
        return ()
    edges = versions if len(versions) < 3 else [versions[0], versions[-1]]
    if (environments(versions, ["registry.yaml", "CONTRIBUTING.md"]) != (versions[:1], False)
            or environments(versions, ["src/freetier_radar/models.py"]) != (edges, True)
            or any(environments(versions, paths) != (versions, True)
                   for paths in (None, [PROJECT_FILE], ["uv.lock"], [CI_WORKFLOW], [UV_ACTION]))):
        return ()
    return ("main", "oldest", "newest", PROJECT_FILE, "uv.lock")


def _indexnow_push_filter(root: Path) -> tuple[str]:
    return ("    paths:\n" + "".join(f"      - {json.dumps(node.path)}\n"
                                    for node in MAP if node.published or node.pages_input),)


def _cron_day(workflow: str) -> Callable[[Path], tuple[str, ...]]:
    """The weekday a workflow's one cron line names."""
    def truth(root: Path) -> tuple[str, ...]:
        data = yaml.safe_load((root / workflow).read_text(encoding="utf-8"))
        trigger = data.get("on", data.get(True)) or {}
        days = {str(entry["cron"]).split()[4] for entry in trigger.get("schedule") or []}
        names = ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
        return tuple(names[int(d) % 7] if d.isdigit() else d for d in sorted(days))
    return truth


def _page_recovery_limits() -> tuple[str, ...]:
    from .page_reader import RECOVERY_SECONDS, RECOVERY_REDIRECTS, RECOVERY_BYTES
    return tuple(str(v) for v in (RECOVERY_SECONDS, RECOVERY_REDIRECTS, RECOVERY_BYTES // (1024 * 1024)))


def _archive_review_limits(root: Path) -> tuple[str, ...]:
    from .archive_review import ARCHIVE_RECHECK_DAYS, ARCHIVE_REVIEW_SECONDS
    return (str(ARCHIVE_RECHECK_DAYS), str(ARCHIVE_REVIEW_SECONDS))


def _site_url() -> tuple[str, str]:
    """PAGES_URL as Jekyll's `url` and `baseurl`."""
    host, base = PAGES_URL.rsplit("/", 1)
    return host, "/" + base


def _review_push_base(root: Path) -> tuple[str, ...]:
    from .review import PUSH_BASE_FLAG
    return (PUSH_BASE_FLAG,)


def _review_client_timeout(root: Path) -> tuple[str, ...]:
    from .review import CLIENT_TIMEOUT_SECONDS
    return (str(CLIENT_TIMEOUT_SECONDS),)


def _review_producer_workflows(root: Path) -> tuple[str, ...]:
    from .review import PRODUCER_WORKFLOWS
    return tuple(PRODUCER_WORKFLOWS)


def _bot_conformance_dispatch(root: Path) -> tuple[str, ...]:
    for filename, job, condition in (
            ('update.yml', 'update', "!inputs.dry_run && steps.commit.outputs.pushed == 'true'"),
            ('expire.yml', 'expire', "steps.publish.outputs.changed == 'true'")):
        data = yaml.safe_load((root / '.github/workflows' / filename).read_text())
        steps = [step for step in data['jobs'][job]['steps']
                 if 'freetier-conformance dispatch' in step.get('run', '')]
        if (len(steps) != 1 or condition not in steps[0].get('if', '')
                or steps[0].get('continue-on-error')
                or steps[0].get('env', {}).get('GH_TOKEN') != '${{ github.token }}'
                or data.get('permissions', {}).get('actions') != 'write'):
            return ()
    data = yaml.safe_load((root / '.github/workflows/conformance.yml').read_text())
    trigger = data.get('on', data.get(True))
    if 'expected_sha' not in (trigger.get('workflow_dispatch') or {}).get('inputs', {}):
        return ()
    guards = [step for step in data['jobs']['conformance']['steps']
              if step.get('name') == 'Require the requested commit']
    if (len(guards) != 1 or guards[0].get('env') != {
            'EXPECTED_SHA': '${{ inputs.expected_sha }}', 'ACTUAL_SHA': '${{ github.sha }}'}):
        return ()
    return ('verification', 'expiry')


def _indexnow_delivery(root: Path) -> tuple[str, str, str]:
    from .indexnow import DELIVERY_REF, PAGES_ENVIRONMENT, PAGES_REPAIR_GRACE
    return (PAGES_ENVIRONMENT, DELIVERY_REF, f"{PAGES_REPAIR_GRACE:g}")


def _scout_steps(root: Path) -> list[dict]:
    return yaml.safe_load((root / '.github/workflows/update.yml').read_text())['jobs']['scout']['steps']


def _scout_proposal_artifact(root: Path) -> tuple[str, ...]:
    return tuple(step['with']['name'] for step in _scout_steps(root)
                 if step.get('with', {}).get('path') == '${{ env.SCOUT_PROPOSAL_DIR }}')


def _scout_order(root: Path) -> tuple[str, ...]:
    source = (root / 'src/freetier_radar/scout.py').read_text()
    discovery = source.find('within_budget("discovery")')
    repairs = source.find('within_budget("fixes")')
    return ('discovery', 'repairs') if 0 <= discovery < repairs else ()


def _scout_candidate_checks(root: Path) -> tuple[str, ...]:
    check = next(s for s in _scout_steps(root) if s.get('id') == 'scout_checks')['run']
    if all(text in check for text in ('SCOUT_CANDIDATE_DIR', 'git restore --source=HEAD',
                                      'freetier-render && check_proposal', 'candidates_ready=true')):
        return ('additions',)
    return ()


def _unpriced_catalog_tier(root: Path) -> tuple[str, ...]:
    from .prober import _is_free
    if (_is_free({'tier': 'free'})
            and not _is_free({'tier': 'free', 'pricing': {'prompt': 1, 'completion': 1}})
            and not _is_free({'tier': 'free', 'pricing': {'prompt': 'unknown'}})
            and not _is_free({'tier': 'paid'})
            and _is_free({'pricing': {'prompt': 0, 'completion': 0}})
            and not _is_free({'pricing': {'prompt': 0}})
            and not _is_free({'pricing': [{'input_price': 0, 'output_price': 0}, {'input_price': 0}]})):
        return ('free', 'both input and output')
    return ()


def _page_catalog_views(entries: list[Entry]) -> tuple[str, ...]:
    from .models import _row_payload
    rows = [e for e in entries if e.page_catalog]
    if rows and all(e.models == e.page_catalog.published()
                    and e.newcomers == e.page_catalog.waiting()
                    and not {"models", "newcomers"} & _row_payload(e).keys() for e in rows):
        return ("models", "newcomers")
    return ("invalid canonical catalog",)


def _catalog_arrival_spelling(root: Path) -> tuple[str, ...]:
    from .models import Entry
    from .prober import _catalog_availability
    entry = Entry.model_validate({
        'id': 'claim', 'name': 'Claim', 'category': 'api-free-tier',
        'url': 'https://vendor.example', 'source_urls': ['https://vendor.example/models'],
        'offering': 'Free coding models', 'first_seen': '2026-07-19', 'last_verified': '2026-07-19',
        'api': {'base_url': 'https://vendor.example/v1', 'model_ids': ['known:free']},
        'probe': {'type': 'api-models', 'endpoint': 'https://vendor.example/models',
                  'free_marker': ':free', 'require_zero_price': True}})
    rows = [{'id': 'new-free', 'isFree': True, 'pricing': {'input': 0, 'output': 0}},
            {'id': 'paid', 'isFree': False, 'pricing': {'input': 0, 'output': 0}}]
    return ('probe.free_marker',) if _catalog_availability(rows, entry).arrivals == ['new-free'] else ()


def _catalog_chat_operations(root: Path) -> tuple[str, ...]:
    import httpx
    from .models import Entry
    from .prober import stale_ids
    entry = Entry.model_validate({
        'id': 'claim', 'name': 'Claim', 'category': 'trial',
        'url': 'https://vendor.example', 'offering': 'A shared token balance',
        'first_seen': '2026-07-19', 'last_verified': '2026-07-19', 'free_part': 'sum',
        'api': {'base_url': 'https://vendor.example/v1', 'model_ids': ['candidate']},
        'probe': {'type': 'page-keywords', 'endpoint': 'https://vendor.example/pricing',
                  'keywords': ['100 million free tokens']}})
    def notes(paths):
        row = {'id': 'candidate', **({'supported_endpoints': paths} if paths is not None else {})}
        return stale_ids(httpx.Response(200, json={'data': [row]}), entry)
    return ('Chat Completions',) if (notes(['decisions']) and not notes(['chat.completions'])
                                     and not notes(None)) else ()


def _page_family_text(root: Path) -> tuple[str, ...]:
    import httpx
    from .models import Entry
    from .prober import unevidenced_families
    entry = Entry.model_validate({
        'id': 'claim', 'name': 'Claim', 'category': 'api-free-tier',
        'url': 'https://vendor.example', 'offering': 'Free models',
        'first_seen': '2026-07-19', 'last_verified': '2026-07-19',
        'models': [{'family': 'science-flash'}],
        'probe': {'type': 'page-keywords', 'endpoint': 'https://vendor.example/pricing',
                  'keywords': ['100 free requests per day']}})
    bodies = ['<script>science-flash</script>', '<template>science-flash</template>',
              '<!-- science-flash -->', '<p>science-flash</p>']
    missing = [bool(unevidenced_families(httpx.Response(200, text=b), entry)) for b in bodies]
    return ('inert templates', 'machinery_keywords', 'comments') if missing == [True, True, True, False] else ()


def _unscored_tier_policy(root: Path) -> tuple[str, ...]:
    from .models import Entry
    from .tiers import Scored, review
    entry = Entry.model_validate({
        'id': 'claim', 'name': 'Claim', 'category': 'api-free-tier',
        'url': 'https://vendor.example', 'offering': 'Free models',
        'first_seen': '2026-07-19', 'last_verified': '2026-07-19',
        'models': [{'family': family, 'aa_model': family, 'tier': 'strong'}
                   for family in ('known', 'missing')],
        'probe': {'type': 'page-keywords', 'endpoint': 'https://vendor.example/pricing',
                  'keywords': ['100 free requests per day']}})
    _, marks = review([entry], {
        'top': Scored('top', 'Top', 50, False, False),
        'known': Scored('known', 'Known', None, False, False)})
    known, missing = (next(m for m in marks if m.family == f) for f in ('known', 'missing'))
    return ('clears' if known.moved and known.measured is None else 'invalid',
            'preserves' if missing.unknown and not missing.moved else 'invalid')


def _automatic_aa_hold(root: Path) -> tuple[str, ...]:
    from .models import Entry
    from .tiers import Scored, review, unmeasured
    def row(held=False, explicit=False):
        return Entry.model_validate({
            'id': 'claim', 'name': 'Claim', 'category': 'api-free-tier',
            'url': 'https://vendor.example', 'offering': 'Free models',
            'first_seen': '2026-11-03', 'last_verified': '2026-11-03',
            'models': [{'family': 'reviewed-model', 'aa_auto': not held,
                        **({'aa_model': 'reviewed-model'} if explicit else {})}],
            'probe': {'type': 'page-keywords', 'endpoint': 'https://vendor.example/pricing',
                      'keywords': ['100 free requests per day']}})
    board = {'top': Scored('top', 'Top', 50, False, False),
             'reviewed-model': Scored('reviewed-model', 'Model (Xhigh)', 40, False, False)}
    ordinary = unmeasured([row()], board)
    held = unmeasured([row(held=True), row()], board)
    _, explicit = review([row(held=True, explicit=True)], board)
    return ('hold' if ordinary and not held else 'invalid',
            'measured' if explicit[0].score == board['reviewed-model'] else 'invalid')


def _checkpoint_review_policy(root: Path) -> tuple[str, ...]:
    from .models import Entry
    from .tiers import Scored, checkpoint_reviews
    row = Entry.model_validate({
        'id': 'claim', 'name': 'Claim', 'category': 'api-free-tier',
        'url': 'https://vendor.example', 'offering': 'Free models',
        'provisional': False,
        'first_seen': '2026-07-19', 'last_verified': utc_today(),
        'models': [{'family': 'reviewed-model', 'aa_model': 'reviewed-model'}],
        'probe': {'type': 'page-keywords', 'endpoint': 'https://vendor.example/pricing',
                  'keywords': ['100 free requests per day']}})
    findings = checkpoint_reviews([row], {
        'top': Scored('top', 'Top', 50, False, False),
        'reviewed-model': Scored('reviewed-model', 'Old model', None, True, False),
        'reviewed-model-1017': Scored('reviewed-model-1017', 'Dated model', 40, False, False)})
    return ('report' if findings and findings[0][1][0].slug == 'reviewed-model-1017' else 'invalid',
            'not made' if row.models[0].aa_model == 'reviewed-model' else 'invalid')


def _review_link_formats(root: Path) -> tuple[str, ...]:
    from .review_leads import collect_leads
    source = 'https://vendor.example/pricing'
    examples = {
        'HTML': '<a href="/library">Model comparisons directory</a>',
        'inline Markdown': '[Model comparisons directory](/library)',
        'reference Markdown': '[Model comparisons directory][models]\n\n[models]: /library',
    }
    return tuple(name for name, body in examples.items()
                 if [r['url'] for r in collect_leads({source: body}, {'vendor.example'})]
                 == ['https://vendor.example/library'])


def _source_detail_policy(root: Path) -> tuple[str, ...]:
    import ast
    tree = ast.parse((root / 'src/freetier_radar/review.py').read_text())
    source = next(node for node in tree.body if isinstance(node, ast.AsyncFunctionDef)
                  and node.name == 'sources')
    calls = {node.func.id for node in ast.walk(source)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    return ('rechecks' if {'quota_findings', 'border_changes'} <= calls else 'omits',)


def _prose_access_fields(root: Path) -> tuple[str, ...]:
    return tuple(name for name in ('model_access', 'quote', 'until_year', 'until', 'deadline_quote', 'expired_models')
                 if name in (Entry.model_fields if name in ('model_access', 'expired_models')
                             else ProseModelAccess.model_fields))


def _empty_app_policy(root: Path) -> tuple[str, ...]:
    import httpx
    from .prober import page_response_ok
    shell = '<html><head><title>Free offer</title><script type="module" src="/app.js"></script></head><body><div><template>Free offer</template></div></body></html>'
    response = httpx.Response(200, text=shell, headers={'content-type': 'text/html'})
    return ('unreadable' if not page_response_ok(response) else 'readable',)


def _named_catalog_policy(root: Path) -> tuple[str, ...]:
    from .models import FreePart, ProbeType
    from .prober import _catalog_note_status
    named = Entry.model_construct(
        api=ApiInfo(base_url='https://vendor.example/v1', model_ids=['one']),
        free_part=FreePart.MODELS, probe=Probe.model_construct(
            type=ProbeType.PAGE_KEYWORDS, catalog='https://vendor.example/v1/models'))
    credit = named.model_copy(update={'free_part': FreePart.SUM})
    catalog = named.model_copy(update={'probe': Probe.model_construct(type=ProbeType.API_MODELS)})
    cases = ((named, False, ProbeStatus.INCONCLUSIVE),
             (named, True, ProbeStatus.STALE_IDS), (credit, False, ProbeStatus.STALE_IDS),
             (catalog, False, ProbeStatus.INCONCLUSIVE))
    return ('inconclusive',) if all(_catalog_note_status(row, available) is expected
                                  for row, available, expected in cases) else ()


def _credit_interval(root: Path) -> tuple[str, ...]:
    example = "N credits / M hours"
    row = UsageQuota(source="https://example.org/free", unit="credits", period="hour",
                     scope="account", amount_from_quote=True, window_from_quote=True,
                     quote=example.replace("N", "300").replace("M", "4"))
    return (example,) if (row.amount, row.window) == (300, 4) else ()


def _catalog_requirement_fields(root: Path) -> tuple[str, ...]:
    from .prober import _catalog_availability
    probe = Probe(type='page-keywords', endpoint='https://example.org/offers',
                  keywords=['Models available for free'], catalog='https://example.org/models',
                  catalog_requirements={'cost': 0}, discover_catalog_matches=True)
    entry = Entry.model_construct(probe=probe, api=ApiInfo(model_ids=['listed'], base_url='https://example.org'))
    result = _catalog_availability([{'id': 'new', 'cost': 0}, {'id': 'paid', 'cost': 1}], entry)
    if type(probe.catalog_requirements['cost']) is int and result.arrivals == ['new'] and not result.backed:
        return ('probe.catalog_requirements', 'probe.discover_catalog_matches')
    return ()


def _catalog_route_policy(root: Path) -> tuple[str, ...]:
    from .prober import _matches_catalog_requirement
    required = {'access_tier': 'standard', 'paused': False}
    routes = [{'access_tier': 'standard', 'paused': True},
              {'access_tier': 'premium', 'paused': False}]
    names = ['tools', 'tool_choice']
    if (_matches_catalog_requirement(['extra', *names], names)
            and not _matches_catalog_requirement(names[:1], names)
            and not _matches_catalog_requirement(routes, required)
            and _matches_catalog_requirement([*routes, required], required)):
        return f"supported_parameters: [{', '.join(names)}]", 'One route'
    return ()


def _review_marker_access(root: Path) -> tuple[str, ...]:
    from .review import opencode_read_permissions, opencode_run_flags
    flags = opencode_run_flags('--standalone --auto')
    rules = opencode_read_permissions(flags, Path('marker.txt'))['permissions']
    if flags == ['--standalone'] and rules == [
        {'action': '*', 'resource': '*', 'effect': 'deny'},
        {'action': 'read', 'resource': 'marker.txt', 'effect': 'allow'},
    ]:
        return ('read',)
    return ()


def _catalog_binding_source(root: Path) -> tuple[str, ...]:
    endpoint = 'https://vendor.example/models'
    raw = {'probe': {'type': 'api-models', 'endpoint': endpoint},
           'api': {'model_bindings': {'vendor/model': {'read': 'catalog'}}}}
    bound = Entry._inherited_binding_sources(raw)
    return ('inherits',) if bound['api']['model_bindings']['vendor/model'].get('source') == endpoint else ()


def _catalog_observation_group(root: Path) -> tuple[str, ...]:
    source = 'https://vendor.example/models'
    group = {'ids': ['one', 'two'], 'on': '2026-01-01'}
    raw = {'probe': {'type': 'api-models', 'endpoint': source}, 'api': {'free_since': [group]}}
    dates = Entry._expand_lane_dates(raw)['api']['free_since']
    expected = [{'id': mid, 'on': group['on'], 'source': source} for mid in group['ids']]
    page = {'type': 'page-keywords', 'endpoint': source, 'keywords': ['Free models for developers']}
    direct = Entry._expand_lane_dates({**raw, 'probe': page})['api']['free_since']
    binding = Entry._inherited_binding_sources({'probe': page, 'api': {'model_bindings': {'one': {}}}})
    if binding['api']['model_bindings']['one']['source'] != source:
        return ()
    return ('ids', 'inherits') if dates == direct == expected else ()


def _shared_source(root: Path) -> tuple[str, ...]:
    from .models import _RegistryDumper, _link_evidence
    url = "https://example.org/policy"
    other = "https://example.org/terms"
    row = {"id": "sample", "url": url, "source_urls": [url],
           "probe": {"endpoint": url, "model_exclusions": [{"source": url}]},
           "api": {"model_ids": ["one"], "model_access": {"one": {"source": url}},
                   "codex": {"source": url}},
           "page_catalog": {"source": url, "budgets": [{"amount_source": url}]},
           "quotas": [{"source": url}], "access": {"source": url},
           "border": {"source": other}, "data_use": {"url": other}}
    _link_evidence(row)
    text = yaml.dump(row, Dumper=_RegistryDumper, sort_keys=False)
    return ("source_urls",) if text.count(url) == text.count(other) == 1 and yaml.safe_load(text) == row else ()


def _shared_quota_quote(root: Path) -> tuple[str, ...]:
    from .models import _RegistryDumper, _link_evidence
    quote = "200 requests per hour"
    plan = {"script_id": "plan-data", "collection": "products", "where": {"name": "Starter"}}
    mid = "vendor/chat-v1"
    reset, condition = "Resets at noon", "with caching"
    review = "2026-10-01"
    row = {"id": "sample", "source_urls": [], "api": {"model_ids": [mid]},
           "probe": {"type": "page-keywords", "keywords": [quote]},
           "quotas": [{"quote": quote, "value_phrase": quote, "reset": reset,
                       "condition": condition, "condition_quote": condition},
                      {"quote": quote, "reset": reset},
                      *[{"quote": "Daily and weekly allowances", "reviewed_on": review,
                         "unit": "usage", "scope": "account", "period": period}
                        for period in ("day", "week")],
                      *[{"model_ids": [mid], "read": "table", "quote": column,
                         "table": {"headers": ["Model", "RPM", "RPD"],
                                   "column": column, "rows": [mid]}} for column in ("RPM", "RPD")],
                      *[{"read": "script-field", "quote": f'"{field}":20',
                         "script_field": {**plan, "field": field}} for field in ("tasks", "calls")]]}
    _link_evidence(row)
    text = yaml.dump(row, Dumper=_RegistryDumper, sort_keys=False)
    once = (quote, reset, condition, review, mid, "Model", "RPM", "RPD", "plan-data", "products", "Starter")
    if all(text.count(x) == 1 for x in once) and yaml.safe_load(text) == row:
        return ("value_phrase", "quote", "reset", "condition_quote", "reviewed_on", "probe.keywords",
                "model_ids", "api.model_ids", "header list", *plan)
    return ()


def _payment_tiers(root: Path) -> tuple[str, ...]:
    quota = dict(source="https://example.org/limits", quote='"min_paid_usd":5,"rpm":20,"rpd":800}',
                 amount_from_quote=True, condition="$5 lifetime spend", scope="account", unit="requests")
    minute, day = (UsageQuota(**quota, period=period) for period in ("minute", "day"))
    if (minute.amount, day.amount) != (20, 800) or not (
            minute.condition_quote == day.condition_quote == '"min_paid_usd":5,'):
        return ()
    upgrades = {
        "после пополнения баланса — N запросов/мин и M запросов/сутки":
            ("requests", {"minute": 3, "day": 7}, "After a top-up"),
        "the $N starter pack raises that to M chat calls a day":
            ("requests", {"day": 7}, "After the $3 starter pack"),
        "任意一笔大于 N 元且已到账的充值（多笔不累计）后提升至每日 M 亿 Token":
            ("tokens", {"day": 700_000_000}, "After a single settled top-up above CNY 3"),
    }
    for phrase, (unit, rates, condition) in upgrades.items():
        quote = phrase.replace("N", "3").replace("M", "7")
        for period, amount in rates.items():
            example = UsageQuota(unit=unit, quote=quote, period=period, amount_from_quote=True,
                                 scope="account", source=quota["source"])
            if (example.amount, example.condition) != (amount, condition):
                return ()
    return ("rpm", "rpd", "min_paid_usd", *upgrades)


def _chinese_token_allowance(root: Path) -> tuple[str, ...]:
    trial = UsageQuota(amount_from_quote=True, unit="tokens", scope="account-model", period="one-time",
                       source="https://example.org/trial", quote="50w token 免费推理额度",
                       period_quote="在关闭后无法重新开启")
    return trial.quote, f"{trial.amount:,.0f}"


def _request_rates(root: Path, *, table: bool = False) -> tuple[str, ...]:
    rpm, rph, rpd = (("requests", p) for p in ("minute", "hour", "day"))
    examples = {
        "N requests/minute and M requests/hour": (rpm, rph),
        "N requests a minute, M a day": (rpm, rpd),
        "N requests per minute M requests per hour D requests per day": (rpm, rph, rpd),
        "N tokens a day and M requests a minute per account": (("tokens", "day"), rpm),
        "Per day by e-mail N tokens M requests": (("tokens", "day"), rpd),
        "Free: N RPM, M TPM": (rpm, ("tokens", "minute")),
    }
    if table:
        examples = {"N/min, M/hr, D/day": (rpm, rph, rpd)}
    amounts = {"N": 12, "M": 350, "D": 2500}
    for example, selected in examples.items():
        quote = re.sub(r"\b[NMD]\b", lambda m: f"{amounts[m[0]]:,}", example)
        binding = {"period_quote": "Per day"} if quote.startswith("Per day ") else {}
        if table:
            cell = QuotaTable(headers=["Plan", "Rates"], column="Rates", rows=["Free"], cell_part=quote)
            binding = dict(read="table", table=cell)
            quote = "Free requests"
        rates = [UsageQuota(source="https://example.org/limits", quote=quote, period=period, unit=unit,
                            scope="account", amount_from_quote=True, **binding) for unit, period in selected]
        if [q.amount for q in rates] != list(amounts.values())[:len(selected)]:
            return ()
    return tuple(examples) if table else ("value_phrase", *examples)


def _standard_catalog(root: Path) -> tuple[str, ...]:
    from .models import API_CATALOG_REFERENCE
    raw = {"api": {"base_url": "https://example.org/api/v1/"}, "source_urls": [API_CATALOG_REFERENCE],
           "probe": {"type": "page-keywords", "catalog": API_CATALOG_REFERENCE}}
    resolved = Entry.resolve_lane_sources(raw)
    catalog = resolved["probe"]["catalog"]
    return (API_CATALOG_REFERENCE,) if (catalog == "https://example.org/api/v1/models"
                                        and resolved["source_urls"] == [catalog]) else ()


def _shared_output_cap(root: Path) -> tuple[str, ...]:
    api = ApiInfo.model_validate({"model_ids": ["one", "two"], "model_limits": [
        {"context_tokens": {"one": 64, "two": 128}, "output_tokens": 32}]})
    pairs = [(m.context_tokens, m.output_tokens) for m in api.model_limits.values()]
    return ("context_tokens", "output_tokens") if pairs == [(64, 32), (128, 32)] else ()


def _paired_output_limits(root: Path) -> tuple[str, ...]:
    from .models import OUTPUT_RANGE_RULE, _link_evidence
    evidence = {"source": "https://vendor.example/limits",
                "quote": OUTPUT_RANGE_RULE.format(8, 64, 32)}
    name = "opencode_output_sources"
    api = ApiInfo(base_url="https://vendor.example/v1", model_ids=["one", "two"],
                  opencode_output_sources={"one": evidence, "two": dict(evidence)})
    row = {"id": "example", "probe": {}, "source_urls": [], "api": api.model_dump(exclude_none=True)}
    _link_evidence(row)
    sources = row["api"][name]
    if (api.paired_output_minimum("one") == 8
            and api.opencode_output_tokens == {"one": 32, "two": 32} and sources["one"] is sources["two"]):
        return name, OUTPUT_RANGE_RULE.format("L", "H", "D")
    return ()


def _documented_output_alias(root: Path) -> tuple[str, ...]:
    from .models import OUTPUT_ALIAS_QUOTE, OUTPUT_CAP_RULE, OUTPUT_CLAMP_RULE

    rules = (OUTPUT_CAP_RULE, OUTPUT_CLAMP_RULE)
    for rule in rules:
        evidence = {"source": "https://vendor.example/limits", "quote": rule.format(64, 64),
                    "alias_quote": OUTPUT_ALIAS_QUOTE}
        api = ApiInfo(base_url="https://vendor.example/v1", model_ids=["one"], opencode_output_sources={"one": evidence})
        if api.request_cap("one") != 64:
            return ()
    return ("alias_quote", *(rule.format("N", "N") for rule in rules))


def _catalog_names(root: Path) -> tuple[str, ...]:
    source = 'https://vendor.example/models'
    probe = Probe(type='page-keywords', endpoint='https://vendor.example', keywords=['Free'],
                  catalog=source, model_name_source='catalog')
    return ('catalog',) if probe.model_inventory_source == source else ()


def _native_audio_policy(root: Path) -> tuple[str, ...]:
    from .prober import _is_free
    models = [{'types': kind, 'pricing': {'input': 0, 'output': 0},
               'pricing_source': 'billing_config',
               'pricing_lines': [{'billable': billable, 'cost_usd': 1}]}
              for kind, billable in (('stt', 'audio_input_seconds'), ('t2a', 'audio_generation'))]
    return ('mandatory billing lines' if all(not _is_free(model) for model in models) else 'ignored billing lines',)


def _review_lead_scope(root: Path) -> tuple[str, ...]:
    from .review_leads import collect_leads
    examples = (
        ('other products', 'https://vendor.example/product',
         'https://vendor.example/another-product', {'https://vendor.example/product'}, True),
        ('other repositories', 'https://github.com/owner/one',
         'https://github.com/owner/two', {'https://github.com/owner/one'}, True),
        ('operator blocks', 'https://directory.example/list',
         'https://api.blocked.example/v1', {'blocked.example'}, False),
        ('Query parameters', 'https://vendor.example/list',
         'https://vendor.example/models?product=second', {'https://vendor.example/models?product=first'}, True),
    )
    return tuple(name for name, source, target, known, expected in examples
                 if [r['url'] for r in collect_leads({source: f'<a href="{target}">Read</a>'}, known)]
                 == ([target] if expected else []))


def _utc_date_deadline(root: Path) -> tuple[str, ...]:
    day = date(2026, 11, 30)
    access = FreeAccess(source='https://vendor.example/promo', until=day)
    end = access.ends_at
    return ('inclusive' if (end.date() - day).days == 1 else 'invalid',
            end.tzname(), end.strftime('%H:%M'))


# check_claims validates the complete schedule, including the number of entries.
_UPDATE_SCHEDULE = Claim(
    ".github/workflows/update.yml",
    r'''(?m)^[ \t]*- cron: "([^"\n]+)"[ \t]*(?:#.*)?$''',
    lambda root: (probe_cron(),),
    "models.probe_cron; workflow generation and job-preservation controls in tests/test_claims.py",
    generated=True)


CLAIMS: tuple[Claim[Path] | RegistryClaim, ...] = (
    Claim("CONTRIBUTING.md", r'branch checks, the `([^`]+)` artifact keeps its base\s+commit, registry patch and report',
          _scout_proposal_artifact, "update.yml and the replay check in tests/test_targeted_verification.py",
          generated=True),
    Claim("CONTRIBUTING.md", r'Scout runs (discovery) before\s+(repairs)\.',
          _scout_order, "scout.run_scout and the spent-budget control in tests/test_scout.py"),
    Claim("CONTRIBUTING.md", r'workflow checks the (additions)\s+alone against the verification commit',
          _scout_candidate_checks, "update.yml and the failed-repair replay in tests/test_targeted_verification.py"),
    Claim("CONTRIBUTING.md", rf"scheduled run does this ({_FREQUENCY})\b",
          lambda root: (probe_frequency(),),
          "models.PROBE_WEEKDAYS", generated=True),
    Claim("CONTRIBUTING.md", rf"\b((?i:{_FREQUENCY})) GitHub Actions probes every entry",
          lambda root: (probe_frequency().capitalize(),),
          "models.PROBE_WEEKDAYS", generated=True),
    Claim("assets/README.md", r"`(anchor\.min\.js)` \| Pinned heading permalink library used by the Markdown page layout; its license is in `(anchorjs-LICENSE\.txt)`",
          _local_heading_links, "the layout's local heading library, SRI checksum and bundled license"),
    Claim("README.md", r"(\d+) consecutive failed probes, (\d+) days without a pass",
          lambda root: (str(ARCHIVE_AFTER_FAILURES), str(ARCHIVE_AFTER_DAYS)),
          "models.ARCHIVE_AFTER_FAILURES and ARCHIVE_AFTER_DAYS; archive boundary controls in tests/test_models.py"),
    Claim("README.md", r"These reversible verdicts expire after (\d+) days",
          lambda root: (str(WATCH_RECHECK_DAYS),),
          "models.WATCH_RECHECK_DAYS; current and expired verdict controls in tests/test_discovery.py"),
    Claim("assets/README.md", r"radar beam uses (CSS) animation",
          lambda root: ('CSS',) if 'animation:turn' in _style() else (),
          "pictures._style; animation and reduced-motion controls in tests/test_pictures.py"),
    Claim("assets/README.md", r"the beam stays (still)",
          lambda root: ('still',) if re.search(
              r'@media \(prefers-reduced-motion: reduce\).*?\.turning \{ animation: none \}', _style()) else (),
          "pictures._style; actual generated SVG reduced-motion control in tests/test_pictures.py"),
    Claim(INDEXNOW_WORKFLOW, r"(freetier-render) generates this projection",
          lambda root: next(node.written_by for node in MAP if node.path == INDEXNOW_WORKFLOW),
          "layout.MAP; independent new-file/job-preservation controls in tests/test_claims.py"),
    Claim(INDEXNOW_WORKFLOW, r"(?m)(^    paths:\n(?:      - [^\n]+\n)+)",
          _indexnow_push_filter, "published files and Pages inputs in layout.MAP", generated=True),
    Claim("CONTRIBUTING.md", r"(?s)after the `([\w-]+)`\s+deployment confirms the exact commit\..*?"
          r"advances `(refs/heads/[\w-]+)` only after IndexNow accepts the URLs\s+or the published commit has no changed URLs\. "
          r"The sender gives a push build\s+(\d+) seconds to start, then checks whether Pages needs a rebuild\.",
          _indexnow_delivery, "indexnow Pages deployment API, delivery ref and repair grace; HTTP and Git regressions in tests/test_indexnow.py",
          generated=True),
    Claim("CONTRIBUTING.md", r"It runs `freetier-indexnow (--check-delivery)` before dispatching",
          lambda root: tuple(re.findall(r'(?m)^\s*if \[ "\$REBUILD_PAGES" != true \] && uv run freetier-indexnow (\S+); then$',
                                        (root / ".github/workflows/expire.yml").read_text(encoding="utf-8"))),
          "expire.yml dispatch step; stale, already reconciled and forced rebuild Git controls in tests/test_indexnow.py"),
    Claim("CONTRIBUTING.md", r"each changed page's (content) once\. Shared (layout),",
          _browser_coverage_purposes,
          "review_browser.browser_plan; per-content and bounded-representative regression in tests/test_review.py"),
    Claim("CONTRIBUTING.md", r"Internal changes with no browser-facing output add (no browser cases)",
          _internal_browser_policy,
          "review_browser.browser_scope and browser_plan; internal-change, shared-layout and complete execution-data regressions in tests/test_review.py"),
    Claim("CONTRIBUTING.md", r"A page-only model's quota can name a (pending) family in `newcomers` without",
          _pending_quota_policy,
          "models.Entry._quota_catalog_is_bound_to_the_lane; canonical pending quota, Limits scope and unknown-family controls in tests/test_prose_promotions.py"),
    Claim("CONTRIBUTING.md", r"Pages model orders are `(score)`, `(name)` or `(providers)`",
          lambda root: tuple(option["id"] for option in MODEL_SORT["options"]),
          "render.MODEL_SORT and model-sort.js; ordering and browser history/filter controls"),
    Claim("CONTRIBUTING.md", r"Set `(until_path)` when each card gives a retirement timestamp",
          lambda root: ("until_path",) if "until_path" in ModelCards.model_fields else (),
          "models.ModelCards and quotes._model_card_changes; deadline and expiry controls in tests/test_model_cards.py"),
    Claim("CONTRIBUTING.md", r"An automatic free router declares its upstream catalog in `(api.free_routers)`",
          lambda root: ('api.free_routers',) if 'free_routers' in ApiInfo.model_fields else (),
          "models.ApiInfo and ModelFamily.router; owning/upstream HTTP eligibility, scoped labels, expiry and measured-pool controls in tests/test_free_routers.py"),
    Claim("assets/model-sort.js", r'if \(mode === "(score)"\) return items.slice\(\);',
          lambda root: (MODEL_SORT["default"],),
          "render.MODEL_SORT; generated score order preserved by model-sort.js and tests/test_search_contract.py"),
    Claim("CONTRIBUTING.md", r"Matching Intelligence Index (score)s come first, highest first;"
          r"\s+unavailable scores use the retained (tier), then natural model-(name) order",
          lambda root: MODEL_ORDER_FIELDS, "render.MODEL_ORDER_FIELDS and shared display ordering; tests/test_render.py"),
    Claim('CONTRIBUTING.md',
          r'For a prose-based tool without callable IDs, `(model_access)` on the entry uses\s+'
          r'the exact family and an eligibility `(quote)`\. If that sentence says “free through\s+'
          r'the end of February”, record the announcement year in `(until_year)`\. The writer\s+'
          r'derives `(until)` from the last calendar day of that month\.[^#]*?'
          r'Use `(deadline_quote)` for separate deadline wording\.[^#]*?'
          r'Ended families remain in `(expired_models)`;',
          _prose_access_fields,
          'models.Entry and ProseModelAccess; HTTP Free-plan/deadline, writer-clock and scoped-quota controls in tests/test_prose_promotions.py'),
    Claim('CONTRIBUTING.md',
          r'The sources phase (rechecks) quota review deadlines and recorded territory lists',
          _source_detail_policy,
          'review.sources uses quotas.quota_findings and prober.border_changes; HTTP expiry and region controls in tests/test_review.py'),
    Claim('CONTRIBUTING.md',
          r'no backed ID leaves verification (inconclusive), without incrementing\s+failures',
          _named_catalog_policy,
          'prober._catalog_note_status and apply_results; HTTP source/earned-field controls in tests/test_prober.py'),
    Claim('CONTRIBUTING.md',
          r'Set `(probe\.catalog_requirements)` on a page probe when its catalog publishes\s+'
          r'the access terms for configured model IDs\. Each requirement matches a\s+'
          r'top-level field with the exact string, boolean or integer value\. A missing or changed\s+'
          r'field means that ID cannot verify the advertised lane\.[\s\S]*?'
          r'`(probe\.discover_catalog_matches): true` reports new matching IDs for review',
          _catalog_requirement_fields,
          'models.Probe and prober._catalog_ids; HTTP access and earned-field controls in tests/test_prober.py'),
    Claim('CONTRIBUTING.md', r'nonempty list such as `([^`]+)`\.[^#]*?(One route) must match every condition in the mapping',
          _catalog_route_policy,
          'prober._matches_catalog_requirement; HTTP route controls in tests/test_prober.py', generated=True),
    Claim('CONTRIBUTING.md', r'The temporary OpenCode configuration allows only a `(read)` of the marker file\.',
          _review_marker_access, 'review.opencode_read_permissions and live client tests in tests/test_review.py'),
    Claim('CONTRIBUTING.md', r'Set `probe\.(authenticated_models)` for an own-key OpenAI-compatible lane',
          lambda root: tuple(name for name in ('authenticated_models',) if name in Probe.model_fields),
          'models.Entry and prober.probe_entry; HTTP models reachability and earned-field controls in tests/test_prober.py'),
    Claim('CONTRIBUTING.md',
          r'An HTML response with an empty app mount and a client bootstrap is (unreadable)',
          _empty_app_policy,
          'prober.page_response_ok and page_reader.empty_app_page; metadata-only and rendered HTTP controls across readers in tests/test_page_http_policy.py'),
    Claim('CONTRIBUTING.md',
          r'Native speech transcription and audio generation use (mandatory billing lines)',
          _native_audio_policy,
          'prober._additional_prices; native audio zero/paid/unreadable and optional text input controls in tests/test_catalog_billing.py'),
    Claim('CONTRIBUTING.md',
          r'Unavailable pinned measurements (report) current\s+dated checkpoint candidates for review; automatic substitutions are (not made)',
          _checkpoint_review_policy,
          'tiers.checkpoint_reviews and HTTP writer regressions for deprecated/null records, pinned efforts, archived rows and different-generation controls in tests/test_tiers.py'),
    Claim('CONTRIBUTING.md',
          r'Date-only `until` values are (inclusive) (UTC) dates: the writer expires\s+them at (00:00) UTC on the following day',
          _utc_date_deadline,
          'models.FreeAccess.ends_at and expire_entries; real writer date-preservation, inclusive-day expiry and timestamp controls in tests/test_free_access.py'),
    Claim('CONTRIBUTING.md',
          r'Exact URL decisions preserve links to (other products) and (other repositories);\s+(operator blocks) retain their domain scope\. (Query parameters) remain part of the link identity',
          _review_lead_scope,
          'review_leads.answered_sites and collect_leads; committed-decision HTTP product, supporting-host, repository, alias, navigation and blocklist controls in tests/test_review.py'),
    Claim('CONTRIBUTING.md',
          r'links to comparisons and source directories from\s+(HTML), (inline Markdown) and (reference Markdown)',
          _review_link_formats,
          'review_leads.collect_leads; HTTP source-boundary formats and navigation controls in tests/test_review.py, provenance and hidden-content controls in tests/test_review_leads.py'),
    Claim('CONTRIBUTING.md',
          r'Set `aa_auto: false` to (hold) automatic binding for\s+a family while its available benchmark variant is under review; explicit\s+reviewed bindings remain (measured)',
          _automatic_aa_hold,
          'models.ModelFamily.aa_auto and tiers.unmeasured; repeated HTTP writer, bare-peer and explicit reviewed binding controls in tests/test_tiers.py'),
    Claim("CONTRIBUTING.md", r'Its verdict is `(canonical)`, `(task)`, or `(irrelevant)`',
          lambda _: LEAD_VERDICTS,
          "review.sources and review_leads.validate_dispositions; captured comparison, missing decision, canonical pointer and unresolved task controls in tests/test_review.py, tests/test_review_leads.py and tests/test_quality.py"),
    Claim("CONTRIBUTING.md",
          r'An explicit `null` score in\s+a readable current leaderboard (clears) the old tier; a missing model or unreadable\s+source (preserves) it for review',
          _unscored_tier_policy,
          "tiers.review; full-table HTTP null/zero/missing/malformed/duplicate controls and unreadable-source preservation in tests/test_tiers.py"),
    Claim("CONTRIBUTING.md", r'`remaining_free` records a separately continuing mode with its `(source)`, `(quote)`,\s+`(free_part)` \(`sum` or `unnamed`\) and optional payment `(access)`',
          lambda root: tuple(RemainingFree.model_fields),
          "models.RemainingFree and expire_entries; HTTP current/changed/unreadable offer controls and exact payment-preserving expiry in tests/test_remaining_free.py"),
    Claim("CONTRIBUTING.md", r'Active prose conditions inherit their `(source)` from `(probe.model_name_source)`\s+when set, otherwise from `(probe.endpoint)`\. Expired\s+conditions retain the historical source',
          lambda _: tuple(name for name, cls in (("source", ProseModelAccess), ("probe.model_name_source", Probe), ("probe.endpoint", Probe))
                          if name.rsplit('.', 1)[-1] in cls.model_fields),
          "Entry._inherited_prose_model_sources and _row_payload; active and expired round-trip in tests/test_prose_promotions.py"),
    Claim("CONTRIBUTING.md", r'After a partial prose expiry, the\s+probe reads `(remaining_free)` for the offer and the model page for inventory',
          lambda _: tuple(field for field in Entry.model_fields if field == "remaining_free"),
          "prober._probe_entry; post-expiry HTTP model, changed, and blocked offer controls in tests/test_prose_promotions.py"),
    Claim("CONTRIBUTING.md", r'`(model_bindings)` names the model and `quotas\[\]\.(model_ids)` binds its',
          lambda root: tuple(k for cls, k in ((ClientLane, 'model_bindings'), (UsageQuota, 'model_ids'))
                             if k in cls.model_fields),
          "models.Entry._a_client_lane_is_a_lane_its_probe_reads; HTTP identity/allowance failures, unbound-wallet controls and shared expiry in tests/test_page_client_lane.py"),
    Claim("CONTRIBUTING.md", r'Model names in scripts and (inert templates) need explicit `(machinery_keywords)`; (comments) cannot keep\s+a family listed',
          _page_family_text,
          "prober.unevidenced_families; HTTP machinery/comment regression and rendered-text control in tests/test_page_family_machinery.py"),
    Claim("CONTRIBUTING.md", r'An explicit catalog operation list must include `(Chat Completions)`',
          _catalog_chat_operations,
          "prober.stale_ids; actual page/catalog HTTP boundary and valid/absent metadata controls in tests/test_catalog_operations.py"),
    Claim("CONTRIBUTING.md", r'Discovery checks every available catalog row marked or priced free, even when\s+its ID does not match `(probe.free_marker)`',
          _catalog_arrival_spelling,
          "prober._catalog_availability; HTTP alternate-suffix and paid/unavailable controls in tests/test_model_table_inventory.py and tests/test_prober.py"),
    Claim("CONTRIBUTING.md", r'`models\[\]\.(table_name)` binds',
          lambda root: tuple(k for k in ModelFamily.model_fields if k == 'table_name'),
          "models.ModelFamily; exact decorated-table-row and new-variant HTTP controls in tests/test_model_table_inventory.py"),
    Claim("CONTRIBUTING.md", r'`probe.model_exclusions` records `(name)`, `(source)`, `(quote)` and `(reviewed_on)`',
          lambda root: tuple(ModelTableExclusion.model_fields),
          "models.ModelTableExclusion and HTTP inventory/exclusion controls in tests/test_model_table_inventory.py"),
    Claim("CONTRIBUTING.md", r'exclusion\s+needs another manual review after (\d+) days',
          lambda root: (str(UNKNOWN_RECHECK_DAYS),),
          "prober.model_inventory_findings; dated source and exclusion controls in tests/test_model_table_inventory.py", generated=True),
    Claim("CONTRIBUTING.md", r'On a newcomer, `(table_name)` binds',
          lambda root: tuple(k for k in Newcomer.model_fields if k == 'table_name'),
          "models.Newcomer; exact eligible row-label check in prober.model_inventory_findings"),
    Claim("CONTRIBUTING.md", r'share one `(on)` and `(source)` with a `models` list',
          lambda root: tuple(k for k in Newcomer.model_fields if k in ('on', 'source')),
          "models.Entry and the registry writer; provenance round trip in tests/test_model_table_inventory.py"),
    Claim("CONTRIBUTING.md", r'the table URL in `probe.model_plan\.(source)`',
          lambda root: tuple(k for k in ModelPlanTable.model_fields if k == 'source'),
          "models.ModelPlanTable and the separate pricing/model HTTP controls in tests/test_model_table_inventory.py"),
    Claim("CONTRIBUTING.md", r'the naming page in `probe\.(model_name_source)`',
          lambda root: tuple(k for k in Probe.model_fields if k == 'model_name_source'),
          "models.Probe and the separate pricing/model HTTP controls in tests/test_prober.py"),
    Claim("CONTRIBUTING.md", r'Use `(catalog)` when the\s+same probe catalog supplies the IDs and names',
          _catalog_names, "models.Probe.model_inventory_source and the writer round trip in tests/test_render.py"),
    Claim("CONTRIBUTING.md", r'can share one `(ids)` list\s+and date\. An observation (inherits) the probe catalog URL, falling back to a\s+directly probed page',
          _catalog_observation_group, "models.Entry._expand_lane_dates and the writer round trip in tests/test_bars.py"),
    Claim("CONTRIBUTING.md", r'Set `(amount_from_quote): true` on a page or catalog',
          lambda root: ('amount_from_quote',) if UsageQuota(
              amount=30, unit='requests', period='minute', scope='account',
              source='https://example.org/pricing', quote='30 requests per minute').amount_from_quote else (),
          "quotas.UsageQuota; registry round trip and HTTP drift controls in tests/test_quotas.py"),
    Claim("CONTRIBUTING.md", r'In a Chinese allowance such as `([^`]+)`, the amount is\s+`([^`]+)` tokens',
          _chinese_token_allowance,
          "quotas._numbers and the Chinese trial unit controls in tests/test_quotas.py", generated=True),
    Claim("CONTRIBUTING.md", r'For a table, set `(amount_from_quote): true` with the full value\s+in `table\.(cell_part)`',
          lambda root: ('amount_from_quote', 'cell_part') if ('amount_from_quote' in UsageQuota.model_fields
                            and 'cell_part' in QuotaTable.model_fields) else (),
          "quotas.UsageQuota and quotas._table_changes; exact Free-plan cell controls in tests/test_quotas.py"),
    Claim("CONTRIBUTING.md", r'For a cell with `([^`]+)`,\s+select one request rate per period',
          lambda root: _request_rates(root, table=True),
          "quotas.UsageQuota; shared cell and plan isolation in tests/test_quotas.py", generated=True),
    Claim("CONTRIBUTING.md", r'Set `(window_from_quote): true` when `(period_quote)` selects one\s+'
          r'whole interval in the quota quote,.*?The\s+writer derives `(window)`',
          lambda root: tuple(k for k in ('window_from_quote', 'period_quote', 'window') if k in UsageQuota.model_fields),
          "quotas.UsageQuota; registry round trip and HTTP interval drift controls in tests/test_quotas.py"),
    Claim("CONTRIBUTING.md", r'`archive_review` pairs\s+`(checked_on)` with `(sources)`',
          lambda root: tuple(ArchiveReview.model_fields),
          "models.ArchiveReview; canonical current-source and date controls in tests/test_archive_review.py"),
    Claim("CONTRIBUTING.md", r'(?s)manual review is at least (\d+) days old, through `freetier-archive-review`.*?Source collection has a\s+(\d+)-second budget',
          _archive_review_limits,
          "archive_review.due_entries and collect; scheduled HTTP and exclusion controls in tests/test_archive_review.py", generated=True),
    Claim("CONTRIBUTING.md", r'history ends in `(removed)` appends `(restored)`',
          lambda root: (EventType.REMOVED.value, EventType.RESTORED.value),
          "history.diff_state and record_changes; legacy return preserves arrival and append-only prefix in tests/test_history.py"),
    Claim("CONTRIBUTING.md", r'`payment_kind` accepts `(top-up)`, `(card verification)`, or `(charge)`',
          lambda root: get_args(FreeAccess.model_fields['payment_kind'].annotation),
          "models.FreeAccess; shared payment inheritance and rendering in tests/test_free_access.py"),
    Claim("CONTRIBUTING.md", r'`(initial_payment_quote)`\s+supplies `(initial_payment_usd)`',
          lambda root: ('initial_payment_quote', 'initial_payment_usd')
          if FreeAccess(source='https://vendor.example/billing',
                        initial_payment_quote='Purchase at least $15 of credits.').initial_payment_usd == 15 else (),
          "models.FreeAccess and quotes.access_quotes; registry, publication and HTTP controls in tests/test_free_access.py"),
    Claim("CONTRIBUTING.md", r'Set `(prior_topup_required)` when a retained allowance depends on funding',
          lambda root: tuple(key for key in FreeAccess.model_fields if key == 'prior_topup_required'),
          "models.FreeAccess; tests/test_free_access.py checks named deployments and fallback eligibility"),
    Claim("CONTRIBUTING.md", r'(?s)Use `(prior_grant_quote)` in `api.model_access`.*?set `(prior_grant_list)`',
          lambda root: tuple(k for k in FreeAccess.model_fields if k.startswith('prior_grant_')),
          "models.FreeAccess, quotes.model_binding_changes and conformance.routed_pool_violations"),
    Claim("CONTRIBUTING.md", r'With\s+`(amount_from_quote)` and `(window_from_quote)` together'
          r'[^.]+\. For “N tokens in any M hours”, also set\s+`(rolling): true`',
          lambda root: tuple(k for k in UsageQuota.model_fields if k.endswith('_from_quote') or k == 'rolling'),
          "quotas.UsageQuota.quoted_interval and registry round trips in tests/test_quotas.py"),
    Claim("CONTRIBUTING.md", r'and “([^”]+)”\. For “N tokens in any M hours”',
          _credit_interval, "quotas.UsageQuota.quoted_interval for credit windows", generated=True),
    Claim("CONTRIBUTING.md", r'`(until_date_quote)` supplies `(until)`\s+and is rechecked on its source',
          lambda root: ('until_date_quote', 'until')
          if {'until_date_quote', 'until'} <= FreeAccess.model_fields.keys() else (),
          "models.FreeAccess and quotes.access_quotes; HTTP and expiry regression in tests/test_free_access.py"),
    Claim("CONTRIBUTING.md", r'standalone\s+“Through Month Day UTC” without a year,\s+'
          r'record the announcement year in `(until_year)` and quote the full deadline wording in `(until_date_quote)`',
          lambda root: ('until_year', 'until_date_quote')
          if {'until_year', 'until_date_quote'} <= FreeAccess.model_fields.keys() else (),
          "models.FreeAccess and quoted_through_day; weekday, HTTP drift and expiry checks in tests/test_free_access.py"),
    Claim("CONTRIBUTING.md", r'`(until_time_quote)` supplies `(until)` for a source with an explicit date',
          lambda root: ('until_time_quote', 'until')
          if {'until_time_quote', 'until'} <= FreeAccess.model_fields.keys() else (),
          "models.FreeAccess and quotes.access_quotes; catalog probe and expiry regression in tests/test_free_access.py"),
    Claim("CONTRIBUTING.md", r'an (AM/PM) time with a supported\s+zone such as (KST)',
          lambda root: ("AM/PM", "KST") if FreeAccess.model_validate({
              "source": "https://example.org/program",
              "until_time_quote": "March 31, 2027 12:00 AM (KST)",
          }).ends_at.isoformat() == "2027-03-31T00:00:00+09:00" else (),
          "models.quoted_time_deadline and tests/test_free_access.py"),
    Claim("CONTRIBUTING.md", r'a shutdown\s+notice with matching Pacific and (UTC) times',
          lambda root: ("UTC",) if FreeAccess.model_validate({
              "source": "https://example.com/models/preview",
              "until_time_quote": "This API will shut down on 10/6/2026 at 1:00 AM PDT (08:00 UTC).",
          }).until.isoformat() == "2026-10-06T08:00:00+00:00" else (),
          "models.quoted_shutdown_time; matched and contradictory clocks in tests/test_free_access.py"),
    Claim("CONTRIBUTING.md", r'For a (Beijing) time cutoff, quote the entire end clause',
          lambda root: ("Beijing",) if FreeAccess.model_validate({
              "source": "https://example.org/end",
              "until_time_quote": "本期活动于 2026 年 8 月 20 日 11:15（北京时间）结束",
          }).ends_at.isoformat() == "2026-08-20T11:15:00+08:00" else (),
          "models.quoted_time_deadline, bars.arrivals and the expiry and renewal tests"),
    Claim("CONTRIBUTING.md", r"selects `(rpm)` for minute quotas and `(rpd)` for day quotas\. Any number in the\s+"
          r"condition must match `(min_paid_usd)`[^#]*?whole clause\s+`([^`]+)`[^#]*?allowance for these forms\.\s+- `([^`]+)`\s+- `([^`]+)`",
          _payment_tiers, "quotas.UsageQuota.payment_tier and payment threshold controls in tests/test_quotas.py",
          generated=True),
    Claim("CONTRIBUTING.md", r"The writer derives `(value_phrase)` from the unit and period\s+"
          r"for `([^`]+)`, `([^`]+)`,\s+`([^`]+)`,\s+`([^`]+)`,\s+`([^`]+)` and `([^`]+)`\.",
          _request_rates, "quotas.UsageQuota.quoted_rate and period isolation tests in tests/test_quotas.py",
          generated=True),
    Claim("CONTRIBUTING.md", r"Keep each shared evidence URL in `(source_urls)`\.[^#]*?output budgets and model exclusions", _shared_source,
          "models.save_registry, _link_evidence and the provider isolation test"),
    Claim("CONTRIBUTING.md", r"links an identical `(value_phrase)` to its `(quote)` with a YAML"
          r"[^#]*?including (reset) wording[^#]*?shares its text with `(condition_quote)`"
          r"[^#]*?shares an identical `(reviewed_on)` date"
          r"[^#]*?identical entry in `(probe\.keywords)`\. Quota `(model_ids)` refer to matching\s+"
          r"active IDs in `(api\.model_ids)`[^#]*?same direct source and tab share an identical ordered\s+(header list)"
          r"[^#]*?same direct source and plan share `(script_id)`, `(collection)` and\s+`(where)`",
          _shared_quota_quote, "models._link_evidence and the quota source isolation test"),
    Claim("CONTRIBUTING.md", r'Use `(api\.base_url/models)` for a standard catalog', _standard_catalog,
          "models.Entry and the catalog round trip in tests/test_models.py"),
    Claim("CONTRIBUTING.md", r'Give each group a `(context_tokens)` map keyed by ID and\s+one `(output_tokens)`',
          _shared_output_cap, "models.ApiInfo and the shared limit round trip in tests/test_models.py"),
    Claim("CONTRIBUTING.md", r"For a minimum account balance, use `(minimum_balance_usd)` with a `(balance_quote)`",
          lambda root: tuple(key for key in FreeAccess.model_fields
                             if key in ('minimum_balance_usd', 'balance_quote')),
          "models.FreeAccess and quotes.access_quotes; source and client controls in tests/test_free_access.py"),
    Claim("CONTRIBUTING.md", r'`(balance_quote)` supplies `(minimum_balance_usd)`',
          lambda root: ('balance_quote', 'minimum_balance_usd')
          if {'balance_quote', 'minimum_balance_usd'} <= FreeAccess.model_fields.keys() else (),
          "models.quoted_usd_amount and registry round-trip regression in tests/test_free_access.py"),
    Claim("CONTRIBUTING.md", r"Every page under both carries `(last_modified_at)`",
          lambda root: (MODIFIED,),
          "page_dates.PageDates.stamp; tests/test_page_dates.py checks substantive changes, stable repeats, archives and legacy Git provenance"),
    Claim("CONTRIBUTING.md", r"`(agent-cli)` contains coding tools with ongoing Free usage",
          lambda root: (Category.AGENT_CLI.value,),
          "models.Category; category is canonical registry data; review every advertised free mode on the current primary plan and usage sources"),
    Claim("CONTRIBUTING.md", r"`(trial)` contains offers funded only\s+by a finite introductory grant or trial",
          lambda root: (Category.TRIAL.value,),
          "models.Category; recurring Free plans are distinct from optional paid-plan trials and finite signup grants"),
    Claim("CONTRIBUTING.md", r"Set `read: (catalog)` to bind identity text to that exact ID",
          lambda root: tuple(value for value in ModelBinding.model_fields['read'].annotation.__args__ if value == 'catalog'),
          "quotes.model_binding_changes; exact-ID identity, other-row quote and duplicate-row HTTP controls in tests/test_model_bindings.py"),
    Claim("CONTRIBUTING.md", r"The binding (inherits) the row's probe catalog when `source` is omitted",
          _catalog_binding_source,
          "models.Entry._inherited_binding_sources; registry round-trip and named lane HTTP control in tests/test_model_bindings.py"),
    Claim("CONTRIBUTING.md", r"`api\.(model_bindings)\[ID\]` or `client_lane\.(model_bindings)\[ID\]`",
          lambda root: tuple("model_bindings" for kind in (ApiInfo, ClientLane) if "model_bindings" in kind.model_fields),
          "models.entry_id_family; tests/test_model_bindings.py covers HTTP identity drift, distinct gateways, model pages and expiry"),
    Claim("CONTRIBUTING.md", r"`probe\.(model_prices)` binds",
          lambda root: tuple(k for k in ("model_prices",) if k in Probe.model_fields),
          "models.ModelPriceTable and prober.unevidenced_families; paid-input/free-output HTTP-boundary regression"),
    Claim("CONTRIBUTING.md", r"With a `([^`]+)` column, match the entire callable ID, including case and suffix\.\s+"
          r"A plan cell marked `([^`]+)` can identify a separate signed-in offer\.",
          lambda root: (MODEL_ID_COLUMN, REGISTERED_FREE),
          "models.Probe.lists_exact_ids and ModelPlanTable; joint plan and catalog HTTP checks in tests/test_prober.py",
          generated=True),
    Claim("CONTRIBUTING.md", r"`probe.model_plan\.(list_after)` names",
          lambda root: tuple(k for k in ModelPlanList.model_fields if k == "list_after"),
          "prober._ModelList and the HTTP controls for a keyed model list"),
    Claim("CONTRIBUTING.md", r"set both `(amount_from_quote)` and `(window_from_quote)`",
          lambda root: tuple(k for k in ("amount_from_quote", "window_from_quote") if k in UsageQuota.model_fields),
          "UsageQuota and its HTTP interval and serialization controls"),
    Claim("CONTRIBUTING.md", r"`probe\.(model_plan)` binds",
          lambda root: tuple(k for k in ("model_plan",) if k in Probe.model_fields),
          "models.ModelPlanTable and prober._table_models; Free/Enterprise, missing/duplicate table and duplicate-model HTTP controls"),
    Claim("CONTRIBUTING.md", r"An OpenCode request budget can instead be chosen in `api\.(opencode_output_tokens)\[ID\]`",
          lambda root: tuple(k for k in ("opencode_output_tokens",) if k in ApiInfo.model_fields),
          "models.ApiInfo; client request budgets, distinct from model_limits, in tests/test_models.py"),
    Claim("CONTRIBUTING.md", r"`source` and `quote` in `api\.(opencode_output_sources)\[ID\]`",
          lambda root: tuple(k for k in ("opencode_output_sources",) if k in ApiInfo.model_fields),
          "models.ApiInfo and client_limits.model_limit_changes; documented parameter and changed-source HTTP controls in tests/test_nested_catalog.py"),
    Claim("CONTRIBUTING.md", r"Identical `(opencode_output_sources)` records share a YAML anchor within a lane\.[^#]*?"
          r"For `([^`]+)`\s+the keyless check requests the minimum L and OpenCode uses the default D\.\s+"
          r"For this rule, the client check applies the minimum on every request and\s+"
          r"requires equal values when both fields are sent\.",
          _paired_output_limits, "ApiInfo.paired_output_minimum, keyless HTTP and OpenCode recorder controls",
          generated=True),
    Claim("CONTRIBUTING.md", r"If the catalog omits its parameter list, an explicit `(alias_quote)`[^#]*?"
          r"Pair it with `([^`]+)` or\s+`([^`]+)`\s+to set the request budget to N\.",
          _documented_output_alias, "models.OutputBudgetSource.request_budget and tests/test_nested_catalog.py",
          generated=True),
    Claim("CONTRIBUTING.md", r"By default, `read: (catalog)` compares the limits",
          lambda root: (ModelLimits.model_fields['read'].default,),
          "prober._catalog_ids; catalog cap drift and unavailable/noninteger metadata HTTP controls in tests/test_prober.py"),
    Claim("CONTRIBUTING.md", r"Catalog limits use `probe\.(endpoint)` or `probe\.(catalog)`\s+as their source",
          lambda root: tuple(name for name in ("endpoint", "catalog") if name in Probe.model_fields),
          "models.Probe.model_catalog and Entry._limits_are_rechecked; catalog cap HTTP and round-trip controls"),
    Claim("CONTRIBUTING.md", r"set `read: (opencode-config)` and\s+`(source_provider)`",
          lambda root: (next(v for v in get_args(ModelLimits.model_fields['read'].annotation) if v != 'catalog'),
                        next(k for k in ModelLimits.model_fields if k == 'source_provider')),
          "client_limits.model_limit_changes and prober.probe_entry; exact provider/model, ambiguity, changed/unreadable source HTTP controls in tests/test_client_limits.py"),
    Claim("CONTRIBUTING.md", r"It writes `(max_completion_tokens)` into that model.s request options",
          lambda root: (OPENCODE_OUTPUT_FIELD,),
          "render.build_opencode_config; conformance.check_opencode_output_budget and the real freetier-review client recorder"),
    Claim("CONTRIBUTING.md", r"and gives `(max_tokens)` the same budget for older clients",
          lambda root: (OPENCODE_LEGACY_OUTPUT_FIELD,),
          "render.build_opencode_config; OpenCode1.19.0 real HTTP/request-budget and completed native session control"),
    Claim("CONTRIBUTING.md", r'these `criteria`: `(existing_behavior)`, `(reuse)`,\s+`(copy)`, `(user_path)`, `(regression)`, `(diff)`, `(eligibility)`',
          lambda root: CRITERIA,
          "quality.CRITERIA; judgment and normal pre-push regressions in tests/test_quality.py"),
    Claim("CONTRIBUTING.md", r'current `(plan)`, `(payment)`,\s+`(regions)`, `(limits)`, `(deadline)`, and `(conflicts)`',
          lambda root: ELIGIBILITY_FIELDS, "quality.validate_judgment; tests/test_quality.py"),
    Claim("CONTRIBUTING.md", r'records older than\s+(\w+) (days?) cannot authorize a new push',
          lambda root: (_word(ELIGIBILITY_MAX_AGE_DAYS),
                        'day' if ELIGIBILITY_MAX_AGE_DAYS == 1 else 'days'),
          "quality.fresh_eligibility; tests/test_quality.py", generated=True),
    Claim("CONTRIBUTING.md", r'`conflict_status` as `(none)`, `(resolved)`,\s+or `(unresolved)`',
          lambda root: CONFLICT_STATES,
          "quality.validate_judgment; unresolved withdrawal and ordinary disclosure controls in tests/test_quality.py"),
    Claim("CONTRIBUTING.md", r'Each mode must be\s+`(ended)` or `(ineligible)`',
          lambda root: WITHDRAWAL_VERDICTS,
          "quality.validate_judgment; available recurring mode blocks archival in tests/test_quality.py"),
    Claim("CONTRIBUTING.md", r'inputs: `(provider_ids)` selects',
          lambda root: tuple(k for k in (yaml.safe_load((root / '.github/workflows/update.yml').read_text()).get('on')
              or yaml.safe_load((root / '.github/workflows/update.yml').read_text()).get(True))['workflow_dispatch']['inputs']
              if k == 'provider_ids'),
          "update.yml; exact workflow arguments, injection controls and isolated HTTP verification in tests/test_targeted_verification.py and tests/test_prober.py"),
    Claim("CONTRIBUTING.md", r'an exact model/plan `(table)` binding, the free cell.s `(value)`, and a `(plan_price)`',
          lambda root: tuple(field for field in ('table', 'value', 'plan_price')
                             if field in SessionEligibility.model_fields),
          "models.SessionEligibility and scoped HTTP/paid-plan regressions in tests/test_eligibility.py"),
    Claim("browse.html", r'FreeTierSearch\.wanted\(e\.(search), cat, query\.picked\.filters\)',
          lambda root: ('search',),
          "render.build_index publishes the shared search flags tested in tests/test_evidence_contracts.py"),
    Claim("browse.html", r'dataUseWords = data\.(data_use_words);',
          lambda root: ('data_use_words',),
          "render.build_index publishes DATA_USE_WORDS; reviewed-copy propagation in tests/test_browse.py"),
    Claim("browse.html", r'(?s)<select id="client"[^>]*>(.*?)</select>',
          lambda root: tuple(_site_client_configs([], date.min)),
          "render._site_client_configs; exact eligibility, unsupported native-only lanes and selected-client controls in tests/test_browse.py",
          read=lambda match: tuple(re.findall(r'<option value="([^"]+)"', match[1]))),
    Claim("browse.html", r'configClients = data\.(client_configs) \|\| \{\};',
          lambda root: ('client_configs',),
          "render.build_index derives membership from generated writers; tests/test_site.py and tests/test_browse.py"),
    Claim("browse.html", r'return lane \? lane\.(model_ids) \|\| \[\] : \[\];',
          lambda root: tuple(field for field in ('model_ids',)
                             if all(field in kind.model_fields for kind in (ApiInfo, ClientLane))),
          "models.ApiInfo and ClientLane; current versus ignored exact-ID regression in tests/test_browse.py"),
    Claim("browse.html", r'e\.access_labels\.(ids) && e\.access_labels\.ids\[id\]',
          lambda root: ('ids',),
          "render._index_access_labels uses models.id_access/access_words; full deadline and inherited-payment controls in tests/test_browse.py"),
    Claim("CONTRIBUTING.md", r"last-offer checks in `(historical_checks)`,\s+including source-read failures under `(sources)`",
          lambda root: ("historical_checks", "sources"),
          "review.sources; historical/shared/explicit HTTP-boundary controls in tests/test_review.py"),
    Claim("CONTRIBUTING.md", r"`quotas` stores `(amount)`, `(unit)`, `(period)` and `(scope)`",
          lambda root: tuple(field for field in ("amount", "unit", "period", "scope")
                             if field in UsageQuota.model_fields),
          "quotas.UsageQuota; HTTP-boundary and source-binding regressions in tests/test_quotas.py"),
    Claim("CONTRIBUTING.md", r"dated manual review after (\d+) days",
          lambda root: (str(UNKNOWN_RECHECK_DAYS),),
          "quotas.UNKNOWN_RECHECK_DAYS and quota_moved; expiry regression in tests/test_quotas.py", generated=True),
    Claim("CONTRIBUTING.md", r"probe requests a fresh review\s+after (\d+) days",
          lambda root: (str(UNKNOWN_RECHECK_DAYS),),
          "page_catalog.check_page_catalog and UNKNOWN_RECHECK_DAYS; Markdown HTTP-boundary expiry regression", generated=True),
    Claim("CONTRIBUTING.md", r"Read modes are `(page)`,\s+`(catalog)`, `(constant)`, `(table)`, `(catalog-field)`, and `(script-field)`",
          lambda root: get_args(UsageQuota.model_fields['read'].annotation),
          "quotas.UsageQuota and quota_changes; HTTP-boundary regressions in tests/test_quotas.py"),
    Claim("CONTRIBUTING.md", r"semantics require a dated review every (\d+) days",
          lambda root: (str(UNKNOWN_RECHECK_DAYS),),
          "quotas.quota_moved; JSON plan-field review expiry regression in tests/test_quotas.py", generated=True),
    Claim("CONTRIBUTING.md", r"An unpublished `(amount)` or `(period)` stays null",
          lambda root: tuple(field for field in ('amount','period')
                             if type(None) in get_args(UsageQuota.model_fields[field].annotation)),
          "quotas.UsageQuota; nullable-window regression in tests/test_quotas.py"),
    RegistryClaim("CONTRIBUTING.md", r"`page_catalog` derives `(models)` and `(newcomers)`",
                  _page_catalog_views, "models.PageCatalog, Entry and _row_payload; tests/test_page_catalog.py"),
    Claim("CONTRIBUTING.md", r"Set `probe\.(keywords_in_actions)` when the provider says a signup grant",
          lambda root: ("keywords_in_actions",) if "keywords_in_actions" in Probe.model_fields else (),
          "prober._check_page_keywords and the signup action and archived source controls in tests/test_prober.py and tests/test_review.py"),
    Claim("CONTRIBUTING.md", r"Set `(module_price_model)` to the exact model or group caption",
          lambda root: ("module_price_model",) if "module_price_model" in Probe.model_fields else (),
          "module_prices.free_module_tariff and the model/plan/host controls in tests/test_module_prices.py"),
    Claim("CONTRIBUTING.md", r"Set `(plan_hour_model)` when the source for the example budget",
          lambda root: tuple(name for name in CatalogRead.model_fields if name == "plan_hour_model"),
          "page_catalog.check_model_eligibility and the Free-plan price matrix HTTP regression in tests/test_page_catalog.py"),
    Claim("CONTRIBUTING.md", r"saved selection can set `(in_picker: false)`",
          lambda root: ('in_picker: false',) if PageModel.model_fields['in_picker'].default is True else (),
          "models.PageCatalog source/identity validation; prober.unevidenced_families and page_catalog.check_page_catalog; HTTP saved-access and withdrawal controls in tests/test_page_catalog.py"),
    Claim("CONTRIBUTING.md", r"an `(unmetered)` condition with a model-specific quote",
          lambda root: ('unmetered',) if 'unmetered' in get_args(CatalogCondition.model_fields['kind'].annotation) else (),
          "models.CatalogCondition and PageCatalog.independently_free; HTTP zero-hour offer and changed-source controls in tests/test_page_catalog.py"),
    Claim("CONTRIBUTING.md", r"`prepare (--push-base) <commit>` records the commit immediately before the final",
          _review_push_base, "review.PUSH_BASE_FLAG and prepare; push-range regressions in tests/test_review.py"),
    Claim("CONTRIBUTING.md", r"The client task has (\d+) seconds by default, including queue time\.\s+"
          r"Use `client --timeout <seconds>` to change the wait for one attempt\.",
          _review_client_timeout, "review.CLIENT_TIMEOUT_SECONDS and live_client timeout recording", generated=True),
    Claim("CONTRIBUTING.md", r"For a bot (verification) or (expiry) commit, add `prepare --verification-run",
          _review_producer_workflows,
          "review.PRODUCER_WORKFLOWS and prepare; matching main-writer receipt regressions in tests/test_review.py"),
    Claim("CONTRIBUTING.md", r"and it\s+expires after (\d+) days, at which point the scout",
          lambda root: (str(WATCH_RECHECK_DAYS),), "models.WATCH_RECHECK_DAYS", generated=True),
    Claim("CONTRIBUTING.md", r"Those verdicts expire after (\d+)\s+days",
          lambda root: (str(SOURCE_RECHECK_DAYS),), "models.SOURCE_RECHECK_DAYS", generated=True),
    Claim("CONTRIBUTING.md",
          r"after (\w+) failed\s+probes in a row, or after (\d+) days without a passing probe",
          lambda root: (_word(ARCHIVE_AFTER_FAILURES), str(ARCHIVE_AFTER_DAYS)),
          "models.ARCHIVE_AFTER_FAILURES and ARCHIVE_AFTER_DAYS", generated=True),
    Claim("CONTRIBUTING.md",
          r"`(available_through)` reads the\s+inclusive date from its `(quote)` and rechecks the `(source)`",
          lambda root: ("available_through", "quote", "source")
          if ("available_through" in Entry.model_fields and {"quote", "source"} <= AvailableThrough.model_fields.keys()) else (),
          "models.AvailableThrough, quotes.access_quotes, HTTP controls in tests/test_prose_promotions.py and expiry in tests/test_free_access.py"),
    Claim("CONTRIBUTING.md", r"Chinese calendar dates in the original wording\s+with `(年)`, `(月)` and `(日)`",
          lambda root: ("年", "月", "日") if AvailableThrough(
              source="https://example.org/offer", quote="本期活动时间截至 2028 年 2 月 29 日。"
          ).first_inactive_day == date(2028, 3, 1) else (),
          "models.announcement_date and tests/test_prose_promotions.py"),
    Claim("CONTRIBUTING.md", r"the day it shuts down, `(shutdown_notice)`",
          lambda root: ("shutdown_notice",) if "shutdown_notice" in Entry.model_fields else (),
          "models.AvailabilityNotice and the expiry writer regression in tests/test_free_access.py"),
    Claim("CONTRIBUTING.md",
          r"scores within (\d+(?:\.\d+)?) points of the top\s+of the index, counting current models only,"
          r"\s+`strong` within (\d+(?:\.\d+)?)",
          lambda root: (f"{FRONTIER_WITHIN:g}", f"{STRONG_WITHIN:g}"),
          "tiers.FRONTIER_WITHIN and STRONG_WITHIN", generated=True),
    Claim("CONTRIBUTING.md", r"\[Artificial Analysis Intelligence Index\]\(([^)]+)\)",
          lambda root: (LEADERBOARD_URL,), "tiers.LEADERBOARD_URL", generated=True),
    Claim("CONTRIBUTING.md", r"\[Innovation Graph\]\(([^)]+)\)",
          lambda root: (INNOVATION_GRAPH_URL,), "borders.INNOVATION_GRAPH_URL", generated=True),
    Claim("CONTRIBUTING.md", r"index version `([\d.]+)`; a missing",
          lambda root: (INDEX_VERSION,), "tiers.INDEX_VERSION and HTTP writer revision regressions", generated=True),
    Claim("CONTRIBUTING.md", r"The comparison axis starts at (\d+) and scales to the free models",
          lambda root: (f"{_chart_ticks(33.6)[0]:g}",),
          "pictures._chart_ticks; zero baseline, real score ratios and common-width axis controls in tests/test_pictures.py"),
    Claim("CONTRIBUTING.md", r"vendor output in backticks, (\d+) characters\s+at most",
          lambda root: (str(PROSE_LIMITS["api.notice"]),), "validate.PROSE_LIMITS['api.notice']", generated=True),
    Claim("CONTRIBUTING.md", r"holds a refusal off the failure count for (\d+) days from `since`",
          lambda root: (str(NOTICE_HOLD_DAYS),), "models.NOTICE_HOLD_DAYS", generated=True),
    Claim("CONTRIBUTING.md", r"only events from the last (\d+) days, at most (\w+) per channel",
          lambda root: (str(MAX_AGE_DAYS), _word(POSTS_PER_RUN)),
          "announce.MAX_AGE_DAYS and POSTS_PER_RUN", generated=True),
    Claim("CONTRIBUTING.md",
          r"`freetier-check` holds `offering` to ([\d,]+) characters, `limits` to ([\d,]+) and"
          r"\s+`api.note` to ([\d,]+)",
          lambda root: tuple(f"{PROSE_LIMITS[f]:,}" for f in ("offering", "limits", "api.note")),
          "validate.PROSE_LIMITS", generated=True),
    Claim("CONTRIBUTING.md", r"`freetier-check` caps `README.md` at ([\d,]+) UTF-8 bytes",
          lambda root: (f"{README_BUDGET:,}",), "render.README_BUDGET", generated=True),
    Claim("CONTRIBUTING.md", r"\[Atom feed\]\(([^)]+)\)",
          lambda root: (FEED_URL,), "render.FEED_URL", generated=True),
    Claim("CONTRIBUTING.md", r"The first (\w+) no-card agents are also the top of the README",
          lambda root: (_word(README_STARTERS),), "render.README_STARTERS", generated=True),
    Claim("CONTRIBUTING.md", r"read (\w+) names deep per section",
          lambda root: (_word(README_PICKS),), "render.README_PICKS", generated=True),
    Claim("CONTRIBUTING.md", rf"An undated model on a rotating lane waits ({_DURATION})",
          lambda root: (_weeks(BAR_DAYS),), "bars.BAR_DAYS", generated=True),
    Claim("CONTRIBUTING.md", rf"even if it ends within ({_DURATION})",
          lambda root: (_weeks(BAR_DAYS),), "bars.BAR_DAYS", generated=True),
    Claim("CONTRIBUTING.md", rf"and joins `models\[\]` ({_DURATION}) later",
          lambda root: (_weeks(BAR_DAYS),), "bars.BAR_DAYS", generated=True),
    Claim("CONTRIBUTING.md", rf"The report counts ({_DURATION})\s+from each model's\s+recorded date",
          lambda root: (_weeks(BAR_DAYS),), "bars.BAR_DAYS", generated=True),
    Claim("CONTRIBUTING.md", r"`offering`, the first (\w+)\s+model families and the date",
          lambda root: (_word(README_MODELS),), "render.README_MODELS", generated=True),
    Claim("CONTRIBUTING.md", r"every family past the (\w+), one click from their count",
          lambda root: (_ordinal(README_MODELS),), "render.README_MODELS", generated=True),
    Claim("CONTRIBUTING.md", r"The comparison shows at most (\w+) families;",
          lambda root: (_word(README_COMPARISON),), "render.README_COMPARISON", generated=True),
    Claim("CONTRIBUTING.md", r"a page for every model (\w+) rows or more serve",
          lambda root: (_word(MODEL_PAGE_ROWS),), "render.MODEL_PAGE_ROWS", generated=True),
    Claim("CONTRIBUTING.md", r"sends a (\w+)-token request to `<base_url>/chat/completions`",
          lambda root: (_word(KEYLESS_MAX_TOKENS),), "prober.KEYLESS_MAX_TOKENS", generated=True),
    Claim("CONTRIBUTING.md", r"asks it again with `Authorization: ([^`]+)`",
          lambda root: (PROXY_BEARER,), "prober.PROXY_BEARER", generated=True),
    Claim("CONTRIBUTING.md", r"require a valid `([^`]+)` event",
          lambda root: (CODEX_DONE,), "prober.CODEX_DONE", generated=True),
    Claim("CONTRIBUTING.md", r"model substitution is reported as `([^`]+)`",
          lambda root: (ProbeStatus.STALE_IDS.value,),
          "prober.keyless_lane_verdict and HTTP model substitution controls in tests/test_prober.py and tests/test_codex.py"),
    Claim("CONTRIBUTING.md", r"sends the check on to the next id, up to\s+(\w+),",
          lambda root: (_word(KEYLESS_IDS_TRIED),), "prober.KEYLESS_IDS_TRIED", generated=True),
    Claim("CONTRIBUTING.md", r"a first-id (\d+(?:/\d+)*) fails the probe unless `api.notice` holds it",
          lambda root: ("/".join(map(str, KEYLESS_REFUSED)),), "prober.KEYLESS_REFUSED", generated=True),
    Claim("CONTRIBUTING.md", r"A later id answering is reported as `([^`]+)`\s+naming both results",
          lambda root: (ProbeStatus.STALE_IDS.value,),
          "prober.keyless_lane_verdict and HTTP alternate-completion notice regression in tests/test_prober.py"),
    Claim("CONTRIBUTING.md", r"recovery, with a (\d+)-second budget,\s+up to (\d+) redirects and an (\d+) MiB body limit",
          lambda root: _page_recovery_limits(), "page_reader recovery limits", generated=True),
    Claim("CONTRIBUTING.md", r"always calls under this\s+project's own `([^`]+)`",
          lambda root: (UA["User-Agent"],), "prober.UA", generated=True),
    Claim("CONTRIBUTING.md", r"sends `User-Agent: ([^`]+)`",
          lambda root: (QUICKSTART_USER_AGENT,), "render.QUICKSTART_USER_AGENT", generated=True),
    Claim("CONTRIBUTING.md", r"\| a sentence of (\d+)\+ words quoted from the page \|",
          lambda root: (str(ANCHOR_PHRASE_WORDS),), "models.ANCHOR_PHRASE_WORDS", generated=True),
    Claim("CONTRIBUTING.md", r"reports every quote of (\w+) words or more",
          lambda root: (_word(MIN_WORDS),), "quotes.MIN_WORDS", generated=True),
    Claim("CONTRIBUTING.md", r"is a route, a (\d+), (\d+) or (\d+)\s+is reported",
          lambda root: tuple(str(c) for c in ROUTE_GONE), "prober.ROUTE_GONE", generated=True),
    Claim("CONTRIBUTING.md", r"beside the (\w+) configs it describes",
          lambda root: (_word(len([n for n in MAP if n.kind is Kind.GENERATED
                                   and n.path.startswith("configs/")
                                   and n.path != CONFIGS_README])),),
          "the configs layout.MAP marks generated", generated=True),
    Claim("CONTRIBUTING.md",
          r"a hand edit of `(\w+)`,\s+`(\w+)`, `(\w+)` or `(\w+)`, which only the run's probe",
          lambda root: tuple(sorted(EARNED)), "gate.EARNED",
          read=lambda found: tuple(sorted(found.groups()))),
    Claim("CONTRIBUTING.md", r"Anthropic check's way: a (\d+), (\d+) or (\d+) is",
          lambda root: tuple(str(c) for c in ROUTE_GONE), "prober.ROUTE_GONE", generated=True),
    Claim("CONTRIBUTING.md", r"cannot take is `(\w+)`, the LiteLLM profile's name",
          lambda root: (CODEX_LITELLM_PROFILE,), "models.CODEX_LITELLM_PROFILE"),
    Claim("CONTRIBUTING.md", r"`(context_window_quote)` records\s+the original TOML excerpt",
          lambda root: tuple(k for k in CodexRoute.model_fields if k == 'context_window_quote'),
          "models.CodexRoute; matching model and source-specific quote checks in tests/test_codex.py and tests/test_quotes.py"),
    Claim("CONTRIBUTING.md", r"the header asks for\s+LiteLLM (\d+\.\d+) or later",
          lambda root: (LITELLM_BRIDGE_SINCE,), "render.LITELLM_BRIDGE_SINCE", generated=True),
    Claim("CONTRIBUTING.md", r"since\s+Codex CLI (\d+\.\d+)",
          lambda root: (CODEX_SINCE,), "render.CODEX_SINCE", generated=True),
    Claim("CONTRIBUTING.md", r"Python (\d+\.\d+) to (\d+\.\d+), httpx",
          _ci_pythons, "the package Python floor and the newest Python in CI", generated=True),
    Claim(CI_WORKFLOW, r"(?m)^          PYTHONS: '(\[[^\n]+\])'$",
          lambda root: (json.dumps(_ci_versions(root)),),
          "pyproject.toml requires-python through the newest Python in CI", generated=True),
    Claim("CONTRIBUTING.md", r"CI runs the full matrix every (\w+)", _cron_day(CI_WORKFLOW),
          "CI workflow schedule", generated=True),
    Claim("CONTRIBUTING.md", r"Every push to `(main)` and\s+every pull request runs the full test suite on the (oldest)"
          r"[^#]*?Python code and test changes also run the suite on the (newest) Python"
          r"[^#]*?Changes to `(pyproject\.toml)`, `(uv\.lock)`[^#]*?run every supported Python",
          _ci_coverage, "ci.environments, CI triggers and range tests in tests/test_layout.py"),
    Claim("CONTRIBUTING.md", r"workflows share the uv pin in `([^`]+)`\.\s+"
          r"The renderer derives its default Python from `requires-python` in `([^`]+)`\.\s+"
          r"Only the CI matrix overrides that default", _uv_setup, "workflow calls and shared uv action"),
    Claim(UV_ACTION, r'(?m)^    default: "(\d+\.\d+)"$',
          lambda root: (_python_floor(root),), "pyproject.toml requires-python", generated=True),
    Claim("CONTRIBUTING.md", r"`conformance` workflow runs them every (\w+)",
          _cron_day(".github/workflows/conformance.yml"),
          ".github/workflows/conformance.yml's cron", generated=True),
    Claim("CONTRIBUTING.md", r"The (verification) and (expiry) writers explicitly dispatch this workflow",
          _bot_conformance_dispatch,
          "conformance.dispatch and both bot writers; path, dispatch and exact-commit controls in tests/test_conformance_dispatch.py"),
    Claim("CONTRIBUTING.md", r"An unpriced catalog may use `tier: (free)`[^#]*?check (both input and output)\s+in every published pair and every usage tier",
          _unpriced_catalog_tier,
          "prober._is_free and _token_prices; HTTP controls in tests/test_prober.py and tests/test_catalog_billing.py"),
    RegistryClaim("CONTRIBUTING.md", r"(No) row sets\s+the field today",
                  _no_row_sets("session_header"), "the rows that set api.session_header"),
    Claim("CONTRIBUTING.md", r"countries under comprehensive US embargo — ([^—]+?)\s+—",
          lambda root: (_series(sorted(country_name(c) for c in SHARED)),), "borders.SHARED",
          read=lambda found: (" ".join(found.group(1).split()),)),
    Claim("browse.html", rf"listed for less than ({_DURATION})",
          lambda root: (_weeks(PROVISIONAL_PROMOTE_DAYS),),
          "prober.PROVISIONAL_PROMOTE_DAYS", generated=True),
    Claim("browse.html", r'Select up to <span id="comparison-limit">(\d+)</span> offers',
          lambda root: (str(BROWSE_COMPARE_LIMIT),),
          "render.BROWSE_COMPARE_LIMIT; Browse reads this value when restoring and editing comparisons",
          generated=True),
    Claim(BROWSE_PAGE, r'<link rel="canonical" href="([^"]+)">',
          lambda root: (BROWSE_URL,), "render.BROWSE_URL", generated=True),
    Claim(BROWSE_PAGE, r'<link rel="alternate" type="application/atom\+xml"[^>]* href="([^"]+)">',
          lambda root: (FEED_URL,), "render.FEED_URL", generated=True),
    Claim("browse.html", r'<a class="github-link" href="([^"]+)" aria-label="Star on GitHub">',
          lambda root: (REPO_URL,), "render.REPO_URL", generated=True),
    Claim("browse.html", r'<footer>Generated from <a href="([^"]+)">the registry</a>',
          lambda root: (REPO_URL,), "render.REPO_URL", generated=True),
    Claim(BROWSE_PAGE, r"var ORDER = \{\s*([^}]*?)\s*\}",
          lambda root: (', '.join(f'{json.dumps(category.value)}: {index}'
                                  for index, category in enumerate(CATEGORY_TITLES)),),
          "render.CATEGORY_TITLES order; divergence controls in tests/test_claims.py",
          generated=True),
    Claim("browse.html", r"var LABEL = \{([^}]*)\}",
          lambda root: tuple(c.value for c in CATEGORY_TITLES), "render.CATEGORY_TITLES",
          read=_keys),
    Claim("_config.yml", r"(?m)^url: (\S+)\nbaseurl: (\S+)$",
          lambda root: _site_url(), "render.PAGES_URL", generated=True),
)


# The hand-written files that say how often the list is checked.
SCHEDULED = ("CONTRIBUTING.md", "_config.yml", "browse.html", "assets/social-preview.svg")
_FREQUENCY_PHRASE = re.compile(rf"\b(?:{_FREQUENCY})\b")
_PROJECTIONS = (_UPDATE_SCHEDULE, *(Claim(
    filename, rf"\b({_FREQUENCY})\b", lambda root: (probe_frequency(),),
    "models.PROBE_WEEKDAYS; the existing scheduled-copy check validates every phrase",
    generated=True) for filename in SCHEDULED if filename != "CONTRIBUTING.md"))


def generated_claim_files() -> tuple[str, ...]:
    """Partially written files come from their registered generated values."""
    return tuple(sorted({claim.file for claim in (*CLAIMS, *_PROJECTIONS) if claim.generated}))


def render_claims(text: str, file: str, root: Path) -> str:
    """Generate opted-in values while preserving each registered sentence.

    Missing/reworded assertions still fail check_claims; this writer cannot
    invent prose, rewrite external quotes or renew dated vendor evidence.
    """
    inputs = _ClaimInputs(root)
    for claim in (*CLAIMS, *_PROJECTIONS):
        if claim.file != file or not claim.generated:
            continue
        matches = list(re.finditer(claim.pattern, text))
        if not matches:
            continue
        values = inputs.truth(claim)
        if claim.read is not re.Match.groups or any(len(values) != len(m.groups()) for m in matches):
            raise ValueError(f"{claim.source}: generated claims need one value per plain group")
        for found in reversed(matches):
            for group, value in reversed(list(enumerate(values, 1))):
                start, end = found.span(group)
                text = text[:start] + value + text[end:]
    return text


def _line(text: str, at: int) -> int:
    return text.count("\n", 0, at) + 1


def check_claims(root: Path, claims: Sequence[Claim[Path] | RegistryClaim] = CLAIMS,
                 scheduled: tuple[str, ...] = SCHEDULED, *,
                 entries: list[Entry] | None = None) -> list[str]:
    inputs = _ClaimInputs(root, entries)
    problems = []
    files = {file: (root / file).read_text(encoding="utf-8")
             for file in {c.file for c in claims} | set(scheduled)}
    for claim in claims:
        text = files[claim.file]
        matches = list(re.finditer(claim.pattern, text))
        if not matches:
            problems.append(f"{claim.file} no longer has the sentence stating {claim.source} "
                            f"(claims.CLAIMS: `{claim.pattern}`) — point the claim at the sentence "
                            "that states it now")
            continue
        truth = inputs.truth(claim)
        for found in matches:
            if claim.read(found) != truth:
                said = " ".join(found.group(0).split())
                problems.append(f"{claim.file}:{_line(text, found.start())} says `{said}` and "
                                f"{claim.source} says {', '.join(truth)} — change the sentence or the "
                                "constant, never one of them alone")
    expected = probe_frequency()
    for name in scheduled:
        text = files[name]
        for m in _FREQUENCY_PHRASE.finditer(text):
            if m.group(0) != expected:
                problems.append(f"{name}:{_line(text, m.start())} says `{m.group(0)}` and the "
                                f"scheduled run probes {expected} (models.PROBE_WEEKDAYS)")
    workflow = yaml.safe_load((root / _UPDATE_SCHEDULE.file).read_text(encoding="utf-8"))
    # PyYAML reads a bare `on:` as the boolean true.
    trigger = workflow.get("on", workflow.get(True)) or {}
    schedule = trigger.get("schedule")
    if not schedule:
        problems.append(".github/workflows/update.yml has no scheduled verification")
    elif schedule != [{"cron": probe_cron()}]:
        problems.append(f"{_UPDATE_SCHEDULE.file} schedules {schedule!r}; "
                        f"expected exactly one UTC cron rule `{probe_cron()}` for {expected}")
    return problems
