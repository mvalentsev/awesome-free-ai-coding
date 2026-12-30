import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree

import pytest
import yaml

from freetier_radar.history import Event, EventType
from freetier_radar.models import ARCHIVE_AFTER_DAYS, WATCH_RECHECK_DAYS, Entry, Watched, is_archived
from freetier_radar.render import (
    CELL_TEASER, FEED_ENTRIES, FEED_URL, PAGES_URL, README_CHANGES,
    build_context, build_env_example, build_feed, build_index, build_litellm_config,
    build_opencode_config, env_var, provider_page_url, render_artifacts, render_readme,
)

TODAY = date(2026, 7, 19)

BASE = {
    "name": "X",
    "category": "api-free-tier",
    "url": "https://x.ai",
    "offering": "stuff",
    "first_seen": date(2026, 1, 1),
    "probe": {"type": "page-keywords", "endpoint": "https://x.ai", "keywords": ["x-mini-2", "free"]},
}


def make(**kw) -> Entry:
    d = {**BASE, "id": kw.pop("id", "x"), "last_verified": kw.pop("last_verified", TODAY), **kw}
    return Entry.model_validate(d)


def test_connection_documentation_links_follow_the_shared_sources(tmp_path, monkeypatch):
    from freetier_radar import render
    from freetier_radar.models import save_registry

    registry = tmp_path / 'registry.yaml'
    save_registry(registry, [make(api={'base_url': 'https://x.ai/v1',
                                      'anthropic_base_url': 'https://x.ai/anthropic',
                                      'model_ids': ['alpha']})])
    urls = {client: f'https://docs.example/{client}'
            for client in ('opencode', 'litellm', 'claude_code', 'codex')}
    monkeypatch.setattr(render, 'CLIENT_DOCS', urls, raising=False)
    browse = 'https://site.example/table.html'
    monkeypatch.setattr(render, 'BROWSE_URL', browse)
    templates = Path('templates')
    readme = render.render_readme(registry, templates, tmp_path / 'README.md', TODAY)
    configs = render.render_configs_readme(registry, templates, tmp_path / 'configs/README.md', TODAY)
    site = render.render_site(registry, templates, tmp_path / 'index.html', TODAY)
    for label, client in [('opencode', 'opencode'), ('LiteLLM', 'litellm'),
                          ('Claude Code', 'claude_code'), ('Codex CLI', 'codex')]:
        assert f'[{label}]({urls[client]})' in readme
        assert f'[{label}]({urls[client]})' in configs
        assert f'<a href="{urls[client]}">{label}</a>' in site
    assert f'[`browse.html`]({browse})' in readme
    assert f'[`browse.html`]({browse})' in configs


def test_daily_writer_keeps_unchanged_pages_byte_identical_and_records_real_changes(tmp_path):
    from freetier_radar.models import save_registry
    from freetier_radar.render import render_all

    rows = [make(id='a', models=[{'family': 'alpha'}], limits='10 requests/day'),
            make(id='b', models=[{'family': 'alpha'}]),
            make(id='old', delisted={'on': TODAY, 'reason': 'free plan ended'}),
            make(id='folded', duplicate_of='a',
                 delisted={'on': TODAY, 'reason': 'same service as a'})]
    registry = tmp_path / 'registry.yaml'
    save_registry(registry, rows)

    def pages():
        return {str(p.relative_to(tmp_path)): p.read_bytes()
                for folder in ('providers', 'models') for p in (tmp_path / folder).glob('*.md')}

    render_all(registry, Path('templates'), tmp_path, today=TODAY, contributing_from=Path('.'))
    before = pages()
    tomorrow = TODAY + timedelta(days=1)
    render_all(registry, Path('templates'), tmp_path, today=tomorrow, contributing_from=Path('.'))
    assert pages() == before

    rows[0].limits = '20 requests/day'
    save_registry(registry, rows)
    render_all(registry, Path('templates'), tmp_path, today=tomorrow, contributing_from=Path('.'))
    after = pages()
    assert {p for p in before if before[p] != after[p]} == {'providers/a.md', 'models/alpha.md'}
    assert f'last_modified_at: {tomorrow}' in after['providers/a.md'].decode()
    assert f'verified {TODAY}' in after['providers/a.md'].decode()


def test_every_provider_uses_the_shared_section_contract(committed_registry):
    from freetier_radar.render import build_provider_page
    entries = committed_registry
    today = max(e.last_verified for e in entries)
    for e in entries:
        if e.duplicate_of:
            continue
        archived = is_archived(e, today)
        required = ["What it offered" if archived else "What you get",
                    "Free models it listed" if archived else "Free models",
                    "Limits, in the vendor's words"]
        optional = ["Where it is offered", "What happens to what you send"]
        ending = ([] if archived else ["Connect"]) + ["Evidence", "History"]
        headings = re.findall(r"^## (.+)$", build_provider_page(e, [], today), re.M)
        assert headings == required + [h for h in optional if h in headings] + ending, e.id


def test_an_opencode_refusal_does_not_remove_a_working_api_lane():
    from freetier_radar.render import _site_client_configs, build_provider_page

    reason = "The service rejects a standard OpenCode agent request because of its size."
    source = "https://x.ai/limits"
    api = {"base_url": "https://x.ai/v1", "model_ids": ["alpha"], "auth": "none"}
    blocked = make(id="limited", api={**api, "opencode_unavailable": {
        "since": TODAY, "text": reason, "url": source,
    }})
    peer = make(id="working", api=api)
    entries = [blocked, peer]
    assert set(build_opencode_config(entries, TODAY)["provider"]) == {"working"}
    choices = _site_client_configs(entries, TODAY)
    assert {row["id"] for row in choices["opencode"]} == {"working"}
    assert {row["id"] for row in choices["litellm"]} == {"working", "limited"}
    page = build_provider_page(blocked, [], TODAY)
    connect = page.split("## Connect\n", 1)[1].split("## Evidence\n", 1)[0]
    assert reason in connect and source in connect
    assert 'Callable ids: `alpha`' in connect


def test_model_pages_separate_their_allowance_from_provider_and_other_model_limits():
    from freetier_radar.render import build_model_page, build_provider_page

    row = make(models=[{'family': 'alpha'}, {'family': 'beta'}],
        limits='Shared provider conditions. ' * 10,
        api={'base_url': 'https://api.x.ai/v1', 'model_ids': ['alpha', 'beta']},
        quotas=[
            {'amount': 5, 'unit': 'requests', 'period': 'minute', 'scope': 'account-model',
             'label': 'Coding routes', 'model_ids': ['alpha', 'beta'],
             'source': 'https://x.ai/models', 'quote': '5 requests per minute'},
            {'amount': 200, 'unit': 'requests', 'period': 'hour', 'scope': 'ip',
             'source': 'https://x.ai/limits', 'quote': '200 requests per hour'},
            {'amount': 20, 'unit': 'requests', 'period': 'day', 'scope': 'account-model',
             'label': 'Alpha allowance', 'model_ids': ['alpha'],
             'source': 'https://x.ai/alpha', 'quote': '20 requests per day'},
            {'amount': 30, 'unit': 'requests', 'period': 'day', 'scope': 'account-model',
             'label': 'Beta allowance', 'model_ids': ['beta'],
             'source': 'https://x.ai/beta', 'quote': '30 requests per day'},
        ])
    for family, own, other in [('alpha', 'Alpha allowance', 'Beta allowance'),
                               ('beta', 'Beta allowance', 'Alpha allowance')]:
        page = build_model_page(family, [row], [], TODAY)
        quota = next(line for line in page.splitlines() if 'Coding routes:' in line)
        assert quota.endswith(f'for `{family}`')
        assert own in page and other not in page
        shared = page.split('<summary>Provider-wide limits</summary>', 1)[1].split('</details>', 1)[0]
        assert own not in shared
        assert shared.count('200 requests/hour per IP') == 1
        assert page.count('200 requests/hour per IP') == 1
    provider = build_provider_page(row, [], TODAY)
    assert 'Alpha allowance' in provider and 'Beta allowance' in provider


def test_connect_labels_keep_account_conditions_once_and_model_conditions_on_the_model():
    from freetier_radar.render import build_provider_page

    row = make(access={'source': 'https://x.ai/free', 'initial_payment_usd': 5},
        api={'base_url': 'https://api.x.ai/v1', 'model_ids': ['general', 'special'],
             'model_access': {'special': {'source': 'https://x.ai/special',
                                           'until': '2026-07-30T00:00:00Z'}}})
    page = build_provider_page(row, [], TODAY)
    connect = page.split('## Connect\n', 1)[1].split('## Evidence\n', 1)[0]
    assert 'requires $5 one-time top-up' in page.split('## What you get', 1)[0]
    assert '- `general`:' not in connect
    assert '- `special`: free until 2026-07-30' in connect
    assert 'https://x.ai/special' in connect


def test_page_model_promotion_keeps_exact_picker_names_under_connect():
    from freetier_radar.models import ModelFamily
    from freetier_radar.render import build_model_page, build_provider_page

    row = make(category='agent-cli', free_part='models',
        models=[{'family': 'alpha', 'table_name': 'Alpha Free'}],
        newcomers=[{'family': 'beta', 'table_name': 'Beta Free', 'on': TODAY,
                    'source': 'https://x.ai/pricing'}],
        probe={'type': 'page-keywords', 'endpoint': 'https://x.ai/pricing',
               'keywords': ['Alpha and Beta are free on this platform.'],
               'model_prices': {'headers': ['Model', 'Input', 'Output'],
                                'name_column': 'Model', 'price_columns': ['Input', 'Output']}})
    def choices(entry):
        page = build_provider_page(entry, [], TODAY)
        connect = page.split('## Connect\n', 1)[1].split('## Evidence\n', 1)[0]
        assert connect.count('`Alpha Free`') == connect.count('`Beta Free`') == 1
        return connect
    before = choices(row)
    row.models.append(ModelFamily(family='beta', table_name='Beta Free'))
    row.newcomers = []
    assert choices(row) == before
    model_page = build_model_page('alpha', [row], [], TODAY)
    assert '`Alpha Free`' in model_page and '`Beta Free`' not in model_page


def test_unestablished_upstream_training_does_not_become_a_blanket_no_training_promise():
    from freetier_radar.render import build_provider_page
    source = 'https://gateway.example/terms'
    entry = make(data_use={'trains': 'unknown', 'url': source,
        'quote': 'Upstream providers determine their own training and retention policies.'})
    page = build_provider_page(entry, [], TODAY)
    assert '## What happens to what you send' in page
    assert 'Training policy not established.' in page
    assert 'What you send is not used to train models.' not in page
    assert source in page
    control = make(data_use={'trains': 'no', 'url': source,
        'quote': 'We do not train any model on your API requests.'})
    assert 'What you send is not used to train models.' in build_provider_page(control, [], TODAY)


def test_a_provider_page_names_the_free_list_a_catalog_is_read_with():
    """The Evidence section says what the probe reads, and on a catalog that
    prices nothing "each listed family checked for a zero price" would be
    false twice over: there is no price, and the list is a second document."""
    from freetier_radar.render import build_provider_page

    search = "https://api.ngc.nvidia.com/v2/search/catalog/resources/ENDPOINT?q=free"
    page = build_provider_page(make(id="nimmy", models=[{"family": "kimi-k3"}], probe={
        "type": "api-models", "endpoint": "https://integrate.api.nvidia.com/v1/models",
        "require_zero_price": True, "free_list": search}), [], TODAY)
    assert ("- Probe: the models catalog at <https://integrate.api.nvidia.com/v1/models>, "
            f"each listed family checked for its free mark on the vendor's free list at "
            f"<{search}>") in page
    assert "zero price" not in page


def test_a_provider_page_description_names_the_free_models_from_the_column():
    """The page's meta description names the free models from the Models
    column, the list a probe reads back, since
    `offering` names none; a long column ends in how many more."""
    from freetier_radar.render import README_MODELS, build_provider_page

    def description(**kw) -> str:
        page = build_provider_page(make(**kw), [], TODAY)
        return yaml.safe_load(page.split("---\n")[1])["description"]

    assert description(id="few", offering="A free lane, no card", limits="20 requests a minute",
                       models=[{"family": "kimi-k3"}, {"family": "glm-5.3"}]) == (
        "A free lane, no card. Free models: glm-5.3, kimi-k3. 20 requests a minute")
    many = [{"family": f"m-{i}"} for i in range(README_MODELS + 3)]
    shown = ", ".join(f"m-{i}" for i in range(README_MODELS))
    assert description(id="many", offering="A catalog", models=many).startswith(
        f"A catalog. Free models: {shown} and 3 more.")
    assert description(id="sum", free_part="sum", offering="A credit",
                       limits="$5 a month") == "A credit. $5 a month"


def test_a_provider_page_says_why_its_row_names_no_model():
    """Why a row's Models column is empty depends on its free part — a sum to
    spend, models the vendor does not name, or an unlisted family — and the
    page preserves that scope without inferring vendor availability."""
    from freetier_radar.render import build_provider_page

    credit = build_provider_page(make(id="credit", free_part="sum"), [], TODAY)
    assert "budget for eligible model usage" in credit
    assert "across the catalog" not in credit
    assert "names no free model" not in credit
    auto = build_provider_page(make(id="auto", free_part="unnamed"), [], TODAY)
    assert "The vendor does not identify which models" in auto
    assert "names no free model" not in auto
    page = build_provider_page(make(id="page", free_part="models"), [], TODAY)
    assert "No free model family is currently listed" in page
    pending = build_provider_page(make(id="pending", free_part="models", newcomers=[{
        'family': 'next-model', 'on': TODAY, 'source': 'https://x.ai/models'}]), [], TODAY)

    for rendered in (credit, auto, page, pending):
        section = rendered.split("## Free models\n", 1)[1].split("\n## ", 1)[0]
        assert "column" not in section
    assert pending.split("## Free models\n", 1)[1].split("\n## ", 1)[0] == \
           page.split("## Free models\n", 1)[1].split("\n## ", 1)[0]


def test_a_page_verified_callable_offer_does_not_infer_that_the_vendor_names_no_model():
    from freetier_radar.render import build_provider_page

    entry = make(free_part="models", api={
        "base_url": "https://x.ai/v1", "key_url": "https://x.ai/keys",
        "auth": "api-key", "openai_compatible": True, "model_ids": ["x-mini-2"],
    })
    page = build_provider_page(entry, [], TODAY)
    free_models = page.split("## Free models\n", 1)[1].split("\n## ", 1)[0]
    assert "names no free model" not in free_models
    assert "No free model family is currently listed" in free_models
    assert "`x-mini-2`" in page.split("## Connect\n", 1)[1]


def test_a_provider_page_says_the_families_are_checked_not_that_one_fails_the_row():
    """A family a catalog stops serving free flags the Models column while
    another family stands, so the Evidence line says each family is checked,
    not that each is required."""
    from freetier_radar.render import build_provider_page

    page = build_provider_page(make(id="lane", models=[{"family": "kimi-k3"}], probe={
        "type": "api-models", "endpoint": "https://api.x.ai/v1/models", "free_marker": ":free",
        "require_zero_price": True}), [], TODAY)
    assert ("- Probe: the models catalog at <https://api.x.ai/v1/models>, free rows carrying "
            "`:free`, each listed family checked for a zero price") in page
    page = build_provider_page(make(id="laned", models=[{"family": "kimi-k3"}], probe={
        "type": "api-models", "endpoint": "https://api.x.ai/v1/models", "lane": "free"}), [], TODAY)
    assert ("- Probe: the `free` lane of the models document at <https://api.x.ai/v1/models>, "
            "each listed family checked in that lane") in page
    assert "required" not in page.split("## Evidence")[1]


def test_superseded_models_never_archive():
    """A vendor shipping a newer generation means "bump the row", not "bury the
    entry" — the free tier outlives the model family listed against it."""
    superseded = make(models=[{"family": "old", "superseded_by": "new"}])
    assert not is_archived(superseded, TODAY)
    mixed = make(models=[{"family": "old", "superseded_by": "new"}, {"family": "new"}])
    assert not is_archived(mixed, TODAY)


def test_build_context_rows():
    entries = [make(models=[{"family": "a"}, {"family": "b", "superseded_by": "c"}])]
    ctx = build_context(entries, TODAY)
    assert ctx["date"] == "2026-07-19"
    section = next(s for s in ctx["sections"] if "LLM APIs" in s["title"])
    assert section["rows"][0]["models"] == "`a`"
    assert section["rows"][0]["card_flag"] == ""
    assert ctx["archived"] == []


def test_a_card_is_marked_where_it_is_asked_for_and_nowhere_else():
    """A card is the exception, so it is a mark beside the name of a row that
    asks for one and nothing on the rest: easier to see than a column of
    agreement."""
    ctx = build_context([make(id="free", name="Free"),
                         make(id="paid", name="Paid", card_required=True)], TODAY)
    flags = {r["name"]: r["card_flag"]
             for s in ctx["sections"] for r in s["rows"]}
    assert flags == {"Free": "", "Paid": " 💳"}
    assert (ctx["card_count"], ctx["no_card_count"]) == (1, 1)


@pytest.mark.parametrize("card_required", [False, True])
def test_a_free_access_condition_does_not_imply_a_card_in_the_strong_model_caption(tmp_path, card_required):
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(models=[{"family": "kimi-k3", "tier": "strong", "aa_model": "kimi-k3"}],
                            card_required=card_required,
                            access={"source": "https://x.ai/terms", "initial_payment_usd": 1})])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    caption = next(line for line in text.splitlines() if line.startswith("**Free models, compared.**"))
    assert ("💳" in caption) is card_required
    assert "requires $1" in text


