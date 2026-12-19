"""freetier-bars: when a model a lane has served free for two weeks earns its family."""
import os
import subprocess
from datetime import date
from pathlib import Path

import httpx
import pytest
import respx
import yaml

from freetier_radar.bars import arrivals, main, report, vendor_dates, waiting
from freetier_radar.models import save_registry

from test_prober import NGC_SEARCH, ngc_endpoint, ngc_search
from test_render import make as _make

TODAY = date(2026, 9, 24)


def make(**kw):
    """A row verified this week, so not archived (an archived row is owed
    nothing), whose free part is models unless the test says otherwise."""
    return _make(last_verified=kw.pop("last_verified", date(2026, 9, 21)),
                 free_part=kw.pop("free_part", "models"), **kw)
LANE = {"type": "api-models", "endpoint": "https://x.ai/v1/models", "free_marker": ":free",
        "require_zero_price": True}


def _git(repo: Path, *args: str, day: str | None = None) -> None:
    env = dict(os.environ)
    if day:
        env.update(GIT_AUTHOR_DATE=f"{day}T12:00:00Z", GIT_COMMITTER_DATE=f"{day}T12:00:00Z")
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null",
                    *args], cwd=repo, check=True, env=env, capture_output=True)


def _commit(repo: Path, rows: dict[str, list[str]], day: str,
            free_parts: dict[str, str] | None = None, *,
            row_fields: dict[str, dict] | None = None) -> None:
    """One committed registry.yaml whose rows carry these ids, dated `day`."""
    entries = [{"id": rid, "free_part": (free_parts or {}).get(rid, "models"),
                "api": {"model_ids": ids}, **(row_fields or {}).get(rid, {})}
               for rid, ids in rows.items()]
    (repo / "registry.yaml").write_text(yaml.safe_dump({"entries": entries}), encoding="utf-8")
    _git(repo, "add", "registry.yaml", day=day)
    _git(repo, "commit", "-q", "-m", day, day=day)


def test_age_restarts_when_the_advertised_lane_ends_or_changes(tmp_path):
    _git(tmp_path, "init", "-q")
    rows = {rid: ["same-id"] for rid in ("delisted", "retired", "switched", "peer")}
    deadlines = {
        "calendar-ended": "2026-08-19",
        "timed-ended": "2026-08-20T14:59:59+03:00",
        "renewed-today": "2026-08-20",
        "renewed-at-deadline": "2026-08-20T15:00:00+03:00",
    }
    initial_ids = [*deadlines, "missing"]
    final_ids = [*initial_ids, "introduced"]
    client_ids = ["client-ended", "client-continuous"]
    source = "https://x.ai/pricing"
    _commit(tmp_path, rows | {"gateway": initial_ids, "client": []}, "2026-08-01", row_fields={
        "client": {"api": None, "client_lane": {"model_ids": client_ids}},
    })
    _commit(tmp_path, rows | {"gateway": [], "client": []}, "2026-08-05", row_fields={
        "delisted": {"delisted": {"on": date(2026, 8, 5)}},
        "retired": {"retired_on": date(2026, 8, 10)},
        "gateway": {"api": {"model_ids": [*deadlines, "introduced"], "model_access": {
            model_id: {"source": source, "until": until} for model_id, until in deadlines.items()
        }}},
        "client": {"api": None, "client_lane": {"model_ids": client_ids, "model_access": {
            "client-ended": {"source": source, "until": "2026-08-19"},
        }}},
    })
    _commit(tmp_path, rows | {"gateway": final_ids, "client": [], "other": ["same-id"]},
            "2026-08-20", row_fields={
        "switched": {"api": None, "client_lane": {"model_ids": ["same-id"]}},
        "client": {"api": None, "client_lane": {"model_ids": client_ids}},
    })
    initial, restored = date(2026, 8, 1), date(2026, 8, 20)
    assert arrivals(tmp_path) == {
        ("delisted", "same-id"): restored, ("retired", "same-id"): restored,
        ("switched", "same-id"): restored, ("peer", "same-id"): initial,
        ("other", "same-id"): restored, ("gateway", "missing"): restored,
        ("gateway", "introduced"): date(2026, 8, 5),
        ("gateway", "calendar-ended"): restored, ("gateway", "timed-ended"): restored,
        ("gateway", "renewed-today"): initial, ("gateway", "renewed-at-deadline"): initial,
        ("client", "client-ended"): restored, ("client", "client-continuous"): initial,
    }


