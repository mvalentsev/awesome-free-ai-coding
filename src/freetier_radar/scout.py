from __future__ import annotations

import argparse
import json
import os
import re
import time
import traceback
from collections.abc import Mapping
from functools import partial
from datetime import date
from pathlib import Path
from typing import Callable

import httpx
import yaml

from .discovery import Evidence, fetch_page_texts, format_evidence, gather_evidence
from .models import (utc_today, ANCHOR_PHRASE_WORDS, SOURCE_RECHECK_DAYS, WATCH_RECHECK_DAYS,
                     FreePart, ProbeType, Entry, Source, Watched, announcement_date, prose_names,
                     domain_of, is_anchor, is_archived, is_blocked, is_covered, is_source_current,
                     is_watch_current, known_domains, load_blocklist, load_dismissed,
                     load_registry, load_sources, load_watchlist, save_registry, site_of,
                     probe_frequency, watch_match)
from .prober import (TIMEOUT, UA, ProbeStatus, border_changes, challenge_marker_hit, check_content, family_named,
                     for_a_human, join_free_list_sync, page_response_ok, probe_page_url_sync,
                     model_inventory_findings, retry_after_seconds)
from .page_reader import recover_page_sync
from .quotas import SourceDocument, active_quotas, quota_changes, quota_review_changes, resolved_quota_entry
from .quotes import (access_quote_changes, access_quotes, catalog_urls, flatten, model_exclusion_changes,
                     remaining_free_finding, row_urls)
from .validate import live_entry_problems
from .words import clip, number

EDITABLE = {"offering", "limits", "card_required", "probe", "models"}

# How much of a watchlist reason to quote when a proposal is turned away, "…"
# included. The PR body lists rejections on one line each; the full reason runs
# to a paragraph.
WATCH_REASON_IN_PR = 120
MAX_NEW_PROPOSALS = 8

DISCOVERY_QUERIES = [
    "free tier LLM API for developers",
    "free LLM API no credit card",
    "AI coding agent free plan",
    "free frontier model API access",
    "new LLM inference provider free tier",
]

FALLBACK_OPENROUTER_MODEL = "deepseek/deepseek-chat-v3-0324:free"
PREFERRED_MODEL_HINTS = ("deepseek", "qwen", "gpt-oss", "glm", "llama")

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
# Anonymous, keyless OpenAI-compatible endpoint (rate-limited) — last-resort
# backend so the scout keeps working with zero configured secrets.
OVH_BASE_URL = "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1"
OVH_PREFERRED_HINTS = ("gpt-oss", "qwen3")
RETRY_429_ATTEMPTS = 3
RETRY_429_SLEEP = 20.0

# Read timeout per backend call. The discovery prompt runs to ~20k tokens, and a
# reasoning model can spend minutes on it (the slowest measured answer took
# 202s); the run is twice a week, so waiting is cheap.
LLM_READ_TIMEOUT = 300.0

# Wall-clock ceiling for one backend call, which the read timeout is not — see
# `LLMClient._post`. It sits well above the slowest measured answer.
LLM_CALL_DEADLINE = 420.0

# Wall-clock budget for the whole scout run: four LLM phases over a five-backend
# chain could otherwise run for hours, and the scout is the optional half of the
# run, so a phase out of time is skipped. Overridable via SCOUT_DEADLINE_SECONDS.
SCOUT_DEADLINE_SECONDS = 1800.0

# The share of what is left of that budget the evidence phase may spend before
# the first LLM call (see `Deadline.share`). A working keyless run gathers its
# evidence in ~20s, so the cap only ever fires on a hang.
EVIDENCE_BUDGET_FRACTION = 0.25

# Listing a backend's models is a small GET and must not inherit the long read
# timeout meant for generation.
MODELS_LIST_TIMEOUT = 30.0

# The statuses read as "this model is not served here" from an OpenAI-compatible
# endpoint. See `LLMClient._chat_any`.
BAD_MODEL_STATUS = (400, 404)

# How much of a refusal's body is read, and how much of the vendor's sentence
# reaches the log. A refusal is a short JSON error; the cap is for the backend
# that answers a status with a whole HTML page.
REFUSAL_BODY_LIMIT = 4096
REFUSAL_REASON_CHARS = 200

# Retirement sweep: one page per live entry, trimmed so the prompt stays small.
# A quote shorter than this is too weak to verify against a page.
RETIREMENT_PAGE_CHARS = 2500
MIN_QUOTE_CHARS = 25

# Only pages carrying one of these reach the LLM: every live page would cost tens
# of thousands of tokens for a question that is almost always "no", and could
# exceed a backend's context. The words are broad on purpose: a false positive
# costs a few hundred tokens, a miss costs a retirement.
RETIREMENT_SIGNALS = (
    "retir", "sunset", "discontinu", "deprecat", "shut down", "shutting down",
    "shutdown", "will end", "has ended", "end of life", "no longer available",
    "no longer be available", "no longer offer", "winding down", "last day",
)

SYSTEM_RULES = (
    "You update a registry of LEGAL free LLM coding resources. "
    "Output ONLY a yaml code block, no prose. Never invent URLs or limits: "
    "use only facts from the provided page texts. If unsure, output an empty list."
)

FIX_PROMPT = SYSTEM_RULES + """
TASK: FIX-FAILED probes. For each flagged entry, using its failure detail and
official page text below, propose corrected values (e.g. a working probe endpoint,
updated limits). Allowed keys per update: id (unchanged), offering, limits,
card_required, probe, models. An offering says what the offer is; on an entry of
free_part: models it names no model, since the models list does.
A "stale-models" failure means the probe passed and the offer is alive, but the
entry's model list is in doubt — every family listed for it was marked
superseded, the page no longer names a family the entry lists, or the catalog
no longer serves one of its families free while it still serves another. The
failure detail says which. Leave the probe alone. Only replace an existing
family when its reviewed superseded_by field names the exact replacement and
the current source supports it. Other suspected withdrawals go to the reviewer
to check across every free access mode. New family proposals need an explicit
free offer. Where the probe type is api-models the page text is the catalog;
the proposed family needs an ID matching the entry's free marker and the
catalog's own free flag or zero price where it publishes one.
A failure detail can carry more after " | " about api.model_ids or
client_lane.model_ids, free ids the catalog, its free list or its lane names, the
keyless lane, the Anthropic or Codex route, the public key, the data-use sentence or
the border — that half is addressed to a human and is not yours to repair: `api` and `client_lane` are not keys you may
write, and an exact id copied out of a catalog is not something to reproduce
from memory. Read it as evidence about which way the lane
moved, and answer only with the keys you are allowed.
A corrected page-keywords probe needs at least one keyword that dies with the
offer — a quota or price figure, a model id, or a sentence of {anchor_phrase_words} or more words
quoted verbatim from the page below — and it must be in what the page renders:
keywords are matched with script and style tags stripped out, so a string that
lives only in a state blob or an OpenAPI enum passes every run and proves
nothing. Words like "free", "hobby", "free quota" or "no credit card required"
are rejected for the same reason: they outlive the offer.
To replace only the visible keywords on an existing page-keywords probe, return
`probe: {{keywords: [...]}}` with the full list of still-applicable and corrected
keywords. To change the endpoint, type or other fields, return the complete
probe including every setting that still applies. Preserve the existing Free
model clauses and eligibility table settings. Leave a changed eligibility
clause for human review.
Output only the keys you are actually changing — never a null value, and skip an
entry entirely when you have nothing to correct for it.
Output format:
updates:
  - id: <existing id>
    <changed keys only>
FLAGGED ENTRIES, FAILURE DETAILS AND PAGE TEXTS:
{context}
"""

