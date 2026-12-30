"""Every phrase a row puts in quotation marks, read back against the pages it cites.

A probe checks its keywords and nothing else. The prose around them —
`offering`, `limits`, `api.note`, `client_lane.note` — is written by hand, and
quotation marks say its words are the vendor's; this checks that claim. For each
live row it reads the row's pages (see `row_urls`), keeps both the rendered text and the raw body
— a quote can live in JSON-LD or a framework payload — and looks for every
quote of three words or more in them, with the typography flattened (see
`flatten`). A quote joined across an ellipsis is checked fragment by fragment.
What is not found is printed with its row and field, and the fix is one of two
things: the vendor's exact words, or a source URL that carries them.
"""
from __future__ import annotations

import argparse
import asyncio
import html
import json
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urljoin
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import httpx

from .page_reader import page_evidence, recover_page, unique_object
from .html_actions import visible_words
from .words import contains_phrase
from .models import (ProbeType, Entry, FreeAccess, ProseModelAccess, RemainingFree,
                     is_archived, load_registry, utc_today)
from .prober import CONCURRENCY, TAG, UA, _plain_spaces, _rendered, dead_marker_hit, page_response_ok, probe_document, read_indices
from .quotas import SourceDocument, active_quotas, json_field, resolved_quota_entry, source_index_urls

TIMEOUT = httpx.Timeout(30.0, connect=10.0)
MIN_WORDS = 3

_QUOTED = re.compile(r'"([^"]+)"|“([^”]+)”')
_ELLIPSIS = re.compile(r"\s*(?:…|\.\.\.)\s*")
_MARKDOWN_LINK = re.compile(r"\[([^\]\n]*)\]\([^)\s]*\)")
# Han and kana make up the words of a Chinese or Japanese sentence, and CJK
# punctuation and full-width forms sit between them. Neither script puts a space
# between words, so a space beside any of them is what a stripped tag left.
_HAN_OR_KANA = "぀-ヿ㐀-䶿一-鿿豈-﫿"
_CJK = _HAN_OR_KANA + "、-〿＀-￯"
_CJK_WORD_CHAR = re.compile(f"[{_HAN_OR_KANA}]")
_SPACE_BESIDE_CJK = re.compile(f"\\s+(?=[{_CJK}])|(?<=[{_CJK}])\\s+")
_JSON_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")
_SPACE_BEFORE_PUNCTUATION = re.compile(r"\s+([,.;:!?)])")
_TYPOGRAPHY = str.maketrans({
    "“": '"', "”": '"', "„": '"', "’": "'", "‘": "'", "`": "'",
    "–": "-", "—": "-", "‑": "-", "−": "-",
    "*": " ", "_": " ",
})


@dataclass(frozen=True)
class Missing:
    entry_id: str
    field: str
    quote: str
    # Not on the pages that answered, while another of the row's sources did not
    # answer at all: a refused read is not a vendor rewording.
    unverified: bool = False


def unescape_page(text: str) -> str:
    text = text.replace('\\"', '"').replace("\\n", " ")
    # Page data escapes the way JSON does: Freebuff's JSON-LD FAQ carries
    # "Smart & Fast" as `Smart \u0026 Fast`.
    return html.unescape(_JSON_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), text))


def flatten(text: str) -> str:
    """Text reduced to what a reader would copy: no markup, a markdown link read
    as its text, one kind of quote, apostrophe and dash, single spaces, no space
    a stripped tag left before punctuation or beside a Chinese or Japanese
    character — a sentence there has none, and a link inside it leaves one —
    lower case."""
    text = unescape_page(text)
    text = _plain_spaces(_MARKDOWN_LINK.sub(r"\1", text)).translate(_TYPOGRAPHY)
    text = _SPACE_BEFORE_PUNCTUATION.sub(r"\1", " ".join(text.split()))
    return _SPACE_BESIDE_CJK.sub("", text).lower()


def rendered_text(body: str) -> str:
    """Source text without framework payloads, comments or inert templates."""
    return flatten(TAG.sub(" ", _rendered(body)))


