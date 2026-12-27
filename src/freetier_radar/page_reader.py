"""Recover anonymous public HTML after a challenge or an empty Framer shell."""
from __future__ import annotations

import asyncio
import hashlib
import html
import ipaddress
import json
import os
import re
import socket
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import curl_cffi
import httpx
from curl_cffi.requests.exceptions import RequestException
from curl_cffi.curl import CURL_WRITEFUNC_ERROR

from .models import CHALLENGE_MARKERS


_FLIGHT_CHUNK = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')
_FLIGHT_PROPS = re.compile(r'\[\s*"\$"\s*,\s*"[^"]+"\s*,\s*null\s*,\s*(\{)')


def unique_object(pairs):
    """Reject ambiguous JSON evidence instead of keeping the last value."""
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


class _Scripts(HTMLParser):
    CDATA_CONTENT_ELEMENTS = (*HTMLParser.CDATA_CONTENT_ELEMENTS, "noscript", "textarea", "title")

    def __init__(self, script_id: str | None = None):
        super().__init__()
        self.script_id = script_id
        self.scripts = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            attrs = dict(attrs)
            kind = (attrs.get("type") or "").strip().lower()
            if self.script_id is not None:
                if attrs.get("id") != self.script_id:
                    return
            elif kind not in ("", "module", "text/javascript", "application/javascript"):
                return
            self.current = (attrs, [])

    def handle_data(self, data):
        if self.current is not None:
            self.current[1].append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.current is not None:
            attrs, parts = self.current
            self.scripts.append((attrs, "".join(parts)))
            self.current = None


def page_scripts(page: str, *, script_id: str | None = None) -> list[tuple[dict, str]]:
    parser = _Scripts(script_id)
    parser.feed(without_templates(page))
    parser.close()
    if script_id is not None and parser.current is not None:
        return []
    return parser.scripts


def json_script(page: str, script_id: str) -> object:
    """Read one complete inline data block, including its plan selectors."""
    scripts = page_scripts(page, script_id=script_id)
    if len(scripts) != 1:
        return None
    attrs, body = scripts[0]
    if "src" in attrs or (attrs.get("type") or "").strip().lower() != "application/json":
        return None
    try:
        return json.loads(body, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        return None


def flight_payload(page: str) -> str:
    """Join the JSON string chunks sent by Next.js to the page's components."""
    chunks = []
    for attrs, script in page_scripts(page):
        if 'src' in attrs or not script.lstrip().startswith('self.__next_f.push('):
            continue
        # Only literal push statements carry component data. An example or a
        # commented-out call can survive after a page has removed a price.
        if not _FLIGHT_CHUNK.sub('', script).strip(' ;\r\n\t'):
            chunks.extend(json.loads(chunk) for chunk in _FLIGHT_CHUNK.findall(script))
    return "".join(chunks)


def flight_props(page: str) -> Iterator[dict]:
    payload = flight_payload(page)
    decoder = json.JSONDecoder()
    for match in _FLIGHT_PROPS.finditer(payload):
        try:
            props, _ = decoder.raw_decode(payload, match.start(1))
        except ValueError:
            continue
        yield props

RECOVERY_SECONDS = 20
RECOVERY_REDIRECTS = 5
RECOVERY_BYTES = 8 * 1024 * 1024
# curl_cffi 0.16.3's Chrome alias recovered SEA-LION after ordinary HTTP403 in
# Actions and a local read on 2026-10-19. Alias contract: github.com/lexiforest/curl_cffi#usage.
# This is HTTP browser impersonation, without a JavaScript runtime.
PROFILE = "chrome"
_evidence: ContextVar[Path | None] = ContextVar("page_read_evidence", default=None)


@contextmanager
def page_evidence(directory: Path):
    """Keep public wall/recovery receipts outside tracked repository files."""
    token = _evidence.set(directory)
    try:
        yield
    finally:
        _evidence.reset(token)


def public_page_url(url: str) -> bool:
    """A page URL, excluding credentials, API routes and private destinations."""
    try:
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        if (parsed.scheme != "https" or parsed.username or parsed.password or parsed.query
                or parsed.port not in (None, 443) or "." not in host
                or host.endswith((".local", ".localhost", ".internal"))
                or host.startswith("api.") or "/v1/" in parsed.path
                or "/api/" in parsed.path or parsed.path.rstrip("/").endswith(("/models", "/catalog"))):
            return False
        try:
            ipaddress.ip_address(host)
        except ValueError:
            return True
        return False
    except ValueError:
        return False


def _addresses(host: str) -> list[str]:
    addresses = sorted({result[4][0] for result in socket.getaddrinfo(
        host, 443, type=socket.SOCK_STREAM)})
    if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise ValueError("page hostname does not resolve exclusively to public addresses")
    return addresses


def browser_challenge(response: httpx.Response) -> bool:
    if "html" not in response.headers.get("content-type", "").lower():
        return False
    raw = response.text.lower()
    if response.status_code == 403:
        return any(marker in raw for marker in CHALLENGE_MARKERS)
    # A normal rendered page can contain a noscript notice or discuss bot
    # checks. On HTTP 200 require the challenge title or its actual machinery.
    title = re.search(r"<title[^>]*>(.*?)</title>", raw, re.S)
    return (title is not None and any(m in title.group(1) for m in CHALLENGE_MARKERS)
            or any(m in raw for m in ("cf-browser-verification", "window._cf_chl_opt", "vercel security checkpoint")))


class _Templates(HTMLParser):
    """Locate inert template ranges without rewriting surrounding source."""

    def __init__(self, text: str):
        super().__init__(convert_charrefs=False)
        self.source = text
        self.lines = [0, *(m.end() for m in re.finditer("\n", text))]
        self.depth = 0
        self.start = 0
        self.ranges = []

    def _source_position(self):
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag, attrs):
        if tag == "template":
            if not self.depth:
                self.start = self._source_position()
            self.depth += 1

    def handle_startendtag(self, tag, attrs):
        # HTML ignores the self-closing flag on non-void template elements.
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == "template" and self.depth:
            self.depth -= 1
            if not self.depth:
                self.ranges.append((self.start, self.source.index(">", self._source_position()) + 1))


