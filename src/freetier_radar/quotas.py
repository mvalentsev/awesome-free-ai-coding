"""Sourced usage allowances, shared by the existing Limits surfaces and probes."""
from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date
from functools import cached_property
from html.parser import HTMLParser
from typing import TYPE_CHECKING, Literal
from .html_actions import VOID_TAGS
from .source_urls import valid_source_url
from .words import contains_phrase

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

if TYPE_CHECKING:
    import httpx
    from .models import Entry
    from .prober import SourceReader

UNKNOWN_RECHECK_DAYS = 7
_COUNT = r'(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]*)'
# Shared model tables can have columns beyond the selected binding. Keep their
# expansion bounded too; exact quota tables use their smaller bound width.
MAX_TABLE_COLUMNS = 1000
RATE_UNITS = {'RPM': ('requests', 'minute'), 'RPD': ('requests', 'day'),
              'RPS': ('requests', 'second'), 'TPM': ('tokens', 'minute'),
              'TPD': ('tokens', 'day')}


def review_due(reviewed_on: date, today: date, *, days: int = UNKNOWN_RECHECK_DAYS) -> bool:
    """Whether a manual review is future-dated or its review window has ended."""
    return not 0 <= (today - reviewed_on).days < days


class QuotaCatalogField(BaseModel):
    model_config = ConfigDict(extra='forbid')
    collection: str = Field(pattern=r'^[A-Za-z_][\w]*$')
    where: dict[str,str] = Field(min_length=1)
    field: Literal['rpm','rpd','tpm','tpd','rps']


class QuotaScriptField(BaseModel):
    """A numeric allowance in one explicitly selected JSON plan record."""
    model_config = ConfigDict(extra='forbid')
    script_id: str = Field(min_length=1)
    collection: str = Field(pattern=r'^[\w./-]+$')
    where: dict[str, str] = Field(min_length=1)
    field: str = Field(pattern=r'^[\w./-]+$')

    @property
    def selector(self) -> tuple[str, str, tuple[tuple[str, str], ...]]:
        return self.script_id, self.collection, tuple(sorted(self.where.items()))


def json_field(value: object, path: str, *, missing: object = None) -> object:
    for key in path.split('.'):
        if not isinstance(value, dict) or key not in value:
            return missing
        value = value[key]
    return value


class SourceDocument:
    """Parse the same response once for its quotes and scoped allowances."""

    def __init__(self, body: str):
        self.body = body
        self._scripts = {}
        self._plans = {}
        self._tables = {}

    @cached_property
    def texts(self) -> list[str]:
        from .quotes import page_texts
        return page_texts(self.body)

    @cached_property
    def catalog(self) -> dict[str, list[dict]]:
        import httpx
        from .prober import _catalog_items, _model_id
        items = _catalog_items(httpx.Response(200, text=self.body)) or []
        by_id = {}
        for item in items:
            by_id.setdefault(_model_id(item), []).append(item)
        return by_id

    def tables(self, width: int) -> list[dict]:
        if width not in self._tables:
            self._tables[width] = _read_tables(self.body, width)
        return self._tables[width]

    def script_matches(self, quota: UsageQuota) -> bool:
        from .page_reader import json_script
        binding = quota.script_field
        if binding is None:
            return False
        key = binding.selector
        if key not in self._plans:
            if binding.script_id not in self._scripts:
                self._scripts[binding.script_id] = json_script(self.body, binding.script_id)
            rows = json_field(self._scripts[binding.script_id], binding.collection)
            if not isinstance(rows, list):
                return False
            matches = [row for row in rows if isinstance(row, dict)
                       and all(json_field(row, k) == v for k, v in binding.where.items())]
            self._plans[key] = matches[0] if len(matches) == 1 else None
        value = json_field(self._plans[key], binding.field)
        return type(value) in (int, float) and value == quota.amount


class QuotaTable(BaseModel):
    model_config = ConfigDict(extra='forbid')
    headers: list[str] = Field(min_length=2)
    column: str
    rows: list[str] = Field(min_length=1)
    row_column: int = Field(default=0, ge=0)
    where: dict[str,str] = Field(default_factory=dict)
    cell_part: str = ''
    active_tab: str = ''
    active_class: str = ''

    @model_validator(mode='after')
    def _binding(self):
        if len(set(self.headers)) != len(self.headers) or self.column not in self.headers[1:]:
            raise ValueError('quota table needs unique headers and a value column')
        if self.row_column >= len(self.headers):
            raise ValueError('quota table row column is outside the headers')
        if set(self.where) - set(self.headers):
            raise ValueError('quota table row conditions need named columns')
        if bool(self.active_tab) != bool(self.active_class):
            raise ValueError('quota table selected tab needs its exact class')
        return self