def page_texts(body: str) -> list[str]:
    """What a quote is looked for in on one page: the rendered text and the raw
    body, both flattened — a quote can live in JSON-LD or a framework payload."""
    return [rendered_text(body), flatten(TAG.sub(" ", body))]


def words(text: str) -> float:
    """How many words a phrase holds. Chinese and Japanese put no space between
    words, so `str.split()` would count a whole sentence of them as one; there,
    two characters count as a word."""
    return len(_CJK_WORD_CHAR.sub(" ", text).split()) + len(_CJK_WORD_CHAR.findall(text)) / 2


def quotes_in(text: str) -> list[str]:
    """The quoted phrases worth checking: three words or more. Shorter quotes are
    labels ("Free", "$0") that match anywhere and prove nothing. Quotation marks
    are for the vendor's published words; what an endpoint or a client answered
    — an error body, a status line — is written in backticks, which no page
    carries and this does not read."""
    found = []
    for match in _QUOTED.finditer(text or ""):
        quote = (match.group(1) or match.group(2)).strip()
        if words(quote) >= MIN_WORDS:
            found.append(quote)
    return found


def current_accesses(entry: Entry) -> dict[str, FreeAccess]:
    """The current access conditions and their own sources, before inheritance."""
    accesses = {'access': entry.access}
    if entry.remaining_free:
        accesses['remaining_free.access'] = entry.remaining_free.access
    if lane := entry.api or entry.client_lane:
        field = 'api' if entry.api else 'client_lane'
        accesses.update((f'{field}.model_access.{mid}', access) for mid, access in lane.model_access.items()
                        if mid in lane.model_ids)
    if entry.page_catalog:
        active = {model.name for model in entry.page_catalog.models if not model.expired}
        accesses.update((f'page_catalog.model_access.{name}', access)
                        for name, access in entry.page_catalog.model_access.items() if name in active)
    accesses.update((f'model_access.{family}', access) for family, access in entry.model_access.items()
                    if family not in entry.expired_models)
    return {field: access for field, access in accesses.items() if access}


ACCESS_QUOTE_LABELS = {
    'prior_grant_quote': 'existing grant',
    'initial_payment_quote': 'initial payment',
    'balance_quote': 'minimum balance',
    'until_date_quote': 'deadline',
    'until_time_quote': 'deadline',
}


@dataclass(frozen=True)
class AccessQuote:
    source: str
    quote: str


def access_quotes(entry: Entry) -> dict[str, AccessQuote]:
    """Current terms that must be present on their own rendered source."""
    checks = {f'{field}.quote': AccessQuote(notice.source, notice.quote)
              for field, notice in entry.availability_notices.items()}
    for field, access in current_accesses(entry).items():
        for attribute in ACCESS_QUOTE_LABELS:
            if quote := getattr(access, attribute):
                checks[f'{field}.{attribute}'] = AccessQuote(access.source, quote)
        if isinstance(access, ProseModelAccess):
            checks[f'{field}.quote'] = AccessQuote(access.source, access.quote)
            if access.deadline_quote and access.deadline_quote != access.quote:
                checks[f'{field}.deadline_quote'] = AccessQuote(access.source, access.deadline_quote)
    return checks


def access_quote_changes(checks: dict[str, AccessQuote], bodies: dict[str, str]) -> list[str]:
    notes = []
    rendered = {}
    for field, check in checks.items():
        scope, _, attribute = field.rpartition('.')
        label = ACCESS_QUOTE_LABELS.get(attribute)
        prefix = f'{scope}: {label}' if label else f'{field}:'
        if check.source not in bodies:
            notes.append(f'{prefix} source unreadable')
            continue
        if check.source not in rendered:
            rendered[check.source] = [rendered_text(bodies[check.source])]
        if not quote_found(check.quote, rendered[check.source]):
            notes.append(f'{prefix} source quote missing or changed')
    return notes