def test_gap_after_a_quoted_cutoff_restarts_age_even_without_a_separate_until(tmp_path):
    _git(tmp_path, "init", "-q")
    access = {"day": {"until_date_quote": "Free until Aug 19, 2026 (UTC)"},
              "time": {"until_time_quote": "Free until 20 August 2026, 11:59 UTC"},
              "continuous": {"until_time_quote": "Free until 20 August 2026, 12:00 UTC"}}
    ids = list(access)
    _commit(tmp_path, {"gw": ids}, "2026-08-01", row_fields={"gw": {
        "probe": {"type": "page-keywords", "endpoint": "https://x.ai/pricing"},
        "api": {"model_ids": ids, "model_access": access}}})
    _commit(tmp_path, {"gw": ids}, "2026-08-20")
    assert arrivals(tmp_path) == {("gw", "day"): date(2026, 8, 20),
                                  ("gw", "time"): date(2026, 8, 20),
                                  ("gw", "continuous"): date(2026, 8, 1)}


def test_merge_dates_only_the_free_models_that_reach_the_registry(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "main")
    _commit(tmp_path, {"gw": ["continuous"]}, "2026-08-01")
    _git(tmp_path, "switch", "-c", "proposal")
    _commit(tmp_path, {"gw": ["new"]}, "2026-08-05")
    _commit(tmp_path, {"gw": ["continuous", "new"]}, "2026-08-10")
    _git(tmp_path, "switch", "main")
    _git(tmp_path, "merge", "--no-ff", "-m", "Publish reviewed registry", "proposal",
         day="2026-08-20")
    assert arrivals(tmp_path) == {("gw", "continuous"): date(2026, 8, 1),
                                  ("gw", "new"): date(2026, 8, 20)}


@pytest.mark.parametrize("free_part", ["sum", "unnamed"])
def test_example_ids_do_not_age_a_named_free_lane(tmp_path, free_part):
    _git(tmp_path, "init", "-q")
    rows = {"gw": ["v/new-2:free"], "peer": ["b"]}
    _commit(tmp_path, rows, "2026-08-01", {"gw": free_part})
    _commit(tmp_path, rows, "2026-09-20")
    since = arrivals(tmp_path)
    assert since[("gw", "v/new-2:free")] == date(2026, 9, 20)
    assert since[("peer", "b")] == date(2026, 8, 1)
    pending = waiting([_gateway(model_ids=rows["gw"])], since, TODAY)
    assert pending[0].due_on == date(2026, 10, 4)

    _commit(tmp_path, rows, "2026-09-21", {"gw": free_part})
    _commit(tmp_path, rows, "2026-09-22")
    since = arrivals(tmp_path)
    assert since[("gw", "v/new-2:free")] == date(2026, 9, 22)
    assert since[("peer", "b")] == date(2026, 8, 1)


def _gateway(**api) -> object:
    return make(id="gw", category="aggregator", models=[{"family": "big-1"}], probe=LANE,
                api={"base_url": "https://x.ai/v1", **api})