DISCOVER_PROMPT = SYSTEM_RULES + """
TASK: DISCOVER-NEW legal free coding tools / free-tier LLM APIs / no-card trials.
Existing ids (do not repeat): {existing}
Domains already covered (do not repeat): {domains}
Blocklisted domains (never propose): {blocked}
Checked recently and found to have no reachable free tier — propose one of these
ONLY if the evidence below shows the specific change named after "reopen if":
{watched}
Use ONLY the evidence below (search hits, fetched pages, curated feed excerpts).
Propose an entry ONLY when the evidence explicitly supports its free offering,
and set source_urls to the evidence URLs you used. Official vendor pages only —
no reverse proxies, key-sharing or scraped gateways. Every entry must be
directly usable by a developer in coding tools: either an HTTP API endpoint
(OpenAI-compatible or similar) that plugs into coding agents (opencode, Claude
Code, Codex CLI), or a coding agent/IDE/CLI itself with free included model
usage or credits. Browser-only SDKs, consumer-only apps, and BYOK-only tools
without any bundled free model usage do not qualify. The probe
endpoint must be a server-rendered page containing the keywords, or a public
JSON models API. Prefer the JSON models API whenever the vendor exposes one
without a key. At least one keyword must anchor on something that disappears
together with the offer, in one of these three shapes:
  - a figure: a quota, a price or a grant — "$0.10, subject to change",
    "anonymous users get one request every 15 seconds";
  - an id: the free model's id as the page prints it — "mistral-medium",
    "qwen/qwen3.8-27b";
  - a sentence of {anchor_phrase_words} or more words quoted verbatim from the page and specific
    to this offer — "free models through kilo gateway".
Keywords are matched against what the page renders, with its script and style
tags removed (JSON-LD excepted). A string that occurs only inside a state blob,
an OpenAPI enum, a response sample or an i18n bundle goes on matching long after
the offer it names is gone, so it anchors nothing and the proposal fails
verification.
Anything else is rejected outright, including "free", "hobby", "free quota",
"monthly credits", "no signup" and "no credit card required": those sit on a
vendor page for months after the free tier is withdrawn, so a probe built out of
them verifies nothing but that the page still loads. Copy keywords verbatim from
the evidence — a keyword that is not literally on the page fails immediately.
On a gateway that publishes per-model prices, also set require_zero_price: true,
so that an id kept in the catalog after it starts costing money fails the probe.
For border.source, use a first-party URL from a PAGE excerpt below that describes
access to this offer. Use exactly one of served (the vendor's allow-list) or
left_out (the countries the vendor excludes), with uppercase ISO country codes.
Use left_out: [] only if that source names no restricted countries. If the
available page does not establish access to this offer, leave the entry for review.
Output format:
new_entries:
  - id: <slug>
    name: ...
    category: agent-cli | api-free-tier | trial | aggregator
    url: <official site>
    source_urls: [...]
    border: {{source: <exact PAGE url>, left_out: []}}
    card_required: false
    offering: ...          # what the offer is — the product, how it is reached, what it
                           #   asks; with free_part: models it names no model: models does
    limits: ...
    free_part: models | sum | unnamed
                           # models: the vendor names the models its free part serves — a
                           #   free lane, a zero price, a free quota per model, a free tier or
                           #   trial that names them, caps counted alike on every model;
                           # sum: only an amount spent across the catalog — a signup credit,
                           #   a grant of tokens every model draws on, an allowance at each
                           #   model's own price — so no model is free by itself;
                           # unnamed: the vendor does not say which models the free part reaches
    models:                # ONLY with free_part: models, and ONLY models actually usable for
                           # free on the free tier/plan, never the vendor's paid catalog; omit
                           # when the evidence is silent
      - {{family: <substring of the vendor's API model ids, the most specific one>}}
                           # no tier: tiers are measured on Artificial Analysis, never proposed
    probe: {{type: page-keywords, endpoint: <official url>,
             keywords: ["<free model id / quota figure / price row>", "free"]}}
           # or, when a keyless models API exists:
           {{type: api-models, endpoint: <https://.../v1/models>, free_marker: '',
             require_zero_price: true}}   # true whenever the API publishes prices
Max {max_new_proposals}. Empty list if the evidence shows nothing new.
EVIDENCE:
{evidence}
"""

RETIREMENT_PROMPT = SYSTEM_RULES + """
TASK: FIND-RETIREMENTS. Below are live entries and the current text of their
official pages. Report an entry ONLY when its own page announces that the free
offering is ending or has already ended, and gives a date. A price change, a
paid plan, a deprecated model, a regional restriction or a retired unrelated
product is NOT a whole-offer retirement. Preserve geographic and plan scope.
Copy the announcing sentence verbatim, including its explicit calendar date.
Propose only a sentence with one unambiguous date, including the year.
Output format:
retire:
  - id: <existing id>
    quote: <verbatim sentence from the page text below>
Empty list if no page announces one.
ENTRIES AND PAGE TEXTS:
{context}
"""

GENERATIONS_PROMPT = SYSTEM_RULES + """
TASK: MODEL-GENERATIONS. These model families are currently listed: {families}
Mark families that have a clearly newer generation from the same vendor.
A newer generation must be a DIFFERENT family: never mark a family as
superseded by a model or variant of that same family (e.g. nemotron is
not superseded by nemotron-3-ultra). When unsure, do not mark.
Output format:
supersede:
  - family: <old family>
    superseded_by: <newer family>
Empty list if nothing is clearly superseded.
"""

PR_BODY_TEMPLATE = """## Scout proposals

Discovery sources used: {providers}
Curated feeds that need a look: {feed_warnings}
Backend chain: {backend}
Pinned scout models this registry does not list under that base url: {unlisted_pins}

Updated entries: {updates}
New entries (probe-verified): {new}
Rejected candidates: {rejected}
Flagged by the probe and still unfixed — these need a human: {unfixed}
Retirements announced by the vendor: {retired}
Phases skipped (out of wall-clock budget): {skipped}
Phases that asked and got nothing — every backend in the chain failed: {llm_outages}

Generation bumps suggested — **not applied**, edit registry.yaml yourself if a
free tier really moved on: {supersede}
Already dismissed in dismissed.yaml, not proposed again: {suppressed}
Ruled out by the scout itself — a model of the same family, a family the row
already lists, one the row's own probe page or catalog does not name, or a bump
that would hide a family the row still serves: {supersede_filtered}

Watchlist verdicts due for a re-check (older than {recheck_days} days, and no
longer suppressing anything): {stale_watch}

Lists declined as feeds and due for a re-read (older than {source_days} days):
{stale_sources}

_Proposed by the web-evidence scout — review before merging. After the merge the probes re-verify it {schedule}._
"""


class DeadlineExceeded(RuntimeError):
    """A backend held the call open past the run's wall-clock budget."""