def without_templates(text: str) -> str:
    """Remove inert HTML templates, including nested and unclosed manifests.

    Cline's docs ship state in <template data-mint="manifest">, checked
    2026-11-10. Template content is not rendered until explicitly instantiated:
    https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template
    """
    if not re.search(r"<template\b", text, re.I):
        return text
    parser = _Templates(text)
    parser.feed(text)
    parser.close()
    if parser.depth:
        parser.ranges.append((parser.start, len(text)))
    for start, end in reversed(parser.ranges):
        text = text[:start] + " " + text[end:]
    return text


def jsonld_questions(text: str) -> Iterator[tuple[str, str]]:
    """Named FAQ answers, excluding organization and website metadata."""
    def questions(value):
        if isinstance(value, list):
            for item in value:
                yield from questions(item)
        elif isinstance(value, dict):
            answer = value.get('acceptedAnswer')
            if (value.get('@type') == 'Question' and isinstance(value.get('name'), str)
                    and isinstance(answer, dict) and isinstance(answer.get('text'), str)):
                yield value['name'], answer['text']
            for item in value.values():
                if isinstance(item, (list, dict)):
                    yield from questions(item)
    try:
        yield from questions(json.loads(text))
    except (ValueError, TypeError):
        return


class _PageShell(HTMLParser):
    def __init__(self, path: str = ""):
        super().__init__()
        self.indexes = []
        self.body = False
        self.seen_body = False
        self.hidden = 0
        self.text = []
        self.client_bootstrap = False
        self.structured = None
        self.faq = []
        self.path = path.rstrip("/")
        self.noscript = False
        self.prerender_depth = 0
        self.prerender_text = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name") == "framer-search-index":
            self.indexes.append(attrs.get("content", ""))
        if tag == "body":
            self.body = self.seen_body = True
        if tag == 'script':
            self.structured = [] if attrs.get('type', '').lower() == 'application/ld+json' else None
        if (tag == "script" and attrs.get("src")
                and attrs.get("type", "").lower() in ("", "module", "text/javascript", "application/javascript")):
            self.client_bootstrap = True
        # www.tokenrouter.com/docs/conditions-of-use/, checked 2026-12-18:
        # the complete route document is served as a no-JavaScript fallback.
        if tag == "noscript" and self.body and not self.hidden:
            self.noscript = True
        if tag == "div" and self.noscript and self.hidden == 1:
            if self.prerender_depth:
                self.prerender_depth += 1
            elif (self.path and attrs.get("data-prerender-content") == "complete"
                  and (attrs.get("data-prerender-route") or "").rstrip("/") == self.path):
                self.prerender_depth = 1
        if tag in ("script", "style", "noscript"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag == 'script' and self.structured is not None:
            self.faq.extend(answer for _, answer in jsonld_questions(''.join(self.structured)) if answer.strip())
            self.structured = None
        if tag == "div" and self.prerender_depth:
            self.prerender_depth -= 1
            if not self.prerender_depth:
                self.text.extend(self.prerender_text)
                self.prerender_text.clear()
        if tag == "noscript":
            self.noscript = False
            self.prerender_depth = 0
            self.prerender_text.clear()
        if tag in ("script", "style", "noscript"):
            self.hidden = max(0, self.hidden - 1)
        if tag == "body":
            self.body = False

    def handle_data(self, data):
        if self.structured is not None:
            self.structured.append(data)
        if self.body and not self.hidden:
            self.text.append(data)
        elif self.prerender_depth and self.hidden == 1:
            self.prerender_text.append(data)


def empty_framer_page(response: httpx.Response) -> bool:
    """Only an empty body with one explicitly declared public Framer index.

    CodeAnt's https://codeant.ai/cli returned an empty HTTP200 body on
    2026-11-02; the same URL with the existing Chrome profile returned its
    rendered CLI offer. Its site-wide search index is not page evidence.
    """
    if (response.status_code != 200
            or "html" not in response.headers.get("content-type", "").lower()
            or "framer-search-index" not in response.text):
        return False
    parsed = _PageShell()
    parsed.feed(without_templates(response.text))
    if not parsed.seen_body or "".join(parsed.text).strip() or len(parsed.indexes) != 1:
        return False
    index = parsed.indexes[0]
    if not re.fullmatch(r"https://framerusercontent\.com/sites/[A-Za-z0-9_-]+/searchIndex-[A-Za-z0-9_-]+\.json", index):
        return False
    return True


def empty_app_page(response: httpx.Response) -> bool:
    """A client bootstrap and empty body do not supply rendered page text.

    PLaMo's https://plamo.preferredai.jp/info/terms returned this shape on
    2026-11-09; https://www.trae.ai/pricing used async/defer scripts that day.
    LLM7's https://llm7.io had no named mount on 2026-11-24. Structured FAQ
    answers remain page evidence; title and organization metadata do not.
    A title or description cannot establish the page's offer or terms.
    """
    if (not response.is_success
            or "html" not in response.headers.get("content-type", "").lower()):
        return False
    try:
        path = response.url.path
    except RuntimeError:  # An unbound response cannot establish the route.
        path = ""
    parsed = _PageShell(path)
    parsed.feed(without_templates(response.text))
    if not parsed.seen_body or not parsed.client_bootstrap or "".join(parsed.text).strip():
        return False
    return not parsed.faq


def _eligible(response: httpx.Response, client: httpx.Client | httpx.AsyncClient) -> bool:
    if (any(os.environ.get(k) for k in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"))
            or response.status_code not in (200, 403) or response.headers.get("retry-after")
            or client.auth is not None
            or "html" not in response.headers.get("content-type", "").lower()):
        return False
    credentials = ("authorization", "cookie", "x-api-key", "x-goog-api-key")
    # An ordinary redirect can strip query credentials or an Authorization
    # header. Inspect the original chain before starting an anonymous retry.
    for hop in [*response.history, response]:
        if (not public_page_url(str(hop.request.url)) or not public_page_url(str(hop.url))
                or any(h in hop.request.headers or h in client.headers for h in credentials)):
            return False
    return browser_challenge(response) or empty_framer_page(response)


def _receipt(response: httpx.Response, backend: str) -> dict:
    return {"backend": backend, "at": datetime.now(timezone.utc).isoformat(),
            "status": response.status_code, "final_url": str(response.url),
            "content_type": response.headers.get("content-type"),
            "retry_after": response.headers.get("retry-after"),
            "sha256": hashlib.sha256(response.content).hexdigest(),
            "body": response.content}


def _save(url: str, attempts: list[dict]) -> None:
    directory = _evidence.get()
    if directory is None:
        return
    directory.mkdir(parents=True, exist_ok=True)
    stem = uuid.uuid4().hex
    records = []
    for i, attempt in enumerate(attempts):
        record = {k: v for k, v in attempt.items() if k != "body"}
        if "body" in attempt:
            filename = f"{stem}-{i}.raw"
            (directory / filename).write_bytes(attempt["body"])
            record["file"] = filename
        records.append(record)
    (directory / f"{stem}.json").write_text(json.dumps(
        {"url": url, "attempts": records}, indent=2) + "\n")


def _profile_read(url: str, deadline: float, attempts: list[dict]) -> httpx.Response:
    """One fresh anonymous profile request per hop, with guarded redirects."""
    for hop in range(RECOVERY_REDIRECTS + 1):
        if not public_page_url(url):
            raise ValueError("recovery destination is not an anonymous public page")
        host = urlsplit(url).hostname
        addresses = _addresses(host)
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("page recovery budget exhausted")
        # Pin the checked addresses so a DNS change cannot turn this into a
        # private-network fetch. Never copy the original client's headers/auth.
        resolved = ",".join(f"[{a}]" if ":" in a else a for a in addresses)
        chunks, received = [], 0
        def receive(chunk: bytes) -> int:
            nonlocal received
            received += len(chunk)
            if received > RECOVERY_BYTES or time.monotonic() >= deadline:
                return CURL_WRITEFUNC_ERROR
            chunks.append(chunk)
            return len(chunk)
        answer = curl_cffi.get(url, impersonate=PROFILE, timeout=left,
            content_callback=receive,
            allow_redirects=False, headers={"Cache-Control": "no-cache"},
            curl_options={curl_cffi.CurlOpt.PROXY: b"",
                          curl_cffi.CurlOpt.RESOLVE: [f"{host}:443:{resolved}".encode()],
                          curl_cffi.CurlOpt.MAXFILESIZE_LARGE: RECOVERY_BYTES})
        if httpx.URL(answer.url).copy_with(fragment=None) != httpx.URL(url).copy_with(fragment=None):
            raise ValueError("profile transport changed the requested source")
        content = b"".join(chunks) if chunks else answer.content
        if len(content) > RECOVERY_BYTES:
            raise ValueError("recovered page exceeds the body limit")
        # curl has already decoded the body. Preserve its wire encoding as
        # metadata, without asking httpx to decompress the HTML a second time.
        headers = {k: v for k, v in answer.headers.items()
                   if k.lower() not in ("content-encoding", "content-length")}
        response = httpx.Response(answer.status_code, content=content,
            headers=headers, request=httpx.Request("GET", answer.url))
        receipt = _receipt(response, "curl_cffi")
        receipt["wire_content_encoding"] = answer.headers.get("content-encoding")
        attempts.append(receipt)
        if response.status_code not in (301, 302, 303, 307, 308):
            return response
        location = response.headers.get("location")
        if not location or hop == RECOVERY_REDIRECTS:
            raise ValueError("recovery redirect was not completed")
        url = urljoin(url, location)
    raise ValueError("recovery redirect limit exceeded")


def read_public_page(url: str, time_left: float | None) -> httpx.Response:
    """Read a third-party lead without client credentials, pinning every public hop."""
    seconds = min(RECOVERY_SECONDS, time_left) if time_left is not None else RECOVERY_SECONDS
    try:
        return _profile_read(url, time.monotonic() + seconds, [])
    except (RequestException, OSError, ValueError) as exc:
        raise httpx.RequestError(type(exc).__name__) from exc


def _article_text(zones: dict) -> str:
    """Only follow notes and table cells inserted in the article, in reading order."""
    def inserts(key):
        return (op["insert"] for op in zones[key]["ops"])

    def parts():
        for op in zones["0"]["ops"]:
            attrs = op.get("attributes", {})
            if "zoneId" in attrs:
                yield from inserts(attrs["zoneId"])
            elif "aceTable" in attrs:
                rows, cols = attrs["aceTable"].split()
                for row in inserts(rows):
                    for col in inserts(cols):
                        yield from inserts("x" + row["id"] + "x" + col["id"])
            else:
                yield op["insert"]

    return " ".join(value for value in parts() if isinstance(value, str) and value != "*").strip()


def _public_document(response: httpx.Response) -> httpx.Response:
    """Read only the current article in an otherwise empty app.

    https://docs.trae.ai/ide/privacy-mode and /ide/supported-countries-and-regions,
    checked 2026-12-24. Both route loaders carry the same published document.
    Navigation, scripts, link attributes and other routes are not its text.
    """
    prefix = "window._ROUTER_DATA = "
    if (not response.is_success or prefix.encode() not in response.content
            or not empty_app_page(response) or browser_challenge(response)):
        return response
    try:
        payload, = (script[len(prefix):] for attrs, script in page_scripts(response.text)
                    if "src" not in attrs and script.startswith(prefix))
        data = json.loads(payload)
        loaders = data["loaderData"]
        route = loaders["$"]
        page, doc = route["pageDetail"], route["docDetail"]
        if (data.get("errors") or route["isPublic"] is not True
                or doc != loaders["layout"]["docDetail"] or doc["scope"] != "public"
                or doc["deleted"] is not False or doc["visibility"] != 1
                or doc["status"] != 1 or page["status"] != 1
                or page["app_id"] != doc["app_id"] or page["lang"] != doc["lang"]
                or response.url.path.rstrip("/") != f"/{page['path']}/{doc['path']}"):
            return response
        node = doc["content"]
        while "children" in node:
            node, = node["children"]
        if node["componentType"] != "local.component.Text":
            return response
        text = _article_text(node["props"]["value"]["t"])
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError):
        return response
    if not text:
        return response
    article = httpx.Response(response.status_code, html=f"<article>{html.escape(text)}</article>",
                             request=response.request)
    article.extensions["page_read_attempts"] = [_receipt(response, "httpx"),
                                                 _receipt(article, "route-document")]
    return article


def recover_page_sync(client: httpx.Client | httpx.AsyncClient, response: httpx.Response,
                      *, time_left: float | None = None) -> httpx.Response:
    """Keep the direct answer unless a bounded anonymous page read succeeds.

    Callers opt in for page reads only. A reachable page missing a claim, an
    authentication refusal, a rate limit, or a gone page never starts recovery.
    An empty Framer shell is retried only at the same page URL.
    """
    if time_left is not None and time_left <= 0:
        return response
    if not _eligible(response, client):
        return _public_document(response)
    attempts = [_receipt(response, "httpx")]
    seconds = min(RECOVERY_SECONDS, time_left) if time_left is not None else RECOVERY_SECONDS
    result = response
    framer = empty_framer_page(response)
    try:
        recovered = _profile_read(str(response.url), time.monotonic() + seconds, attempts)
        if (recovered.is_success and "html" in recovered.headers.get("content-type", "").lower()
                and not browser_challenge(recovered) and not empty_framer_page(recovered)
                and (not framer or recovered.url == response.url)):
            result = recovered
    except (RequestException, OSError, ValueError, TimeoutError) as exc:
        attempts.append({"backend": "curl_cffi", "at": datetime.now(timezone.utc).isoformat(),
                         "error": str(exc) or type(exc).__name__})
    for attempt in attempts[1:]:
        attempt.update(version=curl_cffi.__version__, profile=PROFILE)
    result.extensions["page_read_attempts"] = attempts
    _save(str(response.request.url), attempts)
    return result


async def recover_page(client: httpx.AsyncClient, response: httpx.Response) -> httpx.Response:
    if not _eligible(response, client):
        return _public_document(response)
    try:
        return await asyncio.wait_for(asyncio.to_thread(recover_page_sync, client, response),
                                      timeout=RECOVERY_SECONDS)
    except TimeoutError:
        return response
