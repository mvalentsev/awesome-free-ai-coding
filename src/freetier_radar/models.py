from __future__ import annotations

import re
import tomllib
from calendar import monthrange
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from enum import Enum
from itertools import groupby
from pathlib import Path
from urllib.parse import quote, urlparse

import yaml
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, ValidationInfo, field_validator, model_validator

from .words import number
from .quotas import QuotaScriptField, UsageQuota, QuotaTable, _COUNT, _numbers
from .source_urls import valid_source_url
from .countries import ordered_quoted_codes, quoted_codes
from .yaml_data import load_yaml

# Words every vendor keeps on the page long after the offer is gone. A probe
# built out of these alone verifies that the page loads, nothing more.
GENERIC_KEYWORDS = frozenset({
    "free", "free tier", "free plan", "free trial", "free credits", "credits",
    "api", "pricing", "price", "limits", "rate limits", "no credit card",
    "no credit card required", "sign up", "get started",
})

# The same words on their own, to judge the phrases the frozen set above cannot
# enumerate: a phrase is only as specific as the words it is built from, and
# "sign up for free and get started" says as little as "free".
GENERIC_WORDS = frozenset({
    "a", "access", "an", "and", "any", "api", "apis", "are", "available", "card",
    "credit", "credits", "for", "free", "get", "getting", "in", "is", "it", "limit",
    "limits", "need", "needed", "no", "not", "now", "of", "on", "or", "our", "plan",
    "plans", "price", "prices", "pricing", "rate", "required", "sign", "signup",
    "start", "started", "the", "tier", "tiers", "to", "today", "trial", "trials",
    "up", "us", "usage", "use", "using", "with", "without", "you", "your",
})

# A phrase this long, carrying at least one word of its own, is a quote from the
# offer rather than a description of it: "light quota to code with agents" is
# reworded the day the plan changes. Four is where the vendor-neutral filler
# ("no credit card required") stops and the vendor's own sentence begins.
ANCHOR_PHRASE_WORDS = 4

# A model id, a JSON field, a path: TRAE's `advanced_model_request_limit`,
# Mistral's `mistral-medium`, TRAE's `"name":"Free"`. Quotes count as boundary
# characters — a JSON key is exactly as anchoring as the id it holds.
_ID_LIKE = re.compile(r'[\w"][-_/:.][\w"]')


def normalize_keyword(keyword: str) -> str:
    """Punctuation-free lowercase form, so `Free-Tier`, `"free tier"` and
    `free tier.` all read as the same generic phrase."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]+", " ", keyword.lower())).strip()


def is_anchor(keyword: str) -> bool:
    """Does this keyword die together with the free offer?

    Three ways it can, checked after the generic phrases are ruled out so that
    dressing one up ("free-tier", `"free"`) does not sneak it past:

    - a number — a quota, a price, a version: `$0.10, subject to change`,
      `anonymous users get one request every 15 seconds`;
    - an id-shaped token — a model id or a JSON field the vendor's own API uses;
    - a phrase of ANCHOR_PHRASE_WORDS or more with at least one word that is not
      pricing-page filler.

    What this rejects is what a page keeps for months after the tier is
    withdrawn: `hobby`, `free quota`, `monthly credits`, `no signup`.
    """
    normalized = normalize_keyword(keyword)
    if not normalized or normalized in GENERIC_KEYWORDS:
        return False
    if any(ch.isdigit() for ch in keyword):
        return True
    if _ID_LIKE.search(keyword):
        return True
    words = normalized.split()
    return (len(words) >= ANCHOR_PHRASE_WORDS
            and any(w not in GENERIC_WORDS for w in words))

# How a vendor words a withdrawal. Missing keywords catch an offer that quietly
# vanished from the page; these catch the opposite case — the page still lists
# the free tier and announces, a paragraph below, that it is over. Every phrase
# names the free offer itself, so a page retiring some unrelated product does
# not fail a live entry.
DEAD_MARKERS = (
    "no longer free",
    "no longer available for free",
    "free tier has ended",
    "free trial has ended",
    "free plan has ended",
    "free access has ended",
    "free api service has ended",
    "free tier has been discontinued",
    "free plan has been discontinued",
    "free tier is being discontinued",
    "discontinuing the free",
    "discontinued the free",
    "sunsetting the free",
    "we are retiring the free",
    "end of the free tier",
)

# A bot wall answering HTTP 200: a challenge page served in place of the
# vendor's own (Cloudflare's and Vercel's answer 403 and 429, which the read
# calls blocked, but a wall served as 200 is read here); it carries none of the
# probe keywords, so taken for the vendor's page it would fail an offer
# that never stopped working. Nor is it a pass: a challenge is no answer at all,
# which is what INCONCLUSIVE is for.
CHALLENGE_MARKERS = (
    "enable javascript to continue",
    "enable javascript and cookies to continue",
    "please enable javascript to view",
    "please turn javascript on",
    "vercel security checkpoint",
    "checking your browser",
    "verifying you are human",
    "verify you are human",
    "just a moment...</title>",
    "cf-browser-verification",
    "cf_chl_opt",
    "__cf_chl",
    "ddos protection by cloudflare",
    "attention required! | cloudflare",
)


class Category(str, Enum):
    AGENT_CLI = "agent-cli"
    API_FREE_TIER = "api-free-tier"
    TRIAL = "trial"
    AGGREGATOR = "aggregator"


class FreePart(str, Enum):
    """What the free part of an offer is, which decides what its Models column
    may name (CONTRIBUTING, "A sum to spend names no model")."""
    # The vendor names models its free part serves in their own right: a free
    # lane, a zero price, a free quota per model, a free tier or trial that names
    # them — or caps it counts the same on every model it serves, which limit a
    # free tier rather than spend a sum. The column names them.
    MODELS = "models"
    # A budget spent on eligible models. A signup grant can restrict the
    # account to a single model that still charges for every call.
    SUM = "sum"
    # The vendor does not say which models the free part reaches — Copilot Free's
    # "auto model selection only". A family would be a claim it never makes.
    UNNAMED = "unnamed"


class Tier(str, Enum):
    FRONTIER = "frontier"
    STRONG = "strong"
    # The upper half of the index below the strong bar: a model readers still
    # come looking for, which earns a page of its own and no strong mark.
    NOTABLE = "notable"


class ProbeType(str, Enum):
    API_MODELS = "api-models"
    PAGE_KEYWORDS = "page-keywords"


def _squash(s: str) -> str:
    """Case and separators removed: vendors write "Qwen3 Coder" and "GLM-4.7
    Flash" for what the registry calls qwen3-coder and glm-4.7-flash."""
    return re.sub(r"[\s_-]+", "", s.lower())


def _id_squash(s: str) -> str:
    """_squash for a catalog id, where the dot goes too: Kenari lists the
    registry's glm-4.7-flash as glm-4-7-flash:free. A page is prose and keeps
    its dots — "Qwen 3 6B" must not read as qwen3.6 — but an id is one token,
    and a version written with a hyphen is the same version."""
    return re.sub(r"[\s_.\-]+", "", s.lower())


def prose_names(text: str, name: str) -> bool:
    """Whether a sentence names a model, written the way a reader writes it:
    case and separators aside, so "Nemotron 3 Ultra" is nemotron-3-ultra, and
    as a whole word, so "GLM-5.3" names glm-5.3 but not glm-5 and "X Minimal"
    names no x-mini. The dot stays, as in _squash: a version is part of the
    name."""
    kept = [(i, c.lower() if len(c.lower()) == 1 else c) for i, c in enumerate(text)
            if not re.match(r"[\s_-]", c)]
    squashed, target = "".join(c for _, c in kept), _squash(name)
    at = squashed.find(target) if target else -1
    while at != -1:
        first, last = kept[at][0], kept[at + len(target) - 1][0]
        before, after = text[first - 1:first], text[last + 1:last + 2]
        # "5.3" goes on past "5": a dot with a digit after it is inside a version
        version_goes_on = after == "." and text[last + 2:last + 3].isdigit()
        if not before.isalnum() and not after.isalnum() and not version_goes_on:
            return True
        at = squashed.find(target, at + 1)
    return False


# A mixture-of-experts name ends in its active parameters — Qwen's 122B-A10B,
# Gemma's 26B-A4B — and vendors leave them off as often as they write them.
_ACTIVE_PARAMETERS = re.compile(r"-a\d+b$")
_ANOTHER_COUNT = re.compile(r"a\d+b")


def names_family(family: str, squashed: str, squash: Callable[[str], str]) -> bool:
    """Whether `squashed` — a text already squashed with `squash` — names
    `family`: the family as a substring, or, for a mixture-of-experts family,
    its name without the active-parameter count where no other count follows
    it. So Alibaba's qwen3.5-122b-a10b also names Regolo's id for the same
    model, qwen3.5-122b, and the model keeps one family and one page; but
    qwen3-30b-a6b is not qwen3-30b-a3b."""
    if squash(family) in squashed:
        return True
    cut = _ACTIVE_PARAMETERS.search(family)
    if cut is None:
        return False
    base = squash(family[:cut.start()])
    return any(not _ANOTHER_COUNT.match(squashed, m.end())
               for m in re.finditer(re.escape(base), squashed))


def family_names(family: str, model_id: str) -> bool:
    """Whether a catalog id is one of a family's, the one way every part of the
    project decides it: the probe demanding a family back from a catalog, the
    render reading an id's tier, freetier-check and freetier-bars asking which
    ids a row's column already names. A substring of the squashed id, so
    `glm-5.3` also names a `glm-5.3-flash` id — give a family the most
    specific name the lane serves. Numeric endings keep distinct releases
    separate, while dated snapshots and size suffixes stay in the family. See names_family for a
    mixture-of-experts name without its active parameters."""
    if family[-1:].isdigit() and _id_squash(family) in _id_squash(model_id):
        # Keep individual version components when comparing numeric endings.
        # A snapshot date or a parameter count can follow an otherwise exact ID.
        components = _id_squash(family)
        spelling = r"[\s_.-]*".join(map(re.escape, components))
        continuation = r"(?!\d|\.\d|[-_]\d{1,3}(?![a-z0-9]))"
        return re.search(spelling + continuation, model_id.casefold()) is not None
    return names_family(family, _id_squash(model_id), _id_squash)


def id_family(families: Iterable[str], model_id: str) -> str | None:
    """The family an id is, among a row's families: the most specific one that
    names it. A family names every id it is a substring of, so where a row
    carries glm-5.3 beside glm-5.3-flash, an ID ending in glm-5.3-flash
    belongs to the latter. Whose id it is — on a model page, for a tier, for the probe — is
    decided here."""
    named = [f for f in families if family_names(f, model_id)]
    return max(named, key=lambda f: len(_id_squash(f)), default=None)


class RouterMember(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1)
    model_id: str = Field(min_length=1)