class Deadline:
    """The run's remaining wall-clock time, shared by every phase and every call.

    One budget rather than a per-phase allowance: discovery runs before
    repairs and optional sweeps, so a slow first
    phase eats into the last one, not into the job.
    """

    def __init__(self, seconds: float, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._end = clock() + seconds

    def remaining(self) -> float:
        return self._end - self._clock()

    def expired(self) -> bool:
        return self.remaining() <= 0

    def share(self, fraction: float) -> "Deadline":
        """A sub-budget for a phase that must not be able to spend the run.

        Taken from what is left, so it can never outlive the run. The exception
        to the one-budget rule: the phases ordered by value are the LLM ones,
        and a phase that only feeds them, like evidence gathering, must not be
        able to starve them.
        """
        return Deadline(self.remaining() * fraction, self._clock)


def _model_candidates(pinned: str | None, published: list[str]) -> list[str]:
    """The pinned model first, then the ids the registry publishes for that
    endpoint, deduplicated with the order kept. A pin is a deliberate choice and
    outranks the list; the list is what the pin falls back to once the vendor
    retires it."""
    return list(dict.fromkeys(m for m in ([pinned] if pinned else []) + list(published) if m))


def published_model_ids(entries: list[Entry], today: date | None = None) -> dict[str, list[str]]:
    """Collect the published API IDs of offers that are live on the review day."""
    today = today or utc_today()
    pools: dict[str, list[str]] = {}
    for entry in entries:
        if is_archived(entry, today) or entry.api is None or not entry.api.base_url:
            continue
        pools.setdefault(entry.api.base_url.rstrip("/"), []).extend(entry.api.model_ids)
    return pools


class NoCompletion(RuntimeError):
    """An HTTP 200 whose body carries no choices — a gateway reporting an
    upstream failure inside a success status, the way Kilo's does for an
    overloaded model. The message is the vendor's own sentence."""


def refusal_reason(body: bytes) -> str:
    """What a refused call's body says, on one line: the `error.message` of an
    OpenAI-style error, a bare `error` or `message` string, or the text itself.
    An HTML page says nothing a log line can use, so it reads as no reason."""
    text = body.decode("utf-8", "replace").strip()
    if not text or text.startswith("<"):
        return ""
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    message: object = text
    if isinstance(data, dict):
        error = data.get("error")
        if isinstance(error, dict) and isinstance(error.get("message"), str):
            message = error["message"]
        elif isinstance(error, str):
            message = error
        elif isinstance(data.get("message"), str):
            message = data["message"]
    return " ".join(str(message).split())[:REFUSAL_REASON_CHARS]


class LLMClient:
    """Ordered backend chain, first success wins:

    1. custom OpenAI-compatible endpoint (SCOUT_BASE_URL / SCOUT_MODEL /
       optional SCOUT_API_KEY) — point it at NVIDIA NIM, Groq, Cerebras, ...
    2. a second endpoint of the same kind (SCOUT_FALLBACK_BASE_URL /
       SCOUT_FALLBACK_MODEL / SCOUT_FALLBACK_API_KEY)
    3. Gemini API                 (GEMINI_API_KEY)
    4. OpenRouter :free models    (OPENROUTER_API_KEY, model picked live)
    5. anonymous OVH AI Endpoints (no key at all)

    A custom backend's model is a repository variable, outside the registry and
    outside review, so it can name an id the vendor has retired or stopped
    serving free. `models_by_base_url` hands each custom backend the model_ids
    of the registry rows that publish its base url: the configured model is
    tried first, as a pin, and the ids the registry certifies as free stand
    behind it.
    """

    def __init__(self, gemini_key: str | None = None, openrouter_key: str | None = None,
                 openrouter_model: str | None = None,
                 # Google keeps the 2.5 models for keys that already used them;
                 # its changelog: "For any new projects, use our latest models:
                 # 3.5 Flash-Lite or 3.8 Flash".
                 gemini_model: str = "gemini-3.8-flash",
                 custom_base_url: str | None = None, custom_model: str | None = None,
                 custom_key: str | None = None,
                 fallback_base_url: str | None = None, fallback_model: str | None = None,
                 fallback_key: str | None = None,
                 models_by_base_url: dict[str, list[str]] | None = None,
                 http: httpx.Client | None = None,
                 deadline: Deadline | None = None,
                 call_deadline: float = LLM_CALL_DEADLINE,
                 force: str | None = None,
                 clock: Callable[[], float] = time.monotonic):
        self._gemini_key = gemini_key
        self._or_key = openrouter_key
        self._or_model = openrouter_model
        self._gemini_model = gemini_model
        # Both are plain OpenAI-compatible endpoints; an entry is used only when
        # it has a url and at least one model to try, so a half-configured spare
        # stays out.
        pools = models_by_base_url or {}
        self.unlisted_pins: list[str] = []
        self._customs: list[tuple[str, str, list[str], str | None]] = []
        for name, url, model, key in (
            ("custom", custom_base_url, custom_model, custom_key),
            ("custom-fallback", fallback_base_url, fallback_model, fallback_key),
        ):
            if not url:
                continue
            base = url.rstrip("/")
            published = pools.get(base, [])
            candidates = _model_candidates(model, published)
            if candidates:
                self._customs.append((name, base, candidates, key))
            # A pin the registry does not list for its endpoint goes to the PR
            # body: either the variable or the row's ids are wrong, and only a
            # human can tell which. An endpoint the registry does not describe
            # at all claims nothing.
            if model and published and model not in published:
                self.unlisted_pins.append(f"{name}: {model} on {base}")
        # (base url, model) pairs the endpoint has disowned during this run.
        self._dead_models: set[tuple[str, str]] = set()
        self._retry_after: dict[str, float] = {}
        self._payment_refusals: dict[str, str] = {}
        self._ovh_model: str | None = None
        self.answered_by: str | None = None
        self.answered_model: str | None = None
        self._deadline = deadline
        self._call_deadline = call_deadline
        self._clock = clock
        # A dispatch that picks no backend sends "auto", a scheduled run (no
        # inputs) an empty string; both mean the usual chain, so the workflow
        # needs no conditional around the input.
        forced = (force or "").strip().lower()
        self._force = None if forced in ("", "auto") else forced
        self._http = http or httpx.Client(
            timeout=httpx.Timeout(LLM_READ_TIMEOUT, connect=15.0))

    def _backends(self) -> list[tuple[str, Callable[[str], str]]]:
        backends: list[tuple[str, Callable[[str], str]]] = [
            (name, partial(self._chat_any, url, candidates, key))
            for name, url, candidates, key in self._customs
        ]
        if self._gemini_key:
            backends.append(("gemini", self._gemini))
        if self._or_key:
            backends.append(("openrouter", self._openrouter))
        backends.append(("ovh-anonymous", self._ovh))
        return backends

    def complete(self, prompt: str, *, validate: Callable[[str], object] | None = None) -> str:
        self.answered_by = None
        self.answered_model = None
        backends = self._backends()
        if self._force is not None:
            # Forcing exercises a backend that never gets its turn in the chain;
            # falling through to another would defeat that, so an unconfigured
            # name is an error, not a silent chain run.
            backends = [b for b in backends if b[0] == self._force]
            if not backends:
                raise RuntimeError(
                    f"forced backend {self._force!r} is not configured; available: "
                    + ", ".join(n for n, _ in self._backends()))
        errors = []
        for name, fn in backends:
            if name in self._payment_refusals:
                errors.append(f"{name}: {self._payment_refusals[name]}")
                continue
            started = self._clock()
            try:
                text = fn(prompt)
                if not isinstance(text, str) or not text.strip():
                    raise RuntimeError("empty completion")
                if validate is not None:
                    validate(text)
                # Name the backend and the model that answered: a run that fell
                # through the chain otherwise reads like a healthy one.
                model = f" ({self.answered_model})" if self.answered_model else ""
                print(f"scout backend {name}{model} answered in {self._clock() - started:.0f}s")
                self.answered_by = name
                return text
            # Broad on purpose: whatever a backend does wrong — a truncated
            # body, invalid JSON — all this loop can do is move to the next one.
            except Exception as exc:
                self.answered_model = None
                reason = f"{type(exc).__name__}: {exc}"
                if (isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 402
                        and 'Retry-After' not in exc.response.headers):
                    # Keep the refusal for this configured backend until the next run.
                    self._payment_refusals[name] = reason
                print(f"scout backend {name} failed: {reason}")
                errors.append(f"{name}: {reason}")
        raise RuntimeError("all LLM backends failed: " + "; ".join(errors))

    def complete_discovery(self, prompt: str) -> list:
        return _parse_discovery(self.complete(prompt, validate=_parse_discovery))

    def describe(self) -> str:
        """One line for the PR body: what the chain was, and who answered."""
        chain = " → ".join(n for n, _ in self._backends())
        head = f"forced {self._force} (configured: {chain})" if self._force else chain
        answered = self.answered_by or "nothing"
        if self.answered_by and self.answered_model:
            answered += f" ({self.answered_model})"
        return f"{head} — answered by {answered}"

    def _budget(self) -> float:
        """Seconds this call may take: its own ceiling, or whatever is left of
        the run — whichever is shorter."""
        budget = self._call_deadline
        if self._deadline is not None:
            budget = min(budget, self._deadline.remaining())
        if budget <= 0:
            raise DeadlineExceeded("no wall-clock budget left for this run")
        return budget

    def _post(self, url: str, headers: dict[str, str], payload: dict) -> tuple[int, bytes, float | None]:
        """POST against the clock, returning status, body and advertised wait.

        httpx's timeout is per read, not per call, so a backend that answers
        HTTP 200 and then trickles bytes never trips it. Reading in chunks
        against the wall clock makes that an ordinary backend failure the chain
        steps over. The read timeout, capped by the same budget, still catches
        a backend that says nothing at all.
        """
        if url in self._retry_after and self._clock() < self._retry_after[url]:
            raise RuntimeError("backend deferred by Retry-After")
        budget = self._budget()
        end = self._clock() + budget
        timeout = httpx.Timeout(min(LLM_READ_TIMEOUT, budget), connect=15.0)
        with self._http.stream("POST", url, headers=headers, json=payload,
                               timeout=timeout) as r:
            # RFC 9110 section 10.2.3, checked 2026-11-03:
            # https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after
            # Keep the wait across phases and aliases of this endpoint. The
            # shared reader conservatively defers dates/unreadable values.
            wait = retry_after_seconds(r)
            if wait is None or wait > 0:
                self._retry_after[url] = (float('inf') if wait is None else self._clock() + wait)
            if r.status_code == 429:
                return r.status_code, b"", wait
            if r.is_error:
                raise self._refusal(r, end)
            chunks = []
            for chunk in r.iter_bytes():
                chunks.append(chunk)
                if self._clock() > end:
                    raise DeadlineExceeded(
                        f"backend was still streaming after {budget:.0f}s")
        return r.status_code, b"".join(chunks), wait

    def _refusal(self, r: httpx.Response, end: float) -> httpx.HTTPStatusError:
        """The error for a refused call, carrying the start of the vendor's body.

        A streamed response has none of its body read yet, and the body is where
        the vendor says why. Read against the same clock as a success, and
        capped, since a refusal can be a whole HTML page. The message leaves the
        url out: Gemini's carries the key."""
        body = b""
        for chunk in r.iter_bytes():
            body += chunk
            if len(body) >= REFUSAL_BODY_LIMIT or self._clock() > end:
                break
        reason = refusal_reason(body)
        kept = httpx.Response(r.status_code, content=body[:REFUSAL_BODY_LIMIT],
                              headers={k: v for k, v in r.headers.items()
                                       if k.lower() not in ('content-encoding', 'content-length')},
                              request=r.request)
        return httpx.HTTPStatusError(
            f"HTTP {r.status_code}" + (f": {reason}" if reason else ""),
            request=r.request, response=kept)

    def _chat_any(self, base_url: str, candidates: list[str], key: str | None,
                  prompt: str) -> str:
        """Try this endpoint's models in turn, dropping the ones it disowns.

        A vendor can retire a model id while the endpoint and the key stay good,
        so a BAD_MODEL_STATUS answer costs a candidate, not the backend. So does
        an HTTP 200 with no choices in it, a gateway's way of saying the
        upstream behind one model failed. Every other answer — 401, the 402 of a
        spent wallet, 429, 5xx, a trickle — is the backend's own problem and
        goes to the chain above.
        """
        rejected = []
        for model in candidates:
            # Remembered for the whole run: four phases against one endpoint
            # would otherwise pay for the same retired id four times over.
            if (base_url, model) in self._dead_models:
                continue
            try:
                return self._chat(base_url, model, key, prompt)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code not in BAD_MODEL_STATUS:
                    raise
                self._dead_models.add((base_url, model))
                reason = refusal_reason(exc.response.content)
                rejected.append(f"{model} ({exc.response.status_code}"
                                + (f": {reason})" if reason else ")"))
            except NoCompletion as exc:
                # A gateway's upstream failing for one model says nothing about
                # the others behind it, and it may recover by the next phase,
                # so the candidate is skipped for this call rather than for the
                # run.
                rejected.append(f"{model} (no completion: {exc})")
        raise RuntimeError(
            "no model this endpoint still serves"
            + (f": {', '.join(rejected)}" if rejected else ""))

    def _chat(self, base_url: str, model: str, key: str | None, prompt: str) -> str:
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        for attempt in range(RETRY_429_ATTEMPTS):
            status, body, wait = self._post(
                f"{base_url}/chat/completions", headers,
                {"model": model, "messages": [{"role": "user", "content": prompt}]},
            )
            if status != 429:
                data = json.loads(body)
                choices = data.get("choices") if isinstance(data, dict) else None
                if not choices:
                    raise NoCompletion(refusal_reason(body) or "an answer without choices")
                self.answered_model = model
                return choices[0]["message"]["content"]
            if wait is None or wait > RETRY_429_SLEEP:
                raise RuntimeError("HTTP 429; backend deferred by Retry-After")
            if attempt + 1 < RETRY_429_ATTEMPTS:
                if self._deadline is not None and self._deadline.remaining() <= RETRY_429_SLEEP:
                    raise DeadlineExceeded("not enough run budget for the retry pause")
                time.sleep(RETRY_429_SLEEP)
        raise RuntimeError("rate-limited on every attempt")

    def _gemini(self, prompt: str) -> str:
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               f"{self._gemini_model}:generateContent?key={self._gemini_key}")
        status, body, _ = self._post(url, {}, {"contents": [{"parts": [{"text": prompt}]}]})
        if status == 429:
            raise RuntimeError("HTTP 429; Gemini backend rate-limited")
        text = json.loads(body)["candidates"][0]["content"]["parts"][0]["text"]
        self.answered_model = self._gemini_model
        return text

    def _openrouter(self, prompt: str) -> str:
        if self._or_model is None:
            self._or_model = pick_openrouter_model(self._http, self._list_timeout())
        return self._chat(OPENROUTER_BASE_URL, self._or_model, self._or_key, prompt)

    def _ovh(self, prompt: str) -> str:
        if self._ovh_model is None:
            self._ovh_model = pick_ovh_model(self._http, self._list_timeout())
        return self._chat(OVH_BASE_URL, self._ovh_model, None, prompt)

    def _list_timeout(self) -> float:
        """The catalog read a backend picks its model from is held to the run's
        budget like the call itself: a spent budget reads no catalog."""
        return min(MODELS_LIST_TIMEOUT, self._budget())


