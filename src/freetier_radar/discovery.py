"""Multi-source web discovery: search providers and keyless feeds feeding the scout.

Sources, each optional and independent:
- Tavily search                 (needs TAVILY_API_KEY)
- Hacker News via Algolia       (keyless)
- GitHub repository search      (keyless; GITHUB_TOKEN raises rate limits)
- Curated awesome-list feeds    (keyless raw files on GitHub)
- Published offer directory     (keyless)
- models.dev catalog digest     (keyless)

A source that has no key or errors out contributes nothing instead of failing
the run, so the scout always gets the best evidence available. Entry point:
`gather_evidence`, rendered for the prompt by `format_evidence`.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from itertools import pairwise, zip_longest
from typing import Callable, Mapping
from urllib.parse import urldefrag, urlparse, urlsplit

import httpx

from .page_reader import public_page_url, read_public_page, recover_page_sync
from .models import domain_of, is_covered, under
from .prober import TAG, UA, _rendered, page_response_ok
from .review_leads import collect_leads
from .source_urls import valid_source_url

TIMEOUT = httpx.Timeout(30.0, connect=10.0)


def _sections(url: str, *headings: str) -> list[str]:
    """Read adjacent ranges from one document, sharing each boundary."""
    return [f"{url}#{start}:{end}" for start, end in pairwise(headings)]


# The lists read on every run. Their opposite is sources.yaml: lists read once
# and put down, with the date and the reason. A candidate feed belongs in one
# file or the other, never both — freetier-check enforces that.
# A feed on GitHub is read at HEAD, the branch its repository calls its own,
# never at a branch named here: a project can move its work to another branch
# and leave the named one standing, answering 200 with an old file (see
# test_every_github_feed_is_read_at_the_branch_its_repository_works_on). A
# fragment names the section of the file that is the list — see _section_bounds.
CURATED_FEEDS = [
    # One entry per provider with its free tier in a phrase and its sign-up URL,
    # generated from the project's own catalog (sources.js) by its own script,
    # and what the catalog has removed and why. Leads only, like the rest.
    "https://raw.githubusercontent.com/vava-nessa/free-coding-models/HEAD/docs/providers.md",
    # Leads only: OmniRoute tracks free tiers aggressively but also ships spoofed
    # "no auth" channels for proprietary CLIs — claims still need official-page proof.
    # FREE_TIERS.md is the file the project edits when a free tier moves: a row per
    # provider with a free type, a monthly figure and a ToS flag, and notes on what
    # it has just removed as well as added. Read the table and corrections as
    # separate bounded sections, reusing one HTTP response. Checked 2026-12-08.
    *_sections("https://raw.githubusercontent.com/cheaper-inference/OmniRoute/HEAD/docs/reference/FREE_TIERS.md",
               "per-provider-free-tier", "what-changed-since-the-shipped-catalog", "glossary"),
    # freellm.net README, checked 2026-12-24. The directory heading starts
    # with a changing count. Keep its key links, top models and provider
    # details, including the base URLs, up to the setup instructions.
    *_sections("https://raw.githubusercontent.com/open-free-llm-api/awesome-freellm-apis/HEAD/README.md",
               "contents", "provider-details", "cloudflare-workers-ai", "one-click-setup"),
    # A router's own list of the providers it takes keys for: one line each with a
    # label that says what the free offer is ("daily free-model quota", "shared
    # monthly credits", "$5 monthly with payment method") and the page that issues
    # the key. Leads only, and opinionated: read a lead against the page where the
    # plan is sold, not the docs about it.
    "https://raw.githubusercontent.com/tashfeenahmed/freellmapi/HEAD/client/src/components/keys/shared.tsx",
    # It looks east: Chinese providers such as Intern AI, SenseNova and iFlytek
    # Spark. Its criterion is "limit request rate over token count", so it
    # surfaces recurring lanes rather than credit grants, and it takes
    # OpenAI-format APIs only, so every row arrives with a base URL. Leads only,
    # twice over: the maintainer says the table is LLM-generated, and it lists
    # gateways serving gpt-5.x and claude-* "free", G4F (blocklisted here) among them.
    # Keep the rules, directory and trailing sources through EOF (2026-12-31).
    *_sections("https://raw.githubusercontent.com/for-the-zero/Free-LLM-Collection/HEAD/README.md",
               "free-llm-collection", "markdown", ""),
    # A "Credit Card?" column and a base URL per row, so a lead arrives already
    # shaped like an entry. Leads only: its limits can contradict the vendor's own
    # docs. The directory now needs two bounded reads, followed by its base-URL
    # table (source checked 2026-12-08).
    *_sections("https://raw.githubusercontent.com/nejib1/Free-LLM/HEAD/README.md",
               "provider-directory", "one-time-trial-credits", "quick-reference", "guides"),
    # A proxy that runs Claude Code, Codex and other agents on other providers'
    # models, and the providers it takes keys for: one table row each with the
    # page that issues the key and an example model id. It is read because it
    # adds a provider soon after one opens a free lane. Leads only: the table has
    # no free-tier column, and it takes paid APIs and subscription sign-ins
    # (ChatGPT, GitHub Copilot, Kimi Code) beside the free ones. Read its hosted
    # catalog through the heading for local clients (checked 2026-12-08).
    "https://raw.githubusercontent.com/Alishahryar1/free-claude-code/HEAD/README.md#choose-a-provider:lm-studio",
    # Coding-tool vendor sections, reviewed 2026-11-02. Keep clients and code
    # review agents in scope without reading entire framework/resource lists.
    # Entries are leads; bundled free usage still needs primary vendor proof.
    "https://raw.githubusercontent.com/alihesari/awesome-ai-coding-agents/HEAD/README.md#cli-agents:agent-harnesses",
    "https://raw.githubusercontent.com/bradagi/awesome-cli-coding-agents/HEAD/README.md#closed-source:harnesses",
    "https://raw.githubusercontent.com/tomgranot/awesome-ai-coding/HEAD/README.md#ide-based:learning-resources",
    # Chinese-language allowance leads with eligibility, expiry, review dates
    # and destination links (Markdown page checked 2026-11-14). Consumer, audio
    # and image tools are mixed in; coding/API scope still needs vendor proof.
    # Two bounded sections keep the offers within the existing excerpt budget.
    *_sections("https://aihot.news/free-tokens.md", "每天都能领", "其他福利", "回答提示"),
]

# Published export at aifree.dev/data, reviewed 2026-11-30. Only destination
# URLs go into Scout evidence; offer claims come from the vendors' pages.
OFFER_CATALOG_URL = "https://aifree.dev/data/offers.json"
OFFER_CATALOG_SOURCE = domain_of(OFFER_CATALOG_URL)
OFFER_CATEGORIES = ("coding", "api-credits")
MODEL_API_FORMATS = ("openai", "anthropic", "google")

# A machine catalog rather than a list: one object per model with a published
# cost. Read as a digest instead of a feed — see models_dev_digest.
MODELS_DEV_URL = "https://models.dev/api.json"
MODELS_DEV_MAX_PROVIDERS = 50
MODELS_DEV_CAVEAT = (
    "PROVIDERS ON models.dev PUBLISHING AT LEAST ONE MODEL AT COST 0, excluding every domain "
    "the registry, the watchlist or the blocklist already answers. A zero in this catalog is a "
    "lead and not evidence of a "
    "free tier: it also reads zero when a subscription pays for the usage, as on the "
    "*-coding-plan and *-token-plan rows, and when the vendor bills in another currency "
    "(kenari bills in IDR and reads every row free). Confirm on the vendor's own page before "
    "proposing any of these."
)

# A catalog entry pointing at one of these runs on the user's own machine — a
# runtime, or a vendor's local proxy — and no probe can reach it.
LOCAL_HOSTS = {"127.0.0.1", "localhost", "0.0.0.0", "[::1]", "::1"}

# A catalog entry whose only URL is a package page or a repository names a
# client, not a vendor: nothing on these hosts can be matched to a registry
# domain or probed as an offer.
CODE_HOSTS = {"github.com", "npmjs.com", "pypi.org"}

NOISE_DOMAINS = {
    "reddit.com", "x.com", "twitter.com", "facebook.com", "youtube.com",
    "medium.com", "linkedin.com", "instagram.com", "tiktok.com",
}

PAGE_TEXT_LIMIT = 5000
PROMPT_HIT_LIMIT = 40
# Each selected section contributes this many characters to its document.
FEED_TEXT_LIMIT = 20000


@dataclass
class Hit:
    url: str
    title: str
    snippet: str
    source: str


@dataclass
class Evidence:
    hits: list[Hit] = field(default_factory=list)
    pages: dict[str, str] = field(default_factory=dict)
    feeds: dict[str, str] = field(default_factory=dict)
    # Kept apart from `feeds` because it is not an excerpt of anything a human
    # wrote: it is our own reading of a machine catalog, and the prompt has to
    # say so or the scout will quote it as though the vendor did.
    digests: dict[str, str] = field(default_factory=dict)
    providers: list[str] = field(default_factory=list)
    # One line per curated feed that is failing the scout, for the run's log and
    # status file — never for the prompt. See `_read_feed`.
    feed_warnings: list[str] = field(default_factory=list)
    feed_overflow: dict[str, dict] = field(default_factory=dict)
    # Unavailable pages are logged separately; their bodies never enter prompts.
    page_warnings: list[str] = field(default_factory=list)
    # The number returned by each adapter, or its failure before filtering.
    search_outcomes: dict[str, dict[str, int | str]] = field(default_factory=dict)
    offer_catalog: dict[str, str] = field(default_factory=dict)

    def is_empty(self) -> bool:
        return not (self.hits or self.pages or self.feeds or self.digests)

    def describe_providers(self) -> str:
        """Every source that answered, a search with the hits it kept: a source
        is listed when it answers, before the filter decides what to keep, so
        its name alone does not say the model got anything from it."""
        kept: dict[str, int] = {}
        for h in self.hits:
            kept[h.source] = kept.get(h.source, 0) + 1
        searches = {*SEARCH_SOURCES, OFFER_CATALOG_SOURCE}
        return ", ".join(
            f"{p} ({kept.get(p, 0)} hit{'' if kept.get(p, 0) == 1 else 's'} kept)"
            if p in searches else p
            for p in self.providers)

    def discovery_report(self) -> dict:
        """Public source diagnostics without quotes, request bodies or URL parameters."""
        hits = []
        for index, hit in enumerate(self.hits):
            if not valid_source_url(hit.url, schemes=("http", "https")):
                continue
            url = urlsplit(hit.url)._replace(query="", fragment="").geturl()
            page = self.pages.get(hit.url)
            if page is None:
                page_status = "not_fetched"
            else:
                page_status = "read" if page else "unreadable"
            hits.append({"url": url, "source": hit.source,
                         "selected_for_prompt": index < PROMPT_HIT_LIMIT,
                         "page": page_status})
        return {"searches": self.search_outcomes, "hits": hits,
                "offer_catalog": self.offer_catalog,
                "feeds": list(self.feeds), "digests": list(self.digests),
                "feed_warnings": self.feed_warnings, "feed_overflow": self.feed_overflow}


def tavily_search(client: httpx.Client, key: str, query: str, count: int = 6) -> list[Hit]:
    r = client.post(
        "https://api.tavily.com/search",
        headers={"Authorization": f"Bearer {key}"},
        json={"query": query, "max_results": count},
    )
    r.raise_for_status()
    return [
        Hit(it["url"], it.get("title", ""), (it.get("content") or "")[:400], "tavily")
        for it in r.json().get("results", [])
        if it.get("url")
    ]


def hn_search(client: httpx.Client, query: str, count: int = 8) -> list[Hit]:
    r = client.get(
        "https://hn.algolia.com/api/v1/search",
        params={"query": query, "tags": "story", "hitsPerPage": count},
    )
    r.raise_for_status()
    hits = []
    for h in r.json().get("hits", []):
        url = h.get("url") or f"https://news.ycombinator.com/item?id={h.get('objectID')}"
        hits.append(Hit(url, h.get("title", ""), "", "hn"))
    return hits


def github_headers(token: str | None) -> dict[str, str]:
    """The headers of a GitHub REST API call: its media type, and the token
    where one is given."""
    return {"Accept": "application/vnd.github+json",
            **({"Authorization": f"Bearer {token}"} if token else {})}


def github_search(client: httpx.Client, query: str, token: str | None = None,
                  count: int = 8, min_stars: int = 20) -> list[Hit]:
    r = client.get(
        "https://api.github.com/search/repositories",
        params={"q": query, "sort": "updated", "per_page": count},
        headers=github_headers(token),
    )
    r.raise_for_status()
    return [
        Hit(it["html_url"], it.get("full_name", ""), (it.get("description") or "")[:400], "github")
        for it in r.json().get("items", [])
        if it.get("stargazers_count", 0) >= min_stars
    ]


def _feed_excerpt(text: str, limit: int = FEED_TEXT_LIMIT) -> str:
    """A window on a feed too long to send whole, taken from both of its ends.

    Three quarters from the head and one from the tail, since an append-shaped
    file keeps its newest leads at the bottom. The middle is what goes, and the
    cut is marked so the scout does not read the excerpt as one continuous
    document.
    """
    if len(text) <= limit:
        return text
    head = int(limit * 0.75)
    return f"{text[:head]}\n… {len(text) - limit} characters elided …\n{text[head - limit:]}"


def _slug(heading: str) -> str:
    """A Markdown heading the way GitHub anchors it: lowercase, punctuation
    dropped, spaces as hyphens."""
    visible = TAG.sub("", heading)
    return re.sub(r"\s+", "-", re.sub(r"[^\w\s-]", "", visible.lower()).strip())


def _section_bounds(text: str, url: str, headings: list[tuple[int, str]]) -> tuple[int, int] | None:
    """Where the section a feed's fragment names begins and ends: the whole file
    for a feed without a fragment, None for one whose start heading the file no
    longer carries (the caller reports it and reads the whole file).

    A fragment is how a feed says which section is the list when both ends of a
    long file are prose; the fetch drops it and `_source_key` ignores it. A
    heading is matched as a prefix of its GitHub anchor, so a date the project
    appends to the title does not break the match. `#from:until` also names
    where the list ends: the first heading after the start whose anchor begins
    with `until` (an anchor carries no colon, so the pair cannot be read as one
    heading). An end the file no longer carries reads on to the end of the file,
    which the elision warning then measures."""
    fragment = urlparse(url).fragment.lower()
    if not fragment:
        return 0, len(text)
    begin, _, until = fragment.partition(":")
    start = next((pos for pos, slug in headings if slug.startswith(begin)), None)
    if start is None:
        return None
    end = next((pos for pos, slug in headings
                if until and pos > start and slug.startswith(until)), len(text))
    return start, end


def _feed_name(url: str) -> str:
    """A feed as a warning names it: owner/repo/path on GitHub, host/path elsewhere."""
    parsed = urlparse(url)
    parts = [p for p in parsed.path.split("/") if p]
    if parsed.netloc == "raw.githubusercontent.com" and len(parts) > 3:
        return "/".join(parts[:2] + parts[3:])
    return parsed.netloc + parsed.path


def _read_feeds(client: httpx.Client, source: str, feeds: list[str],
                env: Mapping[str, str], ev: Evidence) -> None:
    """Read one document once. Keep the per-section fallback on overflow."""
    try:
        response = client.get(source)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        failure = (f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError)
                   else type(exc).__name__)
        ev.feed_warnings.append(f"{_feed_name(source)}: not read — {failure}")
        return
    text = response.text
    headings = [(m.start(), _slug(m.group(1)))
                for m in re.finditer(r"^#{1,6}\s+(.+?)\s*$", text, re.M)]
    sections = {}
    warnings = ev.feed_warnings
    name = _feed_name(source)
    for feed in feeds:
        begin, _, until = urlparse(feed).fragment.partition(":")
        bounds = _section_bounds(text, feed, headings)
        if bounds is None:
            warnings.append(f"{name}: no heading matches #{begin} any more, "
                            "so the whole file was read")
            sections[feed] = text
        else:
            start, end = bounds
            if until and end == len(text):
                warnings.append(f"{name}: no end heading matches #{until} any more, "
                                "so the section runs to end of file")
            sections[feed] = text[start:end]

    # One prompt contains every selected section. If they fit together,
    # preserve the original boundaries and all links, even in a long table.
    # Otherwise keep both ends of each section and report actual losses.
    if sum(map(len, sections.values())) <= FEED_TEXT_LIMIT * len(sections):
        ev.feeds.update(sections)
    else:
        for feed, section in sections.items():
            _record_excerpt(ev, feed, section)
    archived = _archived_repo(client, source, env)
    if archived:
        warnings.append(archived)


def _record_excerpt(ev: Evidence, feed: str, section: str) -> None:
    excerpt = _feed_excerpt(section, FEED_TEXT_LIMIT)
    ev.feeds[feed] = excerpt
    elided = len(section) - FEED_TEXT_LIMIT
    if elided > 0:
        ev.feed_warnings.append(
            f"{_feed_name(feed)}: {elided:,} of its {len(section):,} characters "
            f"({100 * elided // len(section)}%) never reach the scout — point the "
            "feed at the part that is the list"
        )
        # Preserve overflow destinations for review without adding unbounded
        # text to the prompt or copying query parameters into public artifacts.
        found = {lead["url"] for lead in collect_leads({feed: section}, set())}
        sent = {lead["url"] for lead in collect_leads({feed: excerpt}, set())}
        omitted_urls = sorted({urlsplit(url)._replace(query="", fragment="").geturl()
                               for url in found - sent})
        ev.feed_overflow[feed] = {
            "section_characters": len(section), "omitted_characters": elided, "omitted_urls": omitted_urls,
        }


def _archived_repo(client: httpx.Client, feed: str, env: Mapping[str, str]) -> str | None:
    """A warning if a GitHub feed's repository is archived. Best effort: an API
    that does not answer is not the feed's fault and says nothing."""
    parsed = urlparse(feed)
    parts = [p for p in parsed.path.split("/") if p]
    if parsed.netloc != "raw.githubusercontent.com" or len(parts) < 2:
        return None
    repo = f"{parts[0]}/{parts[1]}"
    try:
        r = client.get(f"https://api.github.com/repos/{repo}",
                       headers=github_headers(env.get("GITHUB_TOKEN")))
        r.raise_for_status()
        data = r.json()
    except (httpx.HTTPError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("archived"):
        return None
    pushed = str(data.get("pushed_at") or "")[:10] or "on an unknown date"
    return (f"{repo}: archived on GitHub, last pushed {pushed} — its list no longer "
            "changes; put it down in sources.yaml")


def _timeout_within(left: float | None) -> httpx.Timeout:
    """No single wait may outlive the budget it is spending — httpx bounds each
    wait, not the whole request. The cap only ever shrinks the module's own
    timeouts, so a wide budget changes nothing."""
    if left is None:
        return TIMEOUT
    return httpx.Timeout(min(TIMEOUT.read, left), connect=min(TIMEOUT.connect, left))


# Navigation is omitted from the scout's excerpts as well as the machinery
# excluded by the probe's shared reader. A menu's words are no retirement notice.
_NOISE_BLOCK = re.compile(r"<(nav|footer|noscript)\b[^>]*>.*?</\1\s*>", re.S | re.I)


def page_text(html: str) -> str:
    """The page as prose: noise blocks dropped, tags stripped, whitespace
    collapsed. The probe's reader keeps JSON-LD and excludes inert templates;
    raw-body quote matching remains a separate provenance check."""
    text = TAG.sub(" ", _NOISE_BLOCK.sub(" ", _rendered(html)))
    return re.sub(r"\s+", " ", text)


def fetch_page_texts(urls: list[str], client: httpx.Client | None = None,
                     limit: int = PAGE_TEXT_LIMIT,
                     time_left: Callable[[], float] | None = None,
                     on_unread: Callable[[str], None] | None = None,
                     public_urls: set[str] | frozenset[str] = frozenset()) -> dict[str, str]:
    """GET each URL, strip tags, collapse whitespace. Failures become empty strings.

    `time_left` returns the seconds the run has left (`Deadline.remaining`). Given
    one, the loop stops rather than starting a fetch it cannot afford, and each
    fetch's timeout is capped by what is left. A URL left unfetched is absent
    from the result. `on_unread` receives the URL and status or exception class
    for failed reads, without the response body. URLs from the offer directory
    use the anonymous reader that checks and pins public addresses on every hop.
    """
    own = client is None
    client = client or httpx.Client(timeout=TIMEOUT, follow_redirects=True, headers=UA)
    out: dict[str, str] = {}
    try:
        for u in urls:
            left = time_left() if time_left is not None else None
            if left is not None and left <= 0:
                break
            try:
                if u in public_urls:
                    r = read_public_page(u, left)
                else:
                    r = client.get(u, timeout=_timeout_within(left), follow_redirects=True)
                    r = recover_page_sync(client, r,
                        time_left=time_left() if time_left is not None else None)
                if not page_response_ok(r):
                    out[u] = ""
                    if on_unread is not None:
                        on_unread(f"{u}: HTTP {r.status_code}")
                    continue
                # A catalog answers JSON, which the tag stripper would eat from
                # the first "<" in a model's description on.
                is_json = "json" in r.headers.get("content-type", "").lower()
                text = re.sub(r"\s+", " ", r.text) if is_json else page_text(r.text)
                out[u] = text[:limit]
            except httpx.HTTPError as exc:
                out[u] = ""
                if on_unread is not None:
                    on_unread(f"{u}: {type(exc).__name__}")
    finally:
        if own:
            client.close()
    return out


def offer_catalog_hits(client: httpx.Client, answered: set[str],
                       left: float | None) -> tuple[list[Hit], str]:
    """Read candidate links, leaving prices, quotas and model identities to primary sources."""
    try:
        response = client.get(OFFER_CATALOG_URL, timeout=_timeout_within(left))
        response.raise_for_status()
        catalog = response.json()
    except httpx.HTTPStatusError as exc:
        return [], f"HTTP {exc.response.status_code}"
    except (httpx.HTTPError, ValueError) as exc:
        return [], type(exc).__name__
    if not isinstance(catalog, dict) or not isinstance(catalog.get("offers"), list):
        return [], "unrecognized offer list"

    candidates: list[tuple[str, str]] = []
    for offer in catalog["offers"]:
        if not isinstance(offer, dict):
            continue
        category = offer.get("category")
        if category not in OFFER_CATEGORIES and offer.get("apiCompat") not in MODEL_API_FORMATS:
            continue
        url = offer.get("vendorUrl")
        if not isinstance(url, str) or not valid_source_url(url):
            continue
        # Directory links can contain referral IDs or other account parameters.
        url = urlsplit(url)._replace(query="", fragment="").geturl()
        if not public_page_url(url) or is_covered(url, answered):
            continue
        candidates.append((str(offer.get("updatedAt") or ""), url))

    candidates.sort(key=lambda row: row[0], reverse=True)
    urls = dict.fromkeys(url for _, url in candidates)
    return [Hit(url, "Vendor link from offer directory", "", OFFER_CATALOG_SOURCE)
            for url in urls], "read"


def models_dev_digest(client: httpx.Client, known_domains: set[str],
                      url: str = MODELS_DEV_URL,
                      max_providers: int = MODELS_DEV_MAX_PROVIDERS) -> str:
    """Providers on models.dev carrying at least one zero-cost row, minus the ones
    already answered by the curated files.

    Not a feed: the whole catalog is megabytes of prices and cannot go in a
    prompt. What survives is the one question this project asks — which vendor
    publishes a row at zero — as a line per provider with the endpoint to
    probe, most zero-cost rows first, capped at `max_providers`. A zero is a
    lead and never evidence, which MODELS_DEV_CAVEAT says to the model.
    """
    try:
        r = client.get(url)
        r.raise_for_status()
        catalog = r.json()
    except (httpx.HTTPError, json.JSONDecodeError):
        return ""
    if not isinstance(catalog, dict):
        return ""

    rows = []
    for pid, p in catalog.items():
        if not isinstance(p, dict):
            continue
        models = p.get("models")
        if not isinstance(models, dict):
            continue
        free = [m for m in models.values() if isinstance(m, dict) and _is_zero_cost(m)]
        if not free:
            continue
        endpoint = p.get("api") or p.get("doc") or ""
        host = domain_of(endpoint).split(":")[0]
        if not host or host in LOCAL_HOSTS or host in CODE_HOSTS:
            continue
        if any(under(host, k) for k in known_domains if k):
            continue
        ids = ", ".join(str(m.get("id") or "?") for m in free[:3])
        rows.append((len(free), f"- {pid} ({p.get('name') or pid}) api {p.get('api') or '—'} "
                                f"doc {p.get('doc') or '—'} — {len(free)}/{len(models)} "
                                f"rows at cost 0: {ids}"))
    if not rows:
        return ""

    rows.sort(key=lambda r: -r[0])
    lines = [MODELS_DEV_CAVEAT] + [line for _, line in rows[:max_providers]]
    if len(rows) > max_providers:
        lines.append(f"- ... {len(rows) - max_providers} further providers with a zero-cost "
                     f"row omitted from this digest.")
    return "\n".join(lines)


def _is_zero_cost(model: dict) -> bool:
    cost = model.get("cost")
    if not isinstance(cost, dict):
        return False
    return cost.get("input") == 0 and cost.get("output") == 0


# The names _searchers gives its sources, which are also every Hit.source.
SEARCH_SOURCES = ("tavily", "hn", "github")


def _searchers(client: httpx.Client, env: Mapping[str, str]) -> list[tuple[str, Callable[[str], list[Hit]]]]:
    searchers: list[tuple[str, Callable[[str], list[Hit]]]] = []
    if env.get("TAVILY_API_KEY"):
        searchers.append(("tavily", lambda q: tavily_search(client, env["TAVILY_API_KEY"], q)))
    searchers.append(("hn", lambda q: hn_search(client, q)))
    searchers.append(("github", lambda q: github_search(client, q, env.get("GITHUB_TOKEN"))))
    return searchers


def gather_evidence(queries: list[str], known_domains: set[str], env: Mapping[str, str],
                    http: httpx.Client | None = None, max_pages: int = 10,
                    time_left: Callable[[], float] | None = None,
                    answered_domains: set[str] | frozenset[str] = frozenset()) -> Evidence:
    """Run every available source over the queries and assemble deduplicated evidence.

    `known_domains` is the registry's: a hit or a digest line about a listed
    vendor is noise. `answered_domains` is the watchlist's current verdicts and
    the blocklist, and they leave only the models.dev digest — a zero there is a
    lead, and these are leads a human already followed to a written answer.
    Search hits about the same vendors stay in, because a `reopen_if` waits on
    exactly that kind of fresh evidence.

    `time_left` returns the seconds this phase may still spend (see
    `scout.Deadline.share`). Running out is not an error: what has been gathered
    is returned and the scout reasons over that. The clock is read between
    calls, so the phase can overrun by at most the one request already in flight.
    """
    ev = Evidence()
    own = http is None
    client = http or httpx.Client(timeout=TIMEOUT, follow_redirects=True, headers=UA)

    def spent() -> bool:
        return time_left is not None and time_left() <= 0

    try:
        catalog_hits = []
        if OFFER_CATALOG_URL and not spent():
            catalog_hits, status = offer_catalog_hits(
                client, known_domains | set(answered_domains),
                time_left() if time_left is not None else None)
            ev.offer_catalog = {"url": OFFER_CATALOG_URL, "status": status}
            if status == "read":
                ev.providers.append(OFFER_CATALOG_SOURCE)
            else:
                ev.feed_warnings.append(f"{OFFER_CATALOG_SOURCE}: not read — {status}")

        for name, search in _searchers(client, env):
            found = False
            outcomes = ev.search_outcomes[name] = {}
            for q in queries:
                if spent():
                    break
                try:
                    hits = search(q)
                except httpx.HTTPStatusError as exc:
                    outcomes[q] = f"HTTP {exc.response.status_code}"
                    continue
                except (httpx.HTTPError, ValueError) as exc:
                    outcomes[q] = type(exc).__name__
                    continue
                outcomes[q] = len(hits)
                found = found or bool(hits)
                ev.hits.extend(hits)
            if found:
                ev.providers.append(name)

        seen: set[str] = set()
        by_source: dict[str, list[Hit]] = {}
        # If both find an exact URL, keep the search title and snippet. A
        # directory result carries only a link; directory-only links still
        # get their own turn in both budgets.
        for h in (*ev.hits, *catalog_hits):
            d = domain_of(h.url)
            if h.url in seen or d in NOISE_DOMAINS or is_covered(h.url, known_domains):
                continue
            seen.add(h.url)
            by_source.setdefault(h.source, []).append(h)
        # The same ordering serves page reads and the prompt. Each source keeps
        # its own ranking, and an earlier source cannot consume the whole budget.
        ev.hits = [hit for group in zip_longest(*by_source.values())
                   for hit in group if hit is not None]

        ev.pages = fetch_page_texts([h.url for h in ev.hits[:max_pages]], client,
                                    time_left=time_left, on_unread=ev.page_warnings.append,
                                    public_urls={hit.url for hit in catalog_hits})

        documents: dict[str, list[str]] = {}
        for feed in CURATED_FEEDS:
            documents.setdefault(urldefrag(feed)[0], []).append(feed)
        for source, feeds in documents.items():
            if spent():
                break
            _read_feeds(client, source, feeds, env, ev)
        if ev.feeds:
            ev.providers.append("curated-feeds")

        if not spent():
            digest = models_dev_digest(client, known_domains | set(answered_domains))
            if digest:
                ev.digests[MODELS_DEV_URL] = digest
                ev.providers.append("models.dev")
    finally:
        if own:
            client.close()
    return ev


def format_evidence(ev: Evidence, max_hits: int = PROMPT_HIT_LIMIT) -> str:
    lines = ["SEARCH HITS:"]
    for h in ev.hits[:max_hits]:
        lines.append(f"- [{h.source}] {h.title} — {h.url} :: {h.snippet}")
    for url, text in ev.pages.items():
        if text:
            lines.append(f"\nPAGE {url}:\n{text}")
    for url, text in ev.feeds.items():
        lines.append(f"\nCURATED FEED {url} (excerpt):\n{text}")
    for url, text in ev.digests.items():
        lines.append(f"\nDERIVED FROM {url} — our own reading of that catalog, not its words:\n{text}")
    return "\n".join(lines)