def test_an_id_no_family_names_is_due_two_weeks_after_it_arrived():
    """An id no family names, and no_family_ids does not excuse, is due BAR_DAYS
    after it arrived; one still inside the two weeks is waiting."""
    e = _gateway(model_ids=["v/big-1:free", "v/new-2:free", "v/router", "v/fresh-3:free"],
                 no_family_ids=["v/router"])
    since = {("gw", "v/big-1:free"): date(2026, 8, 1), ("gw", "v/new-2:free"): date(2026, 9, 1),
             ("gw", "v/router"): date(2026, 8, 1), ("gw", "v/fresh-3:free"): date(2026, 9, 20)}
    rows = waiting([e], since, TODAY)
    assert [(w.row, w.model_id, w.due_on) for w in rows] == [
        ("gw", "v/new-2:free", date(2026, 9, 15)), ("gw", "v/fresh-3:free", date(2026, 10, 4))]
    assert [w.due_on <= TODAY for w in rows] == [True, False]


def test_numeric_releases_do_not_inherit_the_parent_family():
    releases = ["v/big-1.2-free", "v/big-1-2:free", "v/big-10-free"]
    controls = ["v/big-1-20260924", "v/big-1-32b", "v/big-1-free"]
    row = _gateway(model_ids=releases + controls)
    assert {w.model_id for w in waiting([row], {}, TODAY)} == set(releases)
    dated = make(id="peer", models=[{"family": "qwen3.8"}],
                 api={"base_url": "https://p.ai/v1", "model_ids": ["qwen-3.8-27b"]})
    assert waiting([dated], {}, TODAY) == []


def test_an_id_the_history_has_not_seen_arrives_today():
    rows = waiting([_gateway(model_ids=["v/big-1:free", "v/new-2:free"])], {}, TODAY)
    assert [(w.model_id, w.since) for w in rows] == [("v/new-2:free", TODAY)]


def test_a_row_whose_ids_are_not_a_free_lane_has_no_bars():
    """A credit or an allowance names no free model: its ids are examples to
    paste, and its column is empty on purpose. The same holds where the vendor
    names no model the free part reaches."""
    credit = make(id="credit", free_part="sum",
                  api={"base_url": "https://c.ai/v1", "model_ids": ["m-1"]})
    auto = make(id="auto", free_part="unnamed",
                api={"base_url": "https://a.ai/v1", "model_ids": ["m-3"]})
    lane = make(id="lane", probe=LANE, api={"base_url": "https://l.ai/v1", "model_ids": ["m-2"]})
    since = {("credit", "m-1"): date(2026, 8, 1), ("lane", "m-2"): date(2026, 8, 1),
             ("auto", "m-3"): date(2026, 8, 1)}
    assert [w.row for w in waiting([credit, auto, lane], since, TODAY)] == ["lane"]


def test_a_page_row_whose_free_part_is_models_owes_its_ids_a_family_too():
    """The row's `free_part` decides whether its ids are a free lane, not its probe
    or its column, so a page row with free models and an empty column is owed
    families too."""
    page = make(id="page", api={"base_url": "https://p.ai/v1", "model_ids": ["p-1"]})
    assert [(w.row, w.model_id) for w in waiting([page], {("page", "p-1"): date(2026, 8, 1)},
                                                 TODAY)] == [("page", "p-1")]


def test_an_earlier_record_of_a_free_id_brings_its_bar_forward():
    """A free_since record earlier than the id's arrival (a Wayback snapshot of the
    vendor's page) brings its bar forward and is named in the report; a later
    one moves nothing."""
    snap = "https://web.archive.org/web/20260914103442/https://x.ai/pricing"
    page = make(id="page", api={"base_url": "https://p.ai/v1", "model_ids": ["p-1", "p-2"],
                                "free_since": [{"id": "p-1", "on": "2026-09-14", "source": snap},
                                               {"id": "p-2", "on": "2026-09-30", "source": snap}]})
    since = {("page", "p-1"): date(2026, 9, 25), ("page", "p-2"): date(2026, 9, 25)}
    rows = waiting([page], since, TODAY)
    assert [(w.model_id, w.due_on) for w in rows] == [("p-1", date(2026, 9, 28)),
                                                      ("p-2", date(2026, 10, 9))]
    assert f"free on <{snap}> since 2026-09-14, in api.model_ids since 2026-09-25" in report(
        [page], since, TODAY)