def row_quotes(entry: Entry, *, access: dict[str, AccessQuote] | None = None) -> list[tuple[str, str]]:
    fields = [("offering", entry.offering), ("limits", entry.limits)]
    if entry.api and entry.api.note:
        fields.append(("api.note", entry.api.note))
    if entry.client_lane and entry.client_lane.note:
        fields.append(("client_lane.note", entry.client_lane.note))
    found = [(field, quote) for field, text in fields for quote in quotes_in(text)]
    if access is None:
        access = access_quotes(entry)
    found.extend((field, check.quote) for field, check in access.items())
    if entry.api and entry.api.exact_routing_header:
        found.append(("api.exact_routing_header", entry.api.exact_routing_header))
    # Quoted by construction, whatever its length: the page prints it in quotes.
    if entry.data_use:
        found.append(("data_use.quote", entry.data_use.quote))
    if entry.remaining_free:
        found.append(("remaining_free.quote", entry.remaining_free.quote))
    # The words a keyed lane's Codex profile rests on (see models.CodexRoute).
    if entry.api and (route := entry.api.codex):
        if route.quote:
            found.append(("api.codex.quote", route.quote))
        if route.context_window_quote:
            found.append(("api.codex.context_window_quote", route.context_window_quote))
    if lane := entry.api or entry.client_lane:
        field = "api" if entry.api else "client_lane"
        found.extend((f"{field}.model_bindings.{mid}.quote", b.quote)
                     for mid,b in lane.model_bindings.items() if mid in lane.model_ids)
        if entry.api:
            found.extend((f"api.opencode_output_sources.{mid}.{name}", quote)
                         for mid, s in entry.api.opencode_output_sources.items() if mid in lane.model_ids
                         for name, quote in s.evidence.items())
    if entry.page_catalog:
        from .page_catalog import catalog_quotes
        found.extend(catalog_quotes(entry.page_catalog))
    quotas = list(active_quotas(entry))
    found.extend((f"quotas[{i}].quote", q.quote) for i, q in quotas)
    found.extend((f"quotas[{i}].period_quote", q.period_quote) for i, q in quotas if q.period_quote)
    found.extend((f"quotas[{i}].reset", q.reset) for i, q in quotas if q.reset)
    found.extend((f"quotas[{i}].condition_quote", q.condition_quote)
                 for i, q in quotas if q.condition_quote)
    found.extend((f"probe.model_exclusions[{i}].quote", e.quote)
                 for i, e in enumerate(entry.probe.model_exclusions))
    if entry.api:
        found.extend((f"api.free_routers.{mid}.quote", router.quote)
                     for mid, router in entry.api.free_routers.items() if mid in entry.api.model_ids)
    return found


def row_quote_source(entry: Entry, field: str, *, access: dict[str, AccessQuote] | None = None) -> str | None:
    if access is None:
        access = access_quotes(entry)
    if field in access:
        return access[field].source
    if field == 'data_use.quote' and entry.data_use:
        return entry.data_use.url
    if field in ('api.codex.quote', 'api.codex.context_window_quote') and entry.api and entry.api.codex:
        return entry.api.codex.source
    if field.startswith('api.free_routers.') and field.endswith('.quote'):
        return entry.probe.endpoint
    if (match := re.fullmatch(r"api\.opencode_output_sources\.(.+)\.(?:alias_)?quote", field)) and entry.api:
        return entry.api.opencode_output_sources[match[1]].source
    if field == "remaining_free.quote" and entry.remaining_free:
        return entry.remaining_free.source
    if match := re.fullmatch(r"probe\.model_exclusions\[(\d+)\]\.quote", field):
        return entry.probe.model_exclusions[int(match[1])].source
    if (match := re.fullmatch(r"(?:api|client_lane)\.model_bindings\.(.+)\.quote", field)) and (lane := entry.api or entry.client_lane):
        return lane.model_bindings[match[1]].source
    if match := re.fullmatch(r"quotas\[(\d+)\]\.(?:quote|reset|condition_quote|period_quote)", field):
        return entry.quotas[int(match[1])].source
    if entry.page_catalog and (match := re.fullmatch(r'page_catalog\.conditions\.(.+)\.quote',field)):
        return entry.page_catalog.conditions[match[1]].source or entry.page_catalog.source
    if entry.page_catalog and (match := re.fullmatch(r'page_catalog\.budgets\[(\d+)\]\.amount_quote', field)):
        return entry.page_catalog.budgets[int(match[1])].amount_source
    return entry.page_catalog.source if entry.page_catalog and field.startswith("page_catalog.") else None