def test_rank_orders_rows_within_section():
    entries = [make(id="worst", name="Worst", rank=99), make(id="best", name="Best", rank=1)]
    ctx = build_context(entries, TODAY)
    section = next(s for s in ctx["sections"] if "LLM APIs" in s["title"])
    assert [r["name"] for r in section["rows"]] == ["Best", "Worst"]


def test_the_readme_row_prints_what_you_get_whole_and_leaves_the_quota_to_the_row_page():
    """A README row is one line — what the offer is, whole and unfolded, the
    models, the date — and the quota in the vendor's words is on the row's own
    page and the site."""
    long_offering = ("Open-source coding agent whose gateway prices a rotating set of "
                     "models at zero — one, two, three, four, five and six of them — "
                     "inside the tool only, no sign-in; any provider via BYOK, and a "
                     "desktop app besides the terminal one")
    assert len(long_offering) > 200
    ctx = build_context([make(id="l", name="L", offering=long_offering,
                              limits="1,000,000 free tokens per model, valid 90 days. " * 8)],
                        TODAY)
    row = next(r for s in ctx["sections"] for r in s["rows"])
    assert row["offering"] == long_offering
    assert "<details>" not in row["offering"]
    assert "limits" not in row
    assert row["page"] == "https://mvalentsev.github.io/awesome-free-ai-coding/providers/l/"


def test_the_list_is_one_item_per_row_with_no_table_no_fold_and_no_limits(tmp_path: Path):
    """A row is one list item, with no table, fold or quota: GitHub gives a
    table no more than the screen's width, so on a phone a table row stands a
    screen tall with its models and date behind a sideways scroll."""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="l", name="L", limits="a quota figure, read on a date. " * 40)])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    listing = text.split("## 📋 The list")[1].split("## 📦 Archive")[0]
    assert "| Tool |" not in listing and "| Limits |" not in listing
    assert "a quota figure" not in listing
    items = [line for line in listing.splitlines() if line.startswith("- **[")]
    assert len(items) == 1 and "<details>" not in items[0]


def test_a_list_item_is_the_name_the_offer_and_a_small_line_of_date_and_models(tmp_path: Path):
    """The flags stay beside the name, where the eye lands first. The date
    leads the small line under the offer, since a wrap at the line's end can
    split it; a row that names no model has the date alone."""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="x", name="X", offering="An offer", card_required=True,
                             provisional=True, models=[{"family": "a"}, {"family": "b"}]),
                        make(id="y", name="Y", offering="Another offer")])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    page = "https://mvalentsev.github.io/awesome-free-ai-coding/providers/"
    assert (f"- **[X](https://x.ai)** 💳 🧪 — An offer<br><sub>[verified 2026-07-19]({page}x/)"
            "\u00a0· `a`\u00a0· `b`</sub>") in text
    assert (f"- **[Y](https://x.ai)** — Another offer<br>"
            f"<sub>[verified 2026-07-19]({page}y/)</sub>") in text


def test_the_readme_keeps_the_plug_it_in_heading_and_sends_the_reader_to_configs(tmp_path: Path):
    """The heading stays — its anchor is what the nav and any link from outside
    point at — and the connection table is configs/README.md, beside the files
    it describes, so the README lists the files and nothing else."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import PAGES_URL
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [api_entry(id="groq-free", name="Groq")])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    plug = text.split("## 🔧 Plug it into your agent")[1].split("## 📡 How this list stays fresh")[0]
    assert "[Connection table](configs/README.md)" in plug
    assert "| Provider | Base URL |" not in plug and "https://api.x.ai/v1" not in plug
    assert "[`llms.txt`](llms.txt)" in plug and "[`index.json`](index.json)" in plug
    assert f"{PAGES_URL}/#connections" in plug


def test_the_readme_lists_the_ready_made_files_as_list_items(tmp_path: Path):
    """The ready-made files are list items, not a table: GitHub gives a table
    the screen's width and no more, and on a phone a long command in a cell
    scrolls the table sideways. A list item wraps."""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [api_entry(id="groq-free", name="Groq")])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    plug = text.split("## 🔧 Plug it into your agent")[1].split("## 📡 How this list stays fresh")[0]
    assert not [line for line in plug.splitlines() if line.startswith("|")]
    for f in ("configs/opencode.json", "configs/litellm.yaml", "configs/claude-code.sh",
              "configs/free-llm.env.example"):
        assert any(line.startswith(f"- [`{f}`]({f}) — ") for line in plug.splitlines()), f


def test_a_teaser_is_never_cut_inside_a_code_span():
    """GitHub pairs a backtick the teaser leaves open with the next one it meets,
    which is the same span's opening backtick in the full text, and turns all
    between them into code: `</sub></summary>` included. The fold would then
    show the whole cell with its tags printed as text."""
    long = ("The free ids work inside OpenCode and nowhere else. Since 2026-09-17 Zen has "
            "answered every other client with `403 FreeTierError: OpenCode's free tier can "
            "only be used from within OpenCode`, and on 2026-09-18 an OpenCode maintainer "
            "said the free tier is not for other harnesses. " * 2).strip()
    opens = "`" + " ".join(["an error string that runs on and on"] * 5) + "`" + ", then prose" * 30

    ctx = build_context([make(id="l", name="L", api={"base_url": "https://l.example/v1", "note": long}),
                         make(id="o", name="O", api={"base_url": "https://o.example/v1", "note": opens})],
                        TODAY)
    cells = {c["name"]: c["note"] for c in ctx["connections"]}

    teaser = cells["L"].split("<summary><sub>")[1].split("</sub></summary>")[0]
    assert teaser == ("The free ids work inside OpenCode and nowhere else. Since 2026-09-17 "
                      "Zen has answered every other client with …")
    assert long in cells["L"]
    # a span that opens the cell is kept whole: a teaser has to show something
    teaser = cells["O"].split("<summary><sub>")[1].split("</sub></summary>")[0]
    assert teaser.startswith("`") and teaser.count("`") == 2


def test_a_section_counts_itself_and_the_card_free_rows_in_it():
    entries = [make(id="a", name="A"), make(id="b", name="B"),
               make(id="c", name="C", card_required=True)]
    section = next(s for s in build_context(entries, TODAY)["sections"]
                   if "LLM APIs" in s["title"])
    assert (section["count"], section["no_card"], section["all_no_card"]) == (3, 2, False)

    free_only = next(s for s in build_context(entries[:2], TODAY)["sections"]
                     if "LLM APIs" in s["title"])
    assert free_only["all_no_card"] is True
    # an empty section claims nothing rather than claiming all of nothing
    empty = next(s for s in build_context(entries, TODAY)["sections"]
                 if "Aggregators" in s["title"])
    assert (empty["count"], empty["all_no_card"]) == (0, False)


def test_env_var_naming():
    assert env_var("groq-free") == "GROQ_API_KEY"
    assert env_var("zai-glm") == "ZAI_GLM_API_KEY"


def test_provisional_marker_and_flag():
    ctx = build_context([make(name="Prov", provisional=True),
                         make(id="solid", name="Solid")], TODAY)
    section = next(s for s in ctx["sections"] if "LLM APIs" in s["title"])
    rows = {r["name"]: r for r in section["rows"]}
    # the marker rides beside the name, where the card marker is, not beside
    # the date
    assert rows["Prov"]["new_flag"] == " 🧪"
    assert rows["Prov"]["verified"] == TODAY.isoformat()
    assert rows["Solid"]["new_flag"] == ""
    assert rows["Solid"]["verified"] == TODAY.isoformat()
    assert ctx["has_provisional"] is True
    assert build_context([make(id="solid", name="Solid")], TODAY)["has_provisional"] is False


def api_entry(**kw):
    return make(**{"api": {"base_url": "https://api.x.ai/v1",
                           "key_url": "https://x.ai/keys", "auth": "api-key"}, **kw})


def test_opencode_config_and_env_example():
    entries = [
        api_entry(id="groq-free", name="Groq", models=[{"family": "llama-4"}],
                  api={"base_url": "https://api.x.ai/v1", "key_url": "https://x.ai/keys",
                       "auth": "api-key", "model_ids": ["llama-4"]}),
        make(id="keyless", name="Keyless",
             api={"base_url": "https://free.example/v1", "auth": "none"}),
        make(id="no-api", name="NoApi"),
        make(id="not-compat", name="NC",
             api={"base_url": "https://nc.example", "openai_compatible": False}),
    ]
    entries.append(make(id="pinned", name="Pinned",
                        api={"base_url": "https://p.example/v1", "auth": "none",
                             "model_ids": ["exact-id-1"]},
                        models=[{"family": "ignored-family"}]))
    cfg = build_opencode_config(entries, TODAY)
    assert set(cfg["provider"]) == {"groq-free", "keyless", "pinned"}
    assert cfg["provider"]["pinned"]["models"] == {"exact-id-1": {"name": "exact-id-1"}}
    groq = cfg["provider"]["groq-free"]
    assert groq["options"] == {"baseURL": "https://api.x.ai/v1", "apiKey": "{env:GROQ_API_KEY}"}
    assert groq["models"] == {"llama-4": {"name": "llama-4"}}
    assert "apiKey" not in cfg["provider"]["keyless"]["options"]

    env = build_env_example(entries, TODAY)
    assert 'export GROQ_API_KEY=""' in env
    assert "no key needed" in env
    assert "NoApi" not in env


def test_the_badge_dates_the_evidence_not_the_render():
    """Rendering the README verifies nothing, so the badge carries the oldest
    live probe, never the render's date; a row stale enough to be archived is
    off the page and does not drag it down."""
    entries = [make(last_verified=TODAY - timedelta(days=3)),
               make(id="older", last_verified=TODAY - timedelta(days=9)),
               make(id="buried", last_verified=TODAY - timedelta(days=ARCHIVE_AFTER_DAYS + 1))]
    ctx = build_context(entries, TODAY)
    assert ctx["verified_floor"] == f"{(TODAY - timedelta(days=9)).isoformat()} or later"
    assert ctx["date"] == TODAY.isoformat()


def test_the_badge_says_the_date_is_a_floor_and_colours_itself_by_its_age(tmp_path: Path):
    """The badge's date is a floor over the live rows, so it says "or later",
    and its colour turns amber and then red as the floor ages: a fixed green
    would call a floor of any age fresh."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import BADGE_AMBER, BADGE_FRESH_DAYS, BADGE_GREEN, BADGE_RED

    def badge(days_behind: int) -> str:
        reg = tmp_path / f"registry-{days_behind}.yaml"
        save_registry(reg, [make(id="fresh"),
                            make(id="lagging", last_verified=TODAY - timedelta(days=days_behind))])
        text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
        return next(ln for ln in text.splitlines() if "every%20row%20verified" in ln)

    line = badge(BADGE_FRESH_DAYS)
    # The floor, not the newest row, and never today's render date.
    assert f"{(TODAY - timedelta(days=BADGE_FRESH_DAYS)).isoformat().replace('-', '--')}%20or%20later" in line
    assert line.endswith(f"-{BADGE_GREEN})")
    assert badge(BADGE_FRESH_DAYS + 1).endswith(f"-{BADGE_AMBER})")
    assert badge(ARCHIVE_AFTER_DAYS - 1).endswith(f"-{BADGE_RED})")


def test_the_readme_dates_the_list_once_by_its_floor_and_the_site_the_same_way(tmp_path: Path):
    """The list has one date, the floor, and the README states it once, on the
    badge; the hero picture carries none, since a second date beside the floor
    reads as a contradiction. "Or later" goes where the rows carry more than one
    date, on the README and the site alike."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import render_site

    reg = tmp_path / "registry.yaml"
    floor = (TODAY - timedelta(days=3)).isoformat()
    save_registry(reg, [make(id="fresh"), make(id="lagging", last_verified=TODAY - timedelta(days=3))])
    top = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY).split(
        "## 🚀 Start here")[0]
    assert {d.replace("--", "-") for d in re.findall(r"\d{4}-{1,2}\d{2}-{1,2}\d{2}", top)} == {floor}
    assert f"![Every row verified {floor} or later](" in top
    for svg in sorted((tmp_path / "assets" / "readme").glob("hero*.svg")):
        assert not re.search(r"\d{4}-\d{2}-\d{2}", svg.read_text(encoding="utf-8")), svg.name
    html = render_site(reg, Path("templates"), tmp_path / "index.html", today=TODAY)
    assert f"Every row verified <b>{floor} or later</b>" in html

    # Every live row confirmed the same day: that day is no floor under later ones.
    save_registry(reg, [make(id="fresh"), make(id="also-fresh")])
    top = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY).split(
        "## 🚀 Start here")[0]
    day = TODAY.isoformat()
    assert f"![Every row verified {day}](" in top
    assert f"every%20row%20verified-{day.replace('-', '--')}-" in top
    assert "or later" not in top and "or%20later" not in top
    html = render_site(reg, Path("templates"), tmp_path / "index.html", today=TODAY)
    assert f"Every row verified <b>{day}</b>" in html


def test_repository_render_keeps_one_registry_snapshot_for_every_surface(tmp_path, monkeypatch):
    import json

    from freetier_radar import render
    from freetier_radar.models import save_registry

    registry = tmp_path / "registry.yaml"
    original = make(id="original", name="Original Gateway", api={
        "base_url": "https://original.example/v1", "model_ids": ["alpha"]})
    replacement = make(id="replacement", name="Replacement Gateway", api={
        "base_url": "https://replacement.example/v1", "model_ids": ["beta"]})
    save_registry(registry, [original])
    load = render.load_registry

    def load_then_replace(path):
        rows = load(path)
        save_registry(path, [replacement])
        return rows

    monkeypatch.setattr(render, "load_registry", load_then_replace)
    render.render_all(registry, Path("templates"), tmp_path, today=TODAY)

    assert "Original Gateway" in (tmp_path / "README.md").read_text()
    assert "Original Gateway" in (tmp_path / "index.html").read_text()
    assert "Original Gateway" in (tmp_path / render.CONFIGS_README).read_text()
    assert (tmp_path / "providers/original.md").is_file()
    index = json.loads((tmp_path / "index.json").read_text())
    assert [row["id"] for row in index["entries"]] == ["original"]
    config = json.loads((tmp_path / "configs/opencode.json").read_text())
    assert set(config["provider"]) == {"original"}


def test_check_rendered_catches_an_edit_that_never_reached_the_published_files(tmp_path: Path):
    """Every file this repository publishes is generated and committed, so a
    registry edit that skipped the render leaves the README, the index, the
    configs and the provider pages advertising what the registry stopped
    saying, until the next scheduled run renders."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import CONFIGS_README, SITE_PAGE, check_rendered, render_all

    from freetier_radar.history import record_changes

    reg = tmp_path / "registry.yaml"
    save_registry(reg, [api_entry(id="x", name="X"), make(id="gone", name="Gone")])
    record_changes(reg, tmp_path / "history.jsonl", TODAY,
                   datetime(2026, 7, 19, 9, 30, tzinfo=timezone.utc))
    render_all(reg, Path("templates"), tmp_path, today=TODAY)

    # The date the artifacts carry is what the check renders against, so a
    # repository nobody has touched does not go red on the calendar alone.
    assert check_rendered(reg, Path("templates"), tmp_path, today=TODAY + timedelta(days=30)) == []
    # A self-consistent set of artifacts dated tomorrow cannot set the check's clock.
    assert "index.json" in check_rendered(reg, Path("templates"), tmp_path,
                                          today=TODAY - timedelta(days=1))

    # A row renamed in the registry and nowhere else.
    save_registry(reg, [api_entry(id="x", name="Renamed"), make(id="gone", name="Gone")])
    # A page no row renders any more is still served: check both directions
    # of the file comparison in the same run.
    extra_pages = ("providers/stray.md", "models/stray.md")
    for path in extra_pages:
        (tmp_path / path).write_text("# Stray\n", encoding="utf-8")
    stale = check_rendered(reg, Path("templates"), tmp_path)
    assert "README.md" in stale and "index.json" in stale and "providers/x.md" in stale
    # The site's front page is generated and committed like the rest of them,
    # and so is the connection table beside the configs.
    assert SITE_PAGE in stale and CONFIGS_README in stale

    assert set(extra_pages) <= set(stale)

    # Generated pages can also be current while the history is missing the new row.
    save_registry(reg, [api_entry(id="x", name="X"), make(id="gone", name="Gone"),
                        make(id="added", name="Added")])
    render_all(reg, Path("templates"), tmp_path, today=TODAY)
    assert check_rendered(reg, Path("templates"), tmp_path) == ["history.jsonl"]


def test_a_provider_page_says_when_its_probe_has_started_missing(tmp_path: Path):
    """A row whose probe has started missing says how many misses since its
    last pass and how many archive it: the date alone looks merely late in the
    schedule."""
    from freetier_radar.models import ARCHIVE_AFTER_FAILURES
    from freetier_radar.render import build_provider_page

    healthy = build_provider_page(make(id="ok"), [], TODAY)
    assert "**live** — last verified by a probe on 2026-07-19\u00a0·" in healthy

    once = build_provider_page(make(id="slipping", probe_failures=1), [], TODAY)
    assert "the probe since has not found that evidence" in once
    assert f"{ARCHIVE_AFTER_FAILURES} misses in a row archive the row" in once

    twice = build_provider_page(make(id="slipping", probe_failures=2), [], TODAY)
    assert "the 2 probes since have not found that evidence" in twice