def test_a_page_rows_newcomer_waits_two_weeks_from_its_record():
    """Each of a row's `newcomers`, a family with no id to date, waits two weeks
    from its own record, as an id does from its arrival."""
    snap = "https://web.archive.org/web/20260926080857/https://freebuff.com/"
    page = make(id="page", models=[{"family": "glm-5.3-flash"}],
                newcomers=[{"family": "solar-pro-4", "on": "2026-09-26", "source": snap},
                           {"family": "mimo-v2.6-flash", "on": "2026-09-08", "source": snap}])
    rows = waiting([page], {}, TODAY)
    assert [(w.model_id, w.due_on) for w in rows] == [("mimo-v2.6-flash", date(2026, 9, 22)),
                                                      ("solar-pro-4", date(2026, 10, 10))]
    text = report([page], {}, TODAY)
    assert f"page: `mimo-v2.6-flash`, free on <{snap}> since 2026-09-08 (16 days)" in text
    assert f"- 2026-10-10 page: `solar-pro-4`, free on <{snap}> since 2026-09-26" in text

def test_an_archived_row_has_no_bars():
    gone = make(id="gone", models=[{"family": "big-1"}], probe=LANE, retired_on=date(2026, 9, 1),
                api={"base_url": "https://x.ai/v1", "model_ids": ["v/new-2:free"]})
    assert waiting([gone], {("gone", "v/new-2:free"): date(2026, 8, 1)}, TODAY) == []


def test_the_report_names_what_is_due_and_when_the_rest_falls_due(tmp_path, capsys):
    _git(tmp_path, "init", "-q")
    save_registry(tmp_path / "registry.yaml",
                  [_gateway(model_ids=["v/big-1:free", "v/new-2:free"])])
    _git(tmp_path, "add", "registry.yaml", day="2026-09-01")
    _git(tmp_path, "commit", "-q", "-m", "x", day="2026-09-01")
    main(["--repo", str(tmp_path), "--today", "2026-09-24"])
    out = capsys.readouterr().out
    assert "gw: `v/new-2:free`, in api.model_ids since 2026-09-01" in out
    assert "Due" in out.split("v/new-2:free")[0]


NIM_CATALOG = "https://integrate.api.nvidia.com/v1/models"


def _nim(**api) -> object:
    """A catalog that prices nothing, read with the vendor's free list — the
    shape of the nvidia-nim row."""
    return make(id="nim", models=[{"family": "kimi-k3"}],
                probe={"type": "api-models", "endpoint": NIM_CATALOG,
                       "require_zero_price": True, "free_list": NGC_SEARCH},
                api={"base_url": "https://integrate.api.nvidia.com/v1",
                     "model_ids": ["moonshotai/kimi-k3", "z-ai/glm-5.3", "z-ai/glm-5.3-flash"],
                     **api})


def _answer(url: str, **body) -> httpx.Response:
    return httpx.Response(body.pop("status", 200), request=httpx.Request("GET", url), **body)


def test_the_vendor_s_date_for_a_free_id_brings_its_bar_forward():
    """The two weeks count from the read or from the vendor's own date for the free
    id, whichever is earlier: a vendor date after the read moves nothing, since the
    read already found the model free."""
    e = _gateway(model_ids=["v/big-1:free", "v/new-2:free", "v/old-3:free"])
    since = {("gw", "v/new-2:free"): date(2026, 9, 22), ("gw", "v/old-3:free"): date(2026, 9, 1)}
    vendor = {("gw", "v/new-2:free"): date(2026, 9, 15), ("gw", "v/old-3:free"): date(2026, 9, 5)}
    rows = waiting([e], since, TODAY, vendor)
    assert [(w.model_id, w.since, w.due_on) for w in rows] == [
        ("v/old-3:free", date(2026, 9, 1), date(2026, 9, 15)),
        ("v/new-2:free", date(2026, 9, 15), date(2026, 9, 29))]


