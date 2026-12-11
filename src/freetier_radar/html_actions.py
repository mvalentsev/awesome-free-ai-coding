"""Read the labels of enabled signup actions from public HTML."""
from html.parser import HTMLParser
import re

VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())
_HIDDEN_STYLE = re.compile(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\s*(?:!important\s*)?(?:;|$)", re.I)


class _Actions(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.labels = []

    def handle_starttag(self, tag, attrs):
        if tag in VOID_TAGS:
            return
        attrs = dict(attrs)
        unavailable = (bool(self.stack and self.stack[-1][1])
                       or tag in {"template", "noscript", "script", "style", "textarea", "title"}
                       or any(key in attrs for key in ("hidden", "disabled", "inert"))
                       or any((attrs.get(key) or "").lower() == "true" for key in ("aria-hidden", "aria-disabled"))
                       or bool(_HIDDEN_STYLE.search(attrs.get("style") or "")))
        label = self.stack[-1][2] if self.stack and not unavailable else None
        if not unavailable and (tag == "button" or tag == "a" and (attrs.get("href") or "").strip()
                                or attrs.get("role") == "button" and "tabindex" in attrs):
            label = []
            self.labels.append(label)
        self.stack.append((tag, unavailable, label))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        if self.stack and self.stack[-1][2] is not None:
            self.stack[-1][2].append(data)


def action_labels(body: str) -> set[str]:
    from .quotes import flatten
    parser = _Actions()
    parser.feed(body)
    parser.close()
    return {flatten("".join(parts)) for parts in parser.labels}