class ModelFamily(BaseModel):
    family: str
    table_name: str | None = Field(default=None, min_length=1, exclude_if=lambda v: v is None)
    router: RouterMember | None = Field(default=None, exclude_if=lambda v: v is None)
    # A measurement, never a reputation (CONTRIBUTING, "tier: frontier is a
    # measurement"): how close the model this lane serves scores to the top of
    # the Artificial Analysis Intelligence Index, read by `freetier-tiers`. No
    # tier means not measured, or measured below the notable bar (see
    # tiers.measured_tier).
    tier: Tier | None = None
    superseded_by: str | None = None
    # The Artificial Analysis model the tier was read from: the slug of its page
    # on artificialanalysis.ai/models/, for the variant the lane actually serves.
    aa_model: str | None = None
    # Keep a bare family unmeasured while the applicable benchmark variant is
    # under review. Explicit reviewed bindings are independent of this switch.
    aa_auto: bool = Field(default=True, strict=True, exclude_if=lambda value: value is True)

    @property
    def measurement_held(self) -> bool:
        return not self.aa_auto and self.aa_model is None

    @field_validator("table_name")
    @classmethod
    def _table_label(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        if not value:
            raise ValueError("model table_name must name the eligible table row")
        return value

    @field_validator("family", "superseded_by", mode="before")
    @classmethod
    def _family_is_spelled_one_way(cls, value):
        """A family is matched against catalog ids with case and spacing
        ignored (`family_names`), so "GLM-5.4 Flash" and glm-5.4-flash are one
        family — and one page. It is kept in the registry's one spelling, lower
        case with a hyphen for a space, so a vendor's capitals in a proposal
        make a family rather than a refusal."""
        if isinstance(value, str):
            return re.sub(r"\s+", "-", value.strip().lower())
        return value

    @field_validator("family")
    @classmethod
    def _family_is_a_page_name(cls, value: str) -> str:
        """A family names a page of its own on the site (models/<family>/) and
        the file it is written to, so it is refused here, where the registry is
        read, rather than by the render halfway through a scheduled run."""
        if not re.fullmatch(r"[a-z0-9][a-z0-9.\-]*", value):
            raise ValueError(f"family {value!r} is not a page name — lower case, digits, dots "
                             "and hyphens, the way the registry spells every family")
        if value == "index":
            raise ValueError("family 'index' is not a page name — models/index.md is the index "
                             "of every model")
        return value

    @field_validator("aa_model")
    @classmethod
    def _aa_model_is_a_slug(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[a-z0-9][a-z0-9-]*", value):
            raise ValueError(f"aa_model {value!r} is not an Artificial Analysis model slug — "
                             "the last part of its artificialanalysis.ai/models/ URL")
        return value


class Follow(BaseModel):
    """Where in a JSON index the page a probe reads is named today.

    ModelScope serves its docs under a dated release path —
    …/docdata/2026-9-10_15-4-CN/… — that the site replaces with each release,
    while the old paths go on answering: a keyword read at a pinned path keeps
    matching after the offer changed. The site names the current prefix in a
    JSON index (`Data.TargetPrefix` of main_doc_CN_prod), so the probe starts
    there and reads the page the index names."""
    field: str  # dotted path to the value in the index's JSON
    suffix: str = ""  # appended to that value

    @field_validator("field")
    @classmethod
    def _field_is_a_dotted_path(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z_][\w-]*(\.[A-Za-z_][\w-]*)*", value):
            raise ValueError(f"follow.field {value!r} is not a dotted path such as Data.TargetPrefix")
        return value

    @field_validator("suffix")
    @classmethod
    def _suffix_is_a_path(cls, value: str) -> str:
        if value and not value.startswith("/"):
            raise ValueError(f"follow.suffix {value!r} is joined to a URL, so it starts with /")
        return value


class ModelPriceTable(BaseModel):
    """Bind page model eligibility to both prices in the same table row."""
    model_config = ConfigDict(extra="forbid")
    headers: list[str] = Field(min_length=3)
    name_column: str
    price_columns: list[str] = Field(min_length=2)
    free_value: str = Field(default="Free", min_length=1)

    @model_validator(mode="after")
    def _columns_are_bound(self):
        columns = [self.name_column, *self.price_columns]
        if len(set(columns)) != len(columns) or not set(columns) <= set(self.headers):
            raise ValueError("model_prices needs distinct name and price columns in its headers")
        if len(set(self.headers)) != len(self.headers):
            raise ValueError("model_prices headers must be distinct")
        if self.free_value.casefold() != "free" and not re.fullmatch(r"\$?0(?:\.0+)?", self.free_value):
            raise ValueError("model_prices free_value must be Free or an explicit zero price")
        return self


MODEL_ID_COLUMN = "Model ID"
REGISTERED_FREE = "Registered Free Models"


class ModelPlanTable(BaseModel):
    """Bind page model eligibility to an explicit inclusion cell for one plan."""
    model_config = ConfigDict(extra="forbid")
    headers: list[str] = Field(min_length=2)
    name_column: str
    plan_column: str
    included_value: str = "✅"
    source: str | None = None

    @field_validator("source")
    @classmethod
    def _public_source(cls, value: str | None) -> str | None:
        if value is not None and not valid_source_url(value):
            raise ValueError("model_plan.source needs a public HTTPS page")
        return value

    @model_validator(mode="after")
    def _columns_are_bound(self):
        columns = [self.name_column, self.plan_column]
        if len(set(columns)) != 2 or not set(columns) <= set(self.headers):
            raise ValueError("model_plan needs distinct name and plan columns in its headers")
        if len(set(self.headers)) != len(self.headers):
            raise ValueError("model_plan headers must be distinct")
        if self.included_value.casefold() not in {
            "yes", "true", "included", "free", REGISTERED_FREE.casefold(), "all plans", "✅", "✓", "✔"
        }:
            raise ValueError("model_plan included_value must be an explicit inclusion mark")
        return self


class ModelPlanList(BaseModel):
    """An explicit free API statement immediately preceding a list of IDs."""
    model_config = ConfigDict(extra="forbid")
    list_after: str = Field(pattern=r"^(?:Currently )?[Aa]vailable through the API at no charge\.$")
    source: None = None


class ModelTableExclusion(BaseModel):
    """A sourced, dated decision about an exact eligible table row."""
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1)
    source: str
    quote: str = Field(min_length=1)
    reviewed_on: date

    @field_validator("name", "quote")
    @classmethod
    def _meaningful_words(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("model table exclusion needs nonempty words")
        return value

    @field_validator("quote")
    @classmethod
    def _quote_explains_the_exclusion(cls, value: str) -> str:
        if len(value.split()) < ANCHOR_PHRASE_WORDS:
            raise ValueError("model table exclusion quote needs a complete eligibility statement")
        return value

    @field_validator("source")
    @classmethod
    def _source_is_public(cls, value: str) -> str:
        if not valid_source_url(value):
            raise ValueError("model table exclusion needs a credential-free HTTPS source")
        return value


class ModelCards(BaseModel):
    """Public JSON evidence for each callable ID on a shared API."""
    model_config = ConfigDict(extra="forbid", strict=True, str_min_length=1)
    url_prefix: str
    id_path: str
    requires: dict[str, str | bool] = Field(min_length=1)
    until_path: str | None = None

    @model_validator(mode="after")
    def _check_source(self):
        parsed = urlparse(self.url_prefix)
        if (not valid_source_url(self.url_prefix) or "#" in self.url_prefix
                or not (parsed.path.endswith("/") if not parsed.query else "=" in parsed.query.rsplit("&", 1)[-1])):
            raise ValueError("model cards need a public HTTPS path or query prefix")
        paths = [self.id_path, *self.requires]
        if self.until_path is not None:
            paths.append(self.until_path)
        if len(set(paths)) != len(paths) or not all(all(path.split(".")) for path in paths):
            raise ValueError("model cards need distinct nonempty identity and condition paths")
        return self

    def source(self, model_id: str) -> str:
        return self.url_prefix + quote(model_id, safe="")


API_MODELS_PATH = "/models"
API_CATALOG_REFERENCE = "api.base_url" + API_MODELS_PATH


def chat_completions_url(base_url: str) -> str:
    return base_url.rstrip("/") + "/chat/completions"


def api_catalog_url(base: str | None) -> str | None:
    if isinstance(base, str) and valid_source_url(base) and "?" not in base and "#" not in base:
        return base.rstrip("/") + API_MODELS_PATH
    return None


def catalog_field(kind: ProbeType | str) -> str:
    return "endpoint" if kind == ProbeType.API_MODELS else "catalog"


CatalogValue = StrictStr | StrictBool | StrictInt
CatalogName = Annotated[str, Field(min_length=1)]
CatalogRequirement = (CatalogValue | Annotated[list[CatalogName], Field(min_length=1)]
                      | Annotated[dict[CatalogName, CatalogValue], Field(min_length=1)])


class Probe(BaseModel):
    type: ProbeType
    endpoint: str
    keywords: list[str] = []
    free_marker: str = ""
    # api-models: the matched id must still be free by the catalog's own account —
    # its free flag where it has one, else every price it publishes at zero
    require_zero_price: bool = False
    # page-keywords: a keyless JSON catalog to check api.model_ids against, for a
    # vendor that keeps its offer on one page and its ids at another url
    catalog: str | None = None
    authenticated_models: bool = Field(default=False, exclude_if=lambda v: not v)
    discover_catalog_matches: StrictBool = Field(default=False, exclude_if=lambda value: not value)
    catalog_requirements: dict[CatalogName, CatalogRequirement] = Field(
        default_factory=dict, exclude_if=lambda v: not v)
    # page-keywords: keywords the vendor serves only inside the page's machinery
    # — a framework state blob, an OpenAPI enum, an i18n bundle. `keywords` is
    # read against what the page renders, because an id left behind in a script
    # tag outlives the offer it was anchoring. Where the data blob IS the
    # evidence, say so here and the whole response is searched.
    machinery_keywords: list[str] = []
    keywords_in_actions: bool = Field(default=False, exclude_if=lambda v: not v)
    module_price_model: str | None = Field(default=None, min_length=1, exclude_if=lambda value: value is None)
    model_prices: ModelPriceTable | None = Field(default=None, exclude_if=lambda v: v is None)
    model_plan: ModelPlanTable | ModelPlanList | None = Field(default=None, exclude_if=lambda v: v is None)
    model_name_source: str | None = None
    model_exclusions: list[ModelTableExclusion] = Field(default_factory=list, exclude_if=lambda v: not v)
    model_cards: ModelCards | None = Field(default=None, exclude_if=lambda v: v is None)
    # api-models: the key a vendor lists its free lane under, for a document
    # that publishes lanes side by side instead of flagging rows. Cline's
    # recommended-models answers `recommended`, `free`, `clinePass` and
    # `clineCloud` with no price anywhere, and one model can sit in two of them,
    # so the lane is named rather than every array read. Unset, the rows are the
    # document itself or its `data`, as in an OpenAI catalog.
    lane: str | None = None
    # api-models: a keyless document in which the vendor marks which of the
    # catalog's models are free, for a catalog that publishes no price: NVIDIA's
    # /v1/models names each id and its owner and prices none, and NGC's catalog
    # search returns build.nvidia.com's "Free Endpoint" marks in one call. The
    # probe joins the list onto the catalog and reads it as it reads a price
    # (see prober.join_free_list), so it takes require_zero_price with it.
    free_list: str | None = None
    # page-keywords: the endpoint is a JSON index that names the page to read,
    # for a vendor whose docs move to a new dated path each release (see Follow)
    follow: Follow | None = None

    @property
    def model_catalog(self) -> str | None:
        return self.endpoint if self.type is ProbeType.API_MODELS else self.catalog

    @property
    def lists_exact_ids(self) -> bool:
        binding = self.model_plan or self.model_prices
        return isinstance(binding, ModelPlanList) or (
            binding is not None and binding.name_column.casefold() == MODEL_ID_COLUMN.casefold())

    @property
    def model_inventory_source(self) -> str | None:
        return self.model_plan.source if self.model_plan else self.model_name_source

    @property
    def prose_model_source(self) -> str:
        """A dedicated model page can carry promotions alongside a separate plan."""
        return self.model_name_source or self.endpoint

    @field_validator("model_name_source", mode="before")
    @classmethod
    def _named_in_catalog(cls, value, info: ValidationInfo):
        if value == "catalog":
            if not (source := info.data.get("catalog")):
                raise ValueError("model_name_source: catalog requires a probe catalog")
            return source
        return value

    def evidence_source(self, read: str) -> str | None:
        if read == "catalog":
            return self.model_catalog
        if self.type is ProbeType.PAGE_KEYWORDS and self.follow is None:
            return self.endpoint
        return None

    def deadline_source(self, lane: dict, mid: str, condition: dict) -> str | None:
        """Use the same evidence when reading and writing a callable deadline."""
        if condition.get("until_time_quote") or condition.get("until_date_quote"):
            binding = (lane.get("model_bindings") or {}).get(mid)
            if condition.get("until_time_quote") and isinstance(binding, dict) and binding.get("source"):
                return binding["source"]
            if mid in lane.get("model_ids", []):
                return self.evidence_source("page")
        elif condition.get("until") and self.model_cards and self.model_cards.until_path:
            return self.model_cards.source(mid)
        return None

    @property
    def free_since_source(self) -> str | None:
        return self.model_catalog or self.evidence_source("page")

    def carries_marker(self, model_id: str) -> bool:
        """Whether an id carries `free_marker` in any case — every id does where
        the row sets none."""
        return self.free_marker.lower() in model_id.lower()

    @model_validator(mode="after")
    def _follow_reads_a_page(self) -> Probe:
        if self.follow is not None and self.type is not ProbeType.PAGE_KEYWORDS:
            raise ValueError(
                f"probe {self.endpoint}: follow names a page to read for keywords, so it "
                "belongs on a page-keywords probe")
        return self

    @model_validator(mode="after")
    def _model_prices_read_a_page(self) -> Probe:
        if self.module_price_model and (self.type is not ProbeType.PAGE_KEYWORDS or self.model_prices or self.model_plan):
            raise ValueError("module_price_model requires a page-keywords probe without another price or plan table")
        if self.model_prices is not None and self.type is not ProbeType.PAGE_KEYWORDS:
            raise ValueError("model_prices belongs on a page-keywords probe")
        if self.model_plan is not None and self.type is not ProbeType.PAGE_KEYWORDS:
            raise ValueError("model_plan belongs on a page-keywords probe")
        if self.model_prices is not None and self.model_plan is not None:
            raise ValueError("use one model eligibility table binding per probe")
        if self.model_name_source is not None:
            if self.type is not ProbeType.PAGE_KEYWORDS or self.model_prices or self.model_plan:
                raise ValueError("model_name_source needs a page-keywords probe without a model table")
            if not valid_source_url(self.model_name_source, schemes=("https",)):
                raise ValueError("model_name_source needs a public HTTPS page")
        if self.model_exclusions and not (self.model_prices or self.model_plan):
            raise ValueError("model_exclusions needs a bound model eligibility table")
        if len({_squash(e.name) for e in self.model_exclusions}) != len(self.model_exclusions):
            raise ValueError("model_exclusions names must be distinct")
        return self

    @model_validator(mode="after")
    def _lane_needs_a_catalog(self) -> Probe:
        """A lane is a key of the JSON document an api-models probe parses. A
        page-keywords probe reads the response as text, so the field would sit
        there changing nothing — which lane a model is in is exactly the
        question a substring cannot answer."""
        if self.lane is not None and self.type is not ProbeType.API_MODELS:
            raise ValueError(
                f"probe {self.endpoint}: lane is an api-models field — a page-keywords "
                "probe reads text, not the arrays of a JSON document")
        return self

    @model_validator(mode="after")
    def _catalog_requirements_need_a_catalog(self) -> Probe:
        if self.discover_catalog_matches and not self.catalog_requirements:
            raise ValueError("discover_catalog_matches needs catalog_requirements")
        if self.catalog_requirements and (self.type is not ProbeType.PAGE_KEYWORDS or not self.catalog):
            raise ValueError("catalog_requirements needs a page-keywords probe with probe.catalog")
        return self

    @model_validator(mode="after")
    def _zero_price_needs_a_price_list(self) -> Probe:
        """Only a models API publishes prices. Set on a page-keywords probe the
        flag would silently do nothing, and a free model acquiring a price would
        go unnoticed."""
        if self.require_zero_price and self.type is not ProbeType.API_MODELS:
            raise ValueError(
                f"probe {self.endpoint}: require_zero_price needs an api-models probe"
            )
        return self

    @model_validator(mode="after")
    def _free_list_answers_the_price_question(self) -> Probe:
        """The list is read only where an api-models probe asks whether a row is
        free, which is what require_zero_price turns on: anywhere else it would
        be fetched, or not, and change nothing either way."""
        if self.free_list is None:
            return self
        if self.type is not ProbeType.API_MODELS or not self.require_zero_price:
            raise ValueError(
                f"probe {self.endpoint}: free_list stands in for the prices a catalog does "
                "not publish, so it needs an api-models probe with require_zero_price: true")
        if not valid_source_url(self.free_list):
            raise ValueError(f"probe {self.endpoint}: free_list must be an https URL")
        return self

    @model_validator(mode="after")
    def _machinery_belongs_to_a_page(self) -> Probe:
        if self.keywords_in_actions and (self.type is not ProbeType.PAGE_KEYWORDS or not self.keywords):
            raise ValueError("keywords_in_actions needs at least one page keyword")
        if self.type is not ProbeType.PAGE_KEYWORDS and self.machinery_keywords:
            raise ValueError(
                f"probe {self.endpoint}: machinery_keywords is a page-keywords field — "
                "a models API has no machinery to tell apart from its answer"
            )
        return self


# How long an `api.notice` holds a refused keyless lane off the failure count:
# longer than the ARCHIVE_AFTER_FAILURES runs that would archive the row, to
# wait for the vendor's word, and a vendor silent this long has answered.
NOTICE_HOLD_DAYS = 30


class Notice(BaseModel):
    """The list owning up, in its own voice, to a lane that does not work as
    published while it waits for the vendor to say why — dated, so it can go
    stale (NOTICE_HOLD_DAYS), and linked to where the problem is followed."""
    since: date
    text: str
    url: str | None = None

    @field_validator("text")
    @classmethod
    def _text_says_something(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("notice text is empty — say what a reader will run into")
        return value.strip()

    @field_validator("url")
    @classmethod
    def _url_is_https(cls, value: str | None) -> str | None:
        if value is not None and not valid_source_url(value):
            raise ValueError("notice url must be an https URL — a reader clicks it from the README")
        return value

    @property
    def hold_through(self) -> date:
        return self.since + timedelta(days=NOTICE_HOLD_DAYS)


def notice_holds(notice: Notice | None, today: date) -> bool:
    """Whether a notice still holds a refused lane's row off the failure count."""
    return notice is not None and today <= notice.hold_through


class FreeSince(BaseModel):
    """A record older than this registry's own first read that shows an id
    free: a Wayback snapshot of the vendor's free list, the vendor's own
    snapshot of its lane. freetier-bars counts the two-week bar from the
    earliest day it knows, this record's included."""
    id: str
    on: date
    source: str  # the record itself, one a reader can open

    @field_validator("source")
    @classmethod
    def _source_is_a_page(cls, value: str) -> str:
        if not valid_source_url(value):
            raise ValueError(f"free_since source {value!r} is not an https URL — name the record "
                             "that shows the id free: a Wayback snapshot, the vendor's own snapshot")
        return value


def _dated_ids_are_listed(field: str, model_ids: list[str], free_since: list[FreeSince]) -> None:
    unlisted = [s.id for s in free_since if s.id not in model_ids]
    if unlisted:
        raise ValueError(f"{field}.free_since dates {', '.join(unlisted)}, which {field}.model_ids "
                         "does not list — a date for an id the lane does not carry dates nothing")



class Newcomer(BaseModel):
    """A model a page row's own page serves free that its Models column does not
    name yet: the family it will join as, the first day a record shows it free
    and that record — a Wayback snapshot of the page, the commit of this list
    that first named it in prose. A lane dates its ids from this registry's
    history; a page row has no ids, so freetier-bars counts a newcomer's two
    weeks from here, and the record goes when the family joins."""
    family: str
    on: date
    source: str  # the record itself, one a reader can open
    table_name: str | None = Field(default=None, min_length=1, exclude_if=lambda v: v is None)

    @field_validator("table_name")
    @classmethod
    def _table_label(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        if not value:
            raise ValueError("newcomer table_name must name the eligible table row")
        return value

    @field_validator("family")
    @classmethod
    def _family_is_a_page_name(cls, value: str) -> str:
        return ModelFamily._family_is_a_page_name(value)

    @field_validator("source")
    @classmethod
    def _source_is_a_page(cls, value: str) -> str:
        if not valid_source_url(value):
            raise ValueError(f"newcomer source {value!r} is not an https URL — name the record "
                             "that shows the model free: a Wayback snapshot, a commit of this list")
        return value


class CodexRoute(BaseModel):
    """Where Codex CLI calls a lane directly, and on whose word.

    Codex speaks only the OpenAI Responses API, and a provider's `base_url` is
    where it sends it, appending /responses. That is the lane's own base on most
    rows, but a vendor may keep Codex apart: Vercel's AI Gateway serves it at
    /codex/v1, whose model list is in the shape Codex reads at start. A lane
    without an account is its own evidence — every run sends it the request
    Codex sends. A keyed lane opens nothing to a call without a key, so its
    evidence is the vendor's page setting Codex up on it, `source`, and words
    from that page naming Codex, `quote`, which the run reads back with the
    row's other quotes: a vendor that takes the page down leaves a quote gone.
    """
    base_url: str
    source: str | None = None
    quote: str | None = None  # verbatim; the pages print it inside quotation marks
    context_window_quote: str | None = Field(default=None, exclude_if=lambda value: value is None)

    @property
    def documented_context(self) -> tuple[str, int] | None:
        if self.context_window_quote is None:
            return None
        sample = tomllib.loads(self.context_window_quote)
        model = sample.get("model")
        window = sample.get("model_context_window")
        if not isinstance(model, str) or not model.strip() or type(window) is not int or window <= 0:
            raise ValueError("api.codex.context_window_quote needs a model and a positive model_context_window")
        return model, window

    @field_validator("base_url")
    @classmethod
    def _base_is_what_codex_appends_to(cls, value: str) -> str:
        value = value.rstrip("/")
        if not valid_source_url(value):
            raise ValueError("api.codex.base_url must be an https URL")
        if value.endswith("/responses"):
            raise ValueError("api.codex.base_url is the base Codex appends /responses to — "
                             "drop the route from it")
        return value

    @field_validator("source")
    @classmethod
    def _source_is_https(cls, value: str | None) -> str | None:
        if value is not None and not valid_source_url(value):
            raise ValueError("api.codex.source must be an https URL")
        return value

    @field_validator("quote")
    @classmethod
    def _quote_names_codex(cls, value: str | None) -> str | None:
        """Words that name Codex die with the page that sets it up; a sentence
        about the gateway in general outlives it."""
        if value is None:
            return value
        if '"' in value or "“" in value or "”" in value:
            raise ValueError("api.codex.quote holds quotation marks — it is printed inside a "
                             "pair of its own")
        if "codex" not in value.lower():
            raise ValueError("api.codex.quote does not name Codex — quote the words on the "
                             "source page that set Codex up on this lane")
        return value.strip()

    @model_validator(mode="after")
    def _page_and_words_together(self) -> CodexRoute:
        if (self.source is None) != (self.quote is None):
            raise ValueError("api.codex.source and api.codex.quote go together — the vendor's "
                             "page and its words that set Codex up on the lane")
        if self.documented_context is not None and self.source is None:
            raise ValueError("api.codex.context_window_quote needs the vendor's setup source")
        return self

# What a lane can ask every request to carry besides its key — `ApiInfo.asks`.
# Each page and config that says how to connect keys its words by these names,
# and the render's tests refuse a table without one, so a new ask cannot reach
# some pages and not others.
ASKS = ("user-agent", "session-header", "exact-routing")
# The name `codex -p` takes for Codex CLI's profile over litellm.yaml, and so
# the one id a row with a Codex route of its own (api.codex) cannot have: every
# other Codex profile is named after its row.
CODEX_LITELLM_PROFILE = "litellm"
# Placeholder for clients that require a key even on anonymous routes.
KEYLESS_CLIENT_TOKEN = "none"


# Maximum characters in stored source quotations and catalog notes.
SOURCE_TEXT_LIMIT = 1200


def quoted_usd_amount(quote: str) -> float | None:
    values = re.findall(r'(?<![-−])\$\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)(?![\w,]|\.\d)', quote)
    if len(values) == 1:
        value = float(values[0].replace(',', ''))
        if 0 < value < float('inf') and _numbers(quote) == {value}:
            return value
    return None


class FreeAccess(BaseModel):
    """Conditions on free usage, not its token price; shared by offers and IDs."""
    model_config = ConfigDict(extra="forbid")
    source: str
    initial_payment_usd: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    initial_payment_quote: str = Field(default="", max_length=SOURCE_TEXT_LIMIT,
                                       exclude_if=lambda v: not v)
    prior_topup_required: bool = Field(default=False, exclude_if=lambda v: not v)
    prior_grant_quote: str = Field(default="", max_length=SOURCE_TEXT_LIMIT, exclude_if=lambda v: not v)
    prior_grant_list: bool = Field(default=False, strict=True, exclude_if=lambda v: not v)
    payment_kind: Literal["top-up", "card verification", "charge"] = Field(
        default="top-up", exclude_if=lambda v: v == "top-up")
    topup_fee_percent: float = Field(default=0, ge=0, allow_inf_nan=False,
                                     exclude_if=lambda v: not v)
    minimum_balance_usd: float | None = Field(default=None, gt=0, allow_inf_nan=False, strict=True)
    balance_quote: str = Field(default="", max_length=SOURCE_TEXT_LIMIT, exclude_if=lambda v: not v)
    until: datetime | date | None = None
    until_date_quote: str = Field(default="", max_length=SOURCE_TEXT_LIMIT, exclude_if=lambda v: not v)
    until_year: int | None = Field(default=None, ge=1, le=9999, strict=True)
    until_time_quote: str = Field(default="", max_length=SOURCE_TEXT_LIMIT, exclude_if=lambda v: not v)

    @field_validator("source")
    @classmethod
    def _source_is_https(cls, value: str) -> str:
        if not valid_source_url(value):
            raise ValueError("access source must be an https URL")
        return value

    @field_validator("until", mode="before")
    @classmethod
    def _parse_deadline(cls, value):
        if isinstance(value, str):
            return (date.fromisoformat(value) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)
                    else datetime.fromisoformat(value))
        return value

    @field_validator("until")
    @classmethod
    def _deadline_has_a_timezone(cls, value: datetime | date | None) -> datetime | date | None:
        if isinstance(value, datetime) and value.utcoffset() is None:
            raise ValueError("access.until needs the vendor's timezone")
        if value == date.max:
            raise ValueError("a UTC date deadline needs a following expiry day")
        return value

    @property
    def ends_at(self) -> datetime | None:
        """An exact instant, or the midnight after an inclusive UTC date."""
        if self.until is None or isinstance(self.until, datetime):
            return self.until
        return datetime.combine(self.until + timedelta(days=1), datetime.min.time(), timezone.utc)

    @property
    def initial_payment_required(self) -> bool:
        return self.initial_payment_usd is not None or self.prior_topup_required

    @property
    def payment_required(self) -> bool:
        return self.initial_payment_required or self.minimum_balance_usd is not None

    @property
    def restricted(self) -> bool:
        return self.payment_required or bool(self.prior_grant_quote)

    def _quoted_deadline(self) -> tuple[str, datetime | date] | None:
        if self.until_date_quote and self.until_time_quote:
            raise ValueError("a free deadline needs one source quote")
        if self.until_year is not None:
            if not self.until_date_quote:
                raise ValueError("until_year needs an until_date_quote without a year")
            return self._through_date("until_date_quote", self.until_date_quote)
        if self.until_time_quote:
            value = quoted_time_deadline(self.until_time_quote)
            if value is None:
                raise ValueError("until_time_quote needs a quoted date, time and supported zone")
            return "until_time_quote", value
        if self.until_date_quote:
            value = quoted_through_day(self.until_date_quote, None) or quoted_utc_deadline(self.until_date_quote)
            if value is None:
                raise ValueError("until_date_quote needs one inclusive 'free through' date "
                                 "or an explicit UTC date without a time")
            return "until_date_quote", value
        return None

    def _through_date(self, field: str, quote: str) -> tuple[str, date]:
        value = quoted_through_day(quote, self.until_year)
        if value is None:
            raise ValueError("until_year needs an inclusive through date or month end")
        return field, value

    @model_validator(mode="after")
    def _conditions_are_complete(self) -> FreeAccess:
        if self.initial_payment_quote:
            amount = quoted_usd_amount(self.initial_payment_quote)
            if amount is None or '...' in self.initial_payment_quote or '…' in self.initial_payment_quote:
                raise ValueError("initial_payment_quote needs a complete fragment with one positive USD amount")
            if self.initial_payment_usd is not None and self.initial_payment_usd != amount:
                raise ValueError("initial_payment_usd does not match initial_payment_quote")
            self.initial_payment_usd = amount
        if quoted := self._quoted_deadline():
            field, deadline = quoted
            if self.until is not None and self.until != deadline:
                raise ValueError(f"until does not match {field}")
            self.until = deadline
        if self.minimum_balance_usd is None and self.balance_quote:
            self.minimum_balance_usd = quoted_usd_amount(self.balance_quote)
        if self.prior_grant_list or self.prior_grant_quote:
            if (len(self.prior_grant_quote.split()) < ANCHOR_PHRASE_WORDS
                    or '...' in self.prior_grant_quote or '…' in self.prior_grant_quote):
                raise ValueError("prior grants need a complete source statement")
        if not self.restricted and self.until is None:
            raise ValueError("access needs a payment condition, existing quota or a free-until deadline")
        if bool(self.minimum_balance_usd) != bool(self.balance_quote) or (
                self.balance_quote and self.minimum_balance_usd not in _numbers(self.balance_quote)):
            raise ValueError("minimum_balance_usd needs a source quote naming that amount")
        if self.prior_topup_required and self.payment_kind != "top-up":
            raise ValueError("previously funded access requires a top-up")
        if self.topup_fee_percent and (self.initial_payment_usd is None
                                      or self.payment_kind != "top-up"):
            raise ValueError("a top-up fee needs an initial top-up")
        if self.payment_kind != "top-up" and self.initial_payment_usd is None:
            raise ValueError("a payment kind needs its charge")
        return self


class ProseModelAccess(FreeAccess):
    """Free model conditions on a page without a callable API or client ID."""
    quote: str = Field(min_length=12, max_length=SOURCE_TEXT_LIMIT)
    deadline_quote: str | None = Field(default=None, min_length=12, max_length=SOURCE_TEXT_LIMIT,
                                       exclude_if=lambda value: value is None)

    def _quoted_deadline(self) -> tuple[str, datetime | date] | None:
        quote = self.deadline_quote
        if self.until_year and not (self.until_date_quote or self.until_time_quote):
            return self._through_date("deadline_quote" if quote else "quote", quote or self.quote)
        inherited = super()._quoted_deadline()
        if quote and (value := quoted_time_deadline(quote)
                      or quoted_utc_deadline(quote, require_through=True)):
            if inherited and inherited[1] != value:
                raise ValueError(f"{inherited[0]} does not match deadline_quote")
            return "deadline_quote", value
        return inherited

    @model_validator(mode="after")
    def _dated_offer_has_its_deadline_words(self):
        if self.until_year and not self.until_date_quote and not self.deadline_quote:
            self.deadline_quote = self.quote
        if bool(self.until) != bool(self.deadline_quote):
            raise ValueError("a prose promotion needs its until and deadline quote together")
        # Older rows supplied the whole date alongside a yearless announcement.
        if self.until and self.deadline_quote and self.until_year is None:
            implied = quoted_through_day(self.deadline_quote, self.until.year)
            if implied and implied != self.until:
                raise ValueError("until does not match deadline_quote")
        if any('...' in text or '…' in text for text in (self.quote, self.deadline_quote or '')):
            raise ValueError("prose model conditions need complete source quotes")
        return self


class RemainingFree(BaseModel):
    """A separately sourced free mode that survives the last model promotion."""
    model_config = ConfigDict(extra="forbid")
    source: str
    quote: str = Field(min_length=12, max_length=SOURCE_TEXT_LIMIT)
    free_part: Literal[FreePart.SUM, FreePart.UNNAMED]
    access: FreeAccess | None = None

    @field_validator("source")
    @classmethod
    def _source_is_public(cls, value):
        return FreeAccess._source_is_https(value)

    @model_validator(mode="after")
    def _remaining_access_is_not_another_model_deadline(self):
        if self.access and self.access.until:
            raise ValueError("remaining_free access records payment, not a model deadline")
        if not self.quote.strip() or "..." in self.quote or "…" in self.quote:
            raise ValueError("remaining_free needs one complete offer quote")
        return self

    def offer_probe(self, catalog: str | None = None) -> Probe:
        return Probe(type=ProbeType.PAGE_KEYWORDS, endpoint=self.source,
                     keywords=[self.quote], catalog=catalog)

    @property
    def limits_text(self) -> str:
        return self.quote + ' Current model IDs and account eligibility must be confirmed with the provider.'


class CatalogRead(BaseModel):
    """The named table and FAQ answers which a page catalog rechecks."""
    model_config = ConfigDict(extra="forbid", str_min_length=1)
    format: Literal['html','markdown'] = Field(default='html', exclude_if=lambda v: v == 'html')
    table_heading: str | None = None
    plan_hour_model: str | None = Field(default=None, min_length=1, exclude_if=lambda value: value is None)
    models_question: str
    budgets_question: str
    limited_question: str
    limited_prefix: str
    limited_suffix: str


class CreditBudget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9-]+$")
    amount: int | None = Field(default=None, gt=0, strict=True)
    quote: str | None = Field(default=None, min_length=3, max_length=SOURCE_TEXT_LIMIT)
    amount_source: str | None = Field(default=None, exclude_if=lambda v: v is None)
    amount_quote: str | None = Field(default=None, min_length=3, max_length=SOURCE_TEXT_LIMIT,
                                     exclude_if=lambda v: v is None)
    scope: Literal["countries", "else", "vpn"] = Field(
        default="countries", exclude_if=lambda v: v == "countries")
    countries: list[str] = Field(default_factory=list, exclude_if=lambda v: not v)

    @model_validator(mode="before")
    @classmethod
    def _countries_from_quote(cls, data):
        if isinstance(data, dict) and data.get("scope", "countries") == "countries" and "countries" not in data and data.get("quote"):
            return {**data, "countries": ordered_quoted_codes(data["quote"])}
        return data

    @field_validator('amount_source')
    @classmethod
    def _amount_source_is_https(cls, value):
        return FreeAccess._source_is_https(value) if value else value

    @field_validator('amount_quote')
    @classmethod
    def _amount_quote_is_checkable(cls, value):
        if value is not None and (len(value.split()) < 3 or '…' in value or '...' in value):
            raise ValueError('a budget amount needs one checkable source fragment of at least three words')
        return value

    @model_validator(mode="after")
    def _scope_names_known_countries(self) -> CreditBudget:
        from .countries import COUNTRIES
        if (self.scope == "countries") != bool(self.countries):
            raise ValueError("a country budget needs countries; else/vpn budgets do not name countries")
        if len(set(self.countries)) != len(self.countries) or any(c not in COUNTRIES for c in self.countries):
            raise ValueError("budget countries must be distinct known country codes")
        if bool(self.amount_source) != bool(self.amount_quote) or (
                self.amount_quote and (self.amount is None or not self.quote)):
            raise ValueError('a separately sourced budget amount needs its amount, source and quote')
        return self


class SessionEligibility(BaseModel):
    """Bind an active free offer to a model cell and its named plan."""
    model_config = ConfigDict(extra="forbid")
    plan: str = Field(min_length=1)
    table: QuotaTable
    value: str = Field(min_length=1)
    plan_price: QuotaTable | None = Field(default=None, exclude_if=lambda v: v is None)

    @model_validator(mode="after")
    def _names_the_plan(self) -> SessionEligibility:
        binding = self.table
        if self.plan not in (binding.column, binding.active_tab, *binding.where.values()):
            raise ValueError("session eligibility must bind its exact plan")
        if binding.cell_part:
            raise ValueError("session eligibility checks the whole cell")
        if self.plan_price:
            price = self.plan_price
            if (self.plan not in (price.column, price.active_tab, *price.where.values())
                    or len(price.rows) != 1 or price.cell_part):
                raise ValueError("session eligibility needs one whole price cell for its exact plan")
        if any(word in self.value.casefold() for word in ("paid", "locked", "unavailable")):
            raise ValueError("session eligibility cannot accept a paid or unavailable cell")
        return self


class CatalogCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["free-session", "unmetered", "paid", "specialist", "wallet"]
    quote: str | None = Field(default=None, min_length=3, max_length=SOURCE_TEXT_LIMIT, exclude_if=lambda v: v is None)
    note: str | None = Field(default=None, min_length=3, max_length=SOURCE_TEXT_LIMIT, exclude_if=lambda v: v is None)
    reviewed_on: date | None = Field(default=None, exclude_if=lambda v: v is None)
    source: str | None = None
    eligibility: SessionEligibility | None = Field(default=None, exclude_if=lambda v: v is None)

    @field_validator('source')
    @classmethod
    def _condition_source(cls,value):
        return FreeAccess._source_is_https(value) if value else value

    @model_validator(mode="after")
    def _eligibility_belongs_to_a_free_offer(self) -> CatalogCondition:
        if bool(self.quote) == bool(self.note):
            raise ValueError("a catalog condition needs a checked quote or a dated manual note")
        if self.note and (not self.source or not self.reviewed_on or self.kind == "free-session"):
            raise ValueError("a manual condition needs its source and review date; it cannot establish a free session")
        if self.eligibility and (self.kind != "free-session" or not self.source):
            raise ValueError("session eligibility needs a free-session condition and its source")
        if self.kind == 'unmetered' and (not self.quote or not self.source):
            raise ValueError('an unmetered offer needs its checked source quote')
        return self


class DatedSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    on: date
    source: str

    @field_validator("source")
    @classmethod
    def _source_is_https(cls, value: str) -> str:
        return FreeAccess._source_is_https(value)


class PageModel(BaseModel):
    """One catalog offer, including saved access absent from the current picker."""
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)
    model: ModelFamily | None = None
    hours: int | Literal["unlimited"] | None = None
    limited: bool = Field(default=False, exclude_if=lambda v: not v)
    condition: str | None = None
    first_free: DatedSource | None = None
    listed: bool = Field(default=False, exclude_if=lambda v: not v)
    expired: bool = Field(default=False, exclude_if=lambda v: not v)
    in_picker: bool = Field(default=True, exclude_if=lambda v: v)

    @field_validator("hours", mode="before")
    @classmethod
    def _hours_are_a_positive_count(cls, value):
        if value not in (None, "unlimited") and (type(value) is not int or value <= 0):
            raise ValueError("hours must be a positive integer or unlimited")
        return value

    @field_validator("name")
    @classmethod
    def _name_is_plain_text(cls, value: str) -> str:
        if any(c in value for c in "<>|\n\r") or value != value.strip():
            raise ValueError("catalog model names must be plain single-line text")
        return value

    @model_validator(mode="after")
    def _one_kind_of_offer(self) -> PageModel:
        if (self.hours is None) == (self.condition is None):
            raise ValueError("a model needs hours or a condition, not both")
        return self


class PageCatalog(BaseModel):
    """Canonical budget and picker data; published families are a derived view."""
    model_config = ConfigDict(extra="forbid")
    source: str
    unit: str = Field(pattern=r"^[A-Za-z][A-Za-z ]*$")
    period: Literal["day", "week", "month"]
    budgets: list[CreditBudget] = Field(min_length=1)
    example_budget: str
    read: CatalogRead
    conditions: dict[str, CatalogCondition] = Field(default_factory=dict)
    models: list[PageModel] = Field(min_length=1)
    model_access: dict[str, FreeAccess] = Field(default_factory=dict, exclude_if=lambda v: not v)
    limited_allowance: str | None = Field(default=None, min_length=3, max_length=200, pattern=r"\S")
    notes: list[str] = Field(default_factory=list, exclude_if=lambda v: not v)
    reviewed_on: date | None = None

    @field_validator("source")
    @classmethod
    def _source_is_https(cls, value: str) -> str:
        return FreeAccess._source_is_https(value)

    @property
    def example(self) -> CreditBudget:
        return next(budget for budget in self.budgets if budget.id == self.example_budget)

    @staticmethod
    def quoted_amount(quote: str | None, unit: str) -> int | None:
        amounts = re.findall(rf"(?<![\w.,-])(\d+)\s+{re.escape(unit)}\b", quote or "", re.I)
        return int(amounts[0]) if len(amounts) == 1 and int(amounts[0]) > 0 else None

    @model_validator(mode="before")
    @classmethod
    def _amounts_from_plan(cls, data):
        if not isinstance(data, dict) or not isinstance(data.get("unit"), str):
            return data
        budgets = data.get("budgets")
        if not isinstance(budgets, list):
            return data
        return {**data, "budgets": [
            {**b, "amount": cls.quoted_amount(b.get("amount_quote"), data["unit"])}
            if isinstance(b, dict) and "amount" not in b and b.get("amount_quote") else b
            for b in budgets
        ]}

    def independently_free(self, model: PageModel) -> bool:
        return not model.expired and (model.hours == "unlimited" or (
            model.condition is not None and self.conditions[model.condition].kind in ('free-session', 'unmetered')) or (
            model.limited and (self.limited_allowance is not None or self.read.plan_hour_model is not None)
            and (model.hours is not None or (model.condition and self.conditions[model.condition].kind == 'wallet'))
            and (model.model is None or model.first_free is not None)))

    def published(self) -> list[ModelFamily]:
        return [m.model for m in self.models if m.listed and self.independently_free(m)]

    def waiting(self) -> list[Newcomer]:
        return [Newcomer(family=m.model.family, on=m.first_free.on, source=m.first_free.source)
                for m in self.models if m.model and not m.listed and self.independently_free(m)]

    @model_validator(mode="after")
    def _references_and_free_families_are_consistent(self) -> PageCatalog:
        if any(b.amount is None for b in self.budgets) and self.reviewed_on is None:
            raise ValueError('unpublished budget amounts need a dated review')
        if any(b.quote for b in self.budgets):
            if not all(b.quote for b in self.budgets):
                raise ValueError('quoted budgets need evidence for every scope')
            for budget in self.budgets:
                if budget.amount is not None and not re.search(rf'\b{budget.amount}\b', budget.amount_quote or budget.quote):
                    raise ValueError('budget amount must match its evidence quote')
                if budget.countries and set(budget.countries) != quoted_codes(budget.quote):
                    raise ValueError('budget countries must match their evidence quote')
        if not self.read.table_heading and not self.read.plan_hour_model:
            if any(m.hours is not None for m in self.models):
                raise ValueError('published hour amounts need a checked table heading')
            if self.reviewed_on is None:
                raise ValueError('unpublished model hour prices need a dated review')
        names = [m.name for m in self.models]
        if len(set(names)) != len(names):
            raise ValueError("page catalog has duplicate model names")
        ids = [b.id for b in self.budgets]
        scopes = [(b.scope, tuple(sorted(b.countries))) for b in self.budgets]
        countries = [c for b in self.budgets for c in b.countries]
        if len(set(ids)) != len(ids) or len(set(scopes)) != len(scopes) or len(set(countries)) != len(countries):
            raise ValueError("page catalog has duplicate or overlapping budgets")
        if self.example_budget not in ids:
            raise ValueError("example_budget must name a budget")
        if self.read.plan_hour_model and (self.read.table_heading or not self.example.amount_source
                or not re.search(r"\bFree\s+\$0(?:\.0+)?(?![\d.])", self.example.amount_quote or "", re.I)
                or not any(m.name == self.read.plan_hour_model and m.in_picker and not m.expired
                           and type(m.hours) is int for m in self.models)):
            raise ValueError("plan_hour_model needs a current metered reference model and a sourced zero-price Free plan budget")
        if any(m.hours is not None for m in self.models) and self.example.amount is None:
            raise ValueError('model hour examples need a published example budget amount')
        if any(not note.strip() or len(note) > SOURCE_TEXT_LIMIT for note in self.notes):
            raise ValueError(f"catalog notes must be nonempty sourced sentences of at most {SOURCE_TEXT_LIMIT} characters")
        used = {m.condition for m in self.models if m.condition is not None}
        if used != self.conditions.keys():
            raise ValueError("every catalog condition must be defined and used")
        if self.model_access.keys() - set(names):
            raise ValueError("page_catalog.model_access names an unlisted model")
        published = []
        for m in self.models:
            free = self.independently_free(m)
            if not m.in_picker and not (self.read.plan_hour_model and m.hours is not None):
                condition = self.conditions.get(m.condition)
                if (condition is None or not condition.source
                        or m.name.casefold() not in (condition.quote or condition.note).casefold()):
                    raise ValueError('an unlisted model needs its own sourced condition')
            if m.condition and self.conditions[m.condition].kind == 'unmetered':
                if m.name.casefold() not in self.conditions[m.condition].quote.casefold():
                    raise ValueError('an unmetered offer needs a model-specific source quote')
            if m.expired and not ((a := self.model_access.get(m.name)) and a.until):
                raise ValueError("an expired catalog offer needs its model_access.until")
            if m.listed and (m.model is None or not free):
                raise ValueError("only an independently free named model may be listed")
            if m.model and free and m.first_free is None:
                raise ValueError("a free named catalog model needs first_free evidence")
            if m.first_free and not free and not m.expired:
                raise ValueError("a spending wallet without a free lane, paid and specialist models do not start a free-family bar")
            if m.listed:
                published.append(m.model.family)
        if len(set(published)) != len(published):
            raise ValueError("a page catalog publishes each family once")
        return self


def _metadata_ids_are_listed(model_ids: list[str], ignored_ids: list[str],
                             **fields: Mapping[str, object]) -> None:
    listed = set(model_ids) | set(ignored_ids)
    for field, values in fields.items():
        if unknown := values.keys() - listed:
            raise ValueError(f"{field} names unlisted IDs: {', '.join(sorted(unknown))}")


OPENCODE_OUTPUT_FIELD = "max_completion_tokens"
OPENCODE_LEGACY_OUTPUT_FIELD = "max_tokens"
OPENCODE_OUTPUT_FIELDS = (OPENCODE_OUTPUT_FIELD, OPENCODE_LEGACY_OUTPUT_FIELD)


class ModelLimits(BaseModel):
    """Documented token limits used by clients and rechecked at their source."""
    model_config = ConfigDict(extra="forbid")
    context_tokens: int = Field(gt=0, strict=True)
    output_tokens: int = Field(gt=0, strict=True)
    source: str | None = None  # Catalog limits inherit the row's checked catalog.
    read: Literal["catalog", "opencode-config"] = Field(
        default="catalog", exclude_if=lambda v: v == "catalog")
    source_provider: str | None = None

    @field_validator("source")
    @classmethod
    def _catalog_is_https(cls, value: str | None) -> str | None:
        if value is not None and not valid_source_url(value):
            raise ValueError("model_limits source must be an https URL")
        return value

    @model_validator(mode="after")
    def _output_fits_context(self) -> ModelLimits:
        if self.output_tokens > self.context_tokens:
            raise ValueError("model_limits output_tokens exceeds context_tokens")
        if self.read == "opencode-config":
            if self.source is None:
                raise ValueError("opencode-config limits need a source")
            if not self.source_provider or any(c.isspace() for c in self.source_provider):
                raise ValueError("opencode-config limits need an exact source_provider")
        elif self.source_provider is not None:
            raise ValueError("source_provider is only used by opencode-config limits")
        return self


class ModelBinding(BaseModel):
    """A sourced identity for a gateway ID that omits its model's variant."""
    model_config = ConfigDict(extra="forbid")
    family: str
    source: str
    quote: str = Field(min_length=3, max_length=SOURCE_TEXT_LIMIT)
    read: Literal["page", "catalog"] = Field(default="page", exclude_if=lambda v: v == "page")
    target: str | None = Field(default=None, exclude_if=lambda v: v is None)

    @field_validator("family", mode="before")
    @classmethod
    def _canonical_family(cls, value):
        return ModelFamily._family_is_spelled_one_way(value)

    @field_validator("family")
    @classmethod
    def _safe_family(cls, value):
        return ModelFamily._family_is_a_page_name(value)

    @field_validator("source", "target")
    @classmethod
    def _public_source(cls, value):
        if value is not None and not valid_source_url(value):
            raise ValueError("model binding needs a public https source or target")
        return value

    @field_validator("quote")
    @classmethod
    def _complete_quote(cls, value):
        if len(value.strip()) < 3 or not any(c.isalnum() for c in value) or '...' in value or '…' in value:
            raise ValueError("model binding needs one complete identity source fragment")
        return value.strip()

    @model_validator(mode="after")
    def _link_is_on_a_page(self):
        if self.target and self.read != "page":
            raise ValueError("model binding target requires a page source")
        return self


OUTPUT_ALIAS_QUOTE = (f"{OPENCODE_LEGACY_OUTPUT_FIELD} Limit on the number of response tokens. "
                      f"{OPENCODE_OUTPUT_FIELD} is understood the same way.")
OUTPUT_CAP_RULE = f"A {OPENCODE_LEGACY_OUTPUT_FIELD} above {{}} is answered with 400"
OUTPUT_CLAMP_RULE = ("The output is capped at {} tokens: a "
                     f"{OPENCODE_LEGACY_OUTPUT_FIELD} larger than that or missing is treated as {{}}")
OUTPUT_RANGE_RULE = (f"{OPENCODE_LEGACY_OUTPUT_FIELD} and {OPENCODE_OUTPUT_FIELD} accept {{}} to {{}} "
                     "and must agree when both are sent. The default is {} when neither is sent.")


def _output_pattern(rule: str, count: str = r"[1-9][0-9]*") -> re.Pattern[str]:
    """Capture only the numeric slots in the documented rule, keeping literal numbers intact."""
    return re.compile(f"({count})".join(map(re.escape, rule.split("{}"))))


_OUTPUT_CAP = _output_pattern(OUTPUT_CAP_RULE)
_OUTPUT_CLAMP = _output_pattern(OUTPUT_CLAMP_RULE, _COUNT)
_OUTPUT_RANGE = _output_pattern(OUTPUT_RANGE_RULE)


class OutputBudgetSource(BaseModel):
    """An official parameter description backing a chosen request budget."""
    model_config = ConfigDict(extra="forbid")
    source: str
    quote: str = Field(min_length=3)
    alias_quote: str | None = Field(default=None, min_length=3)

    @property
    def evidence(self) -> dict[str, str]:
        quotes = {"quote": self.quote}
        if self.alias_quote:
            quotes["alias_quote"] = self.alias_quote
        return quotes

    @property
    def request_budget(self) -> int | None:
        if not self.alias_quote:
            return limits[1] if (limits := self.paired_limits) else None
        # https://nexroute.run/docs, checked 2026-12-31. The service now
        # clamps large requests. Keep the older rejection rule for history.
        cap = _OUTPUT_CAP.fullmatch(self.quote) or _OUTPUT_CLAMP.fullmatch(self.quote)
        if not cap or len(set(cap.groups())) != 1 or self.alias_quote != OUTPUT_ALIAS_QUOTE:
            raise ValueError("output alias needs equivalent parameters and one consistent cap")
        return int(cap[1].replace(",", ""))

    @field_validator("source")
    @classmethod
    def _public_source(cls, value):
        if not valid_source_url(value):
            raise ValueError("output budget source must be a public https URL")
        return value

    @property
    def paired_limits(self) -> tuple[int, int] | None:
        """The request minimum and default when both parameter names share a range."""
        # https://haidra-org.github.io/AI-Horde/how-to/send_chat_completions/
        # checked 2026-12-30. The model catalog lists only the legacy spelling.
        match = _OUTPUT_RANGE.fullmatch(" ".join(self.quote.split()))
        if not match:
            return None
        minimum, maximum, default = map(int, match.groups())
        if not minimum <= default <= maximum:
            raise ValueError("output token default must be within the quoted range")
        return minimum, default


class FreeRouter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str
    quote: str

    @field_validator("source")
    @classmethod
    def _public_catalog(cls, value):
        if not valid_source_url(value):
            raise ValueError("free router source must be a public HTTPS catalog")
        return value

    @field_validator("quote")
    @classmethod
    def _forwarding_statement(cls, value):
        from .quotes import words
        if words(value) < ANCHOR_PHRASE_WORDS:
            raise ValueError("free router quote needs its complete forwarding statement")
        return ModelBinding._complete_quote(value)


class ApiInfo(BaseModel):
    """Connection details a developer pastes into an agent/SDK config."""
    base_url: str | None = None
    key_url: str | None = None
    auth: str = "api-key"  # "api-key" | "none"
    openai_compatible: bool = True
    model_ids: list[str] = []  # exact callable ids for generated configs
    model_bindings: dict[str, ModelBinding] = Field(default_factory=dict, exclude_if=lambda v: not v)
    free_routers: dict[str, FreeRouter] = Field(default_factory=dict, exclude_if=lambda v: not v)
    model_access: dict[str, FreeAccess] = Field(default_factory=dict, exclude_if=lambda v: not v)
    model_limits: dict[str, ModelLimits] = Field(default_factory=dict, exclude_if=lambda v: not v)
    # Chosen OpenCode request budgets; these do not assert vendor model limits.
    opencode_output_tokens: dict[str, Annotated[int, Field(gt=0, strict=True)]] = Field(
        default_factory=dict, exclude_if=lambda v: not v)
    opencode_output_sources: dict[str, OutputBudgetSource] = Field(
        default_factory=dict, exclude_if=lambda v: not v)

    def paired_output_minimum(self, mid: str) -> int | None:
        """Minimum under a quoted rule requiring both output fields to agree."""
        source = self.opencode_output_sources.get(mid)
        limits = source.paired_limits if source else None
        return limits[0] if limits else None

    def request_cap(self, mid: str) -> int | None:
        """Use a shared parameter cap across clients, leaving defaults client-specific."""
        source = self.opencode_output_sources.get(mid)
        return source.request_budget if source and source.alias_quote else None

    # A dated failure of the normal OpenCode agent request. The API can still
    # serve smaller requests, so other clients keep their own compatibility.
    opencode_unavailable: Notice | None = Field(default=None, exclude_if=lambda v: v is None)
    # Zero-priced ids the catalog carries that are deliberately not in
    # model_ids — an image generator, a row whose own description says it was
    # removed, a lane the row does not track — with the reason in the commit
    # message. The probe reports every free id it finds outside model_ids,
    # and this is where a decision about
    # one of them is recorded so it is not reported again. Written only where
    # set: every api block already carries model_ids and note, and this list
    # means something only on the rows whose catalog prices are read.
    ignored_ids: list[str] = Field(default_factory=list, exclude_if=lambda ids: not ids)
    # Ids in model_ids that no Models-column family will name, on purpose: a
    # router, a stealth codename, a model its own developer advises against
    # agentic coding — with the reason in the commit message. Every other id
    # a free lane has carried for two weeks is owed a family, and freetier-bars says so;
    # this is where a decision not to give one is recorded.
    no_family_ids: list[str] = Field(default_factory=list, exclude_if=lambda ids: not ids)
    # Ids in model_ids that an older record than this registry shows free, with
    # the day and the record, so freetier-bars counts their bar from there.
    free_since: list[FreeSince] = Field(default_factory=list, exclude_if=lambda v: not v)
    # Why the row lists no id to call, where it can list none: the vendor's
    # catalog answers only a key and no page it publishes names the ids. Every
    # other connectable row carries at least one (see freetier-check). Written
    # only where set.
    no_ids: str = Field(default="", exclude_if=lambda v: not v)
    # The base of the vendor's Anthropic-format Messages API — the value Claude
    # Code's ANTHROPIC_BASE_URL takes, the client appending /v1/messages itself.
    # Set only where the vendor documents the route, never from a 401 alone:
    # a gateway's auth wall answers 401 on any path. The probe then POSTs to it
    # keyless on every run, and a 404 is reported beside a dead model id — the
    # same kind of fact, a connection detail this list publishes and the world
    # stopped backing.
    anthropic_base_url: str | None = None
    # The header in which the vendor wants a stable id for each conversation,
    # such as opencode Zen's x-opencode-session ("any stable UUID per
    # conversation"). A config written once cannot mint one, so a row that sets
    # this stays out of litellm.yaml and opencode.json (see render._configurable);
    # every place that tells a reader how to connect names the header, and the
    # keyless probe and the README's quickstart curl send a fresh id.
    session_header: str | None = None
    # Only a public route selector. Never interpolate arbitrary headers or
    # credentials into shell commands, config files, or provider pages.
    exact_routing_header: str | None = Field(default=None, exclude_if=lambda v: v is None,
                                              pattern=r"^X-[A-Za-z0-9-]+-Routing: exact$")
    # The vendor asks every client to name itself in the User-Agent. OpenCode's
    # client rules read "Identify itself with its own user agent, such as
    # my-coding-agent/1.0, rather than a generic SDK or HTTP-library name" beside
    # the session id, and curl left to itself sends curl/8.x — so the README's
    # command names itself, and every place that tells a reader how to connect
    # says their client must too. Written only where set.
    client_user_agent: bool = Field(default=False, exclude_if=lambda v: not v)
    # A key the vendor itself prints for anyone to call its lane with — LLM
    # Tech's quickstart publishes "a shared free trial key" so that anyone can
    # "try before you talk to anyone". A reader needs no account, so the row
    # counts with the keyless ones wherever the list answers "no account at
    # all", the env example carries the key filled in, and every run calls the
    # lane with it the way it calls a keyless lane without one. It is the
    # vendor's key only as long as the vendor's own page prints it: `key_url`
    # names that page and the run reads it back. A key anyone else hands out —
    # leaked, pooled, passed around — is key sharing, which does not qualify.
    public_key: str | None = None
    # A keyless lane that accepts a bare call but refuses the bearer header.
    # LiteLLM 1.98.0 and 1.115.0 send it even on anonymous routes (see
    # conformance, checked 2026-12-26). Recheck both directions on each run.
    refuses_bearer: bool = Field(default=False, exclude_if=lambda v: not v)
    # Where Codex CLI calls the lane directly (see CodexRoute): set where a
    # keyless call of the request Codex sends completes, or where the vendor's
    # own page sets Codex up on the lane. The row then gets a Codex profile of
    # its own, and every run asks again — the whole request on a lane without
    # an account, the route on a keyed one.
    codex: CodexRoute | None = None
    note: str = ""
    # A lane that does not work as published right now, owned up to while the
    # list waits for the vendor (see Notice). Rendered under the README's
    # quickstart curl, in the connection table, on the provider page and in
    # llms.txt; on a keyless row it also holds a refusal off the failure count
    # for NOTICE_HOLD_DAYS, and the run asks for it to come down the day the
    # lane answers again.
    notice: Notice | None = None

    @field_validator("model_limits", mode="before")
    @classmethod
    def _expand_shared_limits(cls, value):
        if not isinstance(value, list):
            return value
        if not value:
            raise ValueError("model_limits needs at least one group")
        limits = {}
        for group in value:
            if not isinstance(group, dict) or not isinstance(contexts := group.get("context_tokens"), dict) or not contexts:
                raise ValueError("a model_limits group needs context_tokens by ID")
            for mid, context in contexts.items():
                if mid in limits:
                    raise ValueError(f"duplicate model_limits for {mid}")
                limits[mid] = {**group, "context_tokens": context}
        return limits

    @model_validator(mode="before")
    @classmethod
    def _codex_inherits_the_chat_base(cls, data):
        if not isinstance(data, dict) or not isinstance(codex := data.get("codex"), dict):
            return data
        if "base_url" in codex or not data.get("base_url"):
            return data
        return {**data, "codex": {**codex, "base_url": data["base_url"]}}

    @model_validator(mode="after")
    def _access_names_ids(self) -> ApiInfo:
        _metadata_ids_are_listed(
            self.model_ids, self.ignored_ids, model_access=self.model_access,
            model_bindings=self.model_bindings, model_limits=self.model_limits,
            opencode_output_tokens=self.opencode_output_tokens,
            opencode_output_sources=self.opencode_output_sources)
        for mid, source in self.opencode_output_sources.items():
            if budget := source.request_budget:
                if self.opencode_output_tokens.setdefault(mid, budget) != budget:
                    raise ValueError("output budget must match the quoted default or cap")
                continue
            tokens = self.opencode_output_tokens.get(mid)
            if tokens is None or tokens not in _numbers(source.quote):
                raise ValueError("output budget source must quote its chosen token count")
            if not re.search(r"\bmax_(?:completion_)?tokens\b|\bmax_output_tokens\b", source.quote):
                raise ValueError("output budget source must name an output-token parameter")
        for mid, tokens in self.opencode_output_tokens.items():
            if mid in self.model_limits and tokens > self.model_limits[mid].output_tokens:
                raise ValueError("opencode_output_tokens exceeds the catalog output limit")
        if self.opencode_output_tokens and (not self.base_url or not self.openai_compatible):
            raise ValueError("opencode_output_tokens needs an OpenAI-compatible endpoint")
        if self.opencode_unavailable and (not self.base_url or not self.openai_compatible):
            raise ValueError("opencode_unavailable needs an OpenAI-compatible endpoint")
        return self

    @property
    def key_kind(self) -> str:
        """How a client is let in, decided once for every page, config and probe
        that says it or acts on it: "none" (no key at all), "public" (the key
        the vendor prints for anyone) or "own" (the reader's). A key the vendor
        prints for anyone rides on a keyed lane, so it is its own kind: no
        account, and still a key on every request."""
        if self.auth == "none":
            return "none"
        return "public" if self.public_key is not None else "own"

    def asks(self) -> list[tuple[str, str]]:
        """What the lane asks every request to carry besides its key, as (name,
        value) by the names in ASKS, in the order the pages list them."""
        out = []
        if self.client_user_agent:
            out.append(("user-agent", ""))
        if self.session_header:
            out.append(("session-header", self.session_header))
        if self.exact_routing_header:
            out.append(("exact-routing", self.exact_routing_header))
        return out

    @property
    def routing_headers(self) -> dict[str, str]:
        if not self.exact_routing_header:
            return {}
        name, value = self.exact_routing_header.split(": ")
        return {name: value}

    @model_validator(mode="after")
    def _client_user_agent_needs_an_endpoint(self) -> ApiInfo:
        if self.client_user_agent and not self.base_url:
            raise ValueError("client_user_agent says how to call base_url, and there is no base_url")
        return self

    @model_validator(mode="after")
    def _public_key_is_the_vendor_s_for_a_keyed_lane(self) -> ApiInfo:
        """The key is sent as a bearer token on a lane that wants one; the page
        that prints it is what makes it the vendor's; and the run calls the lane
        with it on the first of model_ids."""
        if self.public_key is None:
            return self
        if not self.public_key or re.search(r"\s", self.public_key):
            raise ValueError("public_key is empty or holds whitespace — it is sent as a bearer token")
        if self.auth == "none":
            raise ValueError("public_key is the key a keyed lane is called with, and auth is none")
        if not self.base_url:
            raise ValueError("public_key says how to call base_url, and there is no base_url")
        if not self.key_url:
            raise ValueError("public_key needs key_url, the vendor's page that prints it")
        if not self.model_ids and not self.no_ids:
            raise ValueError("public_key is checked by a call on the first of model_ids, "
                             "and there is none")
        return self

    @model_validator(mode="after")
    def _refuses_bearer_is_a_keyless_lane_s(self) -> ApiInfo:
        if self.refuses_bearer and self.auth != "none":
            raise ValueError("refuses_bearer is said of a keyless lane, and auth is not none — "
                             "a keyed lane is always called with a bearer token")
        return self

    @model_validator(mode="after")
    def _codex_is_a_lane_codex_can_call(self) -> ApiInfo:
        """The Responses API is OpenAI's; the profile names the first of
        model_ids and the run calls it; a Codex profile's headers are fixed
        values, so a lane that wants a new id per conversation in one cannot
        take a profile at all; and a lane behind a key is asked only its route,
        so the vendor's page is the one evidence that Codex's request works
        there."""
        if self.codex is None:
            return self
        if not self.openai_compatible:
            raise ValueError("api.codex is said of an OpenAI-shaped lane, and "
                             "openai_compatible is false")
        if not self.model_ids and not self.no_ids:
            raise ValueError("api.codex needs a callable id: the Codex profile names the "
                             "first of model_ids, and the run calls it")
        if self.session_header:
            raise ValueError("api.codex beside session_header: a Codex profile's headers "
                             "are fixed values, so none carries a new id per conversation")
        if self.key_kind == "own" and self.codex.source is None:
            raise ValueError("api.codex on a keyed lane needs source and quote — a call without "
                             "a key reaches only the route, so the vendor's page setting Codex "
                             "up on the lane is the evidence")
        return self

    @model_validator(mode="after")
    def _notice_needs_an_endpoint(self) -> ApiInfo:
        if self.notice and not self.base_url:
            raise ValueError("notice speaks about calling base_url, and there is no base_url")
        return self

    @model_validator(mode="after")
    def _free_since_dates_listed_ids(self) -> ApiInfo:
        _dated_ids_are_listed("api", self.model_ids, self.free_since)
        return self

    @field_validator("session_header")
    @classmethod
    def _session_header_is_a_header_name(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", value):
            raise ValueError(f"session_header {value!r} is not an HTTP header name")
        return value

    @model_validator(mode="after")
    def _session_header_needs_an_endpoint(self) -> ApiInfo:
        if self.exact_routing_header:
            if not self.base_url or not self.openai_compatible or self.codex:
                raise ValueError("exact routing requires Chat Completions and the proxy profile")
            if (self.session_header or "").lower() == self.exact_routing_header.split(":")[0].lower():
                raise ValueError("the routing and session headers must differ")
        if self.session_header and not self.base_url:
            raise ValueError("session_header says how to call base_url, and there is no base_url")
        return self

    @model_validator(mode="after")
    def _no_ids_is_a_reason_for_none(self) -> ApiInfo:
        if self.no_ids and self.model_ids:
            raise ValueError("api.no_ids says why the row lists no id, and model_ids lists some — "
                             "take one of the two out")
        if self.no_ids and not self.base_url:
            raise ValueError("api.no_ids says why base_url has no id to call, and there is no "
                             "base_url")
        return self

    @field_validator("anthropic_base_url")
    @classmethod
    def _anthropic_base_is_a_base(cls, value: str | None) -> str | None:
        """Claude Code appends /v1/messages; a value that already carries the
        route would be sent to /v1/messages/v1/messages. A trailing slash is
        dropped, so every page prints the base one way."""
        if value is None:
            return value
        value = value.rstrip("/")
        if not valid_source_url(value):
            raise ValueError("anthropic_base_url must be an https URL")
        if value.endswith("/messages"):
            raise ValueError(
                "anthropic_base_url is the base Claude Code appends /v1/messages to — "
                "drop the route from it")
        return value


class ClientLane(BaseModel):
    """The ids of a free lane served only inside the vendor's own client.

    Cline's free models are picked in Cline's own model picker — "Free model
    usage is not supported through the Cline API. Free models are only
    available in the Cline IDE Extension and CLI" — so the row has no endpoint
    to paste and no `api` block. The ids are held to the lane on every run in
    both directions, as `api.model_ids` are held to a catalog, and dated from
    this list's history for the two-week bar. Nothing a reader pastes is
    written from them: there is nothing to connect to."""
    model_ids: list[str]
    model_bindings: dict[str, ModelBinding] = Field(default_factory=dict, exclude_if=lambda v: not v)
    model_access: dict[str, FreeAccess] = Field(default_factory=dict, exclude_if=lambda v: not v)
    ignored_ids: list[str] = Field(default_factory=list, exclude_if=lambda v: not v)
    # Ids the lane carries that no Models-column family will name, on purpose —
    # a stealth codename, a router — with the reason in the commit message, as
    # `api.no_family_ids`. A lane no config is written from needs no second
    # list for ids left out of it: every id it carries is listed here.
    no_family_ids: list[str] = Field(default_factory=list, exclude_if=lambda ids: not ids)
    # As `api.free_since`: the vendor's own snapshots of its lane date an id
    # before this list's history does.
    free_since: list[FreeSince] = Field(default_factory=list, exclude_if=lambda v: not v)
    note: str = Field(default="", exclude_if=lambda v: not v)

    @model_validator(mode="after")
    def _access_names_ids(self) -> ClientLane:
        _metadata_ids_are_listed(self.model_ids, self.ignored_ids,
                                 model_access=self.model_access, model_bindings=self.model_bindings)
        return self

    @model_validator(mode="after")
    def _a_lane_records_ids(self) -> ClientLane:
        ended = self.ignored_ids and all(
            (a := self.model_access.get(i)) and a.until for i in self.ignored_ids)
        if not self.model_ids and not ended:
            raise ValueError("client_lane.model_ids is empty — a lane with no ids records nothing, "
                             "so drop the block")
        return self

    @model_validator(mode="after")
    def _free_since_dates_listed_ids(self) -> ClientLane:
        _dated_ids_are_listed("client_lane", self.model_ids, self.free_since)
        return self


@dataclass(frozen=True)
class LaneIds:
    """Where a row records the ids of its free lane, read the one way the probe,
    freetier-check and freetier-bars read it: `api` for a lane an API serves,
    `client_lane` for one served only inside the vendor's own client."""
    field: str
    model_ids: list[str]
    ignored_ids: list[str]
    no_family_ids: list[str]
    free_since: list[FreeSince]


def lane_ids(entry: Entry) -> LaneIds | None:
    if entry.api is not None:
        return LaneIds("api", entry.api.model_ids, entry.api.ignored_ids,
                       list(dict.fromkeys([*entry.api.no_family_ids, *entry.api.free_routers])),
                       entry.api.free_since)
    if entry.client_lane is not None:
        return LaneIds("client_lane", entry.client_lane.model_ids, entry.client_lane.ignored_ids,
                       entry.client_lane.no_family_ids, entry.client_lane.free_since)
    return None


class DataUse(BaseModel):
    """What the vendor says it does with what a reader sends on the free offer —
    prompts, code, conversations — in its own words, on a page anyone can open.

    A free tier's price is often paid in data, and the vendors say so where they
    split tiers: the Gemini API's free tier lists "Content used to improve our
    products" and its paid tier "Content not used to improve our products".
    `trains` is `yes` (it may train or improve models on it), `opt-out` (it does
    until the reader turns it off), `no` (it says it does not), or `unknown`
    (the source leaves relevant upstream training unestablished). A row whose
    vendor says nothing either way carries none. The README marks yes and
    opt-out with one glyph beside the name; the row's page quotes the sentence,
    and the run reads `url` back for it.
    """
    trains: Literal["yes", "opt-out", "no", "unknown"]
    quote: str  # verbatim; the page prints it inside quotation marks
    url: str

    @field_validator("quote")
    @classmethod
    def _quote_is_a_sentence(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("data_use.quote is empty — the vendor's own words go here")
        if '"' in value or "“" in value or "”" in value:
            raise ValueError("data_use.quote holds quotation marks — it is printed inside a pair "
                             "of its own")
        return value.strip()

    @field_validator("url")
    @classmethod
    def _url_is_https(cls, value: str) -> str:
        if not valid_source_url(value):
            raise ValueError("data_use.url must be an https URL")
        return value


class Border(BaseModel):
    """Where the free offer reaches, in the vendor's own words: the countries it
    serves or the countries it leaves out, as ISO codes, read on a day from a
    source the run reads back.

    CONTRIBUTING's "A border counts like a wall" ranks an offer lower the more
    of the list's readers it keeps out (see borders.share).

    It is recorded in the vendor's own form, never a computed one: `served` is a
    vendor's allow-list (Google's region list, a sign-up that takes mainland
    Chinese papers only), `left_out` a deny-list — every country it names,
    sanctioned ones too, so a reader can tell a vendor that names their country
    from one that does not. A generic "sanctioned jurisdictions" clause
    names no country, and neither does a vendor that says nothing: both are
    `left_out: []`.

    `read` is how the run reads it back — the names still on the page (`page`),
    the quote alone where the page names documents rather than countries
    (`quote`: a sign-up that takes mainland ID cards), a list of codes the
    vendor publishes as data (`codes`, NVIDIA's), the answer a resolver gives
    from inside each country (`dns`, CodeBuddy's), or not at all where only a
    browser gets the page (`none`). A change is reported, never
    failed: the offer is still there, and the border is a reviewer's to reread.
    `also_named` are the countries the source page names outside its list, so a
    name the page adds is told apart from one it always carried.
    """
    served: list[str] | None = None
    left_out: list[str] | None = None
    on: date
    source: str
    quote: str = ""  # verbatim; the pages print it inside quotation marks
    read: Literal["page", "quote", "codes", "dns", "none"] = "page"
    also_named: list[str] = []

    @field_validator("source")
    @classmethod
    def _source_is_https(cls, value: str) -> str:
        if not valid_source_url(value):
            raise ValueError("border.source must be an https URL")
        return value

    @field_validator("quote")
    @classmethod
    def _quote_prints_inside_its_own_marks(cls, value: str) -> str:
        if '"' in value or "“" in value or "”" in value:
            raise ValueError("border.quote holds quotation marks — it is printed inside a pair "
                             "of its own")
        return value.strip()

    @model_validator(mode="after")
    def _one_list_of_known_codes(self) -> Border:
        from .countries import COUNTRIES, DNS_SUBNETS
        if (self.served is None) == (self.left_out is None):
            raise ValueError("border holds exactly one of served (the vendor's allow-list) and "
                             "left_out (the countries it names as left out)")
        if self.served is not None and not self.served:
            raise ValueError("border.served is empty — an allow-list names the countries served; "
                             "a vendor that names none leaves out none: left_out: []")
        listed = self.served if self.served is not None else self.left_out
        for field, codes in (("served" if self.served is not None else "left_out", listed),
                             ("also_named", self.also_named)):
            unknown = [c for c in codes if c not in COUNTRIES]
            if unknown:
                raise ValueError(f"border.{field} names {', '.join(unknown)}, which is no ISO "
                                 "country code the list knows")
            twice = sorted({c for c in codes if codes.count(c) > 1})
            if twice:
                raise ValueError(f"border.{field} names {', '.join(twice)} twice")
        both = sorted(set(listed) & set(self.also_named))
        if both:
            raise ValueError(f"border.also_named holds {', '.join(both)}, which the list itself "
                             "names — also_named is for the page's names outside its list")
        if self.read == "quote" and not self.quote:
            raise ValueError("border.read is quote, but the border has no quote to read back")
        if self.read == "codes" and not listed:
            raise ValueError("border.read is codes, but the border names no codes to compare")
        if self.read == "dns":
            if not self.left_out:
                raise ValueError("border.read is dns: name the countries the host does not "
                                 "answer in, under left_out")
            unasked = [c for c in self.left_out if c not in DNS_SUBNETS]
            if unasked:
                raise ValueError(f"border.read is dns, and there is no subnet to ask from in "
                                 f"{', '.join(unasked)} — add one to countries.DNS_SUBNETS")
        return self


class ArchiveReview(BaseModel):
    checked_on: date
    sources: list[str] = Field(min_length=1)

    @field_validator('sources')
    @classmethod
    def _primary_sources(cls, values: list[str]) -> list[str]:
        if any(not valid_source_url(value) for value in values):
            raise ValueError('archive_review.sources needs HTTPS sources without credentials')
        return list(dict.fromkeys(values))


class Delisting(BaseModel):
    """A row a reviewer took off the list, kept in the registry as the record of
    what the list published: a row leaves through the Archive, with the day and
    the reason, and never by deletion (see history.deleted_rows).
    """
    on: date
    reason: str  # what the Archive prints beside the row; the long account is the verdict's

    @field_validator("reason")
    @classmethod
    def _says_why(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("delisted.reason is empty — say why the row left the list")
        return value


_CHINESE_DATE = r"(?<![0-9])([0-9]{4}) ?年 ?([0-9]{1,2}) ?月 ?([0-9]{1,2}) ?日"
_ANNOUNCEMENT_DATE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|(?:\d{1,2} [a-z]+|[a-z]+ \d{1,2},?) \d{4})\b"
    rf"|{_CHINESE_DATE}", re.I)
_ANNOUNCEMENT_DATE_FORMATS = ("%Y-%m-%d", "%d %B %Y", "%B %d %Y", "%d %b %Y", "%b %d %Y")


def announcement_date(quote: str) -> date | None:
    """Return the one explicit date in the vendor's words, if unambiguous."""
    dates = set()
    for match in _ANNOUNCEMENT_DATE.finditer(' '.join(quote.split())):
        value = "-".join(match.groups()) if match[1] else match[0].replace(",", "")
        for fmt in _ANNOUNCEMENT_DATE_FORMATS:
            try:
                dates.add(datetime.strptime(value, fmt).date())
            except ValueError:
                continue
            break
    return next(iter(dates)) if len(dates) == 1 else None


def quoted_utc_deadline(quote: str, *, require_through: bool = False) -> date | None:
    utc = re.search(r' (?:UTC|\(UTC\))[.!]?$', ' '.join(quote.split()))
    if utc and '…' not in quote and '...' not in quote:
        value = utc.string[:utc.start()]
        if any(match.end() == len(value)
               and (not require_through or re.search(r'\bthrough $', value[:match.start()], re.I))
               for match in _ANNOUNCEMENT_DATE.finditer(value)):
            deadline = announcement_date(value)
            if deadline is not None and deadline != date.max:
                return deadline
    return None


def quoted_through_day(quote: str, year: int | None) -> date | None:
    """Read an inclusive day with the quoted or separately reviewed year."""
    text = ' '.join(quote.split())
    # Accept only a standalone UTC cutoff, not a trailing date on another plan.
    if year and (short := re.fullmatch(r"Through ([a-z]+ \d{1,2}) UTC[.!]?", text, re.I)):
        return quoted_utc_deadline(f"{short[1]} {year:04d} UTC")
    if '…' in text or '...' in text or text.lower().count('free through ') != 1:
        return None
    if year and (end := re.search(r"\bfree through the end of ([a-z]+)[.!]?$", text, re.I)):
        first = announcement_date(f'{end[1]} 1 {year:04d}')
        if first is None:
            return None
        last = first.replace(day=monthrange(year, first.month)[1])
        return last if last != date.max else None
    match = re.search(r"\bfree through (?:(?P<weekday>[a-z]+), )?(?P<day>[a-z]+ \d{1,2})"
                      r"(?:, (?P<year>\d{4}))?(?:, after which [a-z ,'-]+)?[.!]?$", text, re.I)
    if match is None:
        return None
    quoted_year = match['year']
    if quoted_year is not None and year is not None:
        return None
    year = int(quoted_year) if quoted_year else year
    if year is None:
        return None
    value = announcement_date(f'{match["day"]} {year:04d}')
    if value is None or value == date.max:
        return None
    if match['weekday'] and value.strftime('%A').lower() != match['weekday'].lower():
        return None
    return value


# Abbreviations in vendor deadline quotes carry these fixed offsets.
_DEADLINE_ZONES = {"UTC": timezone.utc, "TRT": timezone(timedelta(hours=3)),
                   "KST": timezone(timedelta(hours=9)),
                   "PST": timezone(timedelta(hours=-8)), "PDT": timezone(timedelta(hours=-7))}


def quoted_shutdown_time(text: str) -> datetime | None:
    match = re.search(r'\bshut down on (?P<date>\d{1,2}/\d{1,2}/\d{4}) at '
                      r'(?P<clock>\d{1,2}:\d{2} [AP]M) (?P<zone>P[SD]T) '
                      r'\((?P<utc>\d{2}:\d{2}) UTC\)[.!]?$', text)
    if match is None:
        return None
    try:
        local = datetime.strptime(f'{match["date"]} {match["clock"]}', '%m/%d/%Y %I:%M %p')
        utc = local.replace(tzinfo=_DEADLINE_ZONES[match['zone']]).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None
    return utc if utc.strftime('%H:%M') == match['utc'] else None


def quoted_time_deadline(quote: str) -> datetime | None:
    text = " ".join(quote.split())
    if "…" in text or "..." in text:
        return None
    beijing = re.fullmatch(r"本期活动于 ?" + _CHINESE_DATE + r" ([0-9]{2}):([0-9]{2})（北京时间）结束", text)
    if beijing:
        return datetime(*map(int, beijing.groups()), tzinfo=timezone(timedelta(hours=8)))
    clock = re.search(r"(?: at |,? )([0-9]{1,2}):([0-9]{2}) (?:([AP]M) )?"
                      r"(?:\(([A-Z]+)\)|([A-Z]+))[.!]?$", text)
    if clock:
        day_text = text[:clock.start()]
        if any(match.end() == len(day_text) for match in _ANNOUNCEMENT_DATE.finditer(day_text)):
            day = announcement_date(day_text)
            zone = _DEADLINE_ZONES.get(clock[4] or clock[5])
            hour, minute = int(clock[1]), int(clock[2])
            if clock[3]:
                if not 1 <= hour <= 12:
                    return None
                hour = hour % 12 + (12 if clock[3] == "PM" else 0)
            elif len(clock[1]) != 2:
                return None
            valid_clock = hour < 24 and minute < 60 or (hour, minute) == (24, 0)
            if day is not None and zone is not None and valid_clock and (day != date.max or hour < 24):
                return datetime.combine(day, time.min, zone) + timedelta(hours=hour, minutes=minute)
    return quoted_shutdown_time(text)


class AvailabilityNotice(BaseModel):
    """A whole-service availability date quoted from a primary source."""

    model_config = ConfigDict(extra='forbid')
    source: str
    quote: str = Field(min_length=12, max_length=SOURCE_TEXT_LIMIT)

    @field_validator('source')
    @classmethod
    def _primary_source(cls, value: str) -> str:
        if not valid_source_url(value):
            raise ValueError('an availability notice needs an HTTPS source without credentials')
        return value

    @field_validator('quote')
    @classmethod
    def _one_date(cls, value: str) -> str:
        if '...' in value or '…' in value or announcement_date(value) in (None, date.max):
            raise ValueError('an availability notice needs a complete source fragment with one explicit date')
        return value

    @property
    def on(self) -> date:
        on = announcement_date(self.quote)
        assert on is not None  # The quote validator requires one date.
        return on


class AvailableThrough(AvailabilityNotice):
    """The vendor explicitly includes this last day of availability."""

    @property
    def first_inactive_day(self) -> date:
        return self.on + timedelta(days=1)


def retirement_date(retired_on: date | None, available_through: AvailableThrough | None,
                    shutdown_notice: AvailabilityNotice | None = None) -> date | None:
    dates = (retired_on, available_through.first_inactive_day if available_through else None,
             shutdown_notice.on if shutdown_notice else None)
    return min((day for day in dates if day is not None), default=None)


# The provider pages that are no row's: providers/index.md and
# providers/checked.md, beside a page per row named by its id.
PROVIDERS_INDEX_PAGE = "index"
CHECKED_PAGE = "checked"


class Entry(BaseModel):
    id: str
    name: str
    category: Category
    url: str
    source_urls: list[str] = []
    card_required: bool = False
    access: FreeAccess | None = None
    remaining_free: RemainingFree | None = Field(default=None, exclude_if=lambda v: v is None)
    offering: str
    limits: str = ""
    quotas: list[UsageQuota] = Field(default_factory=list, exclude_if=lambda v: not v)
    # Which kind of free this is; freetier-check refuses a live row without it.
    free_part: FreePart | None = None
    models: list[ModelFamily] = []
    model_access: dict[str, ProseModelAccess] = Field(default_factory=dict, exclude_if=lambda v: not v)
    expired_models: list[str] = Field(default_factory=list, exclude_if=lambda v: not v)
    # Models a page row's page serves free, waiting for their family — see Newcomer.
    newcomers: list[Newcomer] = Field(default_factory=list, exclude_if=lambda v: not v)
    page_catalog: PageCatalog | None = None
    api: ApiInfo | None = None
    client_lane: ClientLane | None = None
    data_use: DataUse | None = None
    # Where the offer reaches; freetier-check refuses a live row without it.
    border: Border | None = None
    probe: Probe
    first_seen: date
    last_verified: date
    retired_on: date | None = None  # vendor-announced shutdown; archives the row on that day
    available_through: AvailableThrough | None = None
    shutdown_notice: AvailabilityNotice | None = None
    delisted: Delisting | None = None  # taken off the list by a reviewer; archives the row
    archive_review: ArchiveReview | None = None  # manual judgment and its current primary sources
    # The row that holds this same service, where two rows named one: the id of
    # the row that keeps the offer, the evidence and the history, and the reason
    # this one is listed nowhere a reader counts services.
    duplicate_of: str | None = None
    probe_failures: int = 0
    provisional: bool = False
    rank: int = 100  # sort key within a category: lower renders higher

    @model_validator(mode="after")
    def _router_members_are_bound(self) -> Entry:
        for model in self.models:
            if member := model.router:
                if (not self.api or self.probe.type is not ProbeType.API_MODELS
                        or member.id not in self.api.model_ids or member.id not in self.api.free_routers):
                    raise ValueError("a routed family needs a declared callable API router")
                if not names_family(model.family, _id_squash(member.model_id), _id_squash):
                    raise ValueError("router member must name its exact model family")
        if self.api:
            if (set(self.api.free_routers) & set(self.api.model_ids)
                    and self.probe.type is not ProbeType.API_MODELS):
                raise ValueError("active free routers require their owning API catalog probe")
            if self.api.free_routers.keys() & self.api.model_bindings.keys():
                raise ValueError("an automatic router cannot bind a fixed model identity")
            retained = {mid for mid in self.api.ignored_ids
                        if (access := self.api.model_access.get(mid)) and access.until}
            if self.api.free_routers.keys() - set(self.api.model_ids) - retained:
                raise ValueError("free router metadata needs a callable or retained expired ID")
        return self

    @model_validator(mode="after")
    def _prose_model_conditions_are_scoped(self) -> Entry:
        if not self.model_access and not self.expired_models:
            return self
        if self.api or self.client_lane or self.page_catalog or self.probe.type is not ProbeType.PAGE_KEYWORDS:
            raise ValueError("use the API, client or page catalog's own model_access")
        active = {model.family for model in self.models}
        expired = set(self.expired_models)
        if len(expired) != len(self.expired_models) or active & expired:
            raise ValueError("expired prose families must be distinct from active families")
        if self.model_access.keys() - active - expired or expired - self.model_access.keys():
            raise ValueError("prose model_access must name an active or retained expired family")
        for family, access in self.model_access.items():
            if _id_squash(family) not in _id_squash(access.quote):
                raise ValueError("the prose access quote must identify its exact family")
            if family in active and (self.probe.follow or access.source != self.probe.prose_model_source):
                raise ValueError("active prose model conditions use the probed model page")
            if family in expired and not access.until:
                raise ValueError("an expired prose model needs its recorded deadline")
        return self

    @property
    def continuing_prose_offer(self) -> RemainingFree | None:
        """The offer anchor after a prose promotion expires and inventory remains."""
        if self.expired_models and self.free_part is FreePart.MODELS:
            return self.remaining_free
        return None

    @property
    def retirement_date(self) -> date | None:
        return retirement_date(self.retired_on, self.available_through, self.shutdown_notice)

    @property
    def qualification_date(self) -> date:
        """The earliest UTC day a passing probe can confirm a provisional offer."""
        return self.first_seen + timedelta(days=QUALIFICATION_DAYS)

    @property
    def primary_sources(self) -> list[str]:
        return list(dict.fromkeys([*self.source_urls, *self.card_sources.values(),
                                   *(notice.source for notice in self.availability_notices.values())]))

    @property
    def card_sources(self) -> dict[str, str]:
        if self.api and (cards := self.probe.model_cards):
            return {mid: cards.source(mid) for mid in self.api.model_ids}
        return {}

    @model_validator(mode="after")
    def _check_card_sources(self):
        if self.probe.model_cards and (not self.api or not self.api.model_ids):
            raise ValueError("model_cards needs callable API IDs")
        return self

    @property
    def availability_notices(self) -> dict[str, AvailabilityNotice]:
        return {field: notice for field, notice in (('available_through', self.available_through),
                                                     ('shutdown_notice', self.shutdown_notice)) if notice is not None}

    @model_validator(mode="after")
    def _archive_review_describes_an_archived_row(self) -> Entry:
        if self.archive_review is not None:
            archived_on = self.delisted.on if self.delisted else self.retirement_date
            if archived_on is None or self.archive_review.checked_on < archived_on:
                raise ValueError('archive_review needs a row archived by that review date')
        return self

    @model_validator(mode="before")
    @classmethod
    def _inherited_quota_sources(cls, data):
        if not isinstance(data, dict) or not isinstance(quotas := data.get("quotas"), list):
            return data
        inherited = [i for i, q in enumerate(quotas) if isinstance(q, dict)
                     and "source" not in q and not q.get("follow")]
        if not inherited or "probe" not in data:
            return data
        probe = Probe.model_validate(data["probe"])
        bound = quotas.copy()
        for i in inherited:
            read = quotas[i].get("read", "page")
            source = probe.evidence_source(read)
            if not source:
                raise ValueError(f"a {read} quota needs an explicit source or a matching probe source")
            bound[i] = {**quotas[i], "source": source}
        return {**data, "probe": probe, "quotas": bound}

    @field_validator("newcomers", mode="before")
    @classmethod
    def _expand_newcomer_groups(cls, records):
        if not isinstance(records, list):
            return records
        newcomers = []
        for record in records:
            if not isinstance(record, dict) or "models" not in record:
                newcomers.append(record)
                continue
            models = record["models"]
            if set(record) != {"on", "source", "models"} or not isinstance(models, list) or not models:
                raise ValueError("a newcomer group needs a date, a source and at least one model")
            for model in models:
                if not isinstance(model, dict) or set(model) - {"family", "table_name"}:
                    raise ValueError("a grouped newcomer can only name a family and table row")
                newcomers.append({**model, "on": record["on"], "source": record["source"]})
        return newcomers

    @model_validator(mode="before")
    @classmethod
    def _inherited_prose_model_sources(cls, data):
        if not isinstance(data, dict) or not isinstance(access := data.get("model_access"), dict):
            return data
        expired = data.get("expired_models") or []
        inherited = {family: condition for family, condition in access.items()
                     if family not in expired and isinstance(condition, dict) and "source" not in condition}
        if not inherited or "probe" not in data:
            return data
        probe = Probe.model_validate(data["probe"])
        bound = {family: {**condition, "source": probe.prose_model_source} for family, condition in inherited.items()}
        return {**data, "probe": probe, "model_access": access | bound}

    @classmethod
    def _inherited_callable_deadline_sources(cls, data):
        if not isinstance(data, dict) or "probe" not in data:
            return data
        for field in ("api", "client_lane"):
            lane = data.get(field)
            if not isinstance(lane, dict) or not isinstance(access := lane.get("model_access"), dict):
                continue
            bound = {}
            for mid, condition in access.items():
                if not isinstance(condition, dict) or "source" in condition:
                    continue
                probe = Probe.model_validate(data["probe"])
                if source := probe.deadline_source(lane, mid, condition):
                    bound[mid] = {**condition, "source": source}
                elif mid in lane.get("model_ids", []) and (
                        condition.get("until_time_quote") or condition.get("until_date_quote")):
                    raise ValueError("a quoted deadline needs an explicit source or a directly probed page")
            if bound:
                data = {**data, field: {**lane, "model_access": access | bound}}
        return data

    @model_validator(mode="before")
    @classmethod
    def _inherited_offer_payment_source(cls, data):
        if not isinstance(data, dict) or not isinstance(access := data.get('access'), dict):
            return data
        if 'source' in access or not access.get('initial_payment_quote') or 'probe' not in data:
            return data
        probe = Probe.model_validate(data['probe'])
        if probe.type is not ProbeType.PAGE_KEYWORDS or probe.follow:
            raise ValueError('a quoted initial payment needs an explicit source or a directly probed page')
        return {**data, 'probe': probe, 'access': {**access, 'source': probe.endpoint}}

    @model_validator(mode="before")
    @classmethod
    def _expand_lane_dates(cls, data):
        if not isinstance(data, dict) or "probe" not in data:
            return data
        for field in ("api", "client_lane"):
            lane = data.get(field)
            if not isinstance(lane, dict) or not isinstance(lane.get("free_since"), list):
                continue
            default_source = Probe.model_validate(data["probe"]).free_since_source
            dates = []
            for record in lane["free_since"]:
                if not isinstance(record, dict):
                    dates.append(record)
                    continue
                if "source" not in record:
                    if not default_source:
                        raise ValueError("free_since needs a dated source, a probe catalog or a direct page")
                    record = {**record, "source": default_source}
                if "ids" not in record:
                    dates.append(record)
                    continue
                ids = record["ids"]
                if set(record) != {"on", "source", "ids"} or not isinstance(ids, list) or not ids:
                    raise ValueError("a shared free_since date needs on, a source and a nonempty list of ids")
                dates.extend({"id": mid, "on": record["on"], "source": record["source"]} for mid in ids)
            data = {**data, field: {**lane, "free_since": dates}}
        return data

    @classmethod
    def _inherited_binding_sources(cls, data):
        if not isinstance(data, dict) or "probe" not in data:
            return data
        for field in ("api", "client_lane"):
            lane = data.get(field)
            if not isinstance(lane, dict) or not isinstance(bindings := lane.get("model_bindings"), dict):
                continue
            to_bind = {mid: binding for mid, binding in bindings.items()
                       if isinstance(binding, dict) and "source" not in binding}
            if to_bind:
                probe = Probe.model_validate(data["probe"])
                bound = {}
                for mid, binding in to_bind.items():
                    read = binding.get("read", "page")
                    source = probe.evidence_source(read)
                    if not source:
                        raise ValueError(f"a {read} model binding needs a source or a matching probe")
                    bound[mid] = {**binding, "source": source}
                data = {**data, "probe": probe, field: {**lane, "model_bindings": bindings | bound}}
        return data

    @classmethod
    def _inherited_remaining_free_probe(cls, data):
        if not isinstance(data, dict) or not isinstance(probe := data.get("probe"), dict):
            return data
        if (probe.get("type") != ProbeType.PAGE_KEYWORDS or probe.keys() - {"type", "catalog"}
                or not data.get("remaining_free")):
            return data
        continuing = RemainingFree.model_validate(data["remaining_free"])
        if data.get("free_part") != continuing.free_part or data.get("models") or data.get("newcomers"):
            return data
        return {**data, "probe": continuing.offer_probe(probe.get("catalog")),
                "limits": data.get("limits", continuing.limits_text)}

    @classmethod
    def expand_api_catalog(cls, data):
        # Resolve this before any validator inherits a source from the probe.
        if not isinstance(data, dict) or not isinstance(probe := data.get("probe"), dict):
            return data
        field = catalog_field(probe.get("type"))
        sources = data.get("source_urls") or []
        if probe.get(field) != API_CATALOG_REFERENCE:
            if API_CATALOG_REFERENCE in sources or probe.get("endpoint") == API_CATALOG_REFERENCE:
                raise ValueError(f"{API_CATALOG_REFERENCE} needs a matching catalog probe")
            return data
        api = data.get("api")
        base = api.get("base_url") if isinstance(api, dict) else getattr(api, "base_url", None)
        if not (url := api_catalog_url(base)):
            raise ValueError(f"{API_CATALOG_REFERENCE} needs an HTTPS API base without a query or fragment")
        resolved = {**data, "probe": {**probe, field: url}}
        if API_CATALOG_REFERENCE in sources:
            resolved["source_urls"] = [url if s == API_CATALOG_REFERENCE else s for s in sources]
        return resolved

    @model_validator(mode="before")
    @classmethod
    def resolve_lane_sources(cls, data):
        """Use the same source precedence for today's rows and the historical age check."""
        data = cls.expand_api_catalog(data)
        data = cls._inherited_remaining_free_probe(data)
        data = cls._inherited_binding_sources(data)
        return cls._inherited_callable_deadline_sources(data)

    @model_validator(mode="after")
    def _quota_catalog_is_bound_to_the_lane(self) -> Entry:
        for quota in self.quotas:
            if quota.families:
                if self.api or self.client_lane or self.page_catalog:
                    raise ValueError('use model_ids for quotas on an API or client lane')
                known = ({model.family for model in self.models}
                         | {model.family for model in self.newcomers} | set(self.expired_models))
                if set(quota.families) - known:
                    raise ValueError('a family quota needs an active, pending or expired prose family')
            if quota.read == "catalog":
                if quota.source not in (self.probe.endpoint, self.probe.catalog):
                    raise ValueError("catalog quota source must be this row's checked catalog")
                retained = ({mid for mid in self.api.ignored_ids
                             if mid in self.api.model_access and self.api.model_access[mid].until}
                            if self.api else set())
                if not self.api or set(quota.model_ids) - set(self.api.model_ids) - retained:
                    raise ValueError("catalog quota must name this row's callable model_ids")
        return self

    @model_validator(mode="after")
    def _whole_offer_access_is_an_initial_payment(self) -> Entry:
        if self.access is not None and self.access.until is not None:
            raise ValueError("whole-offer expiry uses retired_on; access.until belongs to model_access")
        lane = self.api or self.client_lane or self.page_catalog
        scoped_access = lane.model_access if lane else self.model_access
        if ((self.access and self.access.prior_grant_quote)
                or (self.remaining_free and self.remaining_free.access and self.remaining_free.access.prior_grant_quote)
                or (not self.api and any(a.prior_grant_quote for a in scoped_access.values()))):
            raise ValueError("prior grants must name API model IDs in api.model_access")
        if self.access:
            if self.access.initial_payment_required and any(
                    a.initial_payment_required for a in scoped_access.values()):
                raise ValueError("record the whole-offer payment once in access")
            if self.access.minimum_balance_usd and any(a.minimum_balance_usd for a in scoped_access.values()):
                raise ValueError("record the whole-offer minimum balance once in access")
        return self

    @field_validator("id")
    @classmethod
    def _id_is_a_row_page_name(cls, value: str) -> str:
        """A row's page is providers/<id>.md, beside the index of every provider
        and the page of services checked, so neither name is a row's."""
        if value in (PROVIDERS_INDEX_PAGE, CHECKED_PAGE):
            raise ValueError(f"id {value!r} is not a row's page name — providers/{value}.md "
                             "is a page of the site's own")
        return value

    @model_validator(mode="after")
    def _keywords_must_anchor(self) -> Entry:
        """A page-keywords probe needs at least one keyword that dies with the
        offer (see is_anchor) — the free model's id, its quota figure, or the
        vendor's own sentence about it. Generic words alone keep passing for
        months after a free tier is withdrawn.

        A delisted row is exempt. No probe reads it again, and it keeps the probe
        it was published with as part of the record.
        """
        probe = self.probe
        if self.delisted is None and probe.type is ProbeType.PAGE_KEYWORDS:
            every = [*probe.keywords, *probe.machinery_keywords]
            if not any(is_anchor(k) for k in every):
                raise ValueError(
                    f"probe {probe.endpoint}: none of the keywords {every} anchors on "
                    "the offer — use a free model id, a quota or price figure, or a phrase "
                    f"of {number(ANCHOR_PHRASE_WORDS)} or more words quoted from the page"
                )
        return self

    @model_validator(mode="after")
    def _only_a_free_part_of_models_names_models(self) -> Entry:
        """The Models column lists models the vendor serves free in their own
        right. A sum to spend makes none of them free by itself, and a free part
        the vendor names no model for makes no claim a family could repeat."""
        if self.models and self.free_part is FreePart.SUM:
            raise ValueError(
                f"{self.id}: free_part is sum — a sum to spend names no model, since no model is "
                "free by itself; empty models[] and keep a few of the vendor's exact ids in "
                "api.model_ids")
        if self.models and self.free_part is FreePart.UNNAMED:
            raise ValueError(
                f"{self.id}: free_part is unnamed — the vendor names no model its free part "
                "reaches, so a family would be a claim it never makes; empty models[], or set "
                "free_part: models where it names them")
        return self

    @model_validator(mode="after")
    def _a_probe_that_reads_free_models_reads_a_free_part_of_models(self) -> Entry:
        """A probe that reads each model's own free mark — a zero price, a free
        marker, a lane key, a free list — or a lane served inside the vendor's
        client is reading free models, whatever else the row offers: Vercel's $5
        a month sits beside the models it prices at zero, and those are its
        column."""
        p = self.probe
        reads_free = (bool(self.client_lane and self.client_lane.model_ids)
                      or p.model_plan is not None or p.discover_catalog_matches
                      or (p.type is ProbeType.API_MODELS
                          and bool(p.require_zero_price or p.free_marker or p.lane or p.free_list)))
        if reads_free and self.free_part in (FreePart.SUM, FreePart.UNNAMED):
            raise ValueError(
                f"{self.id}: the probe reads free models — each model's own free mark, or the "
                f"lane the vendor's client serves — so free_part is models, not "
                f"{self.free_part.value}")
        return self

    @model_validator(mode="after")
    def _a_fold_is_a_reviewers_decision_about_another_row(self) -> Entry:
        """`duplicate_of` is for two rows that named one service.

        A row is never deleted, so the fold is recorded rather than applied:
        the duplicate keeps its id, since the id is its page's URL, and names
        the row that holds the service. That is a reviewer's reading of two
        rows, not a probe result, so the row carries the `delisted` that says
        so — and a row folded into itself would be a page pointing at itself.
        """
        if self.duplicate_of is None:
            return self
        if self.duplicate_of == self.id:
            raise ValueError(f"{self.id}: duplicate_of names the row itself — it names the "
                             "other row, the one that holds the service")
        if self.delisted is None:
            raise ValueError(
                f"{self.id}: a row folded into {self.duplicate_of} leaves the list by a "
                "reviewer's hand — give it `delisted` with the reason, or drop duplicate_of")
        return self

    @model_validator(mode="after")
    def _limits_are_rechecked(self) -> Entry:
        if self.api is not None and (self.api.model_limits or self.api.opencode_output_tokens):
            catalog = self.probe.model_catalog
            if (self.api.opencode_output_tokens and not catalog
                    and set(self.api.opencode_output_tokens) - self.api.opencode_output_sources.keys()):
                raise ValueError("api.opencode_output_tokens requires a catalog this probe rechecks")
            inherited = {}
            for mid, limits in self.api.model_limits.items():
                if limits.read != "catalog":
                    continue
                if not catalog or not valid_source_url(catalog) or limits.source not in (None, catalog):
                    raise ValueError("api.model_limits source must be the HTTPS catalog this probe rechecks")
                if limits.source is None:
                    inherited[mid] = limits.model_copy(update={"source": catalog})
            if inherited:
                self.api = self.api.model_copy(update={"model_limits": self.api.model_limits | inherited})
        return self

    @model_validator(mode="after")
    def _ignored_ids_need_discovery(self) -> Entry:
        """Undated exclusions need an arrival check. Dated IDs preserve expired offers."""
        if self.api is None or not self.api.ignored_ids:
            return self
        undated = [i for i in self.api.ignored_ids
                   if not ((a := self.api.model_access.get(i)) and a.until)]
        if undated and not (self.probe.require_zero_price or self.probe.discover_catalog_matches):
            raise ValueError(
                f"{self.id}: api.ignored_ids needs an api-models probe with "
                "require_zero_price or a page probe with discover_catalog_matches")
        both = sorted(set(self.api.ignored_ids) & set(self.api.model_ids))
        if both:
            raise ValueError(
                f"{self.id}: {', '.join(both)} cannot sit in both api.model_ids and "
                "api.ignored_ids")
        return self

    @model_validator(mode="after")
    def _newcomers_wait_on_a_page_row_of_models(self) -> Entry:
        """A newcomer is dated where nothing else dates it: on a row with no lane,
        whose free part is models. A lane's ids are dated from the registry's own
        history, with `free_since` for an older record; and a sum names no model
        for a newcomer to join."""
        if not self.newcomers:
            return self
        if self.api is not None or self.client_lane is not None:
            raise ValueError(
                f"{self.id}: newcomers date the models of a row with no lane — this row's lane "
                "dates its ids itself, with free_since for an older record")
        if self.free_part is not FreePart.MODELS:
            raise ValueError(
                f"{self.id}: newcomers wait for the Models column of a row whose free part is "
                "models — a sum or an unnamed part names no model to join it")
        if any(n.table_name for n in self.newcomers) and not (self.probe.model_prices or self.probe.model_plan):
            raise ValueError("newcomer table_name needs a bound model eligibility table")
        return self

    @model_validator(mode="after")
    def _table_exclusions_do_not_hide_recorded_models(self) -> Entry:
        if any(m.table_name for m in self.models) and not (self.probe.model_prices or self.probe.model_plan):
            raise ValueError("model table_name needs a bound model eligibility table")
        for excluded in self.probe.model_exclusions:
            if any((_squash(m.table_name) == _squash(excluded.name) if m.table_name else
                    names_family(m.family, _squash(excluded.name), _squash)) for m in self.models) or any(
                    (_squash(n.table_name) == _squash(excluded.name) if n.table_name else
                     names_family(n.family, _squash(excluded.name), _squash)) for n in self.newcomers):
                raise ValueError("model_exclusions cannot hide a listed family or newcomer")
        return self

    @model_validator(mode="after")
    def _a_client_lane_is_a_lane_its_probe_reads(self) -> Entry:
        """`client_lane` records a lane no API serves, and its ids are held to what
        the probe reads, in both directions — so the probe must be able to tell
        the free lane from the rest of what it reads: the key the vendor lists
        it under (`probe.lane`), prices it reads at zero, or a page-based identity
        and independent allowance for every ID. An unbound page or unpriced
        catalog would leave the list checked by nothing.
        And a lane an API serves keeps its ids in `api.model_ids`, which the
        configs are written from: two lists of one lane drift apart."""
        if self.client_lane is None:
            return self
        if self.api is not None:
            raise ValueError(
                f"{self.id}: a lane an API serves keeps its ids in api.model_ids — "
                "client_lane is for a lane served only inside the vendor's own client")
        probe = self.probe
        if probe.type is ProbeType.PAGE_KEYWORDS:
            # A client promotion can be documented in prose rather than a JSON
            # picker. Identity and the independent allowance must both be read
            # back for each ID; a general signup wallet cannot vouch for it.
            lane = self.client_lane
            for mid in lane.model_ids:
                binding = lane.model_bindings.get(mid)
                if not binding or binding.read != "page" or not any(
                        q.model_ids == [mid] and q.scope.endswith("-model")
                        and q.source == binding.source
                        for q in self.quotas):
                    raise ValueError("a page client lane needs per-model identity and allowance "
                                     "sources for every listed ID")
            return self
        if probe.type is not ProbeType.API_MODELS or not (probe.lane or probe.require_zero_price):
            raise ValueError(
                f"{self.id}: client_lane.model_ids are held to the lane an api-models probe "
                "reads — name it in probe.lane, or read prices with require_zero_price")
        return self

    @model_validator(mode="after")
    def _a_codex_profile_is_not_the_litellm_one(self) -> Entry:
        if self.api and self.api.codex and self.id == CODEX_LITELLM_PROFILE:
            raise ValueError(f"a row named {CODEX_LITELLM_PROFILE} that sets api.codex "
                             "would have its Codex profile written over the one for LiteLLM — "
                             "an id is its page's URL, so rename the LiteLLM profile")
        return self

    @model_validator(mode="after")
    def _catalog_needs_ids_to_check(self) -> Entry:
        """`probe.catalog` is read once, to check `api.model_ids` on a row whose
        probe reads prose. An api-models probe already reads its endpoint as
        the catalog, so a second one there is two answers to one question; and
        a page row without an API lane or retained promotion IDs has nothing
        for the catalog to check."""
        if self.probe.catalog is None:
            return self
        if self.probe.type is not ProbeType.PAGE_KEYWORDS:
            raise ValueError(
                f"{self.id}: probe.catalog belongs on a page-keywords probe — an "
                "api-models probe reads its endpoint as the catalog")
        if self.api is None or not (self.api.model_ids or self.api.no_ids or self.api.ignored_ids):
            raise ValueError(
                f"{self.id}: probe.catalog has nothing to check without api.model_ids")
        return self

    @model_validator(mode="after")
    def _authenticated_models_needs_documented_free_ids(self) -> Entry:
        if self.probe.authenticated_models and (
            self.probe.type is not ProbeType.PAGE_KEYWORDS or self.probe.catalog is not None
            or not (self.probe.model_plan or self.probe.model_prices)
            or self.free_part is not FreePart.MODELS or self.api is None
            or not (self.api.base_url and self.api.openai_compatible)
            or not (self.api.model_ids or self.api.no_ids or self.api.ignored_ids)
            or self.api.key_kind != "own"
        ):
            raise ValueError("authenticated_models needs an own-key OpenAI-compatible lane and a page that lists its free models")
        return self

    @model_validator(mode="after")
    def _page_catalog_is_the_single_model_record(self) -> Entry:
        if self.page_catalog is None:
            return self
        catalog = self.page_catalog
        if self.api or self.client_lane or self.probe.type is not ProbeType.PAGE_KEYWORDS:
            raise ValueError("page_catalog belongs on a page row without an API or client lane")
        if catalog.source != self.probe.endpoint or self.probe.follow:
            raise ValueError("page_catalog source must be the page this probe reads directly")
        free = any(catalog.independently_free(m) for m in catalog.models)
        if self.free_part is not (FreePart.MODELS if free else FreePart.SUM):
            raise ValueError("page_catalog free_part must distinguish its free offers from its wallet")
        if self.models and self.models != catalog.published():
            raise ValueError("page_catalog derives models; edit its model records instead")
        if self.newcomers and self.newcomers != catalog.waiting():
            raise ValueError("page_catalog derives newcomers from first_free")
        self.models, self.newcomers = catalog.published(), catalog.waiting()
        return self


def live_families(entry: Entry) -> list[str]:
    """The model families this entry actually publishes.

    Superseded ones are a note to a reviewer — "bump this row to the generation
    the free tier serves" — and the README hides them. Anything that reports on
    what the list says must hide them too, or it announces a change no reader
    can see.
    """
    return [m.family for m in entry.models if m.superseded_by is None]


def entry_id_family(entry: Entry, model_id: str, families: Iterable[str] | None = None) -> str | None:
    """Resolve a row's exact ID before applying the common name matcher."""
    if entry.api and model_id in entry.api.free_routers:
        return None
    names = list(families) if families is not None else live_families(entry)
    lane = entry.api or entry.client_lane
    binding = lane.model_bindings.get(model_id) if lane else None
    if binding is not None:
        return binding.family if binding.family in names else None
    return id_family(names, model_id)


def id_access(entry: Entry, model_id: str) -> FreeAccess | None:
    lane = entry.api or entry.client_lane
    scoped = (lane.model_access.get(model_id) if lane else
              entry.page_catalog.model_access.get(model_id) if entry.page_catalog
              else entry.model_access.get(model_id))
    if scoped is None:
        return entry.access
    base = entry.access
    if not base:
        return scoped
    inherited = {}
    if base.initial_payment_required:
        inherited.update(initial_payment_usd=base.initial_payment_usd,
                         prior_topup_required=base.prior_topup_required,
                         payment_kind=base.payment_kind, topup_fee_percent=base.topup_fee_percent)
    if base.minimum_balance_usd:
        inherited.update(minimum_balance_usd=base.minimum_balance_usd, balance_quote=base.balance_quote)
    return scoped.model_copy(update=inherited)


def family_access(entry: Entry, family: str) -> FreeAccess | None:
    """The least restrictive surviving ID: a free variant keeps a family free."""
    lane = lane_ids(entry)
    ids = [i for i in lane.model_ids if entry_id_family(entry, i) == family] if lane else []
    ids += [model.router.id for model in entry.models if model.family == family and model.router]
    if entry.page_catalog:
        ids = [m.name for m in entry.page_catalog.models if m.model and m.model.family == family
               and entry.page_catalog.independently_free(m)]
    if family in entry.model_access:
        ids = [family]
    conditions = [id_access(entry, i) for i in ids] or [entry.access]
    return min(conditions, key=lambda a: (
        bool(a and a.prior_grant_quote), bool(a and a.prior_topup_required),
        max((a.initial_payment_usd or 0) * (1 + a.topup_fee_percent / 100),
            a.minimum_balance_usd or 0) if a else 0,
        -(a.ends_at.timestamp() if a and a.until else float("inf"))))


def _deadline_label(until: datetime | date) -> str:
    """Keep the vendor's offset and precision even in compact model labels."""
    if isinstance(until, datetime):
        precision = 'auto' if until.second or until.microsecond else 'minutes'
        return until.isoformat(sep=' ', timespec=precision)
    return f"{until.isoformat()} UTC"


def access_words(access: FreeAccess | None, *, compact: bool = False, historical: bool = False) -> str:
    if access is None:
        return ""
    words = []
    if access.prior_grant_quote:
        words.append("existing quota only")
    if access.initial_payment_required:
        amount = f"${access.initial_payment_usd:g} " if access.initial_payment_usd else ""
        if access.prior_topup_required:
            words.append(f"requires a qualifying prior {amount}top-up")
        else:
            once = "" if compact else "one-time "
            words.append(f"requires {amount}{once}{access.payment_kind}")
        if access.topup_fee_percent:
            words[-1] += f" + {access.topup_fee_percent:g}% fee"
    if access.minimum_balance_usd:
        words.append(f"requires a balance of at least ${access.minimum_balance_usd:g}")
    if access.until:
        prefix = "original deadline" if historical else ("until" if compact else "free until")
        words.append(f"{prefix} {_deadline_label(access.until)}")
    return "; ".join(words)


def restricted_access(entry: Entry, family: str | None = None, *, payment_only: bool = False) -> bool:
    """A family or offer is restricted only when every route has a prerequisite."""
    def restricted(access):
        return bool(access and (access.payment_required if payment_only else access.restricted))

    if family:
        return restricted(family_access(entry, family))
    lane = lane_ids(entry)
    if lane and lane.model_ids:
        return all(restricted(id_access(entry, mid)) for mid in lane.model_ids)
    return restricted(entry.access)


def requires_payment(entry: Entry, family: str | None = None) -> bool:
    return restricted_access(entry, family, payment_only=True)


def preferred_ids(entry: Entry) -> list[str]:
    """Default to unfunded, undated access; retain the registry order on ties."""
    lane = lane_ids(entry)
    return sorted(lane.model_ids, key=lambda i: (
        bool((a := id_access(entry, i)) and a.prior_grant_quote),
        bool(a and a.payment_required), bool(a and a.prior_topup_required),
        (a.minimum_balance_usd or 0) if a else 0,
        bool(a and a.until))) if lane else []


def _ended_access(conditions: Mapping[str, FreeAccess], names: Iterable[str],
                  now: datetime) -> dict[str, datetime]:
    return {name: end for name in names if (access := conditions.get(name))
            and (end := access.ends_at) is not None and end <= now}


def _after_final_promotion(entry: Entry, ended: Mapping[str, datetime], *,
                           catalog: str | None = None) -> dict:
    if continuing := entry.remaining_free:
        return {
            'free_part': continuing.free_part,
            'access': continuing.access,
            'offering': 'A separately documented free allowance continues after the named model promotions',
            'limits': continuing.limits_text,
            'probe': continuing.offer_probe(catalog),
        }
    ended_on = max(ended.values()).astimezone(timezone.utc).date()
    return {'retired_on': min(entry.retired_on, ended_on) if entry.retired_on else ended_on}


def expire_entries(entries: list[Entry], now: datetime) -> list[Entry]:
    """Withdraw ended promotions atomically; retain their conditions as evidence.

    Called by the publication writer, never by validation or --check. Family
    matching uses the same most-specific mapping as probes and generated configs.
    """
    if now.utcoffset() is None:
        raise ValueError("expiry clock needs a timezone")
    out = []
    for e in entries:
        if e.model_access:
            expired = _ended_access(e.model_access, (m.family for m in e.models), now)
            if not expired:
                out.append(e)
                continue
            surviving = [m for m in e.models if m.family not in expired]
            updates = {'models': surviving,
                       'expired_models': list(dict.fromkeys([*e.expired_models, *sorted(expired)]))}
            # A sourced newcomer is already free while its listing waits.
            if not (surviving or e.newcomers) and e.free_part is FreePart.MODELS:
                updates.update(_after_final_promotion(e, expired))
            out.append(Entry.model_validate(_row_payload(e.model_copy(update=updates))))
            continue
        if e.page_catalog:
            active_names = (m.name for m in e.page_catalog.models if not m.expired)
            expired_names = _ended_access(e.page_catalog.model_access, active_names, now)
            if expired_names:
                row = e.model_dump(mode="json", exclude_none=True)
                row.pop("models", None)
                row.pop("newcomers", None)
                for model in row["page_catalog"]["models"]:
                    if model["name"] in expired_names:
                        model.update(expired=True, listed=False)
                catalog = PageCatalog.model_validate(row["page_catalog"])
                row["free_part"] = (FreePart.MODELS if any(catalog.independently_free(m) for m in catalog.models)
                                    else FreePart.SUM)
                out.append(Entry.model_validate(row))
            else:
                out.append(e)
            continue
        block = e.api or e.client_lane
        expired = _ended_access(block.model_access, block.model_ids, now) if block else {}
        if not expired:
            out.append(e)
            continue
        surviving = [i for i in block.model_ids if i not in expired]
        families = live_families(e)
        affected = {entry_id_family(e, i, families) for i in expired}
        kept = {entry_id_family(e, i, families) for i in surviving}
        affected |= {model.family for model in e.models if model.router and model.router.id in expired}
        kept |= {model.family for model in e.models if model.router and model.router.id in surviving}
        updates = {"model_ids": surviving,
                   "ignored_ids": list(dict.fromkeys([*block.ignored_ids, *sorted(expired)])),
                   "no_family_ids": [i for i in block.no_family_ids if i not in expired],
                   "free_since": [s for s in block.free_since if s.id not in expired]}
        if e.api and e.api.base_url and not surviving:
            updates["no_ids"] = "the documented free promotions have ended; no current free ID is listed"
        current = block.model_copy(update=updates)
        entry_updates = {
            "api" if e.api else "client_lane": current,
            "models": [m.model_copy(update={"router": None}) if m.router and m.router.id in expired else m
                       for m in e.models if m.family not in affected or m.family in kept]}
        if not surviving and e.probe.model_cards:
            entry_updates["probe"] = e.probe.model_copy(update={"model_cards": None})
        if not surviving and e.free_part is FreePart.MODELS:
            if e.remaining_free:
                # The new prose probe cannot recheck undated price-catalog
                # exclusions. Retain dated promotion evidence and its metadata;
                # prior specialist decisions remain in the published Git history.
                retained = {i for i in current.ignored_ids
                            if (a := current.model_access.get(i)) and a.until}
                metadata = {name: {i: value for i, value in getattr(current, name).items()
                                   if i in retained}
                            for name in ("model_access", "model_bindings", "model_limits",
                                         "opencode_output_tokens", "opencode_output_sources") if hasattr(current, name)}
                current = current.model_copy(update={
                    "ignored_ids": [i for i in current.ignored_ids if i in retained], **metadata})
                entry_updates["api" if e.api else "client_lane"] = current
                entry_updates["quotas"] = [q for q in e.quotas
                                          if not q.model_ids or set(q.model_ids) & retained]
                current.note = "The named model promotions have ended; check the continuing offer's current models and eligibility in your account."
            catalog = e.probe.model_catalog if e.api else e.probe.catalog
            entry_updates.update(_after_final_promotion(e, expired, catalog=catalog))
        out.append(Entry.model_validate(_row_payload(e.model_copy(update=entry_updates))))
    return out


def domain_of(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def under(host: str, domain: str) -> bool:
    """Whether `host` is `domain` or one of its subdomains: api.siliconflow.com
    is under siliconflow.com, and notsiliconflow.com is not."""
    return host == domain or host.endswith("." + domain)


# Hosts that serve anyone's repository, where the path names the publisher and
# the host names nobody. Each maps to the host its owners are counted under, so
# a raw file and the repository it came from are the same owner.
SHARED_HOSTS = {
    "github.com": "github.com",
    "raw.githubusercontent.com": "github.com",
    "gist.github.com": "github.com",
    "huggingface.co": "huggingface.co",
}
# On huggingface.co these lead the path and the owner follows them.
_HF_KINDS = {"spaces", "datasets", "models"}


def site_of(url: str) -> str:
    """Who publishes a URL: its host, or on a shared host, host and owner."""
    host = domain_of(url)
    if host not in SHARED_HOSTS:
        return host
    parts = [p for p in urlparse(url).path.lower().split("/") if p]
    if host == "huggingface.co" and parts and parts[0] in _HF_KINDS:
        parts = parts[1:]
    return f"{SHARED_HOSTS[host]}/{parts[0]}" if parts else host


def is_covered(url: str, known: set[str]) -> bool:
    """Whether a URL belongs to a vendor `known` already names.

    A host is covered by itself, by any host it is a subdomain of and by any it
    is the parent of: with rows at z.ai and build.nvidia.com, api.z.ai and
    nvidia.com are covered. A sibling is not — docs.api.nvidia.com is not
    integrate.api.nvidia.com — and on a shared host only the same owner is,
    since github.com is the parent of docs.github.com and of every repository.
    """
    site = site_of(url)
    if site in known:
        return True
    host = domain_of(url)
    if not host or host in SHARED_HOSTS:
        return False
    return any(host.endswith("." + k) or k.endswith("." + host)
               for k in known if "/" not in k)


def known_domains(entries: list[Entry]) -> set[str]:
    """Every site the registry already reaches an entry at — a host, or an
    owner on a shared host (see `site_of`) — through a row's url, its
    source_urls and its api.base_url: NVIDIA is listed at build.nvidia.com,
    documented at docs.api.nvidia.com and served at integrate.api.nvidia.com.

    A delisted row reaches nothing: it is the record of a row, and the verdict
    that took it off lives in the watchlist or the blocklist, which answer for
    the vendor — the watchlist's expiring so that the question comes back.
    """
    entries = [e for e in entries if e.delisted is None]
    urls = [e.url for e in entries] + [u for e in entries for u in e.source_urls]
    urls += [e.api.base_url for e in entries if e.api and e.api.base_url]
    return {s for s in map(site_of, urls) if s}


ARCHIVE_AFTER_DAYS = 60
# The observation period for undated free offers and rotating model families.
QUALIFICATION_DAYS = 14
# One UTC run on each of these weekdays (Sunday is 0 in cron).
PROBE_TIME_UTC = time(hour=5, minute=23)
PROBE_WEEKDAYS = frozenset({1, 4})
TIMES_A_WEEK = {1: "once a week", 2: "twice a week", 3: "three times a week",
                 4: "four times a week", 5: "five times a week", 6: "six times a week",
                 7: "every day"}


def utc_today() -> date:
    """The calendar day used by verification, review and publication."""
    return datetime.now(timezone.utc).date()


def probe_frequency() -> str:
    """How often the list says a row is checked, in the words its pages use."""
    return TIMES_A_WEEK[len(PROBE_WEEKDAYS)]


def probe_cron() -> str:
    """The GitHub Actions rule for one run per scheduled weekday."""
    days = "*" if len(PROBE_WEEKDAYS) == 7 else ",".join(map(str, sorted(PROBE_WEEKDAYS)))
    return f"{PROBE_TIME_UTC.minute} {PROBE_TIME_UTC.hour} * * {days}"


# Consecutive FAILs before a row is buried. Two is a vendor reshuffling a
# page between two runs; three is the offer being gone. The
# provider page quotes it, so the countdown a reader is shown and the rule
# that ends it are the same number.
ARCHIVE_AFTER_FAILURES = 3


class ArchiveRule(Enum):
    """The rules that put a row in the Archive, in the order they are asked."""
    DELISTED = "delisted"  # a reviewer took the row off
    RETIRED = "retired"  # the vendor's own shutdown date has come
    FAILED = "failed"  # ARCHIVE_AFTER_FAILURES probes failed in a row
    STALE = "stale"  # no probe passed in ARCHIVE_AFTER_DAYS


def withdrawal_rule(delisted: bool, retired_on: date | None, today: date) -> ArchiveRule | None:
    """A recorded withdrawal, independent of whether a recent probe passed."""
    if delisted:
        return ArchiveRule.DELISTED
    if retired_on is not None and today >= retired_on:
        return ArchiveRule.RETIRED
    return None


def archive_rule(entry: Entry, today: date) -> ArchiveRule | None:
    """The first rule that archives the row, or None while it is live — the one
    ordering is_archived, is_archived_for_good and the Archive's wording read."""
    if rule := withdrawal_rule(entry.delisted is not None, entry.retirement_date, today):
        return rule
    if entry.probe_failures >= ARCHIVE_AFTER_FAILURES:
        return ArchiveRule.FAILED
    if (today - entry.last_verified).days > ARCHIVE_AFTER_DAYS:
        return ArchiveRule.STALE
    return None


def is_archived(entry: Entry, today: date) -> bool:
    """Liveness comes from probes, staleness, vendor-announced retirement and a
    reviewer's delisting — never from model generations. A provider whose catalog
    moves on is still free, so a superseded family means "bump the row", not
    "bury the entry".
    """
    return archive_rule(entry, today) is not None


def folded_into(entries: list[Entry], entry: Entry) -> Entry | None:
    """The row this one was folded into, where the registry holds it.

    None for a row of its own, and None for a fold whose target the registry
    has lost — the renderer then has a page to build either way, and
    `freetier-check` is where a dangling fold is reported."""
    if entry.duplicate_of is None:
        return None
    return next((e for e in entries if e.id == entry.duplicate_of), None)


def is_connectable(entry: Entry, today: date) -> bool:
    """A live row a reader can point an OpenAI client at: the rows the configs,
    the connection table and the key check are written from."""
    return (not is_archived(entry, today) and entry.api is not None
            and bool(entry.api.base_url) and entry.api.openai_compatible)


def is_archived_for_good(entry: Entry, today: date) -> bool:
    """Archived by a date or by a reviewer rather than by the probe — so no probe
    result can bring the row back, and none is asked for. A row the probe
    archived stays probed, and the first pass restores it."""
    return archive_rule(entry, today) in (ArchiveRule.DELISTED, ArchiveRule.RETIRED)


# ---- the files this repository curates by hand ----------------------------
# The loaders live here rather than in scout.py: the scout, the renderer and
# freetier-check read them, and importing the scout would drag an LLM client
# and an HTTP stack in behind them. A missing file always means "empty", never
# an error — each of these is optional to a caller that has no opinion about it.

def _records(path: Path, key: str) -> list:
    """The records a file lists under `key`, or as the whole file where it is a
    bare list; none for a missing or empty file."""
    if not path.exists():
        return []
    data = load_yaml(path.read_text(encoding="utf-8")) or {}
    return (data.get(key) if isinstance(data, dict) else data) or []


def load_blocklist(path: Path) -> dict[str, str]:
    """domain -> reason; missing file means an empty blocklist."""
    if not path.exists():
        return {}
    data = load_yaml(path.read_text(encoding="utf-8")) or []
    return {str(d["domain"]).lower(): str(d.get("reason", ""))
            for d in data if isinstance(d, dict) and d.get("domain")}


def is_blocked(domain: str, blocklist: dict[str, str]) -> bool:
    return any(under(domain, b) for b in blocklist)


def load_dismissed(path: Path) -> set[tuple[str, str, str]]:
    """(entry id, family, newer family) triples a human has already rejected.

    A supersede bump is only ever proposed, so the registry records no decision
    about one, and every run would propose again the bumps a reviewer threw
    out. This file is that memory: a suggestion declined stays declined until a
    human removes the line.
    """
    return {
        (str(d["entry"]), str(d["family"]), str(d["superseded_by"]))
        for d in _records(path, "dismissed")
        if isinstance(d, dict) and d.get("entry") and d.get("family") and d.get("superseded_by")
    }


class Watched(BaseModel):
    """A service that belongs on neither list yet: legitimate, but with no free
    tier a developer can reach today.

    `blocklist.yaml` is a verdict on the *service* — pooled piracy, spoofed
    clients, hostile to agents, a product that is gone — and it is meant to be
    permanent, so putting a legitimate vendor there buries it on the day it
    opens a free lane; leaving it in neither file has the scout propose it
    again and a reviewer re-derive the same "no".

    This is a verdict on the *offer, on a date*. `checked_on` is what makes it
    different from a quiet blocklist — it expires. `reopen_if` names the evidence
    that would change the answer, so the next look starts from the last one
    instead of from zero.
    """
    # A list, unlike blocklist.yaml's single domain, because a watched service is
    # routinely reachable under more than one of them and a proposal may arrive
    # under either: ModelScope answers on both .cn and .ai, and suppressing one
    # spelling while the other sails through is the same as not suppressing.
    domains: list[str]
    name: str
    checked_on: date
    reason: str
    reopen_if: str = ""

    @model_validator(mode="after")
    def _needs_a_domain(self) -> Watched:
        if not self.domains:
            raise ValueError(f"watchlist entry {self.name}: needs at least one domain")
        return self


# How long a "no free tier today" verdict is worth trusting. Long enough that a
# lead does not churn through every run, short enough that a tier opened in the
# meantime is noticed within a quarter. Past this the entry stops suppressing
# proposals and is reported as due for a re-check instead.
WATCH_RECHECK_DAYS = 90


def load_watchlist(path: Path) -> list[Watched]:
    """Missing file means an empty watchlist — the file is optional the way
    blocklist.yaml is."""
    return [Watched.model_validate(w) for w in _records(path, "watched")]


class Source(BaseModel):
    """A list, catalog or directory read as a possible feed and not adopted.

    `Watched` records a verdict on a service; this is the same record one level
    up, on the thing that *proposes* services — the negative half of
    CURATED_FEEDS in discovery.py, the lists the scout reads every run, so a
    list that carries no provider data is not opened again every time the link
    resurfaces.

    A verdict on a SOURCE, on a DATE, for the same reason `Watched` is: a
    directory can start carrying endpoints long after someone first opened it.
    """
    url: str
    name: str
    checked_on: date
    reason: str
    reopen_if: str = ""


# Longer than WATCH_RECHECK_DAYS: a vendor can open a free tier in any given
# week, but a directory rarely changes what kind of directory it is, and
# re-reading one as often would spend a session to re-learn the same thing.
# Twice a year is often enough to catch a list that grew into a feed.
SOURCE_RECHECK_DAYS = 180


def load_sources(path: Path) -> list[Source]:
    """Missing file means nothing has been declined yet."""
    return [Source.model_validate(s) for s in _records(path, "read")]


def is_source_current(source: Source, today: date) -> bool:
    """Whether the verdict is at most SOURCE_RECHECK_DAYS old. Past that it is
    not wrong, only old enough to be worth asking again."""
    return 0 <= (today - source.checked_on).days <= SOURCE_RECHECK_DAYS


def is_watch_current(watched: Watched, today: date) -> bool:
    """Is this verdict still young enough to answer for the service?"""
    return 0 <= (today - watched.checked_on).days <= WATCH_RECHECK_DAYS


def watch_match(domain: str, watchlist: list[Watched], today: date) -> Watched | None:
    """The current verdict covering this domain, if there is one.

    Suffix-matched like the blocklist, so `siliconflow.com` also covers
    `api.siliconflow.com`. An expired verdict matches nothing, so the service
    can be proposed again: it is watched, not buried.
    """
    for w in watchlist:
        if not is_watch_current(w, today):
            continue
        for raw in w.domains:
            d = raw.lower()
            if under(domain, d):
                return w
    return None


def load_registry(path: Path) -> list[Entry]:
    data = load_yaml(path.read_text(encoding="utf-8"))
    return [Entry.model_validate(e) for e in data["entries"]]


class _FlowList(list):
    """A list the registry writes as one wrapped line: a border's country codes,
    which one to a line would run longer than the row they belong to (Google's
    allow-list is 230 codes)."""


class _EvidenceText(str):
    """One named URL, source fragment or callable ID within a provider."""
    anchor: str

    def __new__(cls, value: str, anchor: str):
        item = super().__new__(cls, value)
        item.anchor = anchor
        return item


class _RegistryDumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        if isinstance(data, _EvidenceText):
            return False
        return super().ignore_aliases(data)

    def generate_anchor(self, node):
        if isinstance(node.value, _EvidenceText):
            return node.value.anchor
        if node in self.names:
            return self.names[node]
        return super().generate_anchor(node)

    def represent_shared(self, data):
        node = self.represent_dict(data) if isinstance(data, dict) else self.represent_list(data)
        self.names[node] = data.anchor
        return node

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.names = {}


class _SharedHeaders(list):
    def __init__(self, headers, anchor: str):
        super().__init__(headers)
        self.anchor = anchor


class _SharedMapping(dict):
    def __init__(self, condition: dict, anchor: str):
        super().__init__(condition)
        self.anchor = anchor


_RegistryDumper.add_representer(_EvidenceText, yaml.SafeDumper.represent_str)
_RegistryDumper.add_representer(_SharedMapping, _RegistryDumper.represent_shared)
_RegistryDumper.add_representer(_SharedHeaders, _RegistryDumper.represent_shared)
_RegistryDumper.add_representer(
    _FlowList, lambda d, data: d.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=True))


def _row_payload(e: Entry) -> dict:
    row = e.model_dump(mode="json", exclude_none=True)
    if e.access and e.access.initial_payment_quote and e.probe.type is ProbeType.PAGE_KEYWORDS \
            and not e.probe.follow and e.access.source == e.probe.endpoint:
        del row['access']['source']
    if e.api and e.api.base_url and e.api.codex and e.api.codex.base_url == e.api.base_url.rstrip("/"):
        row["api"]["codex"].pop("base_url")
    if e.api and e.api.opencode_output_sources:
        budgets = row["api"]["opencode_output_tokens"]
        for mid, source in e.api.opencode_output_sources.items():
            if source.request_budget:
                del budgets[mid]
        if not budgets:
            del row["api"]["opencode_output_tokens"]
    access_conditions = [row.get('access'), row.get('remaining_free', {}).get('access')]
    for block in (row, row.get('api'), row.get('client_lane'), row.get('page_catalog')):
        if block:
            for name, access in block.get('model_access', {}).items():
                access_conditions.append(access)
                prose = e.model_access.get(name) if block is row else None
                if prose and prose.until_year and not prose.until_date_quote and prose.deadline_quote == prose.quote:
                    del access['deadline_quote']
                if ('until_date_quote' in access or 'until_time_quote' in access
                        or (prose and prose._quoted_deadline())):
                    access.pop('until')
    for access in filter(None, access_conditions):
        if 'initial_payment_quote' in access:
            del access['initial_payment_usd']
        if ('balance_quote' in access and quoted_usd_amount(access['balance_quote'])
                == access['minimum_balance_usd']):
            del access['minimum_balance_usd']
    if (e.remaining_free and e.free_part == e.remaining_free.free_part and not (e.models or e.newcomers)
            and e.probe == e.remaining_free.offer_probe(e.probe.catalog)):
        # A continuing offer's source and anchor are edited in remaining_free.
        row["probe"] = {"type": e.probe.type.value}
        if e.probe.catalog is not None:
            row["probe"]["catalog"] = e.probe.catalog
        if e.limits == e.remaining_free.limits_text:
            row.pop("limits")
    if e.api and e.probe.model_catalog and e.probe.model_catalog == api_catalog_url(e.api.base_url):
        row["probe"][catalog_field(e.probe.type)] = API_CATALOG_REFERENCE
        row["source_urls"] = [API_CATALOG_REFERENCE if u == e.probe.model_catalog else u for u in e.source_urls]
    for i, quota in enumerate(e.quotas):
        quota_payload = row["quotas"][i]
        if quota.table:
            quota_payload["table"] = quota.table.model_dump(mode="json", exclude_defaults=True)
        if quota.amount_from_quote:
            del quota_payload["amount"]
            if tier := quota.payment_tier():
                del quota_payload["condition_quote"], quota_payload["value_phrase"]
                if tier[2]:
                    del quota_payload["condition"]
            elif quota.quoted_rate():
                del quota_payload["value_phrase"]
        if quota.window_from_quote:
            quota_payload.pop("window", None)
            if quota.quoted_interval() == (quota.value_phrase, quota.period_quote):
                del quota_payload["value_phrase"], quota_payload["period_quote"]
        if quota.follow is None and quota.source == e.probe.evidence_source(quota.read):
            del quota_payload["source"]
    if (plan := e.probe.model_plan) and plan.source == e.probe.endpoint and e.probe.follow is None:
        row["probe"]["model_plan"].pop("source")
    if e.probe.catalog and e.probe.model_name_source == e.probe.catalog:
        row["probe"]["model_name_source"] = "catalog"
    for family, condition in e.model_access.items():
        if family not in e.expired_models and condition.source == e.probe.prose_model_source:
            del row["model_access"][family]["source"]
    if e.api and e.api.model_limits:
        limits = row["api"]["model_limits"]
        for mid, cap in e.api.model_limits.items():
            if cap.read == "catalog":
                limits[mid].pop("source", None)

        def shared_cap(mid):
            return {k: v for k, v in limits[mid].items() if k != "context_tokens"}

        groups = [{"context_tokens": {mid: limits[mid]["context_tokens"] for mid in ids}, **shared}
                  for shared, ids in groupby(limits, shared_cap)]
        if len(groups) < len(limits):
            row["api"]["model_limits"] = groups
    if lane := e.api or e.client_lane:
        field = "api" if e.api else "client_lane"
        if lane.free_since:
            dates = []
            for (on, source), group in groupby(lane.free_since, lambda record: (record.on, record.source)):
                ids = [record.id for record in group]
                saved = {"id": ids[0]} if len(ids) == 1 else {"ids": ids}
                saved["on"] = on.isoformat()
                if source != e.probe.free_since_source:
                    saved["source"] = source
                dates.append(saved)
            row[field]["free_since"] = dates
        for mid, condition in row[field].get("model_access", {}).items():
            if condition.get("source") == e.probe.deadline_source(row[field], mid, condition):
                condition.pop("source", None)
        for mid, binding in lane.model_bindings.items():
            if binding.source == e.probe.evidence_source(binding.read):
                del row[field]["model_bindings"][mid]["source"]
    if e.page_catalog:
        if e.models != e.page_catalog.published() or e.newcomers != e.page_catalog.waiting():
            raise ValueError("page_catalog derived models/newcomers diverged before saving")
        row.pop("models", None)
        row.pop("newcomers", None)
        for saved, budget in zip(row["page_catalog"]["budgets"], e.page_catalog.budgets):
            if budget.countries and budget.countries == ordered_quoted_codes(budget.quote or ""):
                saved.pop("countries", None)
            if budget.amount is not None and budget.amount == e.page_catalog.quoted_amount(budget.amount_quote, e.page_catalog.unit):
                saved.pop("amount", None)
    elif e.newcomers:
        groups = []
        for (on, source), items in groupby(row["newcomers"], lambda item: (item["on"], item["source"])):
            records = list(items)
            if len(records) == 1:
                groups.extend(records)
            else:
                models = [{k: v for k, v in record.items() if k not in ("on", "source")} for record in records]
                groups.append({"on": on, "source": source, "models": models})
        row["newcomers"] = groups
    if e.border is not None:
        # Only what the row says: the defaults — no quote, a page read, no names
        # outside the list — are left out.
        border = e.border.model_dump(mode="json", exclude_defaults=True)
        for field in ("served", "left_out", "also_named"):
            if field in border:
                border[field] = _FlowList(border[field])
        row["border"] = border
    return row


def _link_table(table: dict, anchor: str, tables: dict, source) -> dict:
    """Link selectors only within one document, selected tab and header layout."""
    key = (source, table.get("active_tab"), table.get("active_class"), tuple(table["headers"]))
    if key not in tables:
        headers = [_EvidenceText(label, f"{anchor}-{i}")
                   for i, label in enumerate(table["headers"], 1)]
        tables[key] = _SharedHeaders(headers, f"{anchor}-headers"), {}
    headers, cells = tables[key]
    table["headers"] = headers
    columns = {str(label): label for label in headers}
    for field in ("column", "name_column", "plan_column"):
        if field in table:
            table[field] = columns[table[field]]
    if "price_columns" in table:
        table["price_columns"] = [columns[label] for label in table["price_columns"]]

    def cell(column, value):
        if isinstance(value, _EvidenceText):
            return value
        return cells.setdefault((column, value), _EvidenceText(value, f"{anchor}-cell-{len(cells) + 1}"))

    if "rows" in table:
        column = headers[table.get("row_column", 0)]
        table["rows"] = [cell(column, label) for label in table["rows"]]
    if "where" in table:
        table["where"] = {columns[k]: cell(k, v) for k, v in table["where"].items()}
    return columns


def _link_evidence(row: dict) -> None:
    # Let the YAML writer emit an anchor only for a source used again in this
    # row. Keep connection targets and archived citations independent.
    links = {}
    for number, url in enumerate(row["source_urls"], start=1):
        if url.startswith("https://"):
            link = _EvidenceText(url, f"{row['id']}-source-{number}")
            row["source_urls"][number - 1] = links[url] = link

    def reuse(block, field):
        url = block and block.get(field)
        if url and url.startswith("https://"):
            if url not in links:
                links[url] = _EvidenceText(url, f"{row['id']}-evidence-{len(links) + 1}")
            block[field] = links[url]

    for field in ("endpoint", "catalog", "model_name_source"):
        reuse(row["probe"], field)
    for exclusion in row["probe"].get("model_exclusions", []):
        reuse(exclusion, "source")
    for fact in (*row.get("quotas", []), row.get("border"), row.get("access"),
                 row.get("remaining_free"), row.get("available_through"), row.get("shutdown_notice")):
        reuse(fact, "source")
    probe = row["probe"]
    for kind in ("model_prices", "model_plan"):
        if not (table := probe.get(kind)):
            continue
        reuse(table, "source")
        if "list_after" in table:
            continue
        _link_table(table, f"{row['id']}-{kind}", {}, table.get("source"))

    lane = row.get("api") or row.get("client_lane") or {}
    ids = lane.get("model_ids", [])
    active = {}
    for i, mid in enumerate(ids):
        ids[i] = active[mid] = _EvidenceText(mid, f"{row['id']}-model-{i + 1}")
    for i, mid in enumerate(lane.get("no_family_ids", [])):
        if mid in active:
            lane["no_family_ids"][i] = active[mid]

    # Keep mapping keys bound to the callable ID. Historical observations
    # and inactive IDs retain their own spelling.
    def link_keys(block, field):
        if field in block:
            block[field] = {active.get(mid, mid): value for mid, value in block[field].items()}

    for field in ("model_bindings", "model_access", "free_routers",
                  "opencode_output_tokens", "opencode_output_sources"):
        link_keys(lane, field)
    limits = lane.get("model_limits", {})
    if isinstance(limits, list):
        for group in limits:
            link_keys(group, "context_tokens")
    else:
        link_keys(lane, "model_limits")
    for cap in limits if isinstance(limits, list) else limits.values():
        reuse(cap, "source")

    # The same page fragment may establish several caps. Separate model
    # records and followed documents can change independently.
    fragments = {}
    tables = {}
    selected_cells = {}
    script_quotes = {}
    script_plans = {}
    for number, quota in enumerate(row.get("quotas", []), start=1):
        for i, mid in enumerate(quota.get("model_ids", [])):
            if mid in active:
                quota["model_ids"][i] = active[mid]
        if (script := quota.get("script_field")) and not quota.get("follow"):
            key = (quota.get("source"), QuotaScriptField.model_validate(script).selector)
            if key not in script_plans:
                prefix = f"{row['id']}-quota-{number}"
                script_plans[key] = {
                    "script_id": _EvidenceText(script["script_id"], f"{prefix}-script"),
                    "collection": _EvidenceText(script["collection"], f"{prefix}-collection"),
                    "where": _SharedMapping(script["where"], f"{prefix}-where"),
                }
            script.update(script_plans[key])
        if table := quota.get("table"):
            for i, label in enumerate(table["rows"]):
                if label in active and label in quota.get("model_ids", []):
                    table["rows"][i] = active[label]
            source = number if quota.get("follow") else quota.get("source")
            columns = _link_table(table, f"{row['id']}-table-{number}", tables, source)
            if table.get("cell_part"):
                # The same cell may publish several periods. Never link equal
                # values from a different plan, row, column, tab or document.
                key = (table["headers"].anchor, table["column"], table.get("row_column", 0),
                       tuple(table["rows"]), tuple(sorted(table.get("where", {}).items())), table["cell_part"])
                quota["table"] = selected_cells.setdefault(
                    key, _SharedMapping(table, f"{row['id']}-quota-{number}-table"))
            labels = {str(label): label for label in table["rows"]}
            labels[table["column"]] = columns[table["column"]]
            for field in ("quote", "condition_quote", "period_quote"):
                if quota.get(field) in labels:
                    quota[field] = labels[quota[field]]
        page = quota.get("read", "page") == "page" and not quota.get("follow")
        scope = (quota.get("source"), tuple(quota.get("model_ids", [])),
                 tuple(quota.get("families", []))) if page else number
        shared_cell = table and table.get("cell_part")
        if shared_cell:
            scope = (quota["table"].anchor, tuple(quota.get("model_ids", [])),
                     tuple(quota.get("families", [])))
        # A plan may describe several windows in one sentence without giving
        # their amounts. Keep those reviews separate across units and plans.
        rate = quota.get("amount_from_quote")
        shared_rate = rate and (shared_cell or (page and quota.get("scope") == "unspecified"))
        unpublished = page and not rate and "amount" not in quota
        if ((shared_rate or unpublished) and quota.get("period") and not quota.get("state")
                and (day := quota.get("reviewed_on"))):
            key = (scope, quota["scope"], quota["quote"], quota.get("label"), quota.get("condition"),
                   quota.get("condition_quote"), quota.get("reset"), quota["unit"] if unpublished else None, day)
            quota["reviewed_on"] = fragments.setdefault(
                key, _EvidenceText(day, f"{row['id']}-quota-{number}-reviewed"))
        for field in ("quote", "condition_quote", "period_quote", "reset"):
            if (phrase := quota.get(field)) and not isinstance(phrase, _EvidenceText):
                key = (scope, phrase)
                # A verbatim plan condition shared by one table column can
                # apply to several models. Their individual caps stay separate.
                if (table and field == "condition_quote" and phrase == quota.get("condition")
                        and not quota.get("follow")):
                    key = (table["headers"].anchor, table["column"], quota.get("label"), phrase)
                if key not in fragments:
                    fragments[key] = _EvidenceText(phrase, f"{row['id']}-quota-{number}-{field}")
                quota[field] = fragments[key]
        if (quota.get("read") == "script-field" and not quota.get("source") and not quota.get("follow")
                and not quota.get("model_ids") and not quota.get("families")):
            phrase = quota["quote"]
            # A keyword has no plan selector. Never tie it to an arbitrary
            # one of several plans with the same current amount.
            script_quotes[phrase] = None if phrase in script_quotes else phrase
        for field, evidence in (("value_phrase", "quote"), ("condition", "condition_quote")):
            if quota.get(field) and quota[field] == quota.get(evidence):
                quota[field] = quota[evidence]
    # An omitted page source inherits the direct probe URL in _row_payload.
    if probe.get("type") == ProbeType.PAGE_KEYWORDS and not probe.get("follow"):
        provider_page = (None, (), ())
        if (plan := row.get("remaining_free")) and plan["source"] == probe.get("endpoint"):
            anchor = _EvidenceText(plan["quote"], f"{row['id']}-remaining-free")
            plan["quote"] = fragments.setdefault((provider_page, anchor), anchor)
        for i, keyword in enumerate(probe.get("machinery_keywords", [])):
            if match := script_quotes.get(keyword):
                probe["machinery_keywords"][i] = match
        for i, keyword in enumerate(probe.get("keywords", [])):
            if match := fragments.get((provider_page, keyword)):
                probe["keywords"][i] = match
            elif keyword in active:
                probe["keywords"][i] = active[keyword]
    reuse(row.get("data_use"), "url")
    if catalog := row.get("page_catalog"):
        reuse(catalog, "source")
        for budget in catalog.get("budgets", []):
            reuse(budget, "amount_source")
        for condition in catalog.get("conditions", {}).values():
            reuse(condition, "source")
    for field in ("api", "client_lane"):
        lane = row.get(field, {})
        reuse(lane.get("codex"), "source")
        for mid in lane.get("model_ids", []):
            for checks in ("model_bindings", "model_access", "opencode_output_sources", "free_routers"):
                reuse(lane.get(checks, {}).get(mid), "source")
        # Only complete, explicitly sourced conditions within the same lane
        # and lifecycle share a record. An inherited source can vary by ID.
        for role, name in (("model_access", "access"), ("opencode_output_sources", "output")):
            shared = {}
            conditions = lane.get(role, {})
            for i, (mid, condition) in enumerate(conditions.items(), 1):
                if condition.get("source"):
                    key = (mid in active, tuple(sorted(condition.items())))
                    if key not in shared:
                        shared[key] = _SharedMapping(condition, f"{row['id']}-{field}-{name}-{i}")
                    conditions[mid] = shared[key]
    if row.get("url") in links:
        row["url"] = links[row["url"]]


def save_registry(path: Path, entries: list[Entry]) -> None:
    rows = [_row_payload(e) for e in entries]
    # Keep unusual IDs and duplicate candidates readable for validation.
    linked = set()
    for row in rows:
        name = row["id"]
        if name not in linked and re.fullmatch(r"[a-zA-Z0-9_-]+", name):
            _link_evidence(row)
            linked.add(name)
    path.write_text(
        yaml.dump({"entries": rows}, Dumper=_RegistryDumper, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