class _Tables(HTMLParser):
    """Keep cells, headers and selected tabs together, including split tables."""
    def __init__(self, max_columns: int = MAX_TABLE_COLUMNS):
        super().__init__()
        self.max_columns = max_columns
        self.tables, self.current, self.row, self.cell, self.button = [], None, None, None, None
        self.stack, self.spans = [], {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        semantic = {'table':'table','row':'tr','columnheader':'th','cell':'td'}.get(attributes.get('role'),tag)
        if tag not in VOID_TAGS:
            self.stack.append(semantic)
        tag = semantic
        if tag == 'table':
            self.current = {'headers': [], 'rows': [], 'tabs': [], 'valid': True}
            self.spans = {}
        elif self.current is not None:
            if tag == 'tr':
                self.row = []
            elif tag in ('th','td') and self.row is not None:
                try:
                    rows = int(attributes.get('rowspan', '1'))
                    cols = int(attributes.get('colspan', '1'))
                except (ValueError, TypeError):
                    rows = cols = 0
                # The binding supplies the table width. Reject ambiguous spans
                # and wider tables before allocating columns from remote HTML.
                if rows < 1 or not 1 <= cols <= self.max_columns:
                    self.current['valid'] = False
                    return
                kind = 'group' if tag == 'th' and (attributes.get('scope') or '').lower() == 'colgroup' else tag
                self.cell = [kind, [], rows, cols]
            elif tag == 'button':
                self.button = [dict(attrs).get('class','').split(), []]

    def handle_data(self, data):
        if self.cell is not None:
            self.cell[1].append(data)
        if self.button is not None:
            self.button[1].append(data)

    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = self.stack.pop() if self.stack else tag
        if self.current is None:
            return
        if not self.current['valid']:
            if tag == 'table':
                self.tables.append(self.current)
                self.current, self.row, self.cell, self.button = None, None, None, None
            return
        if tag == 'button' and self.button is not None:
            self.current['tabs'].append((self.button[0], ' '.join(''.join(self.button[1]).split())))
            self.button = None
        elif tag in ('th','td') and self.cell is not None:
            self.row.append((self.cell[0], ' '.join(''.join(self.cell[1]).split()),self.cell[2],self.cell[3]))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            expanded, column = [], 0
            def carried():
                nonlocal column
                while column in self.spans:
                    value, left = self.spans[column]
                    expanded.append(value)
                    if left == 1:del self.spans[column]
                    else:self.spans[column] = (value,left-1)
                    column += 1
            for _,value,rows,cols in self.row:
                carried()
                if column + cols > self.max_columns:
                    self.current['valid'] = False
                    self.row = None
                    return
                for _ in range(cols):
                    expanded.append(value)
                    if rows > 1:self.spans[column] = (value,rows-1)
                    column += 1
            carried()
            if self.row and all(cell[0] != 'td' for cell in self.row):
                headers = self.current['headers']
                # A full-width section title leaves the columns in place.
                # A new layout must never relabel cells already collected.
                section = (len(self.row) == 1 and self.row[0][0] == 'group'
                           and self.row[0][2:] == (1, len(headers)))
                if not section and self.current['rows'] and headers != expanded:
                    self.current['valid'] = False
                elif not section:
                    self.current['headers'] = expanded
            elif expanded:
                self.current['rows'].append(expanded)
            self.row = None
        elif tag == 'table':
            self.tables.append(self.current)
            self.current, self.row, self.cell, self.button = None, None, None, None


def _read_tables(body: str, width: int) -> list[dict]:
    from .page_reader import without_templates
    body = without_templates(body)
    parser = _Tables(width)
    try:
        parser.feed(body)
    except (ValueError, TypeError):
        return []
    tables = parser.tables
    if not tables:
        lines = body.splitlines()
        for i,line in enumerate(lines[:-1]):
            if '|' in line and re.fullmatch(r'[\s|:\-]+',lines[i+1]) and '-' in lines[i+1]:
                def cells(value):return [v.strip().strip('`*') for v in value.strip().strip('|').split('|')]
                rows = []
                for next_line in lines[i+2:]:
                    if '|' not in next_line:break
                    rows.append(cells(next_line))
                tables.append({'headers':cells(line),'rows':rows,'tabs':[]})
    return tables


def table_values(body: str | SourceDocument, binding: QuotaTable) -> list[tuple[str, str]]:
    """Resolve exact model/plan cells; missing or duplicate cells stay visible."""
    document = SourceDocument(body) if isinstance(body, str) else body
    header, tabs, matches = [], [], []
    for table in document.tables(len(binding.headers)):
        if not table.get('valid', True):
            header, tabs = [], []
            continue
        if table['headers']:
            header, tabs = table['headers'], table['tabs']
        if header != binding.headers:
            continue
        if binding.active_tab and not any(binding.active_class in classes and text == binding.active_tab
                                          for classes, text in tabs):
            continue
        column = header.index(binding.column)
        for row in table['rows']:
            if any(header.index(name) >= len(row) or row[header.index(name)] != value
                   for name,value in binding.where.items()):
                continue
            if len(row) > binding.row_column and row[binding.row_column] in binding.rows:
                matches.append((row[binding.row_column], row[column] if column < len(row) else ''))
    return matches


def _table_changes(body: SourceDocument, quota: UsageQuota) -> list[str]:
    binding = quota.table
    matches = table_values(body, binding)
    notes = []
    for row in binding.rows:
        values = [value for name, value in matches if name == row]
        if binding.cell_part:
            valid = values == [binding.cell_part]
        else:
            valid = len(values) == 1 and _numbers(values[0]) == {quota.amount}
        if not valid:
            notes.append(f'quota table {row} / {binding.column}: changed, ambiguous or unreadable cell')
    return notes


_NUMBER_WORDS = {'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,
                 'nine':9,'ten':10,'eleven':11,'twelve':12,'fifteen':15,'twenty':20}


def _numbers(text: str) -> set[float]:
    # https://docs.volcengine.com/docs/ark/free-tokens-only-mode?lang=zh
    # checked 2026-12-30. Only expand w as 万 in a Chinese token allowance.
    text = re.sub(r'(?<=\d)w(?=\s+tokens?\s+免费(?:推理)?额度)', '万', text)
    # LLMTR uses Turkish "500.000" and "500 bin" for its daily token cap:
    # https://llmtr.com/blog/shanghai-ai-lab-modelleri-intern-s2-atria-dawn-agents-a1-sage
    # checked 2026-10-23. Require Turkish context for ambiguous dot grouping;
    # keep English decimals and fractional prices such as 0.001 unchanged.
    if re.search(r'\b(?:günde|günlük|kişi|hesap|bin|milyon)\b', text, re.I):
        text = re.sub(r'(?<![a-zA-Z0-9_.])([1-9]\d{0,2}(?:\.\d{3})+)(?!\d|\.\d)',
                      lambda m: m[1].replace('.', ''), text)
    values = set()
    for m in re.finditer(r'(?<![a-zA-Z0-9_.])([0-9][0-9,]*(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?)\s*(million|milyon|thousand|bin\b|[mk]\b|万|亿)?', text, re.I):
        scale = {'million':1e6,'milyon':1e6,'m':1e6,'thousand':1e3,'bin':1e3,'k':1e3,'万':1e4,'亿':1e8}.get((m[2] or '').lower(),1)
        values.add(float(m[1].replace(',',''))*scale)
    modifiers = r'(?:concurrent|free(?:[ -]model)?|queued(?:\s+or\s+running)?|running|outstanding)'
    for m in re.finditer(r'\b('+'|'.join(_NUMBER_WORDS)+r')[ -]+(?:'+modifiers+r'\s+)*((?:short\s+)?requests?|calls?|credits?|tasks?|reviews?|seconds?|minutes?|days?|weeks?|months?|hours?|dollars?|tokens?)\b',text,re.I):
        values.add(_NUMBER_WORDS[m[1].lower()])
    return values


class UsageQuota(BaseModel):
    model_config = ConfigDict(extra='forbid')

    @property
    def script_scalar(self) -> str | None:
        """Only an exact integer property can stand in for a literal source quote."""
        if self.read == 'script-field' and self.script_field:
            leaf = re.escape(self.script_field.field.split('.')[-1])
            if match := re.fullmatch(rf'"{leaf}"\s*:\s*([1-9][0-9]*)', self.quote):
                return match[1]
        return None

    def payment_tier(self) -> tuple[str, str, str] | None:
        """Return exact selectors from a single quoted payment tier."""
        if self.read != 'page':
            return None
        # https://getheli.ru/free, checked 2026-12-31. The second pair
        # applies only after funding the account.
        tier = re.fullmatch(
            rf'(после пополнения баланса) — (?P<minute>{_COUNT} запросов/мин) и (?P<day>{_COUNT} запросов/сутки)',
            self.quote)
        condition = 'After a top-up' if tier else ''
        if not tier:
            tier = re.fullmatch(
                r'("min_paid_usd":(?:0|[1-9][0-9]*),)(?P<minute>"rpm":[1-9][0-9]*),(?P<day>"rpd":[1-9][0-9]*)}',
                self.quote)
        if tier:
            if self.unit != 'requests' or self.period not in tier.groupdict() or self.window != 1:
                raise ValueError('quota unit and period must match the quoted request tier')
            return tier[1], tier[self.period], condition
        # https://inferall.ai/docs/rate-limits, checked 2026-12-24.
        if upgrade := re.fullmatch(
                rf'(the \${_COUNT} [a-z -]+) raises that to (?P<rate>{_COUNT} (?:chat )?(?:calls|requests) a day)',
                self.quote):
            unit, condition = 'requests', f'After {upgrade[1]}'
        # https://www.qiniu.com/ai/free-models/conatus-2026, checked 2026-12-30.
        elif upgrade := re.fullmatch(
                rf'(任意一笔大于 (?P<cny>{_COUNT}) 元且已到账的充值（多笔不累计）)后提升至(?P<rate>每日 {_COUNT} 亿 Token)',
                self.quote):
            unit, condition = 'tokens', f'After a single settled top-up above CNY {upgrade["cny"]}'
        else:
            return None
        if self.unit != unit or self.period != 'day' or self.window != 1:
            raise ValueError('quota unit and period must match the daily upgrade')
        return upgrade[1], upgrade['rate'], condition

    def quoted_interval(self) -> tuple[str, str] | None:
        """Select the value and window together, so neither needs a second copy."""
        if not (self.amount_from_quote and self.window_from_quote):
            return None
        pattern = {
            'requests': r'(?P<value>\w+ requests?) every (?P<period>\w+ \w+)',
            'USD': rf'(?P<period>every [1-9]\d* [a-z]+) (?P<value>[$]{_COUNT}(?:\.\d+)?)',
            'credits': (rf'(?:[a-z ]+ )?(?P<value>{_COUNT} (?:AI )?credits?) '
                        r'(?P<period>(?:per |/ )[1-9]\d*[ -][a-z]+)\.?'),
            'tokens': (rf'(?P<value>{_COUNT}[KM]? tokens) in any (?P<period>[1-9]\d* [a-z]+)'
                       if self.rolling else None),
        }.get(self.unit)
        if pattern and (parts := re.fullmatch(pattern, self.quote, re.I)):
            return parts['value'], parts['period'].removeprefix('/ ')
        return None

    def quoted_rate(self) -> str | None:
        """Select a rate only when the complete clause identifies its unit and period."""
        if self.read != 'page':
            return None
        count = _COUNT
        # A plan can publish request and token limits on the same line.
        # Keep the label in the evidence even when a paid plan repeats a rate.
        rate = rf'{count} (?:{"|".join(RATE_UNITS)})'
        if pair := re.fullmatch(rf'[^:\n]+: ({rate}), ({rate})', self.quote, re.I):
            matches = [part for part in pair.groups()
                       if RATE_UNITS[part.split()[-1].upper()] == (self.unit, self.period)]
            if self.window != 1 or len(matches) != 1:
                raise ValueError('quota unit and period must select one labeled rate')
            return matches[0]
        # https://vaaya.ai/terms, checked 2026-12-25. Keep both caps and
        # the account scope together, even if a comparison repeats one cap.
        mixed = rf'(?P<day>{count} tokens a day) and (?P<minute>{count} requests a minute) per account'
        if match := re.fullmatch(mixed, self.quote, re.I):
            if (self.scope != 'account' or self.window != 1
                    or (self.unit, self.period) not in (('tokens', 'day'), ('requests', 'minute'))):
                raise ValueError('quota must match the quoted account rate, unit and period')
            return match[self.period]
        # https://nexroute.run/, checked 2026-12-30. Both account limits
        # have the same period, so select the amount by unit.
        daily = rf'Per day by e-mail (?P<tokens>{count} tokens) (?P<requests>{count} requests)'
        if match := re.fullmatch(daily, self.quote, re.I):
            if (self.scope != 'account' or self.period != 'day' or self.window != 1
                    or self.unit not in match.groupdict()):
                raise ValueError('quota must match the daily account limits')
            return match[self.unit]
        if self.unit != 'requests':
            return None
        for pattern in (
            rf'(?P<minute>{count} requests/minute) and (?P<hour>{count} requests/hour)(?: per [^0-9./]+)?\.?',
            rf'(?:[A-Za-z ]+ )?(?P<minute>{count} requests a minute), (?P<day>{count} a day)\.?',
            rf'(?P<minute>{count} запросов в минуту) и (?P<day>{count} запросов в сутки)',
            rf'(?:[A-Za-z /]+ )?(?P<minute>{count} requests per minute) '
            rf'(?P<hour>{count} requests per hour) (?P<day>{count} requests per day)(?: {count})?',
        ):
            if match := re.fullmatch(pattern, self.quote, re.I):
                if self.window != 1 or self.period not in match.groupdict():
                    raise ValueError('quota period must match a rate in the quoted limits')
                return match[self.period]
        return None

    amount: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    amount_from_quote: bool = Field(default=False, strict=True, exclude_if=lambda v: not v)
    unit: Literal['requests','queries','tokens','neurons','credits','USD','tasks','one-hour sessions','list-price value','usage',
                  'messages','completions','edit predictions','points','CUH','input tokens','output tokens',
                  'Hypercredits','AnyTokens','weighted units','interactions','INR','reviews','sessions','lines']
    period: Literal['second','minute','hour','day','week','month','one-time','concurrent'] | None = None
    window: int = Field(default=1, gt=0, exclude_if=lambda v: v == 1)
    window_from_quote: bool = Field(default=False, strict=True, exclude_if=lambda v: not v)
    rolling: bool = Field(default=False, exclude_if=lambda v: not v)
    scope: Literal['account','person','ip','account-model','project','key','unspecified','ip-model',
                   'organization','organization-model','project-model','key-model','plan','team','workspace','repository',
                   'endpoint','disputed']
    state: Literal['variable','unmetered','account-specific','disputed'] | None = None
    label: str = Field(default='', max_length=120, exclude_if=lambda v: not v)
    condition: str = Field(default='', max_length=200, exclude_if=lambda v: not v)
    condition_quote: str = Field(default='', exclude_if=lambda v: not v)
    reset: str = Field(default='', max_length=200, exclude_if=lambda v: not v)
    source: str
    quote: str = Field(min_length=3)
    value_phrase: str = Field(default='', exclude_if=lambda v: not v)
    period_quote: str = Field(default='', exclude_if=lambda v: not v)
    read: Literal['page','catalog','constant','table','catalog-field','script-field'] = Field(default='page', exclude_if=lambda v: v == 'page')
    constant: str | None = None
    table: QuotaTable | None = None
    catalog_field: QuotaCatalogField | None = None
    script_field: QuotaScriptField | None = None
    follow: dict[str,str] | None = None
    model_ids: list[str] = Field(default_factory=list, exclude_if=lambda v: not v)
    families: list[str] = Field(default_factory=list, exclude_if=lambda v: not v)
    reviewed_on: date | None = None

    @model_validator(mode='after')
    def _one_model_namespace(self):
        if self.families and (self.model_ids or self.is_catalog):
            raise ValueError('family quotas do not name callable catalog IDs')
        if len(set(self.families)) != len(self.families):
            raise ValueError('quota families must be distinct')
        return self

    @property
    def subjects(self) -> list[str]:
        return self.model_ids or self.families

    @property
    def needs_review(self) -> bool:
        return (self.read == 'script-field' or self.amount is None or self.period is None
                or self.state is not None or self.scope in ('unspecified', 'disputed'))

    @property
    def is_catalog(self) -> bool:
        return self.read in ('catalog', 'catalog-field')

    @field_validator('amount', mode='before')
    @classmethod
    def _numeric_amount(cls, value):
        if isinstance(value, bool):
            raise ValueError('quota.amount is a number, not a boolean')
        return value

    @field_validator('source')
    @classmethod
    def _http_source(cls, value):
        if not valid_source_url(value, schemes=('http','https')):
            raise ValueError('quota.source needs a public HTTP source without credentials')
        return value

    @field_validator('follow')
    @classmethod
    def _source_index(cls, value):
        if value is None:return value
        from .models import Follow
        if set(value) - {'field','suffix'}:
            raise ValueError('quota source index accepts only field and suffix')
        return Follow.model_validate(value).model_dump()

    @model_validator(mode='after')
    def _evidence(self):
        if '…' in self.quote or '...' in self.quote:
            raise ValueError('quota.quote needs one complete source fragment')
        fixed = self.amount_from_quote or self.amount is not None
        # Keep the complete label for source checks but exclude its version from the cap.
        labeled = re.fullmatch(rf'[^:\n]+: ({_COUNT}) ([A-Za-z]+)', self.quote) if fixed and self.read == 'page' else None
        selected_amount = self.script_scalar if fixed else None
        if selected_amount:
            self.amount_from_quote = True
        if labeled and (units := RATE_UNITS.get(labeled[2].upper())):
            if units != (self.unit, self.period) or self.window != 1:
                raise ValueError('quota unit and period must match the labeled rate')
            if self.value_phrase and self.value_phrase not in (self.quote, self.quote[labeled.start(1):]):
                raise ValueError('quota value_phrase must include the labeled rate')
            self.value_phrase = self.value_phrase or self.quote
            self.amount_from_quote = True
            selected_amount = labeled[1]
        selected = self.quoted_rate() if fixed else None
        if selected:
            if self.value_phrase and self.value_phrase != selected:
                raise ValueError('quota value_phrase must match the rate for its period')
            self.value_phrase = selected
        if fixed and (tier := self.payment_tier()):
            threshold, rate, condition = tier
            if self.condition_quote and self.condition_quote != threshold:
                raise ValueError('quota condition must match the quoted payment threshold')
            if not _numbers(self.condition).issubset(_numbers(threshold)):
                raise ValueError('quota condition numbers must match the quoted payment threshold')
            if self.value_phrase and self.value_phrase != rate:
                raise ValueError('quota value_phrase must match the rate for its period')
            if condition:
                if self.condition and self.condition != condition:
                    raise ValueError('quota condition must match the quoted upgrade')
                self.condition = condition
            self.condition_quote, self.value_phrase = threshold, rate
        if self.window_from_quote:
            if not (self.value_phrase or self.period_quote) and (parts := self.quoted_interval()):
                self.value_phrase, self.period_quote = parts
            phrase = ' '.join(self.period_quote.casefold().split())
            interval = re.fullmatch(r'(?:(?:per|every) )?([1-9][0-9]*|[a-z]+(?=[ -]))[ -]?(s|seconds?|minutes?|hours?|days?|weeks?|months?)',
                                    phrase)
            unit = ('second' if interval[2] == 's' else interval[2].removesuffix('s')) if interval else None
            if interval is None or unit != self.period or not (interval[1].isdigit() or interval[1] in _NUMBER_WORDS):
                raise ValueError('quota.period_quote needs one positive whole interval in quota.period units')
            quoted = ' '.join(self.quote.casefold().split())
            if not re.search(r'(?<![\w.,])' + re.escape(phrase) + r'(?!\w)', quoted):
                raise ValueError('quota.period_quote must occur in the quota quote')
            window = int(interval[1]) if interval[1].isdigit() else _NUMBER_WORDS[interval[1]]
            if 'window' in self.model_fields_set and self.window != window:
                raise ValueError('quota.window does not match the interval in its source phrase')
            self.window = window
        if fixed and self.read == 'table' and self.table and self.table.cell_part:
            self.amount_from_quote = True
        if self.amount_from_quote:
            if self.read == 'table' and self.table and self.table.cell_part:
                phrase = self.table.cell_part
                rates = re.fullmatch(rf'(?P<minute>{_COUNT})/min, (?P<hour>{_COUNT})/hr, (?P<day>{_COUNT})/day', phrase)
                if rates:
                    if self.unit != 'requests' or self.period not in rates.groupdict() or self.window != 1:
                        raise ValueError('quota unit and period must match the request rates in the cell')
                    phrase = rates[self.period]
                elif phrase.count('/') > 1:
                    raise ValueError('ambiguous request rates in the table cell')
                rate = re.fullmatch(r'([1-9]\d*), on a ([1-9]\d*)-second sliding window', phrase)
                if rate:
                    seconds = {'second': 1, 'minute': 60, 'hour': 3600}.get(self.period)
                    if not seconds or seconds * self.window != int(rate[2]):
                        raise ValueError('quota period must match the sliding window in its cell')
                    phrase = rate[1]
            elif selected_amount or self.read in ('page', 'catalog'):
                phrase = selected_amount or self.value_phrase or self.quote
            else:
                raise ValueError('quota.amount_from_quote needs a page or catalog quote or an exact table cell')
            values = _numbers(phrase)
            if len(values) != 1 or not 0 < (amount := next(iter(values))) < float('inf'):
                raise ValueError('quota.amount_from_quote needs one positive amount in its source phrase')
            if self.amount is not None and self.amount != amount:
                raise ValueError('quota.amount does not match the amount in its source phrase')
            self.amount = amount
        if self.amount is not None and self.read not in ('table','catalog-field','script-field') and self.amount not in _numbers(self.quote):
            raise ValueError('quota.amount is not a number in its source quote')
        if self.window > 1 and self.window not in _numbers(self.quote):
            raise ValueError('quota.window is not a number in its source quote')
        if bool(self.condition) != bool(self.condition_quote):
            raise ValueError('quota.condition needs its condition_quote')
        if not _numbers(self.condition).issubset(_numbers(self.quote + ' ' + self.condition_quote)):
            raise ValueError('quota condition numbers need source evidence')
        if self.amount is not None and self.read not in ('constant','table','catalog-field','script-field'):
            phrase = self.value_phrase
            if not phrase:
                numbers = re.findall(r'(?<![\w.])[0-9][0-9,]*(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?', self.quote, re.I)
                if len(numbers) != 1:
                    raise ValueError('a multi-number quota quote needs a specific value_phrase')
                phrase = self.quote
            if not contains_phrase(' '.join(self.quote.casefold().split()), ' '.join(phrase.casefold().split())):
                raise ValueError('quota.value_phrase must be part of its source quote')
            amounts = _numbers(phrase)
            if self.amount not in amounts:
                raise ValueError('quota.amount is not the number in its value_phrase')
            # A fixed page or catalog amount already verified against a single
            # value can be reconstructed on every load. Never infer a missing cap.
            if len(amounts) == 1:
                self.amount_from_quote = True
            units = {'requests':r'\b(?:requests?|(?:api )?calls?|запросов)\b|(?<![a-z])(?:rpm|rpd|rps|req)(?![a-z])|请求|调用',
                     'USD':r'\$|\b(?:USD|dollars?)\b', 'INR':r'₹|\bINR\b',
                     'credits':r'\b(?:credits?|Hypercredits?)\b|积分|魔粒',
                     'Hypercredits':r'\bhypercredits?\b',
                     'completions':r'\b(?:completions?|autocompletion)\b',
                     'tokens':r'\btokens?\b|(?<![a-z])(?:tpm|tpd)(?![a-z])',
                     'tasks':r'\btasks?\b','reviews':r'\breviews?\b','messages':r'\bmessages?\b', 'points':r'\bpoints?\b|积分',
                     'one-hour sessions':r'\bone.hour sessions?\b', 'sessions':r'\bsessions?\b',
                     'list-price value':r'\b(?:list.price|value.based)\b'}.get(self.unit, r'\b' + self.unit + r'\b')
            periods = {'second':r'\b(?:seconds?|secs?|rps)\b',
                       'minute':r'\b(?:minutes?|min|menit|rpm|tpm|минуту|мин)\b', 'hour':r'\b(?:hours?|rph)\b|小时',
                       'day':r'\b(?:days?|daily|hari|rpd|günde|günlük|сутки)\b|每天|每日|24小时', 'week':r'\b(?:weeks?|weekly)\b|周',
                       'month':r'\b(?:months?|monthly|mo)\b|每月|月',
                       'one-time':r'\b(?:one.time|sign.?up|welcome|initial|new accounts?|new users?|registration|trials?|preview|once|first time|account starts with)\b|注册|首次|试用|仅可领取一次|在关闭后无法重新开启',
                       'concurrent':r'\b(?:concurrent|concurrency|simultaneous|simultaneously|in flight|at a time|at once)\b|并发',
                       None:''}[self.period]
            period_evidence = self.period_quote or phrase
            unit_phrase = phrase
            if self.unit == 'input tokens' and re.search(
                    re.escape(phrase) + r'\s+and\s+[\d,]+\s+output tokens?\b', self.quote, re.I
            ) and phrase.casefold().endswith(' input'):
                # In "N input and M output tokens", both counts share the noun.
                unit_phrase += ' tokens'
            if selected and self.unit == 'requests' and selected.lower().endswith(' a day'):
                unit_phrase += ' requests'
            if not re.search(units, unit_phrase, re.I) or (periods and not re.search(periods, period_evidence, re.I)):
                raise ValueError('quota unit and period need evidence in their source quote')
        if self.needs_review and self.reviewed_on is None:
            if self.read == 'script-field':
                raise ValueError('script fields need a dated unit/period review')
            raise ValueError('an unresolved quota needs a dated review')
        if self.state in ('variable','unmetered','account-specific') and self.amount is not None:
            raise ValueError('a variable, unmetered or account-specific allowance has no fixed amount')
        if self.state == 'unmetered' and not re.search(r'\b(?:unlimited|unmetered)\b|无限|不限量',self.quote,re.I):
            raise ValueError('unmetered usage needs explicit source evidence')
        if self.read == 'catalog' and not self.model_ids:
            raise ValueError('catalog quotas must name exact model_ids')
        if self.read == 'constant':
            if not self.constant or not re.fullmatch(r'[A-Za-z_$][\w$]*', self.constant):
                raise ValueError('constant quotas need a JavaScript constant name')
            if self.amount is None:
                raise ValueError('constant quotas need a numeric amount')
            for suffix, period in (('_RPM', 'minute'), ('_RPD', 'day')):
                if self.constant.endswith(suffix) and (self.unit != 'requests' or self.period != period):
                    raise ValueError('quota units do not match the source constant')
        elif self.constant is not None:
            raise ValueError('quota.constant requires read=constant')
        if self.read == 'table':
            if not self.table or self.amount is None:
                raise ValueError('table quotas need an amount and a cell binding')
            if self.table.column in RATE_UNITS:
                if RATE_UNITS[self.table.column] != (self.unit,self.period) or self.window != 1:
                    raise ValueError('quota unit and period must match the table column')
            else:
                # The fragment includes the table's unit/window heading when
                # the columns are plan names rather than unit abbreviations.
                unit = {'requests':r'requests?|calls?|req|rpm|rpd|rps|chat/completions','tokens':r'tokens?',
                        'credits':r'credits?', 'tasks':r'tasks?'}.get(self.unit,self.unit)
                period = {'day':r'daily|days?|24 hours','concurrent':r'concurrent',
                          'minute':r'minutes?|min|rpm','second':r'seconds?|\d+s\b',
                          'month':r'months?|monthly','hour':r'hours?|hr'}.get(self.period,self.period or '')
                heading = ' '.join((self.quote, *self.table.rows, self.table.column,
                                    self.period_quote, self.table.cell_part))
                if not re.search(unit,heading,re.I) or not re.search(period,self.period_quote or heading,re.I):
                    raise ValueError('quota table unit and period need a source heading')
        elif self.table is not None:
            raise ValueError('quota.table requires read=table')
        if self.read == 'catalog-field':
            if not self.catalog_field or not self.model_ids or self.amount is None:
                raise ValueError('catalog fields need a numeric cap, exact models and tier selector')
            if RATE_UNITS[self.catalog_field.field.upper()] != (self.unit,self.period) or self.window != 1:
                raise ValueError('quota unit and period must match the catalog field')
        elif self.catalog_field is not None:
            raise ValueError('quota.catalog_field requires read=catalog-field')
        if self.read == 'script-field':
            if self.script_field is None or self.amount is None:
                raise ValueError('script fields need a numeric amount and plan selector')
        elif self.script_field is not None:
            raise ValueError('quota.script_field requires read=script-field')
        if self.period in ('one-time','concurrent',None) and (self.window != 1 or self.rolling):
            raise ValueError('a grant, concurrent ceiling or unknown period has no recurring or rolling window')
        return self


def quota_changes(body: str | SourceDocument | None, quota: UsageQuota) -> list[str]:
    from .quotes import flatten
    if quota.follow:
        return ['quota source index could not be resolved to its current document']
    if body is None:
        return ['source unreadable']
    document = SourceDocument(body) if isinstance(body, str) else body
    # A numeric JSON property is read on the selected plan below. Searching
    # the entire payload again would also test the serializer's whitespace.
    evidence = ((None if quota.script_scalar else quota.quote, 'quote'), (quota.reset, 'reset'),
                (quota.condition_quote, 'condition'), (quota.period_quote, 'renewal/grant evidence'))
    phrases = [(flatten(phrase), label) for phrase, label in evidence if phrase]
    if quota.read == 'catalog':
        notes = []
        for mid in quota.model_ids:
            matches = document.catalog.get(mid, [])
            if len(matches) > 1:
                notes.append(f'{mid}: ambiguous quota evidence for duplicate catalog ID')
                continue
            if not matches:
                notes.append(f'{mid}: quota model missing from catalog')
                continue
            model = matches[0]
            text = flatten(str(model.get('description') or model.get('desc') or ''))
            if not all(contains_phrase(text, phrase) for phrase, _ in phrases):
                notes.append(f'{mid}: quota quote no longer in this model description')
        return notes
    notes = []
    for phrase, label in phrases:
        if not any(contains_phrase(text, phrase) for text in document.texts):
            notes.append(f'quota {label} no longer on its source')
    if quota.read == 'constant':
        values = re.findall(r'\bconst\s+' + re.escape(quota.constant) + r'\s*=\s*([0-9]+(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?)\s*[;,]', document.body, re.I)
        if not values:
            notes.append(f'quota constant {quota.constant} unreadable')
        elif any(float(value) != quota.amount for value in values):
            notes.append(f'quota constant {quota.constant}={", ".join(dict.fromkeys(values))} (recorded {quota.amount:g})')
    if quota.read == 'table':
        notes.extend(_table_changes(document, quota))
    if quota.read == 'catalog-field':
        binding = quota.catalog_field
        for mid in quota.model_ids:
            models = document.catalog.get(mid, [])
            values = []
            for model in models:
                rows = model.get(binding.collection)
                if not isinstance(rows,list):continue
                values.extend(row.get(binding.field) for row in rows if isinstance(row,dict)
                              and all(str(row.get(k)) == v for k,v in binding.where.items()))
            try:equal = len(values) == 1 and not isinstance(values[0],bool) and float(values[0]) == quota.amount
            except (ValueError,TypeError):equal = False
            if len(models) != 1 or not equal:
                notes.append(f'quota catalog {mid} / {binding.field}: changed, ambiguous or unreadable tier value')
    if quota.read == 'script-field' and not document.script_matches(quota):
        notes.append('quota JSON plan field: changed, ambiguous or unreadable value')
    return notes


def quota_findings(document: SourceDocument | None, quota: UsageQuota, today: date,
                   *, failure: str = '') -> list[str]:
    """Apply the same evidence and review deadlines to proposals and published limits."""
    notes = ([f'could not be checked against {quota.source}: {failure}']
             if document is None and failure and not quota.follow else quota_changes(document, quota))
    # Matching text cannot renew a manual unit, scope or allowance review.
    if quota.reviewed_on and quota.needs_review and review_due(quota.reviewed_on, today):
        notes.append('unresolved quota needs a fresh dated review')
    return notes


def source_index_urls(entry: Entry) -> set[str]:
    urls = {q.source for _, q in active_quotas(entry) if q.follow}
    if entry.probe.follow:
        urls.add(entry.probe.endpoint)
    return urls


def resolved_quota_entry(entry: Entry, indices: dict[str, httpx.Response | None]) -> Entry:
    """Bind each active quota to its own document in the selected release."""
    from .models import Follow
    from .prober import index_target
    if not any(q.follow for _, q in active_quotas(entry)):
        return entry
    quotas = entry.quotas.copy()
    for i, q in active_quotas(entry):
        if q.follow:
            url = index_target(indices.get(q.source), Follow.model_validate(q.follow))
            if url:
                quotas[i] = q.model_copy(update={'source': url, 'follow': None})
    return entry.model_copy(update={'quotas':quotas})


async def quota_moved(client, entry: Entry, probed, attempts: int, backoff: float, today: date,
                     *, indices=None, read_source: SourceReader | None = None) -> list[str]:
    from .prober import _source_reader, read_indices
    read_source = read_source or _source_reader(client, entry, probed, attempts, backoff)
    notes = []
    indices = await read_indices(client, source_index_urls(entry), attempts, backoff, indices)
    entry = resolved_quota_entry(entry, indices)
    documents = {}
    for i, q in active_quotas(entry):
        key = (q.source, q.is_catalog)
        if key not in documents and not q.follow:
            page, failure = await read_source(q.source, page=not q.is_catalog)
            documents[key] = (SourceDocument(page.text) if page is not None else None, failure)
        doc, failure = documents.get(key, (None, ''))
        notes.extend(f'quotas[{i}]: {n}' for n in quota_findings(doc, q, today, failure=failure))
    return notes


SCOPE_WORDS = {'account':'per account','person':'per person','ip':'per IP','account-model':'per account per model',
               'workspace':'per workspace','repository':'per repository',
               'project':'per project','key':'per key','unspecified':'scope not published',
               'ip-model':'per IP per model','organization':'per organization',
               'organization-model':'per organization per model','project-model':'per project per model','key-model':'per key per model',
               'plan':'per service plan','team':'per team','endpoint':'shared across the endpoint','disputed':'sharing scope disputed'}
PERIOD_ADJECTIVES = {'second':'Per-second','minute':'Per-minute','hour':'Hourly','day':'Daily','week':'Weekly',
                     'month':'Monthly','one-time':'One-time','concurrent':'Concurrent',None:''}
_SINGULAR_UNITS = {'requests':'request', 'queries':'query', 'tokens':'token', 'neurons':'neuron', 'credits':'credit',
                   'tasks':'task', 'reviews':'review', 'sessions':'session', 'one-hour sessions':'one-hour session', 'messages':'message',
                   'completions':'completion', 'edit predictions':'edit prediction', 'points':'point',
                   'input tokens':'input token', 'output tokens':'output token',
                   'Hypercredits':'Hypercredit', 'AnyTokens':'AnyToken', 'weighted units':'weighted unit', 'interactions':'interaction'}


def quota_value(q: UsageQuota) -> str:
    if q.state == 'unmetered':
        return 'Unmetered ' + q.unit
    periods = q.period if q.window == 1 else f'{q.window} {q.period}s'
    if q.rolling:
        periods = 'rolling ' + periods
    if q.amount is None:
        window = ('Rolling ' if q.rolling else '') + (f'{q.window}-{q.period}' if q.window != 1 else PERIOD_ADJECTIVES[q.period])
        text = (window + ' ' + q.unit).strip()
        if q.state != 'disputed':
            status = {'variable':'amount varies', 'account-specific':'see your account for values'}
            text += ' allowance: ' + status.get(q.state, 'amount not published')
        if q.period is None:
            text += ' (period not published)'
        return text[0].upper() + text[1:] if q.period is None else text
    amount = f'{q.amount:,.15g}'
    unit = _SINGULAR_UNITS.get(q.unit, q.unit) if q.amount == 1 else q.unit
    value = {'USD':'$','INR':'₹'}.get(q.unit,'') + amount if q.unit in ('USD','INR') else amount + ' ' + unit
    if q.period == 'concurrent':
        value += ' at once'
    elif q.period == 'one-time':
        if q.unit == 'USD' and re.search(r'\b(?:up to|at most)\s+\$', q.value_phrase or q.quote, re.I):
            value = 'Up to ' + value
        value += ' once'
    elif q.period is None:
        value += ' (period not published)'
    else:
        value += (' per ' if q.unit == 'one-hour sessions' else '/') + periods
    return value


def structured_quotas(entry: Entry) -> list[dict]:
    rows = [{**q.model_dump(mode='json', exclude_none=True, exclude={'amount_from_quote', 'window_from_quote'}),
             'amount': q.amount, 'period': q.period}
            for _, q in active_quotas(entry)]
    if entry.page_catalog and entry.page_catalog.limited_allowance:
        quote = entry.page_catalog.limited_allowance
        m = re.fullmatch(r'(\d+) one-hour sessions per (day|week|month)', quote)
        if m:
            rows.append({'amount':int(m[1]),'unit':'one-hour sessions','period':m[2],
                         'scope':'account','label':'Session-based limited mode',
                         'source':entry.page_catalog.source,'quote':quote})
    return rows


def active_quota(entry: Entry, quota: UsageQuota) -> UsageQuota | None:
    if quota.families:
        families = [family for family in quota.families if family not in entry.expired_models]
        return quota.model_copy(update={'families': families}) if families else None
    lane = entry.api or entry.client_lane
    if not quota.model_ids or not lane:return quota
    ended = {mid for mid in lane.ignored_ids if mid in lane.model_access and lane.model_access[mid].until}
    ids = [mid for mid in quota.model_ids if mid not in ended]
    return quota.model_copy(update={'model_ids':ids}) if ids else None


def active_quotas(entry: Entry) -> Iterator[tuple[int, UsageQuota]]:
    """Current quotas, identified by their index in the canonical row."""
    for index, quota in enumerate(entry.quotas):
        if (current := active_quota(entry, quota)) is not None:
            yield index, current


def quota_summary(entry: Entry) -> str:
    groups = {}
    for row in structured_quotas(entry):
        q = UsageQuota.model_validate(row)
        key = (q.label, q.scope, q.condition, q.reset, q.state == 'disputed', () if q.label else tuple(q.subjects))
        groups.setdefault(key, []).append(q)
    partitions = []
    for key, quotas in groups.items():
        general = [q for q in quotas if not q.subjects]
        if general:
            partitions.append((key, general))
        ids = list(dict.fromkeys(mid for q in quotas for mid in q.subjects))
        profiles = {}
        for mid in ids:
            profile = tuple(sorted({quota_value(q) for q in quotas if mid in q.subjects}))
            profiles.setdefault(profile, []).append(mid)
        for ids in profiles.values():
            bound = [q.model_copy(update={('families' if q.families else 'model_ids'):
                                         [mid for mid in q.subjects if mid in ids]})
                     for q in quotas if set(q.subjects) & set(ids)]
            partitions.append((key, bound))
    paragraphs = []
    for (label, scope, condition, reset, disputed, _), quotas in partitions:
        words = []
        for q in quotas:
            value = quota_value(q)
            if value not in words:words.append(value)
        scoped = SCOPE_WORDS[scope]
        text = (label + ': ' if label else '') + '; '.join(words) + ('; ' if scope == 'unspecified' else ' ') + scoped
        if disputed:
            text += ' (published sources disagree)'
        if condition:
            text += ' (' + condition + ')'
        ids = list(dict.fromkeys(mid for q in quotas for mid in q.subjects))
        if ids:
            text += '; for ' + ', '.join('`' + mid + '`' for mid in ids)
        if reset:
            text += '. ' + reset
        paragraphs.append(text)
    return '\n\n'.join(paragraphs)