def test_configs_call_the_ids_a_row_lists_never_its_family_names():
    """A family names a model; an id is what a request carries. A row with
    families and no api.model_ids gives litellm.yaml and opencode.json nothing
    to call, never its family names, which are ids only by accident."""
    row = api_entry(id="cf", name="CF", models=[{"family": "llama-4", "tier": "strong"}])
    assert [d for d in build_litellm_config([row], TODAY)["model_list"]
            if "llama-4" in d["litellm_params"]["model"]] == []
    assert build_opencode_config([row], TODAY)["provider"]["cf"]["models"] == {}


def test_catalog_limits_reach_named_and_pooled_clients():
    row = api_entry(probe={"type": "api-models", "endpoint": "https://api.x.ai/v1/models"},
                    models=[{"family": "qwen3-coder", "tier": "strong"}], api={
        "base_url": "https://api.x.ai/v1", "model_ids": ["qwen3-coder:free"],
        "model_limits": {"qwen3-coder:free": {
            "context_tokens": 131042, "output_tokens": 16384,
            "source": "https://api.x.ai/v1/models",
        }},
    })
    model = build_opencode_config([row], TODAY)["provider"][row.id]["models"]["qwen3-coder:free"]
    assert model["limit"] == {"context": 131042, "output": 16384}
    deployments = build_litellm_config([row], TODAY)["model_list"]
    assert {d["model_name"] for d in deployments} == {f"{row.id}/qwen3-coder:free", "free/strong"}
    assert all(d["litellm_params"]["max_tokens"] == 16384 for d in deployments)


def test_opencode_request_budget_does_not_invent_catalog_limits():
    row = api_entry(probe={"type": "api-models", "endpoint": "https://api.x.ai/v1/models"},
                    api={"base_url": "https://api.x.ai/v1",
                         "model_ids": ["alpha", "beta"],
                         "opencode_output_tokens": {"alpha": 8000}})
    models = build_opencode_config([row], TODAY)["provider"][row.id]["models"]
    assert models["alpha"]["options"] == {"max_completion_tokens": 8000, "max_tokens": 8000}
    assert "limit" not in models["alpha"]
    assert "options" not in models["beta"]


def test_litellm_config_names_every_free_model_of_every_connectable_entry():
    entries = [api_entry(id="groq-free", name="Groq", models=[{"family": "llama-4"}],
                         api={"base_url": "https://api.x.ai/v1", "key_url": "https://x.ai/keys",
                              "auth": "api-key", "model_ids": ["llama-4"]}),
               api_entry(id="keyless", name="NoKey", api={
                   "base_url": "https://free.example/v1", "auth": "none",
                   "model_ids": ["gpt-oss-120b"]}),
               make(id="plain"),  # no api block: nothing to point a proxy at
               # An auto-routing plan lists no free model of its own, so there is
               # no id a proxy could call: it contributes nothing rather than a
               # broken alias.
               api_entry(id="router", name="Router")]
    cfg = build_litellm_config(entries, TODAY)
    assert [d for d in cfg["model_list"] if not d["model_name"].startswith("free/")] == [
        {"model_name": "groq-free/llama-4",
         "litellm_params": {"model": "openai/llama-4",
                            "api_base": "https://api.x.ai/v1",
                            "api_key": "os.environ/GROQ_API_KEY",
                            "use_chat_completions_api": True}},
        {"model_name": "keyless/gpt-oss-120b",
         "litellm_params": {"model": "openai/gpt-oss-120b",
                            "api_base": "https://free.example/v1",
                            "api_key": "none",  # a placeholder: LiteLLM sends "Bearer none"
                            "use_chat_completions_api": True}},
    ]


def test_litellm_pools_each_tier_without_cross_group_fallback():
    """Measured groups and keyless routes are independent choices.
    A group deployment benches itself after its first failure — a
    key the reader never set fails before any request leaves, a 429 is the
    quota spent — while a model asked for by name keeps LiteLLM's defaults. A
    keyless lane that refuses any bearer token is in none of it, because
    LiteLLM sends one on every call."""
    glm = {"api": {"base_url": "https://glm.example/v1", "auth": "api-key",
                   "model_ids": ["zai/glm-5.3", "zai/glm-5.3-flash"]},
           "models": [{"family": "glm-5.3", "tier": "frontier", "aa_model": "glm-5-3"},
                      {"family": "glm-5.3-flash", "tier": "strong", "aa_model": "glm-5-3-flash"}]}
    entries = [
        make(id="glm", name="GLM", rank=1, **glm),
        make(id="open", name="Open", rank=2, models=[{"family": "gpt-oss"}],
             api={"base_url": "https://open.example/v1", "auth": "none",
                  "model_ids": ["gpt-oss-20b"]}),
        make(id="bare", name="Bare", rank=3, models=[{"family": "qwen3.8", "tier": "strong"}],
             api={"base_url": "https://bare.example/v1", "auth": "none", "refuses_bearer": True,
                  "model_ids": ["qwen3.8-27b"]}),
        make(id="trial", name="Trial", rank=4, models=[{"family": "qwen3.8", "tier": "strong"}],
             api={"base_url": "https://trial.example/v1", "key_url": "https://trial.example/key",
                  "public_key": "pk-123", "model_ids": ["qwen3.8-27b"]}),
        # notable decides a page, not a pool: free/strong is the bar a caller asked for
        make(id="mid", name="Mid", rank=5, models=[{"family": "glm-5", "tier": "notable",
                                                     "aa_model": "glm-5"}],
             api={"base_url": "https://mid.example/v1", "key_url": "https://mid.example/key",
                  "model_ids": ["zai/glm-5"]}),
    ]
    cfg = build_litellm_config(entries, TODAY)
    groups: dict[str, list[tuple[str, str, str]]] = {}
    for d in cfg["model_list"]:
        p = d["litellm_params"]
        if d["model_name"].startswith("free/"):
            groups.setdefault(d["model_name"], []).append((p["model"], p["api_base"], p["api_key"]))
            assert d["model_info"] == {"allowed_fails_policy": {
                "AuthenticationErrorAllowedFails": 0, "InternalServerErrorAllowedFails": 0,
                "RateLimitErrorAllowedFails": 0}}
        else:
            assert "model_info" not in d
    assert groups == {
        "free/frontier": [("openai/zai/glm-5.3", "https://glm.example/v1", "os.environ/GLM_API_KEY")],
        "free/strong": [("openai/zai/glm-5.3-flash", "https://glm.example/v1", "os.environ/GLM_API_KEY"),
                        ("openai/qwen3.8-27b", "https://trial.example/v1", "pk-123")],
        "free/nokey": [("openai/gpt-oss-20b", "https://open.example/v1", "none"),
                       ("openai/qwen3.8-27b", "https://trial.example/v1", "pk-123")],
    }
    assert not [d for d in cfg["model_list"] if "bare.example" in d["litellm_params"]["api_base"]]
    assert cfg["router_settings"] == {
        "routing_strategy": "simple-shuffle", "num_retries": 3}
    # One dict per deployment: PyYAML writes a shared one as an &anchor, and
    # LiteLLM then hands every deployment the same model_info and the same id,
    # so one cooldown benches them all.
    assert "&id" not in yaml.safe_dump(cfg)


def test_every_page_offers_only_the_litellm_groups_the_config_defines(tmp_path: Path):
    """A group exists only while some lane is measured at its tier, and a group
    litellm.yaml lacks is a call LiteLLM refuses with "Invalid model name": the
    config's header, the configs README, llms.txt, the README and the site name
    only the groups the config defines."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import (SITE_PAGE, build_llms_txt, render_configs_readme,
                                       render_site)
    strong = make(id="glm", name="GLM", models=[
        {"family": "glm-5.3", "tier": "strong", "aa_model": "glm-5-3"}],
        api={"base_url": "https://glm.example/v1", "model_ids": ["zai/glm-5.3"]})
    frontier = make(id="top", name="Top", models=[
        {"family": "kimi-k3", "tier": "frontier", "aa_model": "kimi-k3"}],
        api={"base_url": "https://top.example/v1", "model_ids": ["kimi-k3"]})
    untiered = make(id="bare", name="Bare", models=[{"family": "m"}],
                    api={"base_url": "https://bare.example/v1", "model_ids": ["m"]})

    def offered(entries: list[Entry]) -> dict[str, list[str]]:
        reg = tmp_path / "registry.yaml"
        save_registry(reg, entries)
        render_artifacts(reg, tmp_path, today=TODAY)
        header = "".join(line for line in (tmp_path / "configs" / "litellm.yaml")
                         .read_text(encoding="utf-8").splitlines(keepends=True)
                         if line.startswith("#"))
        configs = render_configs_readme(reg, Path("templates"), tmp_path / "configs" / "README.md",
                                        today=TODAY)
        texts = {"header": header, "configs": configs, "llms": build_llms_txt(entries, TODAY),
                 "readme": render_readme(reg, Path("templates"), tmp_path / "README.md",
                                         today=TODAY),
                 "site": render_site(reg, Path("templates"), tmp_path / SITE_PAGE, today=TODAY)}
        return {name: [g for g in ("free/frontier", "free/strong", "free/nokey") if g in text]
                for name, text in texts.items()}

    pages = ("header", "configs", "llms", "readme", "site")
    assert offered([strong]) == {name: ["free/strong"] for name in pages}
    assert offered([strong, frontier]) == {name: ["free/frontier", "free/strong"]
                                           for name in pages}
    assert offered([untiered]) == {name: [] for name in pages}


def test_headline_counts_are_derived_from_the_registry():
    """The numbers at the top of the page are counted from the live rows: a
    hand-typed count goes stale with the next merged row, and an archived row
    props none of them up."""
    entries = [
        api_entry(id="groq-free", name="Groq"),
        api_entry(id="keyless", name="Keyless",
                  api={"base_url": "https://free.example/v1", "auth": "none"}),
        make(id="paid", name="Paid", card_required=True),
        make(id="buried", last_verified=TODAY - timedelta(days=ARCHIVE_AFTER_DAYS + 1)),
    ]
    ctx = build_context(entries, TODAY)
    assert ctx["active_count"] == 3
    assert ctx["no_card_count"] == 2
    assert ctx["no_signup_count"] == 1
    assert ctx["endpoint_count"] == 2


def test_model_lists_rank_before_truncating_and_keep_unbound_scores_out(monkeypatch):
    from freetier_radar import render
    from freetier_radar.render import build_site_context

    entry = make(models=[{"family": "unmeasured", "aa_auto": False},
                         {"family": "alpha", "tier": "strong", "aa_model": "alpha"},
                         {"family": "beta", "tier": "strong", "aa_model": "beta"}])
    scores = {"families": {"alpha": {"slug": "alpha", "index": 20},
                           "beta": {"slug": "beta", "index": 30},
                           "unmeasured": {"slug": "wrong-variant", "index": 100}},
              "top": {"name": "Top", "index": 40}, "read_on": TODAY.isoformat()}
    site = build_site_context([entry], TODAY, scores=scores)
    row = next(row for section in site["sections"] for row in section["rows"])
    assert [m["family"] for m in row["models"] + row["more_models"]] == ["beta", "alpha", "unmeasured"]
    text = next(row["models"] for section in build_context([entry], TODAY, scores=scores)["sections"]
                for row in section["rows"])
    assert text.index("beta") < text.index("alpha") < text.index("unmeasured")
    chart = build_context([entry], TODAY, scores=scores)["chart"]
    assert {bar.family for bar in chart.bars} == {"alpha", "beta"}
    monkeypatch.setattr(render, "load_scores", lambda: scores)
    assert [m["family"] for m in render.build_index([entry], TODAY)["entries"][0]["models"]] == ["beta", "alpha", "unmeasured"]
    page = render.build_provider_page(entry, [], TODAY)
    named = page.split("## Free models\n")[1].split("## Limits,")[0]
    assert named.index("beta") < named.index("alpha") < named.index("unmeasured")
    assert [m.family for m in entry.models] == ["unmeasured", "alpha", "beta"]


def test_model_index_groups_providers_by_family():
    """An unmeasured index uses names; provider grouping keeps rank order.
    Superseded families stay out of it: they are not callable any more."""
    entries = [
        make(id="a", name="A", rank=1, models=[{"family": "qwen3"}, {"family": "gpt-oss"}]),
        make(id="b", name="B", rank=2, models=[{"family": "qwen3"},
                                               {"family": "old", "superseded_by": "new"}]),
        make(id="buried", name="Buried", models=[{"family": "qwen3"}],
             last_verified=TODAY - timedelta(days=ARCHIVE_AFTER_DAYS + 1)),
    ]
    index = build_context(entries, TODAY)["model_index"]
    assert [m["family"] for m in index] == ["gpt-oss", "qwen3"]
    assert [p["name"] for p in index[1]["providers"]] == ["A", "B"]


def test_the_model_index_marks_a_card_where_the_rows_do(tmp_path: Path):
    """A row that needs a card carries its 💳 in the model index too: "free at"
    beside a name with no mark reads as free without one."""
    from freetier_radar.models import save_registry
    entries = [make(id="a", name="A", rank=1, models=[{"family": "kimi-k3"}]),
               make(id="b", name="B", rank=2, card_required=True, models=[{"family": "kimi-k3"}])]
    ctx = build_context(entries, TODAY)
    assert [(p["name"], p["card_flag"]) for p in ctx["model_index"][0]["providers"]] == [
        ("A", ""), ("B", " 💳")]
    reg = tmp_path / "registry.yaml"
    save_registry(reg, entries)
    from freetier_radar.render import SITE_PAGE, render_site
    html = render_site(reg, Path("templates"), tmp_path / SITE_PAGE, today=TODAY)
    assert '<a href="https://x.ai">A</a>, <a href="https://x.ai">B</a> 💳' in html


def test_a_reader_after_one_model_is_sent_to_the_websites_index(tmp_path: Path):
    """The index of every family grows with the families rather than the rows,
    so it is the site's and not the README's, which has a budget: the README
    names the strong models and links the rest."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import PAGES_URL
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="a", name="A", models=[{"family": "qwen3"}, {"family": "glm-5"}])])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    assert "| Model family | Free at |" not in text
    assert (f"[The website's model index]({PAGES_URL}/#model-index) names all 2 model families "
            "on the list and everyone who serves each one free") in text


def test_the_strong_models_are_named_with_every_row_that_serves_them_free(tmp_path: Path):
    """The README's Start here names the frontier and strong models with every
    row that serves each one free: retained tier and name order without a score; a row that
    needs a card says so here as it does in the list."""
    from markdown_it import MarkdownIt

    from freetier_radar.models import save_registry
    strong = {"tier": "strong", "aa_model": "kimi-k3"}
    entries = [
        make(id="a", name="A", rank=1, models=[{"family": "kimi-k3", **strong}, {"family": "small"}]),
        make(id="b", name="B", rank=2, card_required=True, models=[{"family": "kimi-k3", **strong}]),
        make(id="c", name="C", rank=3, models=[{"family": "big", "tier": "frontier",
                                                "aa_model": "big"}]),
        make(id="d", name="D", rank=4, models=[{"family": "glm-5.3", "tier": "strong",
                                                "aa_model": "glm-5-3"}]),
    ]
    ctx = build_context(entries, TODAY, scores={})
    assert [(m["family"], m["frontier"], [p["name"] + p["card_flag"] for p in m["providers"]])
            for m in ctx["strong_models"]] == [
        ("big", True, ["C"]), ("glm-5.3", False, ["D"]), ("kimi-k3", False, ["A", "B 💳"])]
    reg = tmp_path / "registry.yaml"
    save_registry(reg, entries)
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    html = MarkdownIt("commonmark").render(text)
    start = html.split("<h2>🚀 Start here</h2>")[1].split("<h2>📋 The list</h2>")[0]
    # A list, as the rows are, not a table a phone squeezes.
    # Each model links its own page, where every row that serves it has its
    # limits and the ids to call.
    assert (f'<li><a href="{PAGES_URL}/models/big/"><code>big</code></a> <sub>frontier</sub> — '
            '<a href="https://x.ai">C</a></li>') in start
    assert (f'<li><a href="{PAGES_URL}/models/kimi-k3/"><code>kimi-k3</code></a> — '
            '<a href="https://x.ai">A</a>\u00a0· <a href="https://x.ai">B</a> 💳</li>') in start
    assert "<code>small</code>" not in start


def test_a_strong_model_is_marked_and_served_as_its_model_page_says():
    """The strong models read the model pages' grouping and mark: where two rows
    measure one family apart, the family carries the better mark, as its page
    does, and every row that serves it free stands beside it."""
    entries = [
        make(id="a", name="A", rank=1, models=[{"family": "kimi-k3", "tier": "strong",
                                                "aa_model": "kimi-k3"}]),
        make(id="b", name="B", rank=2, models=[{"family": "kimi-k3", "tier": "frontier",
                                                "aa_model": "kimi-k3-thinking"}]),
        make(id="c", name="C", rank=3, models=[{"family": "kimi-k3"}]),
    ]
    ctx = build_context(entries, TODAY)
    assert [(m["family"], m["frontier"], [p["name"] for p in m["providers"]])
            for m in ctx["strong_models"]] == [("kimi-k3", True, ["A", "B", "C"])]


