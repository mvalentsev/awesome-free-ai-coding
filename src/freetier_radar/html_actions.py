"""Read visible text and the labels of enabled signup actions from public HTML."""
from html.parser import HTMLParser
import re

VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())
_HIDDEN_STYLE = re.compile(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\s*(?:!important\s*)?(?:;|$)", re.I)


class _PageText(HTMLParser):
    def __init__(self, *, actions_only: bool):
        super().__init__()
        self.stack = []
        self.labels = []
        self.actions_only = actions_only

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
        if self.actions_only and not unavailable and (
                tag == "button" or tag == "a" and (attrs.get("href") or "").strip()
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
        if not self.actions_only and not (self.stack and self.stack[-1][1]):
            self.labels.append([data])
        elif self.stack and self.stack[-1][2] is not None:
            self.stack[-1][2].append(data)


def _parts(body: str, *, actions_only: bool):
    parser = _PageText(actions_only=actions_only)
    parser.feed(body)
    parser.close()
    return parser.labels


def visible_text(body: str) -> str:
    return " ".join(text for (text,) in _parts(body, actions_only=False))


def visible_words(body: str) -> set[str]:
    return set(visible_text(body).split())


def action_labels(body: str) -> set[str]:
    from .quotes import flatten
    return {flatten("".join(parts)) for parts in _parts(body, actions_only=True)}