def _list_model_ids(http: httpx.Client, base_url: str,
                    timeout: float = MODELS_LIST_TIMEOUT) -> list[str]:
    r = http.get(f"{base_url}/models", timeout=timeout)
    r.raise_for_status()
    return [str(m.get("id", "")) for m in r.json().get("data", []) if isinstance(m, dict)]


def pick_openrouter_model(http: httpx.Client, timeout: float = MODELS_LIST_TIMEOUT) -> str:
    """Pick a currently-listed :free model so the fallback never rots."""
    try:
        ids = _list_model_ids(http, OPENROUTER_BASE_URL, timeout)
    except (httpx.HTTPError, json.JSONDecodeError):
        return FALLBACK_OPENROUTER_MODEL
    free = [i for i in ids if i.endswith(":free")]
    for hint in PREFERRED_MODEL_HINTS:
        for model_id in free:
            if hint in model_id:
                return model_id
    return free[0] if free else FALLBACK_OPENROUTER_MODEL


def pick_ovh_model(http: httpx.Client, timeout: float = MODELS_LIST_TIMEOUT) -> str:
    """Pick a live model on the anonymous OVH endpoint (errors fail the backend over)."""
    ids = _list_model_ids(http, OVH_BASE_URL, timeout)
    for hint in OVH_PREFERRED_HINTS:
        for model_id in ids:
            if hint in model_id.lower():
                return model_id
    if not ids:
        raise RuntimeError("no models listed on OVH endpoint")
    return ids[0]


def extract_yaml_block(text: str) -> str:
    m = re.search(r"```(?:yaml)?\s*\n(.*?)```", text, re.S)
    return m.group(1) if m else text


def _parse(text: str) -> dict:
    data = yaml.safe_load(extract_yaml_block(text))
    return data if isinstance(data, dict) else {}


def _parse_discovery(text: str) -> list:
    try:
        proposals = _parse(text).get("new_entries")
    except yaml.YAMLError:
        raise ValueError("unparseable discovery reply") from None
    if not isinstance(proposals, list):
        raise ValueError("discovery reply must include a new_entries list")
    return proposals


def _ask_discovery(llm, prompt: str) -> list:
    if (complete := getattr(llm, "complete_discovery", None)) is not None:
        return complete(prompt)
    for _ in range(2):
        try:
            return _parse_discovery(llm.complete(prompt))
        except ValueError:
            continue
    raise RuntimeError("no valid discovery reply")


def _ask(llm, prompt: str, attempts: int = 2) -> dict:
    """LLM replies are untrusted YAML: retry a malformed one, then degrade to {}."""
    for attempt in range(attempts):
        try:
            return _parse(llm.complete(prompt))
        except yaml.YAMLError as exc:
            print(f"unparseable LLM reply (attempt {attempt + 1}/{attempts}): {exc}")
    return {}


def answered_domains(watchlist: list[Watched], blocklist: dict[str, str], today: date) -> set[str]:
    """Domains the curated files have already answered for, which the models.dev
    digest leaves out: the watchlist's current verdicts and the whole blocklist.
    An expired verdict answers nothing, as in `format_watchlist`, so its
    domains are not in the set and their zero-cost rows reach the digest again."""
    watched = {d.lower() for w in watchlist if is_watch_current(w, today) for d in w.domains}
    return watched | {b.lower() for b in blocklist}


def format_watchlist(watchlist: list[Watched], today: date) -> str:
    """The current verdicts, for the discovery prompt.

    Expired ones are left out: a verdict the file no longer trusts must not keep
    a service out, or the watchlist becomes a blocklist. `reopen_if` goes in,
    since the instruction is "propose it when this changed" and the model is
    reading evidence the verdict never saw.
    """
    current = [w for w in watchlist if is_watch_current(w, today)]
    if not current:
        return "none"
    return "\n".join(
        f"- {w.name} ({', '.join(w.domains)}), checked {w.checked_on.isoformat()}: "
        f"{w.reason.strip()}"
        + (f" — reopen if: {w.reopen_if.strip()}" if w.reopen_if else "")
        for w in current
    )