def _model_card_changes(entry: Entry, bodies: dict[str, str]) -> list[str]:
    cards = entry.probe.model_cards
    if not cards:
        return []
    notes = []
    for mid, url in entry.card_sources.items():
        try:
            card = json.loads(bodies.get(url, ""), object_pairs_hook=unique_object)
        except (ValueError, RecursionError):
            notes.append(f"model card {mid}: source could not be checked")
            continue
        fields = {cards.id_path: mid, **cards.requires}
        if cards.until_path:
            access = entry.api.model_access.get(mid)
            fields[cards.until_path] = access.ends_at if access else None
        for path, expected in fields.items():
            # A missing field is not an explicit null. Timezone offsets
            # can differ when the card still names the same instant.
            value = json_field(card, path, missing=...)
            if path == cards.until_path and isinstance(value, str):
                try:
                    value = datetime.fromisoformat(value)
                except ValueError:
                    pass
            if type(value) is not type(expected) or value != expected:
                notes.append(f"model card {mid}: changed or missing {path}")
                break
    return notes


def model_binding_changes(entry: Entry, bodies: dict[str, str]) -> list[str]:
    """Check a bound route's identity text and optional model-card link."""
    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.hrefs = []

        def handle_starttag(self, tag, attrs):
            if tag == 'a' and (href := dict(attrs).get('href')):
                self.hrefs.append(href)

    notes = _model_card_changes(entry, bodies)
    if entry.api:
        # A dedicated removal list must match in both directions. Check whole
        # identifiers, preserving punctuation and case even for dated snapshots.
        lists = {}
        for mid, access in entry.api.model_access.items():
            if access.prior_grant_list and mid in entry.api.model_ids:
                lists.setdefault(access.source, set()).add(mid)
        for source, expected in lists.items():
            listed = visible_words(bodies.get(source, "")).intersection(entry.api.model_ids)
            if changed := listed ^ expected:
                notes.append("api.model_access.prior_grant_list: changed or unreadable: " + ", ".join(sorted(changed)))
    lane = entry.api or entry.client_lane
    for mid, binding in lane.model_bindings.items() if lane else []:
        if mid not in lane.model_ids:
            continue
        body = bodies.get(binding.source)
        if body is None:
            notes.append(f"model binding {mid}: source could not be checked")
            continue
        if binding.read == "catalog":
            from .prober import _catalog_items, _model_id
            lane_key = entry.probe.lane if binding.source == entry.probe.model_catalog else None
            items = _catalog_items(httpx.Response(200, text=body), lane_key) or []
            models = [m for m in items if _model_id(m) == mid]
            values = [str(models[0].get(key) or '') for key in ('name', 'model_name', 'description', 'desc')] if len(models) == 1 else []
            if not any(flatten(binding.quote) in flatten(value) for value in values):
                notes.append(f"model binding {mid}: identity quote missing, changed or ambiguous in this catalog row")
        elif flatten(binding.quote) not in page_texts(body)[0]:
            notes.append(f"model binding {mid}: identity quote no longer on its source")
        if binding.target:
            links = Links()
            links.feed(body)
            if binding.target not in {urljoin(binding.source,href) for href in links.hrefs}:
                notes.append(f"model binding {mid}: model-card target no longer linked")
    if entry.api:
        from .prober import _catalog_items, _model_id, _is_free, _is_withdrawn
        pools = {}
        for mid, router in entry.api.free_routers.items():
            if mid not in entry.api.model_ids:
                continue
            if router.source not in pools:
                body = bodies.get(router.source)
                pools[router.source] = _catalog_items(httpx.Response(200, text=body)) if body is not None else None
            items = pools[router.source]
            if items is None or not any(_is_free(item) and not _is_withdrawn(item) for item in items):
                notes.append(f"free router {mid}: upstream free pool could not be established")
        for model in entry.models:
            if not model.router:
                continue
            source = entry.api.free_routers[model.router.id].source
            items = pools.get(source)
            if items is None:
                notes.append(f"routed model {model.family}: upstream catalog could not be checked")
                continue
            matches = [item for item in items if _model_id(item) == model.router.model_id]
            if len(matches) != 1 or not _is_free(matches[0]) or _is_withdrawn(matches[0]):
                notes.append(f"routed model {model.family}: upstream member missing, paid, unavailable or ambiguous")
    return notes