def test_vendor_dates_are_read_off_the_free_list_each_live_row_names():
    """A free list is read once for each live row that names one: a row with no
    free list has no vendor date to read, and an archived row is owed nothing."""
    fetched = []

    def fetch(url: str) -> httpx.Response:
        fetched.append(url)
        return _answer(url, json=ngc_search(
            ngc_endpoint("z-ai", "glm-5-3", created="2026-09-15T19:47:58.961Z"),
            ngc_endpoint("moonshotai", "kimi-k3", created="2026-08-27T20:40:37.796Z")))

    gone = _nim().model_copy(update={"id": "gone", "retired_on": date(2026, 9, 1)})
    dates, notes = vendor_dates([_nim(), _gateway(model_ids=["v/new-2:free"]), gone], fetch, TODAY)
    assert dates == {("nim", "z-ai/glm-5.3"): date(2026, 9, 15),
                     ("nim", "moonshotai/kimi-k3"): date(2026, 8, 27)}
    assert notes == [] and fetched == [NGC_SEARCH]


def test_a_free_list_the_report_cannot_read_is_named_and_its_ids_keep_the_row_s_dates():
    """An unreadable free list is named in the report and its ids keep the row's
    own dates: left silent, it would read as a vendor that dates nothing."""
    def timed_out(url: str) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=httpx.Request("GET", url))

    for fetch, why in ((timed_out, "ConnectTimeout"),
                       (lambda url: _answer(url, status=403, text="<html>Access denied</html>"),
                        "HTTP 403"),
                       (lambda url: _answer(url, text="<html>maintenance</html>"), "JSON")):
        dates, notes = vendor_dates([_nim()], fetch, TODAY)
        assert dates == {}
        assert len(notes) == 1 and notes[0].startswith("nim") and NGC_SEARCH in notes[0], notes
        assert why in notes[0], notes


def test_the_report_says_which_date_a_bar_counts_from_and_which_list_went_unread():
    e = _gateway(model_ids=["v/big-1:free", "v/new-2:free", "v/fresh-3:free"])
    since = {("gw", "v/new-2:free"): date(2026, 9, 22), ("gw", "v/fresh-3:free"): date(2026, 9, 23)}
    unread = f"nim: the free list at {NGC_SEARCH} could not be read"
    out = report([e], since, TODAY, {("gw", "v/new-2:free"): date(2026, 9, 15)}, [unread])
    vendor_line = next(line for line in out.splitlines() if "v/new-2:free" in line)
    assert vendor_line.startswith("- 2026-09-29 gw: ")
    assert "2026-09-15" in vendor_line and "2026-09-22" in vendor_line
    own_line = next(line for line in out.splitlines() if "v/fresh-3:free" in line)
    assert own_line.startswith("- 2026-10-07 gw: ") and "vendor" not in own_line
    assert unread in out


@respx.mock(assert_all_called=False)
def test_the_report_reads_the_vendor_s_free_list_itself(tmp_path, capsys, respx_mock):
    _git(tmp_path, "init", "-q")
    nim = _nim()
    unrelated_url = "https://vendor.example/free-list"
    peer = nim.model_copy(update={"id": "peer", "probe": nim.probe.model_copy(
        update={"free_list": unrelated_url})})
    save_registry(tmp_path / "registry.yaml", [nim, peer])
    _git(tmp_path, "add", "registry.yaml", day="2026-09-22")
    _git(tmp_path, "commit", "-q", "-m", "x", day="2026-09-22")
    respx_mock.get(NGC_SEARCH).mock(return_value=httpx.Response(200, json=ngc_search(
        ngc_endpoint("moonshotai", "kimi-k3"),
        ngc_endpoint("z-ai", "glm-5-3", created="2026-09-15T19:47:58.961Z"),
        ngc_endpoint("z-ai", "glm-5-3-flash", created="2026-09-15T19:46:42.256Z"))))
    unrelated = respx_mock.get(unrelated_url).respond(503)
    main(["--repo", str(tmp_path), "--today", "2026-09-25", "--ids", "nim"])
    out = capsys.readouterr().out
    assert next(line for line in out.splitlines()
                if "`z-ai/glm-5.3`" in line).startswith("- 2026-09-29 nim: ")
    assert not unrelated.called and "peer" not in out