def probe_check_sync(entry: Entry, client: httpx.Client,
                     time_left: Callable[[], float] | None = None,
                     *, today: date | None = None) -> str | None:
    """The run's probe, synchronous and single-shot, for vetting a proposal or a
    corrected row: None when the entry passes, else why it fails."""
    today = today or utc_today()
    try:
        resp = client.get(probe_page_url_sync(client, entry.probe), follow_redirects=True)
        if entry.probe.type is ProbeType.PAGE_KEYWORDS:
            resp = recover_page_sync(client, resp,
                time_left=time_left() if time_left is not None else None)
    except httpx.HTTPError as exc:
        return f"unreachable: {exc}"
    if not page_response_ok(resp):
        return f"HTTP {resp.status_code}"
    if entry.probe.free_list is not None:
        resp, failure = join_free_list_sync(client, entry, resp, today=today)
        if resp is None:
            return failure
    # After partial expiry the model page is still inventory. Read the plan's
    # current offer below with the other supporting sources.
    problem = None if entry.continuing_prose_offer else check_content(resp, entry, today=today)
    if problem is None:
        # The run only flags a live row for this (see `unevidenced_families`); a
        # proposal or a correction has nothing live to protect and is refused.
        catalogs = catalog_urls(entry)
        reads: dict[str, httpx.Response | None] = {}
        if entry.probe.follow is None:
            reads[entry.probe.endpoint] = resp

        def read_source(url: str) -> httpx.Response | None:
            if url not in reads:
                if time_left is not None and time_left() <= 0:
                    return None
                try:
                    page = client.get(url, follow_redirects=True)
                    if url not in catalogs:
                        page = recover_page_sync(client, page,
                            time_left=time_left() if time_left is not None else None)
                    reads[url] = page if page_response_ok(page) else None
                except httpx.HTTPError:
                    reads[url] = None
            return reads[url]

        model_source = entry.probe.model_inventory_source
        models_page = read_source(model_source) if model_source else resp
        if models_page is None and entry.probe.model_name_source:
            return "model inventory: model source could not be checked"
        inventory = model_inventory_findings(models_page, entry, today)
        notes = inventory.notes
        if inventory.missing:
            notes.insert(0, "listed families the page does not name: " + ", ".join(inventory.missing))
        access_checks = access_quotes(entry)
        indices = {q.source: read_source(q.source) for _, q in active_quotas(entry)
                   if q.script_field and q.follow}
        resolved = resolved_quota_entry(entry, indices) if indices else entry
        scripts = [(i, q) for i, q in active_quotas(resolved) if q.script_field]
        sources = [exclusion.source for exclusion in entry.probe.model_exclusions]
        sources.extend(q.source for _, q in scripts)
        sources.extend(check.source for check in access_checks.values())
        if entry.remaining_free:
            sources.append(entry.remaining_free.source)
        bodies = {url: page.text for url in dict.fromkeys(sources)
                  if (page := read_source(url)) is not None}
        notes.extend(access_quote_changes(access_checks, bodies))
        notes.extend(model_exclusion_changes(entry, bodies))
        documents = {url: SourceDocument(bodies[url]) for url in {q.source for _, q in scripts}
                     if url in bodies}
        for i, quota in scripts:
            changes = quota_changes(documents.get(quota.source), quota)
            changes.extend(quota_review_changes(quota, today))
            notes.extend(f'quotas[{i}]: {note}' for note in changes)
        if entry.remaining_free:
            finding = remaining_free_finding(entry.remaining_free, bodies.get(entry.remaining_free.source))
            if finding:
                notes.append(finding)
        return " | ".join(notes) or None
    # Name a bot wall in the rejection: "missing keywords" reads as a bad
    # proposal, while "bot challenge" tells the reviewer the endpoint walls off
    # everything that is not a browser.
    challenge = challenge_marker_hit(resp.text)
    return f'bot challenge: page says "{challenge}"' if challenge else problem


def _measured_marks(models: object, entries: list[Entry], current: Entry | None = None) -> object:
    """A proposal's models with the tiers the registry measured, and no others.

    A tier is read from Artificial Analysis by freetier-tiers, never taken on a
    model's word, so whatever tier or aa_model a proposal writes is dropped, and
    a family the registry has already measured gets the registry's marks back —
    which also keeps one tier per family in the pull request. Anything that is
    not a list of mappings is passed through for validation to refuse. An
    existing family keeps this row's reviewed metadata, including its own
    checkpoint or measurement hold, rather than inheriting another lane's."""
    if not isinstance(models, list):
        return models
    marks = {m.family: (m.tier, m.aa_model) for e in entries for m in e.models if m.aa_model}
    own = {m.family: m.model_dump(mode="json") for m in current.models} if current else {}
    out = []
    for m in models:
        if not isinstance(m, dict):
            out.append(m)
            continue
        if m.get("family") in own:
            out.append(own[m["family"]])
            continue
        m = {k: v for k, v in m.items() if k not in ("tier", "aa_model")}
        if m.get("family") in marks:
            tier, aa_model = marks[m["family"]]
            m.update(tier=tier.value if tier else None, aa_model=aa_model)
        out.append(m)
    return out


def _changes_free_model_evidence(current: Entry, proposal: Entry) -> bool:
    if current.free_part is not FreePart.MODELS or current.probe.type is not ProbeType.PAGE_KEYWORDS:
        return False
    before, after = current.probe, proposal.probe
    if any(getattr(before, field) and getattr(before, field) != getattr(after, field)
           for field in ("model_prices", "model_plan", "model_name_source", "model_exclusions")):
        return True
    # A model name elsewhere on a pricing page can belong to a paid plan.
    # Preserve the reviewed clause, using the same normalization as the probe.
    remaining = {flatten(keyword) for keyword in after.keywords}
    return any(flatten(keyword) not in remaining
               and len(keyword.split()) >= ANCHOR_PHRASE_WORDS
               and any(prose_names(keyword, label) for model in current.models
                       for label in (model.family, model.table_name) if label)
               for keyword in before.keywords)


def apply_updates(entries: list[Entry], updates: list[dict],
                  verifier: Callable[[Entry], str | None] | None = None,
                  ) -> tuple[list[str], list[str]]:
    """Apply the LLM's corrections to flagged entries.

    Returns (applied ids, rejected "id: reason" strings). One bad update must
    not sink the run (see `main`): an update that does not validate is
    rejected, and one that does is run through `verifier`, the check a proposal
    passes — a fix that leaves the row failing is refused, the row keeps its
    values, and the reason goes to the PR.

    One probe cannot establish withdrawal across every free access mode.
    Removing a family requires a reviewer, or an exact replacement already
    authorized by that family's superseded_by field."""
    applied, rejected = [], []
    for i, e in enumerate(entries):
        upd = next((u for u in updates if isinstance(u, dict) and u.get("id") == e.id), None)
        if not upd:
            continue
        # A null means "unchanged", never "erase this field": the model writes
        # one whenever it has nothing to change for a key the prompt named.
        changed = {k: upd[k] for k in EDITABLE if upd.get(k) is not None}
        if not changed:
            continue
        if "models" in changed:
            changed["models"] = _measured_marks(changed["models"], entries, current=e)
        try:
            current = e.model_dump(mode="json")
            probe = changed.get("probe")
            if (e.probe.type is ProbeType.PAGE_KEYWORDS
                    and isinstance(probe, dict) and probe.keys() == {"keywords"}):
                keywords = probe["keywords"]
                if not isinstance(keywords, list) or not any(
                        isinstance(keyword, str) and is_anchor(keyword) for keyword in keywords):
                    raise ValueError("a keyword-only correction needs a visible offer anchor")
                changed["probe"] = {**current["probe"], "keywords": keywords}
            fixed = Entry.model_validate({**current, **changed})
        except Exception as exc:
            print(f"update for {e.id} rejected: {exc}")
            rejected.append(f"{e.id}: invalid update to {', '.join(sorted(changed))}"
                            f" — {_why(exc)}")
            continue
        if "probe" in changed and _changes_free_model_evidence(e, fixed):
            rejected.append(f"{e.id}: changing the probe's free-model evidence needs review")
            continue
        if "models" in changed:
            left = {m.family for m in fixed.models}
            withdrawn = [m.family for m in e.models
                         if m.family not in left and m.superseded_by not in left]
            if withdrawn:
                rejected.append(f"{e.id}: withdrawing {', '.join(withdrawn)} "
                                "needs review of every free access mode")
                continue
        if fixed == e:
            continue
        problem = verifier(fixed) if verifier is not None else None
        if problem:
            print(f"update for {e.id} rejected: {problem}")
            rejected.append(f"{e.id}: update to {', '.join(sorted(changed))}"
                            f" still fails the probe — {problem}")
            continue
        entries[i] = fixed
        applied.append(e.id)
    return applied, rejected