def quote_found(quote: str, pages: list[str]) -> bool:
    """Check a complete quote as written or the substantial parts of an excerpt."""
    fragments = [flatten(part).strip(" ,;:.") for part in _ELLIPSIS.split(quote)]
    if len(fragments) > 1:
        fragments = [part for part in fragments if words(part) >= MIN_WORDS]
    return bool(fragments) and all(part and any(contains_phrase(page, part) for page in pages) for part in fragments)


def remaining_free_finding(offer: RemainingFree, body: str | None) -> str | None:
    if body is None:
        return "remaining free offer: source could not be checked"
    rendered = [rendered_text(body)]
    if dead := dead_marker_hit(rendered[0]):
        return f'remaining free offer: source says "{dead}"'
    if not quote_found(offer.quote, rendered):
        return "remaining free offer: eligibility quote no longer on its source"
    return None


def model_exclusion_changes(entry: Entry, bodies: dict[str, str]) -> list[str]:
    notes = []
    for excluded in entry.probe.model_exclusions:
        body = bodies.get(excluded.source)
        if body is None:
            notes.append("model table: exclusion source could not be checked: " + excluded.name)
        elif not quote_found(excluded.quote, page_texts(body)):
            notes.append("model table: exclusion reason no longer evidenced: " + excluded.name)
    return notes


def row_urls(entry: Entry, page: str | None = None, *, historical_quotas: bool = False) -> list[str]:
    """The row's sources, its probe's page — `page` where the probe follows an
    index to it, the endpoint otherwise — its catalog, the page its word on
    training is quoted from and the page that sets Codex up on its lane."""
    urls = [*entry.primary_sources, page or entry.probe.endpoint]
    if model_source := entry.probe.model_inventory_source:
        urls.append(model_source)
    if entry.api:
        urls.extend(router.source for mid, router in entry.api.free_routers.items() if mid in entry.api.model_ids)
    if entry.archive_review:
        urls.extend(entry.archive_review.sources)
    quotas = entry.quotas if historical_quotas else (q for _, q in active_quotas(entry))
    urls.extend(q.source for q in quotas)
    urls.extend(a.source for a in current_accesses(entry).values())
    if entry.border and entry.border.read not in ('none', 'dns'):
        urls.append(entry.border.source)
    urls.extend(e.source for e in entry.probe.model_exclusions)
    from .client_limits import limit_sources
    urls.extend(limit_sources(entry))
    urls.extend(url for url in (entry.probe.catalog, entry.probe.free_list) if url)
    if entry.data_use:
        urls.append(entry.data_use.url)
    if entry.api and entry.api.codex and entry.api.codex.source:
        urls.append(entry.api.codex.source)
    if entry.remaining_free:
        urls.append(entry.remaining_free.source)
    if lane := entry.api or entry.client_lane:
        urls.extend(b.source for mid,b in lane.model_bindings.items() if mid in lane.model_ids)
    if entry.page_catalog:
        from .page_catalog import catalog_sources
        urls.append(entry.page_catalog.source)
        urls.extend(catalog_sources(entry.page_catalog))
        urls.extend(m.first_free.source for m in entry.page_catalog.models if m.first_free)
    return list(dict.fromkeys(urls))