def test_the_strong_models_on_the_readme_are_capped_and_the_rest_linked(tmp_path: Path,
                                                                       monkeypatch):
    import freetier_radar.render as render
    from freetier_radar.models import save_registry
    monkeypatch.setattr(render, "README_COMPARISON", 1)
    entries = [make(id="a", name="A", models=[
        {"family": "kimi-k3", "tier": "strong", "aa_model": "kimi-k3"},
        {"family": "glm-5.3", "tier": "strong", "aa_model": "glm-5-3"}])]
    reg = tmp_path / "registry.yaml"
    save_registry(reg, entries)
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    start = text.split("## 🚀 Start here")[1].split("## 📋 The list")[0]
    shown = [line for line in start.splitlines() if line.startswith("- [`")]
    assert len(shown) == 1 and shown[0].startswith("- [`glm-5.3`]")
    assert f"[All 2 free model families]({PAGES_URL}/#model-index)" in start


def test_a_row_whose_vendor_trains_on_what_you_send_says_so_beside_its_name(tmp_path: Path):
    """What a free offer costs besides money is often what a reader sends it.
    The README carries it as one glyph beside the name, like the card — the
    vendor's sentence is on the row's page — and a vendor that says it does not
    train gets no glyph, only the page."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import build_provider_page
    yes = make(id="yes", name="Yes", rank=1, data_use={
        "trains": "yes", "quote": "Content used to improve our products",
        "url": "https://x.ai/pricing"})
    optout = make(id="optout", name="OptOut", rank=2, data_use={
        "trains": "opt-out", "quote": "Model training Opt-out", "url": "https://x.ai/plans"})
    no = make(id="no", name="No", rank=3, data_use={
        "trains": "no", "quote": "We never train on your prompts", "url": "https://x.ai/privacy"})
    silent = make(id="silent", name="Silent", rank=4)
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [yes, optout, no, silent])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    listing = text.split("## 📋 The list")[1]
    assert "- **[Yes](https://x.ai)** 👁 — " in listing
    assert "- **[OptOut](https://x.ai)** 👁 — " in listing
    assert "- **[No](https://x.ai)** — " in listing and "- **[Silent](https://x.ai)** — " in listing
    assert "**👁** — what you send may be used to train models" in listing

    from freetier_radar.render import build_llms_txt, render_site
    site = render_site(reg, Path("templates"), tmp_path / "index.html", today=TODAY)
    assert site.count("👁 may train on prompts</span>") == 1
    assert site.count("👁 may train unless you opt out</span>") == 1
    llms = build_llms_txt([yes, optout, no, silent], TODAY).splitlines()
    parts = {name: next(x for x in llms if x.startswith(f"- [{name}]")).split("; ")
             for name in ("Yes", "OptOut", "No", "Silent")}
    # The row page's sentence, as a clause — one wording wherever it is said.
    assert "what you send may be used to train or improve models" in parts["Yes"]
    assert ("what you send may be used to train or improve models unless you turn that off"
            in parts["OptOut"])
    assert "what you send is not used to train models" in parts["No"]
    assert not any("train" in p for p in parts["Silent"])

    page = build_provider_page(yes, [], TODAY)
    assert ("## What happens to what you send\n\nWhat you send may be used to train or improve "
            "models. In the vendor's words: “Content used to improve our products” "
            "([source](https://x.ai/pricing)).") in page
    assert "improve models unless you turn that off. In" in build_provider_page(optout, [], TODAY)
    assert ("What you send is not used to train models. In the vendor's words: “We never train on "
            "your prompts”") in build_provider_page(no, [], TODAY)
    assert "## What happens to what you send" not in build_provider_page(silent, [], TODAY)


def test_quickstart_is_a_registry_entry_not_a_typed_snippet():
    """The curl at the top of the README is the first thing a reader runs. Typed
    by hand it would outlive the entry it calls; generated, it is archived along
    with it. Only a keyless entry with a callable id can carry it."""
    keyless_no_ids = make(id="k1", name="NoIds",
                          api={"base_url": "https://a.example/v1", "auth": "none"})
    assert build_context([keyless_no_ids], TODAY)["quickstart"] is None
    assert build_context([api_entry(id="groq-free", name="Groq")], TODAY)["quickstart"] is None

    usable = make(id="k2", name="Keyless", rank=1,
                  api={"base_url": "https://b.example/v1/", "auth": "none",
                       "model_ids": ["gpt-oss-120b"],
                       "note": "2 requests per minute, per IP and per model"})
    quickstart = build_context([keyless_no_ids, usable], TODAY)["quickstart"]
    assert quickstart == {"name": "Keyless", "url": "https://x.ai",
                          "base_url": "https://b.example/v1",  # no double slash in the curl
                          "model_id": "gpt-oss-120b",
                          # the rate limit that pays for the missing key travels
                          # with the snippet: the reader meets it on this call
                          "note": "2 requests per minute, per IP and per model",
                          "asks": [],
                          # written once, for the README's code block and the
                          # site's <pre> and copy button alike
                          "curl": "curl -s https://b.example/v1/chat/completions \\\n"
                                  "  -H 'Content-Type: application/json' \\\n"
                                  """  -d '{"model":"gpt-oss-120b","messages":"""
                                  """[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'"""}


def test_the_quickstart_curl_sends_the_session_header_its_lane_asks_for(tmp_path: Path):
    """A keyless lane that wants an id per conversation refuses the README's
    first command without the header, so the curl carries it, and the id is
    made in the reader's shell: every reader sends their own and the page
    renders the same twice."""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="zen", name="Zen", rank=1, api={
        "base_url": "https://zen.example/v1", "auth": "none", "model_ids": ["free-a"],
        "session_header": "x-zen-session"})])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    quickstart = text.split("**Try without an account:**")[1].split("## 📋 The list")[0]
    assert '  -H "x-zen-session: quickstart-$RANDOM$RANDOM" \\\n' in quickstart
    assert "curl -s https://zen.example/v1/chat/completions \\\n" in quickstart
    assert render_readme(reg, Path("templates"), tmp_path / "README2.md", today=TODAY) == text


def test_quickstart_note_reaches_the_page(tmp_path: Path):
    """A keyless lane is rate-limited instead of authenticated, and the README's
    first command is where a reader meets that. The caveat is rendered from the
    entry rather than typed into the template, so it cannot outlive the entry."""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="k2", name="Keyless", rank=1,
                             api={"base_url": "https://b.example/v1", "auth": "none",
                                  "model_ids": ["gpt-oss-120b"],
                                  "note": "2 requests per minute, per IP and per model"})])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    quickstart = text.split("**Try without an account:**")[1].split("## 📋 The list")[0]
    assert "2 requests per minute, per IP and per model" in quickstart
    # and it is framed as the demo it is, never as the way to work
    assert "rate-limited connectivity check" in quickstart


def test_starters_answer_what_to_code_with_before_the_reference_table(tmp_path: Path):
    """What a reader wants first is the agents that run on a $0 plan and the
    models they hand over, not the keyless demo curl: live agents with families
    that ask for no card, in rank order."""
    from freetier_radar.models import save_registry
    agent = dict(category="agent-cli", api={"base_url": "https://b.example/v1"})
    entries = [
        make(id="second", name="Second", rank=20, **{**agent, "models": [{"family": "m-2"}]}),
        make(id="first", name="First", rank=10, **{**agent, "models": [{"family": "m-1"}]}),
        # free and good and silent about its models — nothing to put in the row
        make(id="modelless", name="Modelless", rank=15, **agent),
        # a card is what this block promises nobody needs
        make(id="paid", name="Paid", rank=1, card_required=True,
             **{**agent, "models": [{"family": "m-3"}]}),
        # an API is not an agent: it answers a different question, further down
        make(id="api", name="Api", rank=1, models=[{"family": "m-4"}]),
    ]
    starters = build_context(entries, TODAY)["starters"]
    assert [s["name"] for s in starters] == ["First", "Second"]
    assert starters[0]["families"] == ["m-1"]

    reg = tmp_path / "registry.yaml"
    save_registry(reg, entries)
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    hero = text.split("## 🚀 Start here")[1].split("## 📋 The list")[0]
    assert "`m-1`" in hero and "`m-2`" in hero
    starters = hero.split("**Free models, compared.**")[0]
    assert "Paid" not in starters and "Modelless" not in starters


def test_starters_are_capped_and_ordered_by_rank():
    """Four is what fits above the fold; the rest are one section down anyway."""
    entries = [make(id=f"a{i}", name=f"A{i}", rank=i, category="agent-cli",
                    models=[{"family": f"m-{i}"}]) for i in range(9, 0, -1)]
    starters = build_context(entries, TODAY)["starters"]
    assert [s["name"] for s in starters] == ["A1", "A2", "A3", "A4"]


def test_context_connections():
    entries = [api_entry(id="groq-free", name="Groq"), make(id="plain")]
    ctx = build_context(entries, TODAY)
    assert ctx["connections"] == [{"name": "Groq", "base_url": "https://api.x.ai/v1",
                                   "page": "https://mvalentsev.github.io/awesome-free-ai-coding/providers/groq-free/",
                                   "anthropic_base_url": "", "codex": "", "codex_profile": "",
                                   "auth": "`GROQ_API_KEY`", "key_url": "https://x.ai/keys",
                                   "keyless": False, "note": ""}]


def test_a_long_connection_note_folds_like_the_prose_columns():
    """The connection note is the cell that keeps growing — a rotating lane, an
    id spelling, a caveat — so a long one folds, every character kept."""
    long = ("Every :free id the catalog carries is listed, and the vendor's own flag "
            "is what the probe reads. " * 5).strip()
    ctx = build_context([api_entry(id="long", name="L", api={
        "base_url": "https://api.x.ai/v1", "key_url": "https://x.ai/keys",
        "auth": "api-key", "note": long})], TODAY)
    note = ctx["connections"][0]["note"]
    assert note.startswith("<details><summary>") and note.endswith("</details>")
    assert long in note                        # every character survives the fold
    teaser = note.split("<sub>")[1].split("</sub>")[0]
    assert teaser.endswith(" …") and len(teaser) <= CELL_TEASER + 2


def test_render_readme(tmp_path: Path):
    reg = tmp_path / "registry.yaml"
    from freetier_radar.models import save_registry
    save_registry(reg, [make(), make(id="dead", name="Dead Tool", probe_failures=5)])
    out = tmp_path / "README.md"
    text = render_readme(reg, Path("templates"), out, today=TODAY)
    # One live row: its date is the list's, with no later one to be a floor under.
    assert "every%20row%20verified-2026--07--19-" in text
    assert "— 1 live offers, 1 need no card" in text
    assert "Coding agents & CLIs" in text
    assert "LLM APIs with free tier" in text
    assert "## 📡 How this list stays fresh" in text
    assert "```mermaid" in text
    assert 'src="assets/readme/hero.svg"' in text
    assert "## 📦 Archive" in text
    assert "Dead Tool" in text.split("## 📦 Archive")[1]
    assert out.read_text(encoding="utf-8") == text


def watched(name: str = "Example", checked_on: str = "2026-07-01") -> Watched:
    return Watched.model_validate({
        "domains": ["example.ai"], "name": name, "checked_on": checked_on,
        "reason": "no free tier today", "reopen_if": "they publish one"})


def test_watchlist_rows_are_newest_first_and_carry_their_own_freshness():
    old = watched("Old", (TODAY - timedelta(days=WATCH_RECHECK_DAYS + 1)).isoformat())
    ctx = build_context([make()], TODAY, watchlist=[old, watched("New", TODAY.isoformat())])
    assert [w["name"] for w in ctx["watchlist"]] == ["New", "Old"]
    assert [w["current"] for w in ctx["watchlist"]] == [True, False]
    assert ctx["watch_recheck_days"] == WATCH_RECHECK_DAYS