def test_a_client_lane_is_dated_from_the_registry_s_history_too(tmp_path):
    """client_lane.model_ids are dated from the registry's history like
    api.model_ids: a lane served only inside the vendor's client has no api
    block."""
    _git(tmp_path, "init", "-q")
    for day, ids in (("2026-09-14", ["x-free/a-1"]), ("2026-09-23", ["x-free/a-1", "x-free/b-2"])):
        entries = [{"id": "cl", "free_part": "models", "client_lane": {"model_ids": ids}}]
        (tmp_path / "registry.yaml").write_text(yaml.safe_dump({"entries": entries}),
                                                encoding="utf-8")
        _git(tmp_path, "add", "registry.yaml", day=day)
        _git(tmp_path, "commit", "-q", "-m", day, day=day)
    assert arrivals(tmp_path) == {("cl", "x-free/a-1"): date(2026, 9, 14),
                                  ("cl", "x-free/b-2"): date(2026, 9, 23)}


def test_a_client_lane_s_ids_are_owed_a_family_as_an_api_s_are():
    e = make(id="cl", category="agent-cli", models=[{"family": "a-1"}],
             probe={"type": "api-models", "endpoint": "https://x.ai/lanes", "lane": "free"},
             client_lane={"model_ids": ["x-free/a-1", "x-free/b-2", "stealth/c"],
                          "no_family_ids": ["stealth/c"]})
    since = {("cl", "x-free/b-2"): date(2026, 9, 14)}
    assert [(w.row, w.model_id, w.due_on) for w in waiting([e], since, TODAY)] == [
        ("cl", "x-free/b-2", date(2026, 9, 28))]
    assert "`x-free/b-2`, in client_lane.model_ids since 2026-09-14" in report([e], since, TODAY)


def test_waiting_report_orders_a_shutdown_by_the_day_to_act():
    ending = _gateway(model_ids=['a']).model_copy(update={'retired_on': date(2026, 9, 25)})
    other = _gateway(model_ids=['b']).model_copy(update={'id': 'peer'})
    body = report([other, ending], {('peer', 'b'): date(2026, 9, 15)}, TODAY)
    assert body.index('2026-09-25 gw:') < body.index('2026-09-29 peer:')


def test_lane_dates_round_trip_a_shared_catalog_receipt_and_a_separate_snapshot(tmp_path):
    from freetier_radar.models import Entry, load_registry, save_registry
    from freetier_radar.yaml_data import load_yaml

    mids = ['direct', 'sibling', 'separate']
    data = _gateway(model_ids=mids).model_dump(mode='json')
    source = data['probe']['endpoint']
    snapshot = 'https://vendor.example/dated-launch'
    data['api']['free_since'] = [
        {'ids': mids[:2], 'on': '2026-09-01'},
        {'id': mids[2], 'on': '2026-09-03', 'source': snapshot},
    ]
    row = Entry.model_validate(data)
    path = tmp_path / 'registry.yaml'
    save_registry(path, [row])
    saved = load_yaml(path.read_text())['entries'][0]
    assert saved['api']['free_since'] == data['api']['free_since']
    restored = load_registry(path)[0]
    assert [(s.id, str(s.on), s.source) for s in restored.api.free_since] == [
        ('direct', '2026-09-01', source), ('sibling', '2026-09-01', source),
        ('separate', '2026-09-03', snapshot)]