def catalog_urls(entry: Entry) -> set[str]:
    """Known JSON/API reads remain on their original HTTP transport."""
    catalog = entry.probe.model_catalog
    urls = {catalog} if catalog else set()
    if entry.probe.free_list:
        urls.add(entry.probe.free_list)
    if entry.api:
        urls.update(router.source for mid, router in entry.api.free_routers.items() if mid in entry.api.model_ids)
    if lane := entry.api or entry.client_lane:
        urls.update(b.source for b in lane.model_bindings.values() if b.read == "catalog")
    if entry.probe.follow is not None:
        urls.add(entry.probe.endpoint)
    urls.update(q.source for _, q in active_quotas(entry) if q.is_catalog or q.follow is not None)
    return urls


async def fetch_pages(client: httpx.AsyncClient, urls: list[str],
                      by_url: dict[str, SourceDocument] | None = None, *, catalogs: set[str] | None = None,
                      reads: dict[tuple[str, bool], SourceDocument | str] | None = None
                      ) -> tuple[list[str], list[str]]:
    """The flattened rendered text and raw body of every url that answered, and
    a line for each that did not — a quote is only as checked as its sources."""
    sem = asyncio.Semaphore(CONCURRENCY)
    catalogs = set() if catalogs is None else catalogs
    reads = {} if reads is None else reads

    async def read(url: str, page: bool) -> SourceDocument | str:
        async with sem:
            try:
                resp = await client.get(url, timeout=TIMEOUT, follow_redirects=True)
                if page:
                    resp = await recover_page(client, resp)
            except httpx.HTTPError as exc:
                return f"{url}: {type(exc).__name__}"
        if not page_response_ok(resp):
            return f"{url}: HTTP {resp.status_code}"
        return SourceDocument(resp.text)

    async def one(url: str) -> tuple[str, SourceDocument | str]:
        key = (url, url not in catalogs)
        if key not in reads:
            reads[key] = await read(*key)
        return url, reads[key]

    pages: list[str] = []
    unread: list[str] = []
    for url, got in await asyncio.gather(*(one(url) for url in dict.fromkeys(urls))):
        if isinstance(got, str):
            unread.append(got)
        else:
            pages.extend(got.texts)
            if by_url is not None:
                by_url[url] = got
    return pages, unread


def unresolved_documents(entry: Entry, page: str | None) -> set[str]:
    urls = {q.source for _, q in active_quotas(entry) if q.follow}
    if page is None:
        urls.add(entry.probe.endpoint)
    return urls


def checked_quotes(entry: Entry, by_url: dict[str, SourceDocument], incomplete: bool):
    pages = [text for doc in by_url.values() for text in doc.texts]
    scalars = {f'quotas[{i}].quote': q for i, q in active_quotas(entry) if q.script_scalar}
    access = access_quotes(entry)
    for field, quote in row_quotes(entry, access=access):
        source = row_quote_source(entry, field, access=access)
        document = by_url.get(source) if source else None
        if source and document is None:
            yield field, quote, False, True
            continue
        if quota := scalars.get(field):
            yield field, quote, document.script_matches(quota), False
            continue
        texts = document.texts if document else pages
        if field == 'remaining_free.quote' or field in access:
            texts = texts[:1]
        found = quote_found(quote, texts)
        yield field, quote, found, False if source else incomplete


def live_rows(entries: list[Entry], today: date) -> list[Entry]:
    """The rows whose quotes are read: an archived row's pages are the ones that
    ended, and its quotes are history. A shutdown still to come archives
    nothing yet."""
    return [e for e in entries if not is_archived(e, today)]