def test_the_watchlist_is_a_page_of_its_own_and_the_readme_links_it(tmp_path: Path):
    """The verdicts live on a page of their own — the reason, what would reopen
    it and whether the verdict is still current — which the README links
    instead of carrying them."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import build_checked_page
    old = watched("Old", (TODAY - timedelta(days=WATCH_RECHECK_DAYS + 1)).isoformat())
    page = build_checked_page([old, watched("New", TODAY.isoformat())], TODAY)
    meta = yaml.safe_load(page.split("---\n")[1])
    assert meta["permalink"] == "/providers/checked/"
    # Dated for the sitemap like every other page under providers/: by its
    # newest verdict, not by the day it was rendered.
    assert meta["last_modified_at"] == TODAY
    assert yaml.safe_load(build_checked_page([old], TODAY).split("---\n")[1])[
        "last_modified_at"] == TODAY - timedelta(days=WATCH_RECHECK_DAYS + 1)
    assert page.index("**New**") < page.index("**Old**")
    assert "no free tier today <sub>**Reopens if:** they publish one</sub>" in page
    assert f"`{(TODAY - timedelta(days=WATCH_RECHECK_DAYS + 1)).isoformat()}` ⏰" in page
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make()])
    (tmp_path / "watchlist.yaml").write_text(yaml.safe_dump({"watched": [
        {"domains": ["example.ai"], "name": "Example", "checked_on": TODAY.isoformat(),
         "reason": "a reason only the page carries", "reopen_if": "they publish one"}]}), encoding="utf-8")
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    assert "https://mvalentsev.github.io/awesome-free-ai-coding/providers/checked/" in text
    assert "a reason only the page carries" not in text


def test_a_registry_with_no_watchlist_renders_exactly_as_before():
    assert build_context([make()], TODAY)["watchlist"] == []


def test_index_publishes_the_watchlist_beside_the_entries():
    index = build_index([make()], TODAY, [watched()])
    assert [e["id"] for e in index["entries"]] == ["x"]
    assert index["watchlist"] == [
        {"domains": ["example.ai"], "name": "Example", "checked_on": "2026-07-01",
         "reason": "no free tier today", "reopen_if": "they publish one", "current": True}]


# ---- what changed, and the feed that carries it ---------------------------

def ev(**kw) -> Event:
    return Event.model_validate({"ts": "2026-07-18T05:23:00Z", "event": "added",
                                 "id": "x", "name": "X", "url": "https://x.ai", **kw})


def test_a_registry_with_no_history_renders_exactly_as_before():
    assert build_context([make()], TODAY)["changes"] == []


FIRST_EVENT = datetime(2026, 6, 1, 5, 23, tzinfo=timezone.utc)


def test_the_what_changed_rows_are_newest_first_and_capped():
    events = [ev(id=f"e{n}", name=f"E{n}", ts=FIRST_EVENT + timedelta(days=n))
              for n in range(README_CHANGES + 3)]
    rows = build_context([make()], TODAY, history=events)["changes"]
    assert len(rows) == README_CHANGES
    newest = README_CHANGES + 2
    assert [r["name"] for r in rows] == [f"E{n}" for n in range(newest, newest - README_CHANGES, -1)]
    assert rows[0]["date"] == (FIRST_EVENT + timedelta(days=newest)).date().isoformat()


def test_change_links_use_the_live_provider_url_and_keep_historical_fallbacks():
    current = "https://x.ai/signup?source=list"
    live = make(url=current)
    archived = make(id="archived", delisted={"on": TODAY, "reason": "the free lane is gone"})
    events = [ev(), ev(id="archived"), ev(id="missing")]
    expected = [current, provider_page_url(archived.id), "https://x.ai"]

    rows = build_context([live, archived], TODAY, history=events)["changes"]
    assert [row["url"] for row in rows] == expected

    ns = "{http://www.w3.org/2005/Atom}"
    feed = ElementTree.fromstring(build_feed(events, TODAY, entries=[live, archived]))
    assert [node.get("href") for node in feed.findall(f"{ns}entry/{ns}link")] == expected
    assert events[0].url == "https://x.ai"


def test_each_kind_of_event_is_labelled_for_a_reader():
    kinds = ["added", "archived", "restored", "removed", "models"]
    rows = build_context([make()], TODAY,
                         history=[ev(event=k, id=k) for k in kinds])["changes"]
    assert len({r["label"] for r in rows}) == len(kinds)
    assert all(r["label"] for r in rows)


def test_a_pipe_in_an_event_detail_cannot_split_the_table_row():
    rows = build_context([make()], TODAY,
                         history=[ev(detail="free | not free")])["changes"]
    assert rows[0]["detail"] == r"free \| not free"


def test_the_feed_is_well_formed_atom():
    feed = ElementTree.fromstring(build_feed([ev()], TODAY))
    ns = "{http://www.w3.org/2005/Atom}"
    assert feed.tag == f"{ns}feed"
    assert feed.findtext(f"{ns}id") == FEED_URL
    assert feed.findtext(f"{ns}title")
    assert feed.findtext(f"{ns}updated") == "2026-07-18T05:23:00Z"
    assert any(link.get("rel") == "self" and link.get("href") == FEED_URL
               for link in feed.findall(f"{ns}link"))
    entry = feed.find(f"{ns}entry")
    assert entry.findtext(f"{ns}title") == "Added: X"
    assert entry.findtext(f"{ns}updated") == "2026-07-18T05:23:00Z"
    assert entry.findtext(f"{ns}summary") is not None
    assert entry.find(f"{ns}link").get("href") == "https://x.ai"


def test_every_feed_entry_has_its_own_permanent_id():
    events = [ev(id="a", ts="2026-07-18T05:23:00Z"),
              ev(id="a", event="models", ts="2026-07-18T05:23:00Z"),
              ev(id="a", event="models", ts="2026-07-18T06:23:00Z")]
    ns = "{http://www.w3.org/2005/Atom}"
    ids = [e.findtext(f"{ns}id")
           for e in ElementTree.fromstring(build_feed(events, TODAY)).findall(f"{ns}entry")]
    assert len(set(ids)) == 3
    assert all(i.startswith("tag:") for i in ids)


def test_the_feed_escapes_what_would_otherwise_break_the_xml():
    feed = build_feed([ev(name="A & B <script>", detail="1 < 2 & 3 > 2")], TODAY)
    assert "<script>" not in feed
    entry = ElementTree.fromstring(feed).find("{http://www.w3.org/2005/Atom}entry")
    assert entry.findtext("{http://www.w3.org/2005/Atom}title") == "Added: A & B <script>"


def test_the_feed_carries_the_newest_events_first_and_stops_at_the_cap():
    events = [ev(id=f"e{n}", ts=FIRST_EVENT + timedelta(days=n))
              for n in range(FEED_ENTRIES + 3)]
    ns = "{http://www.w3.org/2005/Atom}"
    parsed = ElementTree.fromstring(build_feed(events, TODAY))
    stamps = [e.findtext(f"{ns}updated") for e in parsed.findall(f"{ns}entry")]
    assert len(stamps) == FEED_ENTRIES
    assert stamps == sorted(stamps, reverse=True)
    assert parsed.findtext(f"{ns}updated") == stamps[0]


def test_an_empty_history_still_produces_a_valid_feed():
    ns = "{http://www.w3.org/2005/Atom}"
    parsed = ElementTree.fromstring(build_feed([], TODAY))
    assert parsed.findall(f"{ns}entry") == []
    assert parsed.findtext(f"{ns}updated") == "2026-07-19T00:00:00Z"


def test_render_writes_the_feed_beside_the_other_artifacts(tmp_path: Path):
    from test_history import append_history
    from freetier_radar.models import save_registry
    save_registry(tmp_path / "registry.yaml", [make()])
    append_history(tmp_path / "history.jsonl", [ev()])

    render_artifacts(tmp_path / "registry.yaml", tmp_path, today=TODAY)

    feed = (tmp_path / "feed.xml").read_text(encoding="utf-8")
    assert feed.startswith("<?xml")
    assert "Added: X" in feed


def test_the_readme_shows_what_changed_and_links_the_feed(tmp_path: Path):
    from test_history import append_history
    from freetier_radar.models import save_registry
    save_registry(tmp_path / "registry.yaml", [make()])
    append_history(tmp_path / "history.jsonl", [ev(name="Newcomer", detail="10 free calls")])

    text = render_readme(tmp_path / "registry.yaml", Path("templates"),
                         tmp_path / "README.md", today=TODAY)

    changed = text.split("## 📦 Archive")[0]
    assert "Newcomer" in changed
    assert "10 free calls" in changed
    assert FEED_URL in text


def test_a_departing_entry_is_not_summarised_by_the_models_it_no_longer_serves():
    ns = "{http://www.w3.org/2005/Atom}"
    feed = build_feed([ev(event="removed", models=["gpt-oss"], detail="")], TODAY)
    summary = ElementTree.fromstring(feed).find(f"{ns}entry").findtext(f"{ns}summary")
    assert "gpt-oss" not in summary


def test_an_event_with_nothing_to_say_renders_a_dash_like_every_other_empty_cell():
    rows = build_context([make()], TODAY, history=[ev(event="removed", detail="")])["changes"]
    assert rows[0]["detail"] == "—"


def test_a_delisting_event_says_why_from_the_row_the_archive_keeps():
    """A delisting event recorded with no detail reads the reason from the row
    the Archive keeps, in the changes table and the feed alike."""
    gone = make(id="gone", name="Gone", delisted={"on": TODAY, "reason": "the free lane is gone"})
    delisting = ev(event="removed", id="gone", name="Gone", detail="")
    rows = build_context([make(), gone], TODAY, history=[delisting])["changes"]
    assert rows[0]["detail"] == "the free lane is gone"
    ns = "{http://www.w3.org/2005/Atom}"
    feed = ElementTree.fromstring(build_feed([delisting], TODAY, entries=[make(), gone]))
    assert feed.find(f"{ns}entry").findtext(f"{ns}summary") == "the free lane is gone"


def test_an_event_about_an_archived_row_links_its_page_not_the_vendor():
    """An event about a row in the Archive links the row's page, like the
    Archive does: the vendor of a row that left is dead or, for a row rejected
    for cause, somewhere the list sends no one."""
    gone = make(id="gone", name="Gone", url="https://gone.example",
                delisted={"on": TODAY, "reason": "rejected for cause"})
    events = [ev(id="gone", name="Gone", url="https://gone.example"),
              ev(event="removed", id="gone", name="Gone", url="https://gone.example",
                 ts="2026-07-19T05:23:00Z")]
    page = "https://mvalentsev.github.io/awesome-free-ai-coding/providers/gone/"
    rows = build_context([make(), gone], TODAY, history=events)["changes"]
    assert [r["url"] for r in rows] == [page, page]
    feed = build_feed(events, TODAY, entries=[make(), gone])
    assert "https://gone.example" not in feed and page in feed


def test_a_provider_page_says_why_a_row_was_delisted_once_and_not_which_models_it_had():
    """The header says why the row left, with the reviewer's date. The history
    line of a deletion that carries no reason of its own says "Delisted" alone:
    not the header's reason under an older date, and not the models the row
    had."""
    from freetier_radar.render import build_provider_page
    gone = make(id="gone", name="Gone", models=[{"family": "a"}],
                delisted={"on": TODAY, "reason": "the free lane is gone"})
    page = build_provider_page(gone, [ev(id="gone", name="Gone"),
                                      ev(event="removed", id="gone", name="Gone", models=["a"],
                                         ts="2026-07-19T05:23:00Z")], TODAY)
    body = page.split("{% raw %}")[1]
    assert body.count("the free lane is gone") == 1
    assert _history_lines(page)[0] == "- `2026-07-19` — Delisted"


@pytest.mark.parametrize("kind, word", [
    ("added", "Added"), ("archived", "Archived"), ("restored", "Restored"),
    ("removed", "Delisted"), ("models", "Free models changed")])
def test_an_event_goes_by_one_word_wherever_it_is_named(kind, word):
    """Each event has one word, from EVENT_WORDS, on the README, the row's page,
    the feed and the monthly digest alike, so a word changed once changes
    everywhere."""
    from freetier_radar.announce import build_digest
    from freetier_radar.render import build_provider_page

    row = make(id="row", name="Row")
    event = ev(event=kind, id="row", name="Row", detail="what happened")
    label = build_context([row], TODAY, history=[event])["changes"][0]["label"]
    assert label.split(" ", 1)[1] == word
    ns = "{http://www.w3.org/2005/Atom}"
    feed = ElementTree.fromstring(build_feed([event], TODAY, entries=[row]))
    assert feed.find(f"{ns}entry").findtext(f"{ns}title") == f"{word}: Row"
    assert _history_lines(build_provider_page(row, [event], TODAY)) == [
        f"- `2026-07-18` — {word}: what happened"]
    _, digest = build_digest([row], [event], date(2026, 8, 3))
    assert f"— {word}: **Row** — what happened" in digest


def test_the_digest_says_why_a_row_was_delisted_as_the_readme_does():
    """The monthly digest reads the reason of a delisting that carries none
    from the row the Archive keeps, as the README and the feed do."""
    from freetier_radar.announce import build_digest
    gone = make(id="gone", name="Gone", delisted={"on": TODAY, "reason": "the free lane is gone"})
    removal = ev(event="removed", id="gone", name="Gone", detail="")
    _, digest = build_digest([make(), gone], [removal], date(2026, 8, 3))
    assert "— Delisted: **Gone** — the free lane is gone" in digest


def test_the_archive_says_why_each_row_left_and_links_its_page_not_the_vendor(tmp_path: Path):
    """A row in the Archive says why it left and links the page carrying the
    evidence, not a vendor page that is dead, or worse. It shows no last probe
    pass — a probe anchored on a page that outlives the offer passes after the
    vendor's end date — and never says a row its vendor's date archived
    "stopped verifying"."""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    retired = make(id="gone", name="Gone", url="https://gone.example",
                   retired_on=TODAY - timedelta(days=30), last_verified=TODAY - timedelta(days=10))
    save_registry(reg, [make(), retired])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    archive = text.split("## 📦 Archive")[1].split("\n## ")[0]
    assert "[Gone](https://mvalentsev.github.io/awesome-free-ai-coding/providers/gone/)" in archive
    assert "vendor-announced shutdown on 2026-06-19" in archive
    assert "https://gone.example" not in archive
    assert "2026-07-09" not in archive
    assert "stopped verifying" not in archive


def test_the_archive_lists_the_latest_departure_first():
    older = make(id="older", name="Older", retired_on=TODAY - timedelta(days=40))
    newer = make(id="newer", name="Newer", delisted={"on": TODAY - timedelta(days=2), "reason": "taken off"})
    assert [r["name"] for r in build_context([older, make(), newer], TODAY)["archived"]] == ["Newer", "Older"]


def test_rendering_refuses_a_registry_that_lost_a_row_the_history_recorded(tmp_path: Path):
    """The page is where a deleted row would silently disappear from, so the
    render is the last place that can refuse it: a row leaves through the Archive."""
    from test_history import append_history
    from freetier_radar.models import save_registry
    save_registry(tmp_path / "registry.yaml", [make()])
    append_history(tmp_path / "history.jsonl", [ev(), ev(id="gone", name="Gone")])
    with pytest.raises(ValueError, match="gone"):
        render_readme(tmp_path / "registry.yaml", Path("templates"), tmp_path / "README.md", today=TODAY)
    with pytest.raises(ValueError, match="gone"):
        render_artifacts(tmp_path / "registry.yaml", tmp_path, today=TODAY)


def test_picks_answer_by_need_from_the_registry():
    """Every pick is the top of a section in the registry's own order, card rows
    left out, so a row that dies takes its recommendation with it; frontier
    crosses sections, ordered by how many frontier families a row hands over."""
    entries = [
        make(id="api-1", name="Api1", rank=10, models=[{"family": "f-1", "tier": "frontier"}]),
        # rank orders a row inside its section only; across sections the
        # frontier answer leads with whoever hands over the most such families
        make(id="api-2", name="Api2", rank=20,
             models=[{"family": "f-4", "tier": "frontier"}, {"family": "f-5", "tier": "frontier"}]),
        make(id="api-3", name="Api3", rank=30),
        make(id="api-4", name="Api4", rank=40),
        # a card is what this block promises nobody needs
        make(id="api-card", name="ApiCard", rank=1, card_required=True,
             models=[{"family": "f-2", "tier": "frontier"}]),
        make(id="agent", name="Agent", rank=5, category="agent-cli",
             models=[{"family": "f-3", "tier": "frontier"}, {"family": "s-1"}]),
        # a superseded family is no longer what the row hands you
        make(id="old", name="Old", rank=99, category="agent-cli",
             models=[{"family": "f-old", "tier": "frontier", "superseded_by": "f-new"}]),
        make(id="agg", name="Agg", rank=1, category="aggregator"),
        make(id="trial", name="Trial", rank=1, category="trial"),
        make(id="trial-card", name="TrialCard", rank=0, category="trial", card_required=True),
        make(id="keyless", name="Keyless", rank=50,
             api={"base_url": "https://k.example/v1", "auth": "none", "model_ids": ["m"]}),
    ]
    picks = build_context(entries, TODAY)["picks"]
    # capped, ranked, and never a row that asks for a card
    assert [p["name"] for p in picks["apis"]] == ["Api1", "Api2", "Api3"]
    # the frontier answer names the families that earn it, across sections
    assert [(p["name"], p["families"]) for p in picks["frontier"]] == [
        ("Api2", ["f-4", "f-5"]), ("Agent", ["f-3"]), ("Api1", ["f-1"])]
    assert [p["name"] for p in picks["aggregators"]] == ["Agg"]
    assert [p["name"] for p in picks["keyless"]] == ["Keyless"]
    assert [p["name"] for p in picks["trials"]] == ["Trial"]


def test_picks_are_capped_at_the_same_three_per_need():
    entries = [make(id=f"a{i}", name=f"A{i}", rank=i) for i in range(6, 0, -1)]
    picks = build_context(entries, TODAY)["picks"]
    assert [p["name"] for p in picks["apis"]] == ["A1", "A2", "A3"]
    assert picks["frontier"] == [] and picks["keyless"] == []


def test_picks_render_between_the_starters_and_the_list(tmp_path: Path):
    from freetier_radar.models import save_registry
    entries = [
        make(id="agent", name="Agent", rank=5, category="agent-cli",
             models=[{"family": "f-3", "tier": "frontier"}]),
        make(id="api-1", name="Api1", rank=10),
        make(id="agg", name="Agg", rank=1, category="aggregator"),
    ]
    reg = tmp_path / "registry.yaml"
    save_registry(reg, entries)
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    hero = text.split("## 🚀 Start here")[1].split("## 📋 The list")[0]
    assert "**Or pick by what you need:**" in hero
    assert "- **Frontier-tier models on a $0 plan** — [Agent](https://x.ai) `f-3`" in hero
    assert "[Api1](https://x.ai)" in hero and "[Agg](https://x.ai)" in hero
    # a need nobody on the registry answers is not a line that says so
    assert "No account at all" not in hero.split("**Or pick by what you need:**")[1]
    assert "asks for no card" not in hero.split("**Or pick by what you need:**")[1]


def test_the_readme_opens_on_the_hero_and_a_phone_is_served_the_narrow_one(tmp_path: Path):
    """The top of the README is one picture drawn from the list, and the first
    <source> hands a phone the narrow one by width alone, and the narrow picture
    follows the theme itself. What the picture shows is in its alt text, figures and all."""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="a", name="A", models=[{"family": "m"}]),
                        make(id="b", name="B", category="agent-cli", card_required=True)])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    hero = text.split("## 🚀 Start here")[0]
    sources = re.findall(r'<source media="([^"]+)" srcset="([^"]+)">', hero)
    assert sources == [("(max-width: 600px)", "assets/readme/hero-narrow.svg")]
    img = re.search(r'<img alt="([^"]+)" src="assets/readme/hero.svg" width="860">', hero)
    assert img and "2 live offers, 1 need no card, 1 free models" in img.group(1)
    assert not any(line.startswith("| **") for line in hero.splitlines())


def test_the_render_draws_the_pictures_beside_the_readme(tmp_path: Path):
    """One dot per live row, a section to a colour: the render draws them from
    the same rows the page lists, so the picture cannot show a row the list
    dropped."""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="a", name="A"), make(id="b", name="B", category="agent-cli"),
                        make(id="c", name="C", category="agent-cli"),
                        make(id="gone", name="Gone", probe_failures=5)])
    render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    drawn = sorted(p.name for p in (tmp_path / "assets" / "readme").glob("hero*.svg"))
    assert drawn == ["hero-narrow.svg", "hero.svg"]
    for name in drawn:
        svg = (tmp_path / "assets" / "readme" / name).read_text(encoding="utf-8")
        assert svg.count('<circle class="dot agents"') == 2
        assert svg.count('<circle class="dot apis"') == 1
        assert svg.count('<circle class="dot ') == 3


def test_the_check_reports_a_picture_drawn_from_another_list(tmp_path: Path):
    import shutil
    from freetier_radar.models import save_registry
    from freetier_radar.render import check_rendered, render_all
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="a", name="A")])
    render_all(reg, Path("templates"), tmp_path, today=TODAY, contributing_from=Path("."))
    shutil.copyfile(Path('pyproject.toml'), tmp_path / 'pyproject.toml')
    hero = tmp_path / "assets" / "readme" / "hero.svg"
    hero.write_text(hero.read_text(encoding="utf-8").replace("live offers", "live deals"),
                    encoding="utf-8")
    (tmp_path / "assets" / "readme" / "hero-old.svg").write_text("<svg/>", encoding="utf-8")
    stale = check_rendered(reg, Path("templates"), tmp_path, today=TODAY)
    assert "assets/readme/hero.svg" in stale and "assets/readme/hero-old.svg" in stale


def test_the_start_blocks_are_lists_like_the_rows(tmp_path: Path):
    """The agents and the picks are list items, not tables: a phone gives a
    table the screen's width and no more, and a models column a third of it
    wide breaks the models at every hyphen. A list item takes the whole width."""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="ag", name="Ag", category="agent-cli",
                             models=[{"family": "m-1"}, {"family": "m-2"}]),
                        make(id="api", name="Api")])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    start = text.split("## 🚀 Start here")[1].split("## 📋 The list")[0]
    assert ("\n- **[Ag](https://x.ai)** — `m-1`\u00a0· `m-2`"
            "<br><sub>Training policy not established.</sub>\n") in start
    assert "\n- **Free API access** — [Api](https://x.ai)\n" in start
    assert "| Agent |" not in start and "| I want… |" not in start


def test_a_starter_names_its_strongest_models_first_and_links_the_rest():
    """An agent in Start here leads with the models a reader comes for — frontier
    and strong, then notable, each group in the row's order — and names a few,
    linking its page for the rest, so a phone shows the line at a glance."""
    from freetier_radar.render import README_STARTER_MODELS, _shared_facts
    families = [{"family": "plain-1"}, {"family": "good", "tier": "notable", "aa_model": "good"},
                {"family": "plain-2"}, {"family": "best", "tier": "strong", "aa_model": "best"},
                {"family": "plain-3"}, {"family": "plain-4"}]
    starter, = _shared_facts([make(id="ag", name="Ag", category="agent-cli", models=families)],
                             TODAY)["starters"]
    assert README_STARTER_MODELS == 4
    assert starter["families"] == ["best", "good", "plain-1", "plain-2"]
    assert starter["more"] == 2


def test_a_registry_with_nothing_to_pick_renders_no_picks_table(tmp_path: Path):
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="paid", name="Paid", card_required=True)])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    assert "Or pick by what you need" not in text


def test_a_lane_that_wants_a_session_id_per_conversation_stays_out_of_the_static_configs(
        tmp_path: Path):
    """A lane that wants a stable id per conversation in a header of its own
    cannot be called by an entry written once, which cannot mint one: the row
    is left out of litellm.yaml and opencode.json, and everything that tells a
    reader how to connect names the header instead."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import build_llms_txt, build_provider_page
    zen = api_entry(id="zen", name="Zen", api={
        "base_url": "https://zen.example/v1", "key_url": "https://zen.example/auth",
        "model_ids": ["free-a"], "session_header": "x-zen-session"})
    plain = api_entry(id="plain", name="Plain", models=[{"family": "m"}],
                      api={"base_url": "https://api.x.ai/v1", "model_ids": ["m"]})
    entries = [zen, plain]

    assert [m["model_name"] for m in build_litellm_config(entries, TODAY)["model_list"]] == [
        "plain/m"]
    assert set(build_opencode_config(entries, TODAY)["provider"]) == {"plain"}

    env = build_env_example(entries, TODAY)
    assert 'export ZEN_API_KEY=""' in env
    assert "x-zen-session" in env.split("# ── Zen")[1].split("# ──")[0]

    by_name = {c["name"]: c for c in build_context(entries, TODAY)["connections"]}
    assert "`x-zen-session`" in by_name["Zen"]["auth"]
    assert "session" not in by_name["Plain"]["auth"]

    assert "- Session header: `x-zen-session`" in build_provider_page(zen, [], TODAY)
    assert "x-zen-session" in build_llms_txt(entries, TODAY)

    reg = tmp_path / "registry.yaml"
    save_registry(reg, entries)
    render_artifacts(reg, tmp_path, today=TODAY)
    litellm = (tmp_path / "configs" / "litellm.yaml").read_text(encoding="utf-8")
    assert "zen/free-a" not in litellm
    assert "# Left out: Zen" in litellm and "x-zen-session" in litellm
    assert "plain/m" in litellm


