"""Read a Free tariff from the pricing page's own JavaScript data, without executing it."""
from __future__ import annotations

import json
import re

import httpx
from pygments.lexers.javascript import JavascriptLexer
from pygments.token import Punctuation

from .page_reader import browser_challenge, page_scripts
from .source_urls import valid_source_url


def _mime(response: httpx.Response) -> str:
    return response.headers.get("content-type", "").partition(";")[0].strip().lower()


def price_module_url(page: httpx.Response) -> str | None:
    if page.status_code != 200 or _mime(page) not in {"text/html", "application/xhtml+xml"} or browser_challenge(page):
        return None
    sources = [attrs.get("src") for attrs, _ in page_scripts(page.text)
               if (attrs.get("type") or "").strip().lower() == "module"]
    if len(sources) != 1 or not sources[0]:
        return None
    try:
        url = page.url.join(sources[0])
    except httpx.InvalidURL:
        return None
    if (url.scheme, url.host, url.port) != (page.url.scheme, page.url.host, page.url.port):
        return None
    return str(url) if valid_source_url(str(url)) else None


# The Prime table at plamo.preferredai.jp/api (2026-12-11) is an array of
# static records. Decode only the selected literal. Other models, positive
# Standard rates, and executable expressions cannot establish its Free price.
_STRING = r'"(?:[^"\\]|\\.)*"'
_KEY = re.compile(rf'({_STRING})|([A-Za-z_$][\w$]*)(?=\s*:)')
_MODEL = re.compile(rf'(?:\[|,)\s*(\{{)\s*(?:"model"|model)\s*:\s*({_STRING})')


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate price record property")
    return result


def free_module_tariff(body: str, label: str) -> bool:
    target = json.dumps(label, ensure_ascii=False)
    candidates = {m.start(1) for m in _MODEL.finditer(body) if m[2] == target}
    if not candidates:
        return False
    # Only actual object literals count. The same text in comments, strings,
    # template text or regular expressions is not a tariff.
    starts = []
    last = max(candidates)
    for offset, token, value in JavascriptLexer().get_tokens_unprocessed(body):
        if offset > last:
            break
        if offset in candidates and token is Punctuation and value == "{":
            starts.append(offset)
    if len(starts) != 1:
        return False
    # Bound decoding to one static pricing row within the application bundle.
    literal = body[starts[0]:starts[0] + 8192]
    quoted = _KEY.sub(lambda m: m[1] or json.dumps(m[2]), literal)
    try:
        record, end = json.JSONDecoder(object_pairs_hook=_unique).raw_decode(quoted)
        price = record["free"]
        return (quoted[end:].lstrip().startswith((",", "]"))
                and set(price) == {"input", "output"}
                and all(type(price[key]) in (int, float) and price[key] == 0 for key in ("input", "output")))
    except (KeyError, ValueError, TypeError, RecursionError):
        return False


async def module_tariff_finding(home: str, label: str, read) -> str | None:
    """Both verification and release review follow the pricing page's own entry module."""
    page = await read(home)
    asset_url = price_module_url(page) if page is not None else None
    if asset_url:
        asset = await read(asset_url)
        if (asset is not None and asset.status_code == 200
                and _mime(asset) in {"text/javascript", "application/javascript"}
                and free_module_tariff(asset.text, label)):
            return None
    return f"Free input and output prices could not be confirmed for {label}"
