"""Shared validation and identity for source links."""
import re
from urllib.parse import urlparse, urlsplit, urlunsplit


def valid_source_url(value: str, *, schemes: tuple[str, ...] = ('https',)) -> bool:
    if re.search(r'[\x00-\x20\x7f]', value):
        return False
    try:
        parsed = urlparse(value)
        parsed.port  # Reject malformed port numbers as well as malformed hosts.
        return (parsed.scheme in schemes and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None)
    except ValueError:
        return False


def source_url_key(url: str) -> str:
    """Match source aliases while preserving the path's case and query data."""
    parts = urlsplit(url)
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower().removeprefix('www.'),
                      parts.path.rstrip('/'), parts.query, ''))