def test_claude_code_picks_and_connections_come_from_the_anthropic_field(tmp_path: Path):
    """"Claude Code on a free lane" is a gateway whose vendor documents an
    Anthropic-format route: the picks table, the connection table and the shell
    file all read the row's `anthropic_base_url`, so a route the probe reports
    gone leaves all three."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import build_claude_code_sh
    entries = [
        make(id="gw-one", name="GwOne", rank=10, category="aggregator",
             api={"base_url": "https://one.example/v1", "key_url": "https://one.example/keys",
                  "anthropic_base_url": "https://one.example",
                  "model_ids": ["vendor/model-a:free", "vendor/model-b:free"]}),
        make(id="gw-card", name="GwCard", rank=1, category="aggregator", card_required=True,
             free_part="unnamed",
             api={"base_url": "https://card.example/v1", "anthropic_base_url": "https://card.example"}),
        make(id="gw-plain", name="GwPlain", rank=5, category="aggregator",
             api={"base_url": "https://plain.example/v1"}),
        make(id="gw-noids", name="GwNoIds", rank=20,
             api={"base_url": "https://noids.example/v1", "anthropic_base_url": "https://noids.example/anthropic"}),
    ]
    ctx = build_context(entries, TODAY)
    assert [p["name"] for p in ctx["picks"]["claude_code"]] == ["GwOne", "GwNoIds"]
    by_name = {c["name"]: c for c in ctx["connections"]}
    assert by_name["GwOne"]["anthropic_base_url"] == "https://one.example"
    assert by_name["GwPlain"]["anthropic_base_url"] == ""

    sh = build_claude_code_sh(entries, TODAY)
    assert "claude-gw-one()" in sh and "claude-gw-noids()" in sh and "claude-gw-card()" in sh
    assert "claude-gw-plain" not in sh
    assert "#    callable ids: vendor/model-a:free, vendor/model-b:free" in sh
    assert "ANTHROPIC_MODEL=<model id>" in sh
    assert f"#    Free offer conditions: {provider_page_url('gw-card')}" in sh
    def body(name: str) -> str:
        return sh.split(f"{name}() {{")[1].split("\n}\n")[0]

    block = body("claude-gw-one")
    assert 'ANTHROPIC_BASE_URL="https://one.example"' in block
    assert 'ANTHROPIC_AUTH_TOKEN="$GW_ONE_API_KEY"' in block
    assert 'ANTHROPIC_API_KEY=""' in block
    assert 'ANTHROPIC_MODEL="vendor/model-a:free"' in block
    assert "ANTHROPIC_MODEL=" not in body("claude-gw-noids")

    reg = tmp_path / "registry.yaml"
    save_registry(reg, entries)
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    hero = text.split("## 🚀 Start here")[1].split("## 📋 The list")[0]
    assert "- **Claude Code on a free lane** — [GwOne](https://x.ai)\u00a0· [GwNoIds](https://x.ai)\n" in hero
    from freetier_radar.render import CONFIGS_README, render_configs_readme
    plug = render_configs_readme(reg, Path("templates"), tmp_path / CONFIGS_README, today=TODAY)
    assert "`https://one.example`" in plug and "claude-code.sh" in plug
    render_artifacts(reg, tmp_path, today=TODAY)
    assert "claude-gw-one()" in (tmp_path / "configs" / "claude-code.sh").read_text(encoding="utf-8")


def test_a_provider_page_carries_the_evidence_and_the_history():
    """Search lands on a question — "groq free tier limits" — not on a list of
    rows. A page per provider answers it with the row's own fields, the
    evidence the probe reads and the row's history, and it is generated, so it
    can never say something the registry stopped backing."""
    from freetier_radar.render import build_provider_page, provider_page_url
    e = make(id="groq-free", name="Groq", limits="30 req/min on the free plan",
             source_urls=["https://x.ai/docs/limits"],
             models=[{"family": "llama-3.3"}, {"family": "old", "superseded_by": "new"}],
             api={"base_url": "https://api.x.ai/v1", "key_url": "https://x.ai/keys",
                  "model_ids": ["llama-3.3-70b"], "anthropic_base_url": "https://x.ai/anthropic",
                  "note": "ids are case-sensitive"})
    events = [Event(ts=datetime(2026, 7, 1, tzinfo=timezone.utc), event=EventType.ADDED,
                    id="groq-free", name="Groq", url="https://x.ai", models=["llama-3.3"],
                    detail="stuff"),
              Event(ts=datetime(2026, 7, 2, tzinfo=timezone.utc), event=EventType.ADDED,
                    id="other", name="Other", url="https://o.ai")]
    page = build_provider_page(e, events, TODAY)
    front = yaml.safe_load(page.split("---\n")[1])
    assert front["permalink"] == "/providers/groq-free/"
    assert "Groq" in front["title"] and "2026-07-19" in front["title"]
    assert "30 req/min" in front["description"]
    # Liquid never sees the vendor's words: a "{{" in a quote cannot break the build
    body = page.split("{% raw %}")[1].split("{% endraw %}")[0]
    assert "30 req/min on the free plan" in body
    assert "`llama-3.3`" in body and "`old`" not in body
    assert "https://api.x.ai/v1" in body and "GROQ_API_KEY" in body and "https://x.ai/keys" in body
    assert "https://x.ai/anthropic" in body and "llama-3.3-70b" in body and "case-sensitive" in body
    assert "https://x.ai/docs/limits" in body and "https://x.ai" in body
    assert "2026-07-01" in body and "stuff" in body and "Other" not in body
    assert provider_page_url("groq-free") == "https://mvalentsev.github.io/awesome-free-ai-coding/providers/groq-free/"


def _history_lines(page: str) -> list[str]:
    block = page.split("## History")[1].split("\n---\n")[0]
    return [line for line in block.splitlines() if line.startswith("- ")]


def test_the_render_records_a_change_before_it_writes_the_pages(tmp_path: Path):
    """The render records every change the commit makes in history.jsonl before
    it writes a page that shows it, so a row added by hand has its history line
    on its page, and in the README's changes, from the first render."""
    from freetier_radar.history import load_history
    from freetier_radar.models import save_registry
    from freetier_radar.render import render_repository

    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="new", name="New", offering="free models, no card")])
    now = datetime(2026, 7, 19, 9, 30, tzinfo=timezone.utc)
    written = render_repository(reg, Path("templates"), tmp_path, today=TODAY, now=now,
                                committed="")

    assert [(e.event, e.id, e.ts) for e in written] == [(EventType.ADDED, "new", now)]
    assert load_history(tmp_path / "history.jsonl") == written
    page = (tmp_path / "providers" / "new.md").read_text(encoding="utf-8")
    assert _history_lines(page) == ["- `2026-07-19` — Added: free models, no card"]
    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "| `2026-07-19` | ➕ Added **[New]" in readme


def test_repository_render_uses_the_utc_day_before_a_local_midnight_retirement(tmp_path, monkeypatch):
    import json
    import freetier_radar.render as render_module
    from freetier_radar.models import save_registry

    class LocalDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 7, 20)

    monkeypatch.setattr(render_module, 'date', LocalDate)
    reg = tmp_path / 'registry.yaml'
    save_registry(reg, [make(retired_on=date(2026, 7, 20))])
    render_module.render_repository(reg, Path('templates'), tmp_path,
        now=datetime(2026, 7, 19, 21, tzinfo=timezone.utc), committed='')
    page = (tmp_path / 'providers/x.md').read_text()
    assert '## What you get' in page
    assert '## Connect' in page
    assert json.loads((tmp_path / 'index.json').read_text())['generated'] == '2026-07-19'
    assert '"event": "archived"' not in (tmp_path / 'history.jsonl').read_text()


def test_an_archived_provider_page_says_so_and_why():
    from freetier_radar.render import build_provider_page
    page = build_provider_page(make(id="dead", name="Dead", probe_failures=3), [], TODAY)
    front = yaml.safe_load(page.split("---\n")[1])
    assert "archived" in front["title"].lower()
    assert "3 failed probes" in page


def test_an_archived_page_is_an_epitaph_not_instructions():
    """An archived row's page carries no Connect section, no provisional flag
    and no "re-verified twice a week" about a row no probe reads, and its title
    never says "stopped verifying" of a row its vendor's date archived."""
    from freetier_radar.render import build_provider_page
    gone = make(id="gone", name="Gone", provisional=True, retired_on=TODAY,
                api={"base_url": "https://api.gone.example/v1", "key_url": "https://gone.example/signup"})
    page = build_provider_page(gone, [], TODAY)
    front = yaml.safe_load(page.split("---\n")[1])
    assert "stopped verifying" not in front["title"]
    assert "## Connect" not in page and "https://gone.example/signup" not in page
    assert "provisional" not in page
    assert "re-verified twice a week" not in page
    assert "No probe reads this row any more" in page


def test_a_row_its_probe_archived_is_still_read_and_its_page_says_so():
    from freetier_radar.render import build_provider_page
    page = build_provider_page(make(id="failing", probe_failures=3), [], TODAY)
    assert "the first probe it passes brings it back" in page


def test_the_page_of_a_row_on_a_blocklisted_domain_links_nowhere_near_it():
    """A row on a blocklisted domain keeps its record as text: no link on this
    site sends a reader, or an agent reading along, to the service, since such
    a page can plant instructions for AI agents."""
    from freetier_radar.render import build_provider_page
    row = make(id="bad", name="Bad", url="https://bad.example", source_urls=["https://bad.example/docs"],
               delisted={"on": TODAY, "reason": "rejected for cause"},
               probe={"type": "page-keywords", "endpoint": "https://bad.example/pricing",
                      "keywords": ["bad-mini-2"]})
    page = build_provider_page(row, [], TODAY, blocked=True)
    assert "](https://bad.example" not in page and "<https://bad.example" not in page
    assert "bad.example" in page


def test_the_providers_index_says_why_each_archived_row_left():
    from freetier_radar.render import build_providers_index
    gone = make(id="gone", name="Gone", retired_on=TODAY - timedelta(days=30),
                last_verified=TODAY - timedelta(days=10))
    archived = build_providers_index([make(), gone], TODAY).split("## Archived")[1]
    assert "vendor-announced shutdown on 2026-06-19" in archived
    assert "2026-07-09" not in archived


def test_the_litellm_command_this_repo_prints_listens_on_localhost_only(tmp_path: Path):
    """LiteLLM's proxy binds 0.0.0.0 unless told otherwise (`--host` defaults to
    it in proxy_cli.py), and the config this repo generates sets no master key,
    so the reader's own provider keys would be open to the whole network: every
    place the command is printed names the loopback address."""
    import re
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(api={"base_url": "https://api.x.ai/v1", "model_ids": ["m"]})])
    render_artifacts(reg, tmp_path, today=TODAY)
    readme = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    header = (tmp_path / "configs" / "litellm.yaml").read_text(encoding="utf-8")
    codex = (tmp_path / "configs" / "codex" / "litellm.config.toml").read_text(encoding="utf-8")
    for text in (header, readme, codex):
        commands = re.findall(r"litellm --config \S+[^`\n]*", text)
        assert commands and all("--host 127.0.0.1" in c for c in commands), commands