async def check_entries(entries: list[Entry], client: httpx.AsyncClient,
                        today: date | None = None
                        ) -> tuple[list[Missing], dict[str, list[str]]]:
    missing: list[Missing] = []
    unread: dict[str, list[str]] = {}
    indices = {}
    # Use the same evidence, including refusals, for rows sharing a source
    # under the same transport. A later run makes fresh reads.
    reads: dict[tuple[str, bool], SourceDocument | str] = {}
    for entry in live_rows(entries, today or utc_today()):
        if not row_quotes(entry):
            continue
        await read_indices(client, source_index_urls(entry), indices=indices)
        entry = resolved_quota_entry(entry, indices)
        page = probe_document(entry.probe, indices)
        unresolved = unresolved_documents(entry, page)
        urls = row_urls(entry, page)
        by_url = {u: SourceDocument(indices[u].text) for u in urls if u in indices
                  and indices[u] is not None and u not in unresolved}
        _, failed = await fetch_pages(client, [u for u in urls if u not in indices],
                                      by_url, catalogs=catalog_urls(entry), reads=reads)
        failed.extend(f"{u}: current document unavailable" for u in sorted(
            unresolved | {u for u in urls if u in indices and indices[u] is None}))
        if failed:
            unread[entry.id] = failed
        for field, quote, found, unavailable in checked_quotes(entry, by_url, bool(failed)):
            if not found:
                missing.append(Missing(entry.id, field, quote, unverified=unavailable))
    return missing, unread


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def summary(missing: list[Missing], quotes: int, rows: int) -> str:
    """The line a pass ends on: how much it read and what it did not find."""
    confirmed = sum(not m.unverified for m in missing)
    unverified = len(missing) - confirmed
    return (f"checked {_count(quotes, 'quote')} in {_count(rows, 'row')} — {confirmed} not found on "
            f"the rows' own sources"
            + (f", {unverified} unverified because a source did not answer" if unverified else ""))


def markdown(missing: list[Missing], unread: dict[str, list[str]], quotes: int, rows: int) -> str:
    """The pass as the scheduled run prints it in its summary, beside the models
    owed a family: each quote gone from its row's pages, each one no page that
    answered carries while another did not answer, each source that did not
    answer — a list of rows to read again, not a verdict on any of them."""
    lines = ["## Quotes no longer on their pages", ""]
    gone = [m for m in missing if not m.unverified]
    unsure = [m for m in missing if m.unverified]
    if not missing and not unread:
        lines += ["Every quoted phrase is on its row's own pages.", ""]
    if gone:
        lines += ["**Not on its sources** — read the vendor's page again, then quote its words as "
                  "they stand or point `source_urls` at the page that has them:", ""]
        lines += [f'- {m.entry_id} {m.field}: "{m.quote}"' for m in gone]
        lines.append("")
    if unsure:
        lines += ["**Unverified** — not on the sources that answered, while another did not:", ""]
        lines += [f'- {m.entry_id} {m.field}: "{m.quote}"' for m in unsure]
        lines.append("")
    if unread:
        lines += ["**Sources not read:**", ""]
        lines += [f"- {entry_id}: {line}" for entry_id, failed in unread.items() for line in failed]
        lines.append("")
    lines.append(summary(missing, quotes, rows))
    return "\n".join(lines) + "\n"


async def _amain(registry: Path, ids: list[str], report: bool = False) -> int:
    entries = load_registry(registry)
    if ids:
        entries = [e for e in entries if e.id in ids]
    today = utc_today()
    with page_evidence(Path("failures/page-reads")):
        async with httpx.AsyncClient(headers=UA) as client:
            missing, unread = await check_entries(entries, client, today)
    read = live_rows(entries, today)
    quotes = sum(len(row_quotes(e)) for e in read)
    if report:
        # A report, not a check: the run that prints it carries on to commit
        # what it verified, and the rows it names are read again by a person.
        print(markdown(missing, unread, quotes, len(read)), end="")
        return 0
    for entry_id, lines in unread.items():
        for line in lines:
            print(f"  {entry_id}: source not read — {line}")
    for m in missing:
        if m.unverified:
            print(f"  {m.entry_id} {m.field}: unverified — not on the sources that answered, and "
                  f"{'; '.join(unread[m.entry_id])} — \"{m.quote}\"")
        else:
            print(f"  {m.entry_id} {m.field}: not on its sources — \"{m.quote}\"")
    print(summary(missing, quotes, len(read)))
    # A refused read is a reason to read again, not a quote to rewrite.
    return sum(not m.unverified for m in missing)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--registry", type=Path, default=Path("registry.yaml"))
    parser.add_argument("ids", nargs="*", help="only these rows")
    parser.add_argument("--report", action="store_true",
                        help="print the pass as markdown for a run summary, and exit 0")
    args = parser.parse_args()
    sys.exit(1 if asyncio.run(_amain(args.registry, args.ids, args.report)) else 0)