def _why(exc: Exception) -> str:
    """The rejection in one line, for the PR body rather than the run log: a
    reviewer reads the PR, and nobody reads the log of a run that succeeded.
    A validation error gives its first three errors as `loc: msg`, anything else
    its first line."""
    errors = getattr(exc, "errors", None)
    if not callable(errors):
        return str(exc).splitlines()[0]
    return "; ".join(f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}"
                     for err in errors()[:3]) or str(exc).splitlines()[0]


def apply_new(entries: list[Entry], new_entries: list[dict], today: date,
              verifier: Callable[[Entry], str | None] | None = None,
              blocklist: dict[str, str] | None = None,
              watchlist: list[Watched] | None = None, *,
              pages: Mapping[str, str] | None = None,
              ) -> tuple[list[str], list[str]]:
    """Validate, dedupe (by id and by every site the registry reaches a row at —
    see `is_covered`), blocklist- and watchlist-filter, and probe-verify proposals.

    Returns (added ids, rejected "id: reason" strings). The discovery phase
    supplies its fetched pages to check the proposal's territory evidence.
    With no verifier the live probe is skipped (tests, offline runs).

    The watchlist filter is checked after the blocklist and before the probe: a
    service with no free tier usually still serves a page, so its proposal would
    burn a live probe on a question a human already answered. An expired verdict
    filters nothing (see `format_watchlist`)."""
    existing_ids = {e.id for e in entries}
    # An id is a published page for good. A proposal under an archived row's id
    # is a vendor coming back: it is reported, for a reviewer to restore that
    # row, rather than dropped as a duplicate.
    archived_ids = {e.id for e in entries if is_archived(e, today)}
    existing_sites = known_domains(entries)
    added, rejected = [], []
    for raw in new_entries:
        if not isinstance(raw, dict):
            continue
        rid = raw.get("id", "<missing id>")
        if rid in archived_ids:
            rejected.append(f"{rid}: an archived row holds this id — if the offer is back, "
                            "restore that row instead of adding a second one")
            continue
        if rid in existing_ids:
            continue
        if "models" in raw:
            raw = {**raw, "models": _measured_marks(raw["models"], entries)}
        if isinstance(border := raw.get("border"), dict):
            raw = {**raw, "border": {**border, "on": today}}
        try:
            e = Entry.model_validate({**raw, "first_seen": today, "last_verified": today,
                                      "provisional": True, "probe_failures": 0})
        except Exception as exc:
            rejected.append(f"{rid}: invalid — {_why(exc)}")
            continue
        if blocklist and is_blocked(domain_of(e.url), blocklist):
            rejected.append(f"{e.id}: blocklisted domain")
            continue
        if is_covered(e.url, existing_sites):
            rejected.append(f"{e.id}: domain already covered")
            continue
        watched = watch_match(domain_of(e.url), watchlist or [], today)
        if watched is not None:
            # Cut by length rather than at the first full stop: the reasons are
            # full of hostnames and prices, which a split on "." cuts in half.
            reason = clip(watched.reason, WATCH_REASON_IN_PR)
            rejected.append(
                f"{e.id}: on the watchlist since {watched.checked_on.isoformat()} — {reason}")
            continue
        if problems := live_entry_problems(e, today):
            rejected.extend(f"{e.id}: {problem}" for problem in problems)
            continue
        if pages is not None and e.border is not None:
            body = pages.get(e.border.source)
            if not body or e.border.read in ("dns", "none"):
                rejected.append(f"{e.id}: border source was not checked in discovery: {e.border.source}")
                continue
            if problem := border_changes(body, e.border):
                rejected.append(f"{e.id}: {problem}")
                continue
        if verifier is not None:
            problem = verifier(e)
            if problem is not None:
                rejected.append(f"{e.id}: probe failed ({problem})")
                continue
        entries.append(e)
        existing_ids.add(e.id)
        existing_sites |= known_domains([e])
        added.append(e.id)
    return added, rejected


def supersede_proposals(entries: list[Entry], supersede: list[dict],
                        dismissed: set[tuple[str, str, str]] | None = None,
                        named: Callable[[Entry, str], bool | None] | None = None,
                        ) -> tuple[list[str], list[str], list[str]]:
    """Describe generation bumps for a human to accept — never write them.

    A superseded mark decides what the README lists as free, while the model
    proposing it sees only family names — no entry, no limits, no page — so it
    cannot tell what the free tier serves today.

    Returns (proposed, suppressed, filtered). Only bumps that would change
    something are reported, and a bump listed in dismissed.yaml is reported as
    suppressed rather than dropped, so the filter stays visible. `filtered` is
    what the scout rules out itself: a target of the same family, a target the
    row already lists, a target `named` says the row's own probe page or
    catalog lane does not name, and a family `named` still finds there, which a
    mark would hide while the vendor serves it. What is left is the old family
    gone from the row's evidence and the new one in it. `named` answering None
    means the page could not be read, and the bump goes through."""
    dismissed = dismissed or set()
    proposed, suppressed, filtered = [], [], []
    for s in supersede:
        family, target = s.get("family"), s.get("superseded_by")
        if not family or not target:
            continue
        for e in entries:
            for m in e.models:
                if m.family == family and m.superseded_by != target:
                    line = f"{e.id}: {family} → {target}"
                    if (e.id, family, target) in dismissed:
                        suppressed.append(line)
                    elif target.startswith(family + "-"):
                        filtered.append(f"{line} (a model of the same family)")
                    elif any(other.family == target for other in e.models):
                        filtered.append(f"{line} (the row already lists it)")
                    elif named is not None and named(e, target) is False:
                        filtered.append(f"{line} (not named where the row's probe reads)")
                    elif named is not None and named(e, family) is True:
                        filtered.append(f"{line} (the row's probe still names {family} too)")
                    else:
                        proposed.append(line)
    return proposed, suppressed, filtered


def named_by_row(client: httpx.Client, time_left: Callable[[], float] | None = None,
                 ) -> Callable[[Entry, str], bool | None]:
    """`family_named` against each row's model source, read once a row however
    often it is asked. None — nothing known — when the source cannot
    be read or the run's budget is spent, so an unchecked bump still reaches a
    human."""
    responses: dict[str, httpx.Response | None] = {}

    def named(entry: Entry, family: str) -> bool | None:
        if entry.id not in responses:
            if time_left is not None and time_left() <= 0:
                return None
            try:
                url = entry.probe.model_inventory_source or probe_page_url_sync(client, entry.probe)
                resp = client.get(url, follow_redirects=True)
                if entry.probe.type is ProbeType.PAGE_KEYWORDS:
                    resp = recover_page_sync(client, resp,
                        time_left=time_left() if time_left is not None else None)
            except httpx.HTTPError:
                resp = None
            if resp is not None and page_response_ok(resp) and entry.probe.free_list is not None:
                resp, _ = join_free_list_sync(client, entry, resp)
            responses[entry.id] = resp if resp is not None and page_response_ok(resp) else None
        resp = responses[entry.id]
        return None if resp is None else family_named(resp, entry, family)

    return named