def test_every_printed_litellm_command_starts_the_proxy_without_openai_api_key(tmp_path: Path):
    """LiteLLM gives an entry whose own key variable is not set the OPENAI_API_KEY
    of the environment it runs in, and sends it to that entry's lane: a reader's
    OpenAI key would reach a free lane they hold no key for. Every place the
    command is printed runs the proxy with the variable unset, and the site's
    row, which prints no command, says so."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import render_configs_readme, render_site
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(api={"base_url": "https://api.x.ai/v1", "model_ids": ["m"]})])
    render_artifacts(reg, tmp_path, today=TODAY)
    texts = {
        "README.md": render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY),
        "configs/README.md": render_configs_readme(reg, Path("templates"),
                                                   tmp_path / "configs" / "README.md", today=TODAY),
        "litellm.yaml": (tmp_path / "configs" / "litellm.yaml").read_text(encoding="utf-8"),
        "litellm.config.toml": (tmp_path / "configs" / "codex" / "litellm.config.toml")
        .read_text(encoding="utf-8"),
    }
    for name, text in texts.items():
        prefixes = re.findall(r"(env -u OPENAI_API_KEY LITELLM_DANGEROUSLY_PERMIT_WEAK_OR_UNSET_MASTER_KEY=true )?litellm --config", text)
        assert prefixes and all(prefixes), (name, prefixes)
    site = render_site(reg, Path("templates"), tmp_path / "index.html", today=TODAY)
    assert "OPENAI_API_KEY" in site


def test_a_keyed_claude_code_function_stops_while_its_key_is_not_set(tmp_path: Path):
    """With ANTHROPIC_AUTH_TOKEN empty, Claude Code falls back to the next
    credential it holds — the reader's own sign-in included — and sends it to
    the gateway, so a keyed function refuses to start Claude Code until its
    variable is set; a keyless one passes its "none" as before."""
    import shutil
    import subprocess
    from freetier_radar.render import build_claude_code_sh
    shells = [s for s in (shutil.which("bash"), shutil.which("zsh")) if s]
    if not shells:
        pytest.skip("no bash or zsh here")
    keyed = make(id="gw", api={"base_url": "https://gw.example/v1", "model_ids": ["m"],
                               "anthropic_base_url": "https://gw.example"})
    keyless = make(id="open", api={"base_url": "https://open.example/v1", "model_ids": ["m"],
                                   "auth": "none", "anthropic_base_url": "https://open.example"})
    script = tmp_path / "claude-code.sh"
    script.write_text(build_claude_code_sh([keyed, keyless], TODAY), encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "claude"
    fake.write_text('#!/bin/sh\necho "started with token=$ANTHROPIC_AUTH_TOKEN"\n', encoding="utf-8")
    fake.chmod(0o755)
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": str(tmp_path)}
    for shell in shells:
        def run(fn: str, **extra: str) -> subprocess.CompletedProcess:
            return subprocess.run([shell, "-c", f". {script}; {fn}"], env={**env, **extra},
                                  capture_output=True, text=True, timeout=30)
        unset = run("claude-gw")
        assert unset.returncode != 0 and "started" not in unset.stdout, (shell, unset)
        assert "GW_API_KEY" in unset.stderr, (shell, unset.stderr)
        assert run("claude-gw", GW_API_KEY="k").stdout.strip() == "started with token=k", shell
        assert run("claude-open").stdout.strip() == "started with token=none", shell


def test_render_writes_a_page_per_entry_and_removes_the_stale_ones(tmp_path: Path):
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="b", name="B"), make(id="a", name="A", probe_failures=3)])
    providers = tmp_path / "providers"
    providers.mkdir()
    (providers / "gone.md").write_text("a row that left the registry", encoding="utf-8")
    (providers / "notes.txt").write_text("not ours", encoding="utf-8")
    render_artifacts(reg, tmp_path, today=TODAY)
    assert sorted(p.name for p in providers.iterdir()) == ["a.md", "b.md", "checked.md", "index.md", "notes.txt"]
    index = (providers / "index.md").read_text(encoding="utf-8")
    assert yaml.safe_load(index.split("---\n")[1])["permalink"] == "/providers/"
    assert "https://mvalentsev.github.io/awesome-free-ai-coding/providers/b/" in index
    # live rows first, the archive after
    assert index.index("[B]") < index.index("[A]")


def test_the_readme_dates_link_to_the_provider_pages(tmp_path: Path):
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make(id="x", name="X"), make(id="gone", name="Gone", probe_failures=3)])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    assert "[verified 2026-07-19](https://mvalentsev.github.io/awesome-free-ai-coding/providers/x/)" in text
    assert "[Gone](https://mvalentsev.github.io/awesome-free-ai-coding/providers/gone/)" in text
    assert "https://mvalentsev.github.io/awesome-free-ai-coding/providers/" in text
    index = build_index([make()], TODAY)
    assert index["entries"][0]["page"] == "https://mvalentsev.github.io/awesome-free-ai-coding/providers/x/"


def test_the_evidence_line_names_the_keywords_that_live_in_the_page_data():
    """A row anchored on bytes a reader never sees, the page's own data, names
    those keywords in its evidence line, not an empty "anchored on "."""
    from freetier_radar.render import build_provider_page
    probe = {"type": "page-keywords", "endpoint": "https://x.ai", "keywords": [],
             "machinery_keywords": ['"name":"free"', '"basic_usage_limit":3']}
    page = build_provider_page(make(probe=probe), [], TODAY)
    assert 'anchored on `"name":"free"`, `"basic_usage_limit":3` in the page\'s own data' in page
    both = build_provider_page(make(probe={**probe, "keywords": ["5000 / month"]}), [], TODAY)
    assert 'anchored on `5000 / month` and `"name":"free"`, ' \
           '`"basic_usage_limit":3` in the page\'s own data' in both


def test_evidence_combines_id_and_name_checks_only_for_the_same_catalog(tmp_path):
    from freetier_radar.models import load_registry, save_registry
    from freetier_radar.render import build_provider_page

    catalog = 'https://x.ai/v1/models'
    separate = 'https://x.ai/checkpoints'
    probe = {**BASE['probe'], 'catalog': catalog}
    for name_source in (catalog, separate):
        row = make(probe={**probe, 'model_name_source': name_source},
                   api={'base_url': 'https://x.ai/v1', 'model_ids': ['x-mini-2']})
        evidence = next(line for line in build_provider_page(row, [], TODAY).splitlines()
                        if line.startswith('- Probe:'))
        assert evidence.count(catalog) == 1
        if name_source == separate:
            assert f'ids checked in <{catalog}>; model names checked in <{separate}>' in evidence
        else:
            assert f'ids and model names checked in <{catalog}>' in evidence
        path = tmp_path / 'registry.yaml'
        save_registry(path, [row])
        saved = yaml.safe_load(path.read_text())['entries'][0]['probe']
        assert saved['model_name_source'] == ('catalog' if name_source == catalog else separate)
        assert load_registry(path)[0].probe.model_inventory_source == name_source


def test_the_evidence_line_names_the_lane_a_family_must_sit_in():
    """A lane document lists paid models too, so the evidence line names the
    lane: "the models catalog at" that URL would tell a reader every model in it
    is the evidence."""
    from freetier_radar.render import build_provider_page
    probe = {"type": "api-models", "endpoint": "https://x.ai/recommended-models", "lane": "free"}
    page = build_provider_page(make(probe=probe), [], TODAY)
    evidence = next(line for line in page.splitlines() if line.startswith("- Probe:"))
    assert "`free`" in evidence and "<https://x.ai/recommended-models>" in evidence


# ---- llms.txt: the whole list as one text file an LLM search can read


def _api(**kw) -> dict:
    return {"base_url": "https://x.ai/v1", "auth": "none", "openai_compatible": True, **kw}


def test_llms_txt_opens_with_the_title_and_links_the_machine_readable_files():
    from freetier_radar.render import build_llms_txt
    text = build_llms_txt([make()], TODAY)
    assert text.startswith("# awesome-free-ai-coding\n\n> ")
    assert "2026-07-19" in text.split("\n\n")[1]
    assert "https://mvalentsev.github.io/awesome-free-ai-coding/index.json" in text
    assert FEED_URL in text
    assert "https://mvalentsev.github.io/awesome-free-ai-coding/providers/" in text


def test_llms_txt_lists_live_rows_under_their_section_and_archived_rows_apart():
    from freetier_radar.render import build_llms_txt
    live = make(id="x", name="X", offering="stuff", api=_api(),
                models=[{"family": "a"}, {"family": "old", "superseded_by": "a"}])
    gone = make(id="gone", name="Gone", probe_failures=3)
    text = build_llms_txt([live, gone], TODAY)
    assert "## LLM APIs with free tier" in text
    line = next(l for l in text.splitlines() if l.startswith("- [X]"))
    assert line.startswith("- [X](https://mvalentsev.github.io/awesome-free-ai-coding/providers/x/): stuff")
    assert "no card" in line and "no key" in line and "https://x.ai/v1" in line
    assert "`a`" in line and "old" not in line
    archived = text.split("## Archived")[1]
    assert "- [Gone](https://mvalentsev.github.io/awesome-free-ai-coding/providers/gone/)" in archived
    assert "[X]" not in archived


def test_llms_txt_says_why_an_archived_row_left():
    from freetier_radar.render import build_llms_txt
    text = build_llms_txt([make(), make(id="gone", name="Gone", probe_failures=3)], TODAY)
    assert "stopped answering their probe" not in text
    assert "no longer listed — 3 failed probes in a row, last passed 2026-07-19" in text


def test_index_json_says_why_an_archived_row_left():
    rows = build_index([make(), make(id="gone", retired_on=TODAY)], TODAY)["entries"]
    assert "archived_because" not in rows[0]
    assert rows[1]["archived_because"] == "vendor-announced shutdown on 2026-07-19"


def test_llms_txt_says_when_a_row_wants_a_card_or_a_key():
    from freetier_radar.render import build_llms_txt
    row = make(card_required=True, api=_api(auth="api-key", key_url="https://x.ai/keys"))
    line = next(l for l in build_llms_txt([row], TODAY).splitlines() if l.startswith("- [X]"))
    assert "card required" in line
    assert "key from https://x.ai/keys" in line
    assert "no key" not in line


def test_the_readme_links_the_browse_page_and_llms_txt(tmp_path: Path):
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [make()])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    assert "https://mvalentsev.github.io/awesome-free-ai-coding/browse.html" in text
    assert "[`llms.txt`](llms.txt)" in text


NOTICE = {"since": "2026-07-18", "text": "The vendor refuses every client but its own.",
          "url": "https://github.com/zen/zen/issues/1"}


def _noticed(**api) -> Entry:
    return make(id="zen", name="Zen", rank=1, api={
        "base_url": "https://zen.example/v1", "auth": "none", "model_ids": ["free-a"],
        "note": "rate-limited per IP", "notice": NOTICE, **api})


def test_broken_routes_stay_out_of_setup_and_pools():
    from freetier_radar.render import build_litellm_config, build_opencode_config, _site_client_configs
    row = _noticed(anthropic_base_url="https://zen.example")

    assert "claude" not in build_index([row], TODAY)["entries"][0]["search"]["flags"]
    assert not build_context([row], TODAY)["quickstart"]
    assert not build_litellm_config([row], TODAY)["model_list"]
    assert not build_opencode_config([row], TODAY)["provider"]
    assert not any(_site_client_configs([row], TODAY).values())


def test_a_notice_reaches_every_place_that_tells_a_reader_how_to_connect(tmp_path: Path):
    """A reader copying the base URL from the connection table, landing on the
    provider page from a search, or asking a model that read llms.txt meets the
    same lane — so each of them carries the notice, not only the quickstart."""
    from freetier_radar.render import build_llms_txt, build_provider_page
    row = _noticed()
    note = build_context([row], TODAY)["connections"][0]["note"]
    assert note.startswith("⚠️ <sub>**Does not work as published since "
                           "[2026-07-18](https://github.com/zen/zen/issues/1).**</sub><br>")
    assert "The vendor refuses every client but its own." in note
    assert note.index("refuses every client") < note.index("rate-limited per IP")

    page = build_provider_page(row, [], TODAY)
    body = page.split("{% raw %}")[1].split("## What you get")[0]
    assert "**live**" not in body
    assert f"last verified by a probe on {row.last_verified}" in body
    assert ("> ⚠️ **Does not work as published since [2026-07-18]"
            "(https://github.com/zen/zen/issues/1).** The vendor refuses every client but its own."
            ) in body

    line = next(l for l in build_llms_txt([row], TODAY).splitlines() if l.startswith("- [Zen]"))
    assert ("no key; does not work as published since 2026-07-18: "
            "The vendor refuses every client but its own") in line


def test_quickstart_skips_broken_route_and_recovers_after_review():
    other = make(id="other", rank=2, api={"base_url": "https://other.example", "auth": "none",
                                          "model_ids": ["ok"]})
    assert build_context([_noticed(), other], TODAY)["quickstart"]["model_id"] == "ok"
    assert build_context([_noticed(notice=None), other], TODAY)["quickstart"]["model_id"] == "free-a"


def _own_ua(**api) -> Entry:
    return make(id="zen", name="Zen", rank=1, api={
        "base_url": "https://zen.example/v1", "auth": "none", "model_ids": ["free-a"],
        "session_header": "x-zen-session", "client_user_agent": True, **api})


def test_the_quickstart_curl_names_its_own_user_agent_where_the_lane_asks_for_one(tmp_path: Path):
    """curl sends `curl/8.x` unless told otherwise — the "generic SDK or
    HTTP-library name" OpenCode's client rules exclude — so on a lane that asks
    for a client's own User-Agent the command names itself; a lane that does
    not ask keeps the shorter command."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import QUICKSTART_USER_AGENT
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [_own_ua()])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    curl = text.split("```bash\n")[1].split("```")[0]
    assert f"  -H 'User-Agent: {QUICKSTART_USER_AGENT}' \\\n" in curl
    assert curl.index("User-Agent") < curl.index("x-zen-session")
    assert QUICKSTART_USER_AGENT.split("/")[0] and "/" in QUICKSTART_USER_AGENT

    save_registry(reg, [_own_ua(client_user_agent=False)])
    plain = render_readme(reg, Path("templates"), tmp_path / "README2.md", today=TODAY)
    assert "User-Agent" not in plain.split("```bash\n")[1].split("```")[0]


def test_every_place_that_tells_a_reader_how_to_connect_names_both_headers():
    from freetier_radar.render import build_llms_txt, build_provider_page
    row = _own_ua()
    auth = build_context([row], TODAY)["connections"][0]["auth"]
    assert "your client's own `User-Agent`" in auth and "`x-zen-session` per conversation" in auth

    page = build_provider_page(row, [], TODAY)
    assert ("- User-Agent: your client's own name and version, such as `my-coding-agent/1.0` — not an "
            "SDK's or an HTTP library's") in page

    line = next(l for l in build_llms_txt([row], TODAY).splitlines() if l.startswith("- [Zen]"))
    assert "every request names its client in its own User-Agent" in line


def _trial(**api) -> Entry:
    return make(id="trial", name="Trial", rank=5, api={
        "base_url": "https://api.trial.example/v1", "key_url": "https://trial.example/docs",
        "model_ids": ["qwen-27b"], "public_key": "lt-trial-abc", **api})


def test_a_public_key_reaches_every_place_that_tells_a_reader_how_to_connect():
    """A reader copying the base URL from the connection table, landing on the
    provider page from a search, sourcing the env example or asking a model that
    read llms.txt needs the key the vendor prints for anyone — and needs to know
    it is the vendor's own, from the vendor's page, and not somebody's secret."""
    from freetier_radar.render import build_llms_txt, build_provider_page
    row = _trial()
    auth = build_context([row], TODAY)["connections"][0]["auth"]
    assert "`TRIAL_API_KEY`" in auth and "`lt-trial-abc`" in auth

    env = build_env_example([row], TODAY)
    assert 'export TRIAL_API_KEY="lt-trial-abc"' in env

    page = build_provider_page(row, [], TODAY)
    key_line = next(l for l in page.splitlines() if l.startswith("- Key:"))
    assert "`lt-trial-abc`" in key_line and "https://trial.example/docs" in key_line

    line = next(l for l in build_llms_txt([row], TODAY).splitlines() if l.startswith("- [Trial]"))
    assert "no account" in line and "`lt-trial-abc`" in line and "https://trial.example/docs" in line
    assert "no key" not in line

    config = build_litellm_config([row], TODAY)
    assert {d["model_name"] for d in config["model_list"]} == {"trial/qwen-27b", "free/nokey"}
    assert all(d["litellm_params"]["api_key"] == row.api.public_key for d in config["model_list"])


def test_a_lane_the_vendor_prints_a_key_for_needs_no_account():
    """An account is what a reader with the vendor's public key skips, so the
    row answers "No account at all" beside the keyless ones and counts as
    needing no signup. The README's first command stays a keyless one: it is the
    curl with nothing to paste into it."""
    rows = [_trial(), make(id="keyless", name="Keyless", rank=50,
                             api={"base_url": "https://k.example/v1", "auth": "none",
                                  "model_ids": ["m"]})]
    ctx = build_context(rows, TODAY)
    assert [p["name"] for p in ctx["picks"]["keyless"]] == ["Trial", "Keyless"]
    assert ctx["no_signup_count"] == 2
    assert ctx["quickstart"]["name"] == "Keyless"


def test_the_evidence_line_names_the_index_a_probe_follows():
    """The page a followed index names changes with each release, so the line
    says where the probe starts and what it follows, not a dated URL that would
    be the stale one by the next release."""
    from freetier_radar.render import build_provider_page
    row = make(probe={"type": "page-keywords", "endpoint": "https://x.ai/api/doc-index",
                      "keywords": ["200 credits a day"],
                      "follow": {"field": "Data.TargetPrefix", "suffix": "/dist/limits.md"}})
    line = next(l for l in build_provider_page(row, [], TODAY).splitlines() if l.startswith("- Probe:"))
    assert ("the page the index at <https://x.ai/api/doc-index> names in `Data.TargetPrefix`, "
            "followed by `/dist/limits.md`, anchored on `200 credits a day`") in line


def _mimo_rows() -> list[Entry]:
    """Two rows that name one project: the row that holds it, archived, and a
    placeholder folded into it (`duplicate_of`)."""
    holder = make(id="mimo-code", name="MiMo Code", url="https://mimo.xiaomi.com/coder",
                  offering="Xiaomi's terminal coding agent", retired_on=TODAY)
    folded = make(id="mimocode", name="MiMoCode", url="https://mimocode.ai",
                  offering="Coding agent with free tier", limits="TBD by scout",
                  delisted={"on": TODAY, "reason": "the same project as MiMo Code"},
                  duplicate_of="mimo-code")
    return [holder, folded]


def test_a_folded_row_is_not_a_second_line_in_the_archive():
    """The Archive is what the list carried, one line per service: a row folded
    into another is no second line in it, in llms.txt or in the providers
    index."""
    from freetier_radar.render import build_llms_txt, build_providers_index, build_site_context
    entries = _mimo_rows()
    assert [r["name"] for r in build_context(entries, TODAY)["archived"]] == ["MiMo Code"]
    assert [r["name"] for r in build_site_context(entries, TODAY)["archived"]] == ["MiMo Code"]
    assert "MiMoCode" not in build_llms_txt(entries, TODAY)
    assert "MiMoCode" not in build_providers_index(entries, TODAY)


def test_a_folded_rows_page_sends_the_reader_to_the_row_that_holds_the_service():
    """Its id stays taken — the id is the page's URL — so the page stays, and
    what it says is where the project is. What it must not do is publish the
    claim that was never verified as though the list had carried it."""
    from freetier_radar.render import build_provider_page, provider_page_url
    holder, folded = _mimo_rows()
    page = build_provider_page(folded, [], TODAY, registry=[holder, folded])
    assert f"[MiMo Code]({provider_page_url('mimo-code')})" in page
    assert "## What it offered" not in page and "TBD by scout" not in page
    assert "Coding agent with free tier" not in page
    assert "the same project as MiMo Code" in page


def test_the_row_that_holds_the_service_names_the_id_folded_into_it():
    """So nothing the list published disappears without a word: a reader who
    followed the old link, or the old name, lands here and reads why."""
    from freetier_radar.render import build_provider_page, provider_page_url
    holder, folded = _mimo_rows()
    page = build_provider_page(holder, [], TODAY, registry=[holder, folded])
    assert f"[MiMoCode]({provider_page_url('mimocode')})" in page


def test_the_connection_table_is_a_readme_beside_the_configs(tmp_path: Path):
    """Base URL, key name and the notes that matter, for every live
    OpenAI-compatible API, in configs/README.md: GitHub renders a folder's
    README under its file list, so it sits beside the configs it describes,
    and every link in it is written from there."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import CONFIGS_README, PAGES_URL, render_configs_readme
    assert CONFIGS_README == "configs/README.md"
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [api_entry(id="groq-free", name="Groq",
                                  api={"base_url": "https://api.x.ai/v1", "key_url": "https://x.ai/keys",
                                       "anthropic_base_url": "https://api.x.ai"}),
                        make(id="plain", name="Plain")])
    out = tmp_path / CONFIGS_README
    text = render_configs_readme(reg, Path("templates"), out, today=TODAY)
    assert out.read_text(encoding="utf-8") == text
    assert "| Provider | Base URL | Key env var | Get a key |" in text
    assert f"**[Groq]({PAGES_URL}/providers/groq-free/)**" in text
    assert "`https://api.x.ai/v1`" in text and "Anthropic format: `https://api.x.ai`" in text
    assert "`GROQ_API_KEY`" in text and "[key](https://x.ai/keys)" in text
    assert "Plain" not in text
    # written from configs/: the files beside it by name, the rest one level up
    for link in ("[`opencode.json`](opencode.json)", "[`litellm.yaml`](litellm.yaml)",
                 "[`claude-code.sh`](claude-code.sh)",
                 "[`free-llm.env.example`](free-llm.env.example)",
                 "[`../llms.txt`](../llms.txt)", "[`../index.json`](../index.json)",
                 "(../README.md)", "(../registry.yaml)", f"{PAGES_URL}/#connections"):
        assert link in text, link
    assert "do not edit" in text.lower()


def test_a_provider_page_offers_the_call_that_checks_a_key_in_the_readers_own_terminal():
    """"Does my key work here?" is answered by a command the reader runs, with
    the key read from their own environment — never by a page that asks for
    it. A keyless lane needs no header, a key the vendor prints for anyone is
    its own, and an endpoint that is not OpenAI-shaped gets no command a reader
    could not run."""
    from freetier_radar.render import build_provider_page, env_var
    keyed = build_provider_page(make(id="keyed-free", api={
        "base_url": "https://k.ai/v1/", "key_url": "https://k.ai/keys", "model_ids": ["k-1", "k-2"]}),
        [], TODAY)
    assert (f"Try it from your terminal with your key in `{env_var('keyed-free')}` — it goes "
            "from your machine to the vendor and nowhere else:") in keyed
    assert ("```sh\ncurl -s https://k.ai/v1/chat/completions \\\n"
            f'  -H "Authorization: Bearer ${env_var("keyed-free")}" \\\n'
            "  -H 'Content-Type: application/json' \\\n"
            """  -d '{"model":"k-1","messages":[{"role":"user","content":"2+2? MAKE NO MISTAKES."}]}'\n```""") in keyed
    keyless = build_provider_page(make(id="open", api={
        "base_url": "https://o.ai/v1", "auth": "none", "model_ids": ["o-1"]}), [], TODAY)
    assert "the lane takes no key" in keyless and "Authorization" not in keyless
    public = build_provider_page(make(id="pub", api={
        "base_url": "https://p.ai/v1", "public_key": "pk-123", "key_url": "https://p.ai/key",
        "model_ids": ["p-1"]}), [], TODAY)
    assert '-H "Authorization: Bearer pk-123"' in public
    odd = build_provider_page(make(id="odd", api={
        "base_url": "https://x.ai/api", "openai_compatible": False, "model_ids": ["x-1"]}), [], TODAY)
    assert "Try it from your terminal" not in odd


def test_a_row_that_can_list_no_id_says_why_and_checks_the_key_on_the_catalog():
    """Where the vendor publishes no id a request carries, the page says why,
    and the key is checked against the catalog, which answers only a key."""
    import pytest
    from pydantic import ValidationError
    from freetier_radar.render import build_provider_page, env_var
    page = build_provider_page(make(id="shy", api={
        "base_url": "https://s.ai/v1/", "no_ids": "the catalog answers only a key"}), [], TODAY)
    assert "- Callable ids: none listed — the catalog answers only a key" in page
    assert ("```sh\ncurl -s https://s.ai/v1/models \\\n"
            f'  -H "Authorization: Bearer ${env_var("shy")}"\n```') in page
    with pytest.raises(ValidationError, match="no_ids"):
        make(id="both", api={"base_url": "https://s.ai/v1", "model_ids": ["s-1"], "no_ids": "none"})


SCORES = {"read_on": "2026-07-18", "source": "https://artificialanalysis.ai/leaderboards/models",
          "top": {"slug": "claude-opus-5-5", "name": "Claude Opus 5.5 (Adaptive Reasoning, Max Effort)",
                  "index": 57.6},
          "median": 13.2,
          "families": {"glm-5.3": {"slug": "glm-5-3", "index": 44.8, "estimated": False},
                       "kimi-k3": {"slug": "kimi-k3", "index": 45.9, "estimated": True}}}


def _strong_rows() -> list[Entry]:
    return [make(id="a", name="A", models=[{"family": "glm-5.3", "tier": "strong", "aa_model": "glm-5-3"}]),
            make(id="b", name="B", models=[{"family": "glm-5.3", "tier": "strong", "aa_model": "glm-5-3"},
                                           {"family": "kimi-k3", "tier": "strong", "aa_model": "kimi-k3"}])]


def test_readme_and_site_link_the_leaderboard_that_supplied_the_scores(tmp_path):
    from freetier_radar.models import save_registry
    from freetier_radar.render import render_site

    registry = tmp_path / "registry.yaml"
    save_registry(registry, _strong_rows())
    source = "https://benchmark.example/current"
    scores = {**SCORES, "source": source, "version": "6.2"}
    readme = render_readme(registry, Path("templates"), tmp_path / "README.md", today=TODAY, scores=scores)
    site = render_site(registry, Path("templates"), tmp_path / "index.html", today=TODAY, scores=scores)
    assert f"]({source}) v{scores['version']} scores, read {scores['read_on']}" in readme
    assert f'<a href="{source}">Artificial Analysis Intelligence' in site
    assert f'<a href="{source}">Intelligence Index</a>, read {scores["read_on"]}' in site
    assert SCORES["source"] not in readme + site


def test_current_free_measurements_keep_the_comparison_and_provider_path_without_strong_tiers(tmp_path):
    from freetier_radar.models import save_registry
    rows=_strong_rows()
    for row in rows:
        for model in row.models:
            model.tier=None
    registry=tmp_path/'registry.yaml'
    save_registry(registry,rows)
    text=render_readme(registry,Path('templates'),tmp_path/'README.md',today=TODAY,scores=SCORES)
    assert 'src="assets/readme/strong.svg"' in text
    assert 'Where each one is free' in text
    assert '[A](https://x.ai)' in text and '[B](https://x.ai)' in text
    svg=(tmp_path/'assets/readme/strong.svg').read_text()
    assert 'glm-5.3' in svg and 'kimi-k3' in svg
    assert '## 📦 Archive' in text and '## 🔧 Plug it into your agent' in text


def test_the_free_models_are_compared_with_the_index_leader_named_separately(tmp_path: Path):
    """The free models are a chart, a bar per model as long as its score,
    drawn from the scores the tiers were read off — and the list of who serves
    each is folded under it, in the chart's order, so the two are one answer."""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, _strong_rows())
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY, scores=SCORES)
    strong = text.split("**Free models, compared.**")[1].split("**Or pick by what you need:**")[0]
    assert '<source media="(max-width: 600px)" srcset="assets/readme/strong-narrow.svg">' in strong
    # a line that opens on <a><picture> is a paragraph to GitHub, which empties the
    # <picture> and serves every reader its fallback: the picture sits in an HTML
    # block
    assert '<div align="center">\n<a href="' in strong
    assert 'src="assets/readme/strong.svg" width="860"' in strong
    assert "<details>" in strong and strong.index("<details>") < strong.index("[`kimi-k3`]")
    # the chart's order: the higher score first
    assert strong.index("[`kimi-k3`]") < strong.index("[`glm-5.3`]")
    chart = (tmp_path / "assets" / "readme" / "strong.svg").read_text(encoding="utf-8")
    assert ">45.9*<" in chart
    assert re.search(r'class="m offers"[^>]*>1</text>', chart)
    assert re.search(r'class="m offers"[^>]*>2</text>', chart)
    assert "Claude Opus 5.5, 57.6" in chart and "(Adaptive" not in chart


def test_without_a_measurement_the_strong_models_stay_a_list(tmp_path: Path):
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, _strong_rows())
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY,
                         scores={**SCORES, "families": {}})
    strong = text.split("**Free models, compared.**")[1].split("**Or pick by what you need:**")[0]
    assert "strong.svg" not in strong and "<details>" not in strong
    assert "- [`glm-5.3`]" in strong
    chart = (tmp_path / "assets" / "readme" / "strong.svg").read_text()
    assert "no current measurements" in chart and 'class="bar ' not in chart


@pytest.mark.parametrize("keep_tiers", [False, True])
def test_render_replaces_old_chart_scores_when_none_can_be_drawn(tmp_path, monkeypatch, keep_tiers):
    from freetier_radar.models import save_registry
    from freetier_radar.render import check_rendered, render_repository
    import freetier_radar.render as renderer
    reg = tmp_path / "registry.yaml"
    rows = _strong_rows()
    save_registry(reg, rows)
    render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY, scores=SCORES)
    if not keep_tiers:
        for row in rows:
            for model in row.models:
                model.tier = None
        save_registry(reg, rows)
    monkeypatch.setattr(renderer, "load_scores", lambda: {**SCORES, "families": {}})
    render_repository(reg, Path("templates"), tmp_path, today=TODAY)
    assert check_rendered(reg, Path("templates"), tmp_path, today=TODAY) == []
    for name in ("strong.svg", "strong-narrow.svg"):
        svg = (tmp_path / "assets/readme" / name).read_text()
        assert "glm-5.3" not in svg and "kimi-k3" not in svg
        assert "<title" in svg and 'role="img"' in svg
    assert "strong.svg" not in (tmp_path / "README.md").read_text()


@pytest.mark.parametrize("existing_files", [False, True])
def test_picture_writer_keeps_only_images_used_by_the_readme_and_site(tmp_path, monkeypatch,
                                                                    existing_files):
    from freetier_radar.models import save_registry
    from freetier_radar.render import render_all
    import freetier_radar.render as renderer

    registry = tmp_path / "registry.yaml"
    save_registry(registry, _strong_rows())
    monkeypatch.setattr(renderer, "load_scores", lambda: SCORES)
    pictures = tmp_path / "assets/readme"
    pictures.mkdir(parents=True)
    unrelated = pictures / "keep.txt"
    unrelated.write_text("not a generated image")
    if existing_files:
        for name in ("hero-light.svg", "strong-dark.svg", "orphan.svg"):
            (pictures / name).write_text("<svg/>")

    render_all(registry, Path("templates"), tmp_path, today=TODAY,
               contributing_from=Path("."))
    pages = (tmp_path / "README.md").read_text() + (tmp_path / "index.html").read_text()
    referenced = set(re.findall(r'(?:src|srcset)="(assets/readme/[^"\s]+\.svg)"', pages))
    assert referenced
    generated = {p.relative_to(tmp_path).as_posix() for p in pictures.glob("*.svg")}
    assert generated == referenced
    assert unrelated.read_text() == "not a generated image"


def test_a_picture_is_described_once_for_the_readme_and_for_itself(tmp_path: Path):
    """The README's alt text and the <title> a screen reader finds in the file
    are one sentence from pictures.py, so the two cannot drift apart; and each
    <picture> names the files readme_pictures draws, which the check compares."""
    from freetier_radar.models import save_registry
    from freetier_radar.render import README_PICTURES
    reg = tmp_path / "registry.yaml"
    save_registry(reg, _strong_rows())
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY, scores=SCORES)
    for name in ("hero", "strong"):
        alt = re.search(rf'<img alt="([^"]+)" src="{README_PICTURES}/{name}\.svg"', text).group(1)
        svg = (tmp_path / README_PICTURES / f"{name}.svg").read_text(encoding="utf-8")
        assert re.search(r"<title[^>]*>(.*?)</title>", svg).group(1) == alt.replace("&", "&amp;")
        named = set(re.findall(rf'{README_PICTURES}/({name}(?:-narrow)?\.svg)', text))
        assert named == {f"{name}.svg", f"{name}-narrow.svg"}
        for filename in named:
            rendered = (tmp_path / README_PICTURES / filename).read_text()
            assert "@media (prefers-color-scheme: dark)" in rendered


def test_a_row_that_needs_a_key_links_where_to_get_one(tmp_path: Path):
    """The step between reading a row and calling it is the key, and the row's
    page is one click from the date: the README line links the vendor's key page
    beside the date, where there is a key to get."""
    keyed = make(id="k", name="Keyed", api={"base_url": "https://api.k.ai/v1", "openai_compatible": True,
                                            "key_url": "https://k.ai/keys", "model_ids": ["m"]})
    keyless = make(id="n", name="Keyless", api={"base_url": "https://api.n.ai/v1", "openai_compatible": True,
                                                "auth": "none", "key_url": "https://n.ai", "model_ids": ["m"]})
    rows = {r["name"]: r for s in build_context([keyed, keyless], TODAY)["sections"] for r in s["rows"]}
    assert rows["Keyed"]["key_url"] == "https://k.ai/keys"
    assert rows["Keyless"]["key_url"] == ""
    from freetier_radar.models import save_registry
    reg = tmp_path / "registry.yaml"
    save_registry(reg, [keyed, keyless])
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    assert "[verified 2026-07-19](https://mvalentsev.github.io/awesome-free-ai-coding/providers/k/)\u00a0· [🔑 key](https://k.ai/keys)" in text
    assert "(https://n.ai)\u00a0·" not in text


def test_the_top_names_the_rows_added_this_week():
    """A list is worth a second visit when it moves, and its changes table is
    folded at the foot of the list: the rows added in the last seven days are
    named near the top, each linking its page, the newest first."""
    rows = [make(id="new", name="New (formerly Newer)"), make(id="older", name="Older"), make(id="old", name="Old")]
    events = [Event(ts=datetime(2026, 7, 18, 9, tzinfo=timezone.utc), event=EventType.ADDED, id="new", name="New"),
              Event(ts=datetime(2026, 7, 13, 9, tzinfo=timezone.utc), event=EventType.ADDED, id="older",
                    name="Older"),
              Event(ts=datetime(2026, 7, 1, 9, tzinfo=timezone.utc), event=EventType.ADDED, id="old", name="Old")]
    ctx = build_context(rows, TODAY, history=events)
    assert [r["name"] for r in ctx["new_rows"]] == ["New", "Older"]
    assert ctx["new_rows"][0]["page"].endswith("/providers/new/")


def test_archived_models_keep_the_recorded_order_in_pages_and_exports():
    from freetier_radar.render import build_provider_page
    entry = make(models=[{"family": "zeta"}, {"family": "alpha"}],
                 last_verified=TODAY - timedelta(days=ARCHIVE_AFTER_DAYS + 1))
    page = build_provider_page(entry, [], TODAY, scores={})
    section = page.split("## Free models it listed")[1].split("\n## ")[0]
    assert "`zeta`, `alpha`" in section
    assert [model["family"] for model in build_index([entry], TODAY, scores={})["entries"][0]["models"]] == ["zeta", "alpha"]


def test_a_wrapped_readme_line_keeps_its_names_whole(tmp_path):
    """A phone wraps the README's lines: a middle dot stays with the name before
    it, a nav label with its emoji, and a new row's name that fits a line stays
    on one."""
    from freetier_radar.models import save_registry
    rows = [make(id="short", name="Baidu Comate", models=[{"family": "a"}, {"family": "b"}]),
            make(id="long", name="Gemini Enterprise Agent Platform express mode")]
    events = [Event(ts=datetime(2026, 7, 18, 9, tzinfo=timezone.utc), event=EventType.ADDED,
                    id=r.id, name=r.name) for r in rows]
    names = [r["name"] for r in build_context(rows, TODAY, history=events)["new_rows"]]
    assert names == ["Baidu\u00a0Comate", "Gemini Enterprise Agent Platform express mode"]
    reg = tmp_path / "registry.yaml"
    save_registry(reg, rows)
    text = render_readme(reg, Path("templates"), tmp_path / "README.md", today=TODAY)
    assert "[🔌&nbsp;APIs]" in text and "[🔧&nbsp;Plug&nbsp;it&nbsp;in]" in text
    assert "`a`\u00a0· `b`" in text
    assert " · " not in text.split("```mermaid")[0] + text.split("```mermaid")[1].split("```", 1)[1]


def test_documented_output_cap_follows_the_exact_client_id():
    from freetier_radar.render import build_provider_page

    row = api_entry(api={
        "base_url": "https://api.x.ai/v1", "model_ids": ["alpha", "beta"],
        "note": "Use your dashboard key.",
        "opencode_output_sources": {"alpha": {
            "source": "https://x.ai/docs", "quote": "A max_tokens above 768 is answered with 400",
            "alias_quote": "max_tokens Limit on the number of response tokens. max_completion_tokens is understood the same way.",
        }},
    })
    models = build_opencode_config([row], TODAY)["provider"][row.id]["models"]
    assert models["alpha"]["options"] == {"max_completion_tokens": 768, "max_tokens": 768}
    assert "limit" not in models["alpha"] and "options" not in models["beta"]
    deployments = build_litellm_config([row], TODAY)["model_list"]
    assert [d["litellm_params"].get("max_tokens") for d in deployments] == [768, None]
    page = build_provider_page(row, [], TODAY)
    assert "Use your dashboard key. For alpha, set max_tokens to 768 or less." in page
    assert "For beta" not in page