def _flatten(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _has_retirement_signal(text: str) -> bool:
    lowered = text.lower()
    return any(s in lowered for s in RETIREMENT_SIGNALS)


def _retirement_excerpt(text: str) -> str:
    """The RETIREMENT_PAGE_CHARS the model is shown, cut around the first
    signal rather than from the top of the page: the signal is searched in
    every character the fetcher keeps, and the model must copy the announcing
    sentence verbatim from what it is shown."""
    lowered = text.lower()
    hits = [i for i in (lowered.find(s) for s in RETIREMENT_SIGNALS) if i != -1]
    start = max(0, min(hits, default=0) - RETIREMENT_PAGE_CHARS // 4)
    return text[start:start + RETIREMENT_PAGE_CHARS]


def apply_retirements(entries: list[Entry], retire: list[dict],
                      pages: dict[str, str], rejected: list[str] | None = None) -> list[str]:
    """Set retired_on from a vendor's own shutdown announcement.

    Derive the date from one readable source quote. A proposal with multiple
    dates or an earlier date than a successful verification needs human review."""
    applied = []
    by_id = {e.id: e for e in entries}
    for r in retire:
        if not isinstance(r, dict):
            continue
        entry = by_id.get(r.get("id"))
        quote = _flatten(str(r.get("quote", "")))
        if entry is None or entry.retirement_date is not None or len(quote) < MIN_QUOTE_CHARS:
            continue
        if not any(quote in _flatten(pages.get(url, "")) for url in entry.source_urls):
            continue
        when = announcement_date(quote)
        reported = r.get("retired_on")
        if when is None or (reported is not None and str(reported) != when.isoformat()):
            if rejected is not None:
                rejected.append(f"{entry.id}: retirement date does not match one explicit "
                                "date in the vendor quote — review the announcement")
            continue
        if when < entry.last_verified:
            if rejected is not None:
                rejected.append(f"{entry.id}: retirement on {when} contradicts successful "
                                f"verification on {entry.last_verified} — review the offer's scope")
            continue
        entry.retired_on = when
        applied.append(f"{entry.id} ({when.isoformat()})")
    return applied


def run_scout(llm, entries: list[Entry], failures: list[dict],
              page_fetcher: Callable[[list[str]], dict[str, str]], today: date,
              evidence: Evidence | None = None,
              verifier: Callable[[Entry], str | None] | None = None,
              blocklist: dict[str, str] | None = None,
              dismissed: set[tuple[str, str, str]] | None = None,
              watchlist: list[Watched] | None = None,
              sources: list[Source] | None = None,
              deadline: Deadline | None = None,
              named: Callable[[Entry, str], bool | None] | None = None) -> dict:
    result = {"updates": [], "new": [], "rejected": [], "supersede": [], "suppressed": [],
              "supersede_filtered": [],
              "retired": [], "skipped": [],
              # Phases on which every backend failed — see lost_to_backends.
              "llm_outages": [],
              # Filled in below, from what the fixes phase did not repair.
              "unfixed": [],
              # Verdicts that have aged out of suppressing anything, so the
              # question reaches a human on a schedule.
              "stale_watch": [f"{w.name} (checked {w.checked_on.isoformat()})"
                              for w in (watchlist or []) if not is_watch_current(w, today)],
              # The same for sources.yaml, whose lists the scout never reads:
              # the PR body is the one recurring channel to a human.
              "stale_sources": [f"{s.name} (read {s.checked_on.isoformat()})"
                                for s in (sources or []) if not is_source_current(s, today)],
              "providers": evidence.providers if evidence else []}

    def within_budget(phase: str) -> bool:
        """Phases run in descending order of value, so the one that finds the
        budget spent is always the cheapest one left to lose."""
        if deadline is not None and deadline.expired():
            print(f"{phase} skipped: the run's wall-clock budget is spent")
            result["skipped"].append(phase)
            return False
        return True

    def lost_to_backends(phase: str, exc: Exception) -> None:
        """A phase that had budget, asked, and came back empty-handed because
        the whole chain was down. Reported apart from `skipped`, which never
        asked at all, so a run whose chain was down does not read as one that
        found nothing."""
        print(f"{phase} skipped: {exc}")
        result["llm_outages"].append(phase)

    if evidence is not None and evidence.is_empty():
        print("discovery skipped: the configured sources supplied no usable evidence")
        result["skipped"].append("discovery")
    elif evidence is not None and within_budget("discovery"):
        try:
            proposals = _ask_discovery(llm, DISCOVER_PROMPT.format(
                anchor_phrase_words=number(ANCHOR_PHRASE_WORDS),
                max_new_proposals=MAX_NEW_PROPOSALS,
                existing=", ".join(e.id for e in entries),
                domains=", ".join(sorted({site_of(e.url) for e in entries})),
                blocked=", ".join(sorted(blocklist)) if blocklist else "none",
                watched=format_watchlist(watchlist or [], today),
                evidence=format_evidence(evidence),
            ))
            result["new"], rejected = apply_new(
                entries, proposals[:MAX_NEW_PROPOSALS], today, verifier, blocklist, watchlist,
                pages=evidence.pages)
            result["rejected"] += rejected
            if len(proposals) > MAX_NEW_PROPOSALS:
                result["rejected"].append(f"discovery: reviewed only the first {MAX_NEW_PROPOSALS} proposals")
        except RuntimeError as exc:
            lost_to_backends("discovery", exc)

    # A stale-ids row is not sent to the model. It needs an exact id copied out
    # of a vendor catalog into or out of `api.model_ids` (or `api.ignored_ids`),
    # `api` is not a key the prompt may write, and every key it may write is
    # still correct on that row. It reaches the PR through `unfixed` below.
    fixable = {f["id"]: f for f in failures
               if f.get("status") != ProbeStatus.STALE_IDS.value}
    if fixable and within_budget("fixes"):
        flagged = fixable
        ctx_entries = [e for e in entries if e.id in flagged]
        urls_by_entry = {e.id: row_urls(e) for e in ctx_entries}
        pages = page_fetcher(list(dict.fromkeys(u for urls in urls_by_entry.values() for u in urls)))
        context = "\n\n".join(
            f"ENTRY:\n{yaml.safe_dump(e.model_dump(mode='json', exclude_none=True), sort_keys=False)}"
            + f"FAILURE: {flagged[e.id].get('status', 'fail')} — {flagged[e.id].get('detail', '')}\n"
            + "\n".join(f"PAGE {u}:\n{pages.get(u, '')}" for u in urls_by_entry[e.id])
            for e in ctx_entries
        )
        try:
            data = _ask(llm, FIX_PROMPT.format(context=context,
                                             anchor_phrase_words=number(ANCHOR_PHRASE_WORDS)))
            result["updates"], rejected = apply_updates(entries, data.get("updates") or [], verifier)
            result["rejected"] += rejected
        except RuntimeError as exc:
            lost_to_backends("fixes", exc)

    # Everything the probe flagged that the run did not repair goes into the PR
    # with its verdict: the fixes phase can be skipped, the model can decline,
    # and its answer can be rejected, and the row would otherwise appear nowhere
    # a reviewer looks. A repaired row keeps the half of its detail addressed to
    # a human (`for_a_human`), which no answer of the model can have repaired.
    repaired = set(result["updates"])
    for f in failures:
        detail = f.get("detail", "")
        if f["id"] not in repaired:
            result["unfixed"].append(f"{f['id']}: {f.get('status', 'fail')} — {detail}".strip(" —"))
        elif rest := for_a_human(detail):
            result["unfixed"].append(f"{f['id']}: {rest}")

    # Sweep every live entry for a shutdown announcement, which the probe would
    # otherwise only notice on the day the free tier dies.
    live = [e for e in entries if e.retirement_date is None and e.delisted is None and e.source_urls]
    if live and within_budget("retirement sweep"):
        pages = page_fetcher([e.source_urls[0] for e in live])
        candidates = [e for e in live if _has_retirement_signal(pages.get(e.source_urls[0], ""))]
        context = "\n\n".join(
            f"ENTRY {e.id} ({e.name}) — offering: {e.offering}\n"
            f"PAGE {e.source_urls[0]}:\n{_retirement_excerpt(pages.get(e.source_urls[0], ''))}"
            for e in candidates
        )
        # Named, so a count of 1 does not mean re-fetching every page to find it.
        flagged = f" ({', '.join(e.id for e in candidates)})" if candidates else ""
        print(f"retirement sweep: {len(candidates)}/{len(live)} pages carry a signal{flagged}")
        if context:
            # An optional sweep must never sink the run that finds new entries.
            try:
                data = _ask(llm, RETIREMENT_PROMPT.format(context=context))
                result["retired"] = apply_retirements(
                    entries, data.get("retire") or [], pages, result["rejected"])
            except RuntimeError as exc:
                lost_to_backends("retirement sweep", exc)

    # Archived entries are left out of both halves — the families asked about
    # and the rows a bump is matched against: a bump for a product that is gone
    # is noise, and one matched against an archived row would read its page.
    current = [e for e in entries if not is_archived(e, today)]
    families = sorted({m.family for e in current for m in e.models})
    if families and within_budget("generation check"):
        # Pure suggestions for the PR body — the cheapest thing in the run to
        # lose, and it runs last, so it must never discard what came before it.
        try:
            data = _ask(llm, GENERATIONS_PROMPT.format(families=", ".join(families)))
            result["supersede"], result["suppressed"], result["supersede_filtered"] = \
                supersede_proposals(current, data.get("supersede") or [], dismissed, named)
        except RuntimeError as exc:
            lost_to_backends("generation check", exc)

    return result


def _write_status(path: Path, outages: list[str], aborted: str | None,
                  feed_warnings: list[str] | None = None, *, discovery_skipped: bool = False,
                  discovery_incomplete: bool = False) -> None:
    """The one machine-readable line the workflow reads once everything else is
    written and pushed.

    The scout exits 0 whatever happens (see `main`), so the job's colour is
    decided by a last step reading this file, after the pull request exists — a
    notification, not an invitation to rerun. An oversized section retains its
    omitted destinations in the discovery artifact and marks coverage incomplete."""
    status = {"llm_outages": outages, "aborted": aborted, "feed_warnings": feed_warnings or []}
    if discovery_skipped:
        status["discovery_skipped"] = True
    if discovery_incomplete:
        status["discovery_incomplete"] = True
    path.write_text(json.dumps(status), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", type=Path, default=Path("registry.yaml"))
    parser.add_argument("--failures", type=Path, default=Path("failures/failures.json"))
    parser.add_argument("--blocklist", type=Path, default=Path("blocklist.yaml"))
    parser.add_argument("--dismissed", type=Path, default=Path("dismissed.yaml"))
    parser.add_argument("--watchlist", type=Path, default=Path("watchlist.yaml"))
    parser.add_argument("--sources", type=Path, default=Path("sources.yaml"))
    parser.add_argument("--pr-body", type=Path, default=Path("scout-pr.md"))
    parser.add_argument("--discovery-report", type=Path,
                        help="write search coverage before using an LLM")
    parser.add_argument("--candidate-dir", type=Path,
                        help="write a proposal with just the verified additions, for the branch checks")
    parser.add_argument(
        "--status", type=Path, default=Path("scout-status.json"),
        help="where to record whether the run's LLM work actually happened — "
             "the workflow's last step reads this and decides the job's colour")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="run every phase but leave registry.yaml untouched — how the "
             "fallback backend gets exercised without a PR to close afterwards")
    args = parser.parse_args()

    # This repository's own files load here, outside the catch-all below, and are
    # meant to raise: the catch-all is for what the scout cannot control, and a
    # config error swallowed into it would make a broken repo look like a quiet
    # run.
    today = utc_today()
    entries = load_registry(args.registry)
    blocklist = load_blocklist(args.blocklist)
    dismissed = load_dismissed(args.dismissed)
    watchlist = load_watchlist(args.watchlist)
    sources = load_sources(args.sources)
    failures = json.loads(args.failures.read_text()) if args.failures.exists() else []
    deadline = Deadline(float(os.environ.get("SCOUT_DEADLINE_SECONDS")
                              or SCOUT_DEADLINE_SECONDS))
    llm = LLMClient(
        gemini_key=os.environ.get("GEMINI_API_KEY"),
        openrouter_key=os.environ.get("OPENROUTER_API_KEY"),
        openrouter_model=os.environ.get("SCOUT_OPENROUTER_MODEL"),
        custom_base_url=os.environ.get("SCOUT_BASE_URL"),
        custom_model=os.environ.get("SCOUT_MODEL"),
        custom_key=os.environ.get("SCOUT_API_KEY"),
        fallback_base_url=os.environ.get("SCOUT_FALLBACK_BASE_URL"),
        fallback_model=os.environ.get("SCOUT_FALLBACK_MODEL"),
        fallback_key=os.environ.get("SCOUT_FALLBACK_API_KEY"),
        models_by_base_url=published_model_ids(entries, today),
        deadline=deadline,
        force=os.environ.get("SCOUT_FORCE_BACKEND"),
    )

    evidence = gather_evidence(DISCOVERY_QUERIES, known_domains(entries), os.environ,
                               time_left=deadline.share(EVIDENCE_BUDGET_FRACTION).remaining,
                               answered_domains=answered_domains(watchlist, blocklist, today))
    if args.discovery_report:
        args.discovery_report.write_text(
            json.dumps(evidence.discovery_report(), indent=2) + "\n", encoding="utf-8")
    print(f"evidence: {len(evidence.hits)} hits, {len(evidence.pages)} pages, "
          f"providers: {evidence.describe_providers() or 'none'}")
    for warning in evidence.feed_warnings:
        print(f"feed warning: {warning}")
    for warning in evidence.page_warnings:
        print(f"page warning: {warning}")

    try:
        with httpx.Client(timeout=TIMEOUT, headers=UA) as probe_client:
            # The fetcher also bounds each page read by the remaining phase
            # budget; run_scout only knows it as a callable.
            result = run_scout(llm, entries, failures,
                               partial(fetch_page_texts, time_left=deadline.remaining,
                                       on_unread=lambda warning: print(f"page warning: {warning}",
                                                                       flush=True)),
                               today,
                               evidence=evidence,
                               verifier=lambda e: probe_check_sync(e, probe_client, deadline.remaining,
                                                                   today=today),
                               blocklist=blocklist,
                               dismissed=dismissed,
                               watchlist=watchlist,
                               sources=sources,
                               deadline=deadline,
                               named=named_by_row(probe_client, time_left=deadline.remaining))
    except Exception as exc:
        # Catch-all on purpose. The scout is the optional half of the run: by
        # the time it speaks, the verification commit is already pushed, and a
        # failed job cannot be rerun (it checks out the old SHA and its push is
        # refused as non-fast-forward). So an abort leaves the registry
        # untouched, says so in the PR body and the status file, keeps the
        # traceback in the log and exits 0; the workflow's last step turns the
        # run red once the pull request and the summary have landed.
        traceback.print_exc()
        print(f"scout aborted: {exc}")
        args.pr_body.write_text(f"## Scout proposals\n\nScout aborted: {exc}\n", encoding="utf-8")
        _write_status(args.status, [], aborted=str(exc), feed_warnings=evidence.feed_warnings)
        return

    if args.candidate_dir and result["new"]:
        added = set(result["new"])
        candidates = [e for e in entries if e.id in added and not is_archived(e, today)]
        if candidates:
            args.candidate_dir.mkdir(parents=True, exist_ok=True)
            save_registry(args.candidate_dir / "registry.yaml", load_registry(args.registry) + candidates)
            names = ", ".join(e.id for e in candidates)
            (args.candidate_dir / "report.md").write_text(
                f"## Scout discovery proposals\n\n"
                f"New entries (probe-verified): {names}\n\n"
                "The combined proposal failed its branch checks. Find its patch and full report "
                "in the workflow's `scout-proposal` artifact.\n",
                encoding="utf-8")

    if args.dry_run:
        print("dry run: registry left untouched")
    else:
        # history.jsonl is not written here: the render the workflow runs on
        # the scout's changes records them, on the pull request's branch.
        save_registry(args.registry, entries)
    args.pr_body.write_text(PR_BODY_TEMPLATE.format(
        providers=evidence.describe_providers() or "none",
        feed_warnings="; ".join(evidence.feed_warnings) or "—",
        backend=llm.describe(),
        unlisted_pins="; ".join(llm.unlisted_pins) or "—",
        updates=", ".join(result["updates"]) or "—",
        new=", ".join(result["new"]) or "—",
        rejected="; ".join(result["rejected"]) or "—",
        unfixed="; ".join(result["unfixed"]) or "—",
        supersede=", ".join(result["supersede"]) or "—",
        suppressed=", ".join(result["suppressed"]) or "—",
        supersede_filtered=", ".join(result["supersede_filtered"]) or "—",
        stale_watch=", ".join(result["stale_watch"]) or "—",
        recheck_days=WATCH_RECHECK_DAYS,
        schedule=probe_frequency(),
        stale_sources=", ".join(result["stale_sources"]) or "—",
        source_days=SOURCE_RECHECK_DAYS,
        retired=", ".join(result["retired"]) or "—",
        skipped=", ".join(result["skipped"]) or "—",
        llm_outages=", ".join(result["llm_outages"]) or "—",
    ), encoding="utf-8")
    _write_status(args.status, result["llm_outages"], aborted=None,
                  feed_warnings=evidence.feed_warnings,
                  discovery_skipped="discovery" in result["skipped"],
                  discovery_incomplete=bool(evidence.feed_overflow))
    print(f"scout: {result}")
