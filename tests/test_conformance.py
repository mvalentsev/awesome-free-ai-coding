"""The parts of the conformance run that decide without running LiteLLM or
Codex: which sentences it proves, the commands it reads off the files, the
config it points at its own lanes, and how it tells two requests apart."""
import json
import subprocess
from http.server import BaseHTTPRequestHandler
from pathlib import Path

import httpx
import pytest
import yaml

from freetier_radar.conformance import (ENV_EXAMPLE, Finding, _Record, _chat_answer, _foreign_keys, _serve, as_run, bare,
                                        comment_text, floors, keyed_profile, lanes, listening,
                                        missing_sentences, point_lanes, printed_profile,
                                        printed_run, shape_differences, summary)
from freetier_radar.prober import codex_probe_body
from freetier_radar.render import CODEX_SINCE, LITELLM_BRIDGE_SINCE
from freetier_radar.conformance import check_opencode_output_budget, opencode_output_budget, record_opencode_output_budget

ROOT = Path(__file__).resolve().parent.parent


def test_generated_client_command_changes_trigger_the_real_client_conformance_run():
    import inspect
    from freetier_radar.render import _site_client_configs
    workflow = yaml.safe_load((ROOT / ".github/workflows/conformance.yml").read_text())
    trigger = workflow.get("on", workflow.get(True))["push"]
    source = Path(inspect.getsourcefile(_site_client_configs)).relative_to(ROOT).as_posix()
    assert source in trigger["paths"]


def test_opencode_availability_is_reported_with_its_registered_sentence():
    finding = Finding("opencode-availability", "ok", "configuration", "known refusals excluded")
    assert "known refusals excluded" in summary([finding], ["1.98"], ["0.134"])
    assert "opencode-availability" not in missing_sentences(ROOT)


@pytest.mark.parametrize("fields, valid", [
    ({"max_completion_tokens": 8000}, True),
    ({"max_completion_tokens": 4096, "max_tokens": 4096}, True),
    ({"max_completion_tokens": 32000}, False),
    ({"max_completion_tokens": 32000, "max_tokens": 8000}, False),
    ({"max_tokens": 8000}, False),
    ({"max_completion_tokens": True}, False),
    ({"max_completion_tokens": 0}, False),
    ({"max_completion_tokens": 8000, "max_tokens": 32000}, False),
])
def test_opencode_output_budget_checks_both_wire_fields(fields, valid):
    records = [{"model": "alpha", "tools": True, **fields}]
    assert check_opencode_output_budget(records, "alpha", 8000)["passed"] is valid


def test_opencode_output_budget_needs_a_record_for_the_requested_model():
    records = [{"model": "alpha", "tools": True, "max_completion_tokens": 8000}]
    assert not check_opencode_output_budget(records, "other-model", 8000)["passed"]
    assert not check_opencode_output_budget([], "alpha", 8000)["passed"]


@pytest.mark.parametrize('read', ['catalog', 'opencode-config'])
def test_real_client_budget_uses_sourced_model_limit_and_smaller_explicit_budget(read):
    from freetier_radar.models import ApiInfo, Entry
    limits = dict(context_tokens=131072, output_tokens=4096, source='https://x.ai/limits', read=read)
    if read == 'opencode-config':
        limits['source_provider'] = 'vendor'
    api = ApiInfo(base_url='https://api.x.ai/v1', model_ids=['alpha'], model_limits={'alpha': limits})
    entry = Entry.model_construct(api=api)
    assert opencode_output_budget(entry, 'alpha') == 4096
    assert opencode_output_budget(entry, 'other') is None
    api.opencode_output_tokens = {'alpha': 2048}
    assert opencode_output_budget(entry, 'alpha') == 2048
    assert opencode_output_budget(Entry.model_construct(api=None), 'alpha') is None


@pytest.mark.parametrize('status,retry_after,deferred', [
    (429, None, True),
    (503, '60', True),
    (503, 'Wed, 21 Oct 2015 07:28:00 GMT', True),  # Unparsed dates still defer.
    (503, 'invalid', True),
    (503, None, False),
    (503, '0', False),
])
def test_output_budget_recorder_preserves_requests_and_honors_upstream_waits(status, retry_after, deferred):
    received = []

    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            received.append((self.path, self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(status if len(received) == 2 else 200)
            if retry_after is not None:
                self.send_header("Retry-After", retry_after)
            self.end_headers()
            self.wfile.write(b'{"model":"alpha"}')

    body = b'{"model":"alpha","tools":[{}],"max_completion_tokens":8000}'
    with _serve(Upstream) as server:
        with record_opencode_output_budget(f"http://127.0.0.1:{server.server_port}/v1",
                                           "alpha", 8000) as (base, result):
            with httpx.Client(trust_env=False) as client:
                response = client.post(base + "/chat/completions", content=body)
                assert response.status_code == 200
                assert response.json() == {"model": "alpha"}
                assert response.headers.get("retry-after") == retry_after
                response = client.post(base + "/chat/completions", content=body)
                assert response.status_code == status
                assert response.headers.get("retry-after") == retry_after
                # A refused follow-up can exceed the server's header read buffer.
                follow_up = body + b" " * 65536 if deferred else body
                response = client.post(base + "/chat/completions", content=follow_up)
                assert response.status_code == (429 if deferred else 200)
        expected_requests = 2 if deferred else 3
        assert received == [("/v1/chat/completions", body)] * expected_requests
        assert result["passed"] is (not deferred)
        assert result["rate_limited"] is deferred
        assert result["checked_requests"] == expected_requests
        assert all("authorization" not in record for record in result["records"])


@pytest.mark.parametrize("follow_up,second,headers,router,valid", [
    ({"max_completion_tokens": 8001}, '{"model":"alpha"}', {}, False, False),
    ({"max_tokens": 8001}, '{"model":"alpha"}', {}, False, False),
    ({"max_completion_tokens": 8000}, '{"model":"alpha"}', {}, False, True),
    ({"max_completion_tokens": 7}, '{"model":"alpha"}', {}, False, False),
    ({"max_tokens": 8, "max_completion_tokens": 9}, '{"model":"alpha"}', {}, False, False),
    ({"max_tokens": 8, "max_completion_tokens": 8}, '{"model":"alpha"}', {}, False, True),
    ({}, 'data: {"model":"alpha"}\n\ndata: {"model":"beta"}\n\n', {}, False, False),
    ({}, '{"model":"alpha"}', {"X-Original-Model": "alpha", "X-Served-Model": "beta"}, False, False),
    ({}, '{"model":"alpha"}', {"X-Original-Model": "alpha", "X-Fallback-Used": "true",
                                    "X-Fallback-Model": "beta"}, False, False),
    ({}, '{"choices":[]}', {}, False, False),
    ({"model": "beta"}, '{"model":"beta"}', {}, False, False),
    ({}, '{"model":"beta"}', {}, True, True),
    ({}, '{"model":"alpha"}', {"X-Fallback-Model": "beta"}, False, True),
])
def test_tool_read_and_follow_up_must_use_the_selected_route(follow_up, second, headers, router, valid):
    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            final = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["final"]
            self.send_response(200)
            if final:
                for key, value in headers.items():
                    self.send_header(key, value)
            self.end_headers()
            self.wfile.write(second.encode() if final else b'data: {"model":"alpha"}\n\n')

    with _serve(Upstream) as server:
        with record_opencode_output_budget(f"http://127.0.0.1:{server.server_port}/v1",
                                           "alpha", 8000, router=router, paired_minimum=8) as (base, result):
            with httpx.Client(trust_env=False) as client:
                for final in (False, True):
                    response = client.post(base + "/chat/completions", json={
                        "model": "alpha", "final": final,
                        **(follow_up if final else {"tools": [{}], "max_completion_tokens": 8000})})
                    assert response.status_code == 200
        assert result["passed"] is valid
        assert result["records"][0]["served_models"] == ["alpha"]
        assert bool(result["failures"]) is not valid


def test_output_budget_recorder_rejects_non_object_json_before_forwarding():
    received = []

    class Upstream(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            received.append(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"model":"alpha"}')

    valid = b'{"model":"alpha","tools":[{}],"max_completion_tokens":8000}'
    malformed = (b'null', b'[]', b'42', b'"model"')
    with _serve(Upstream) as server:
        with record_opencode_output_budget(f"http://127.0.0.1:{server.server_port}/v1",
                                           "alpha", 8000) as (base, result):
            with httpx.Client(trust_env=False) as client:
                for body in malformed:
                    assert client.post(base + "/chat/completions", content=body).status_code == 502
                assert client.post(base + "/chat/completions", content=valid).json() == {"model": "alpha"}
        assert received == [valid]
        assert result["checked_requests"] == 1
        assert result["errors"] == ["ValueError"] * len(malformed)
        assert not result["passed"]


def test_every_sentence_a_check_proves_is_in_its_file():
    """A render that rewords one fails here, before the weekly run would find
    its check proving nothing."""
    assert missing_sentences(ROOT) == []


def test_a_sentence_wrapped_across_comment_lines_reads_as_one():
    text = "# The proxy listens on\n# 0.0.0.0 unless --host\n#   says otherwise.\nmodel_list:\n"
    assert "The proxy listens on 0.0.0.0 unless --host says otherwise." in comment_text(text)


def _copied(tmp_path: Path) -> Path:
    """The files the sentences are read from, as committed."""
    for rel in ("configs/litellm.yaml", ENV_EXAMPLE, "CONTRIBUTING.md", "index.html",
                *(p.relative_to(ROOT).as_posix()
                  for p in (ROOT / "configs/codex").glob("*.config.toml"))):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((ROOT / rel).read_text(encoding="utf-8"), encoding="utf-8")
    return tmp_path


def test_a_reworded_sentence_is_reported(tmp_path):
    root = _copied(tmp_path)
    profile = root / "configs/codex/litellm.config.toml"
    profile.write_text(profile.read_text().replace("since every Codex",
                                                   "since Codex"))
    assert missing_sentences(root) == ["tools"]


def _keyed(root: Path, name: str = "gate", var: str = "GATE_API_KEY", filled: str = "") -> Path:
    """A keyed lane's profile beside the committed ones, and its variable in the
    env example — empty for the reader's own key, filled for one the vendor
    prints for anyone."""
    path = root / "configs/codex" / f"{name}.config.toml"
    path.write_text(
        f"# Gate's own page sets Codex CLI up on this lane.\n"
        f"#   cp configs/codex/{name}.config.toml ~/.codex/\n#   codex -p {name}\n#\n"
        f"# The key comes from ${var}, the variable free-llm.env.example exports; get one at\n"
        f"# https://gate.example/keys. With ${var} unset or empty, Codex stops before it sends\n"
        f"# anything, so no other key of yours reaches the lane.\n"
        f'[model_providers.{name}]\nbase_url = "https://gate.example/v1"\n'
        f'wire_api = "responses"\nenv_key = "{var}"\n', encoding="utf-8")
    env = root / ENV_EXAMPLE
    env.write_text(env.read_text(encoding="utf-8") + f'export {var}="{filled}"\n',
                   encoding="utf-8")
    return path


def test_the_keyed_profile_is_one_whose_key_the_reader_brings(tmp_path):
    """A lane whose key the env example leaves empty is the reader's own; one
    it fills in is the vendor's key for anyone, and its profile says nothing
    about a missing key."""
    root = _copied(tmp_path)
    assert keyed_profile(root) is None or keyed_profile(root).startswith("configs/codex/")
    for p in (root / "configs/codex").glob("*.config.toml"):
        if p.name != "litellm.config.toml" and p.name != "kilo-code.config.toml":
            p.unlink()
    assert keyed_profile(root) is None
    _keyed(root, "public", "PUBLIC_API_KEY", filled="sk-for-anyone")
    assert keyed_profile(root) is None
    _keyed(root, "gate")
    assert keyed_profile(root) == "configs/codex/gate.config.toml"


def test_the_keyed_sentences_are_read_off_a_keyed_profile_only_where_one_exists(tmp_path):
    root = _copied(tmp_path)
    for p in (root / "configs/codex").glob("*.config.toml"):
        if p.name not in ("litellm.config.toml", "kilo-code.config.toml"):
            p.unlink()
    assert missing_sentences(root) == []
    path = _keyed(root)
    assert missing_sentences(root) == []
    path.write_text(path.read_text().replace("Codex stops before it sends", "Codex stops before"))
    assert missing_sentences(root) == ["key-unset"]


def test_the_oldest_releases_run_are_the_ones_the_files_ask_for():
    litellm, codex = floors()
    assert (litellm, codex) == (f"{LITELLM_BRIDGE_SINCE}.0", f"{CODEX_SINCE}.0")
    profile = (ROOT / "configs/codex/litellm.config.toml").read_text(encoding="utf-8")
    assert (f"Needs Codex CLI {CODEX_SINCE} or later and LiteLLM {LITELLM_BRIDGE_SINCE} or later"
            in comment_text(profile))


def test_the_commands_are_the_ones_the_files_print():
    run = printed_run((ROOT / "configs/litellm.yaml").read_text(encoding="utf-8"))
    assert run == ["env", "-u", "OPENAI_API_KEY", "LITELLM_DANGEROUSLY_PERMIT_WEAK_OR_UNSET_MASTER_KEY=true", "litellm", "--config", "litellm.yaml",
                   "--host", "127.0.0.1"]
    proxy, cp, codex = printed_profile(
        (ROOT / "configs/codex/litellm.config.toml").read_text(encoding="utf-8"))
    assert proxy[:5] == run[:5] and "--host" in proxy
    assert cp == ["cp", "configs/codex/litellm.config.toml", "~/.codex/"]
    assert codex == ["codex", "-p", "litellm"]
    proxy, cp, codex = printed_profile(
        (ROOT / "configs/codex/kilo-code.config.toml").read_text(encoding="utf-8"))
    assert proxy == [] and codex == ["codex", "-p", "kilo-code"]


def test_a_printed_command_runs_here_as_printed_or_without_its_advice():
    printed = ["env", "-u", "OPENAI_API_KEY", "litellm", "--config", "litellm.yaml",
               "--host", "127.0.0.1"]
    here = as_run(printed, "/v/bin/litellm", "/w/litellm.yaml")
    assert here == ["env", "-u", "OPENAI_API_KEY", "/v/bin/litellm", "--config",
                    "/w/litellm.yaml", "--host", "127.0.0.1"]
    assert bare(here) == ["/v/bin/litellm", "--config", "/w/litellm.yaml"]
    configured = [*printed[:3], "LITELLM_DANGEROUSLY_PERMIT_WEAK_OR_UNSET_MASTER_KEY=true", *printed[3:]]
    assert bare(as_run(configured, "/v/bin/litellm", "/w/litellm.yaml")) == [
        "env", "LITELLM_DANGEROUSLY_PERMIT_WEAK_OR_UNSET_MASTER_KEY=true",
        "/v/bin/litellm", "--config", "/w/litellm.yaml"]


CONFIG = {
    "model_list": [
        {"model_name": "a/one", "litellm_params": {
            "model": "openai/one", "api_base": "https://a.example/v1",
            "api_key": "os.environ/A_API_KEY", "use_chat_completions_api": True}},
        {"model_name": "free/strong", "litellm_params": {
            "model": "openai/two", "api_base": "https://b.example/v1", "api_key": "none",
            "use_chat_completions_api": True},
         "model_info": {"allowed_fails_policy": {"InternalServerErrorAllowedFails": 0}}},
    ],
    "router_settings": {"num_retries": 3},
}


def test_every_entry_goes_to_a_lane_of_its_own_and_nothing_else_changes():
    pointed = point_lanes(CONFIG, "http://127.0.0.1:9")
    assert [e["litellm_params"]["api_base"] for e in pointed["model_list"]] == [
        "http://127.0.0.1:9/lane/0/v1", "http://127.0.0.1:9/lane/1/v1"]
    for before, after in zip(CONFIG["model_list"], pointed["model_list"]):
        assert {k: v for k, v in after["litellm_params"].items() if k != "api_base"} == {
            k: v for k, v in before["litellm_params"].items() if k != "api_base"}
        assert after.get("model_info") == before.get("model_info")
    assert pointed["router_settings"] == CONFIG["router_settings"]
    assert CONFIG["model_list"][0]["litellm_params"]["api_base"] == "https://a.example/v1"


def test_an_entry_names_the_variable_its_key_is_read_from():
    got = lanes(CONFIG)
    assert [(lane.index, lane.name, lane.key) for lane in got] == [
        (0, "a/one", "A_API_KEY"), (1, "free/strong", None)]


def test_a_vendor_public_key_is_available_without_an_environment_variable():
    config = {"model_list": [{"model_name": "free/nokey", "litellm_params": {
        "model": "openai/trial", "api_key": "vendor-public-trial"}}]}
    lane = lanes(config)[0]
    assert lane.key is None and lane.public_key == "vendor-public-trial"
    records = [_Record("0", "/chat/completions", "Bearer vendor-public-trial", {})]
    assert _foreign_keys(records, {0: lane}) == []
    records[0].authorization = "Bearer somebody-else"
    assert _foreign_keys(records, {0: lane})


def test_bridge_requests_an_existing_pool_when_no_strong_pool_is_generated(tmp_path, monkeypatch):
    import freetier_radar.conformance as conformance
    got = lanes({"model_list": [
        {"model_name": "named", "litellm_params": {"model": "openai/model", "api_key": "os.environ/TEST_KEY"}},
        {"model_name": "free/nokey", "litellm_params": {"model": "openai/one", "api_key": "none"}},
        {"model_name": "free/nokey", "litellm_params": {"model": "openai/two", "api_key": "none"}},
    ]})
    requests, records = [], []

    class Proxy(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(body["model"])
            ok = body["model"] in {lane.name for lane in got}
            self.send_response(served.status.get(1, 200) if ok else 404)
            self.send_header("Content-Type", "text/event-stream" if ok else "application/json")
            self.end_headers()
            if ok:
                lane = next(lane for lane in got if lane.name == body["model"])
                records.append(_Record(str(lane.index), "/v1/chat/completions", "", body))
                self.wfile.write(("data: " + json.dumps(answer, separators=(",", ":")) + "\n\n").encode())
            else:
                self.wfile.write(b'{"error":"model is not configured"}')

    class Served:
        status = {}

        def mark(self):
            return len(records)

        def since(self, mark):
            return records[mark:]

        def failing(self, statuses):
            self.status = statuses

    run = conformance._Run(tmp_path, tmp_path, {}, {})
    with _serve(Proxy) as server:
        answer = {"type": "response.completed", "response": {"status": "completed"}}
        monkeypatch.setattr(conformance, "PROXY_PORT", server.server_port)
        served = Served()
        conformance._check_bridge(run, "test", served, got)
        conformance._check_fallback(run, "test", served, got)
        assert all(f.verdict == "ok" for f in run.findings)
        assert requests == ["named", "free/nokey", "free/nokey"]

        answer = {"type": "response.output_text.delta", "delta": "response.completed"}
        conformance._check_bridge(run, "test", served, got)
        assert [f.verdict for f in run.findings[-2:]] == ["violation", "violation"]


@pytest.mark.parametrize("claimed", [False, True])
def test_absent_groups_are_not_reported_as_successful_fallbacks(tmp_path, monkeypatch, claimed):
    import freetier_radar.conformance as conformance
    from freetier_radar.render import _litellm_groups_note
    config = tmp_path / "configs/litellm.yaml"
    config.parent.mkdir()
    config.write_text((_litellm_groups_note(["free/nokey"]) if claimed else "") + "model_list: []\n")
    monkeypatch.setattr(conformance, "_chat", lambda *args: pytest.fail("no configured pool"))
    run = conformance._Run(tmp_path, tmp_path, {}, {})
    conformance._check_fallback(run, "test", None, [])
    assert run.findings[0].verdict == ("violation" if claimed else "not-applicable")
    assert conformance.missing_sentences(tmp_path, {"groups": conformance.SENTENCES["groups"]}) == []


def test_cooldown_benchmark_reports_when_no_pool_can_supply_two_routes(tmp_path, monkeypatch):
    import freetier_radar.conformance as conformance
    got = lanes({"model_list": [{"model_name": "free/nokey", "litellm_params": {
        "model": "openai/one", "api_key": "none"}}]})
    monkeypatch.setattr(conformance.subprocess, "run", lambda *args, **kwargs: pytest.fail("no routing pair"))
    run = conformance._Run(tmp_path, tmp_path, {}, {})
    conformance._check_policy(run, "test", "unused", tmp_path / "unused.json", got, None)
    assert run.findings[0].verdict == "not-applicable"
    text = summary(run.findings, ["test"], ["test"])
    assert "0 checks held; 1 not applicable" in text and "All 1 checks held" not in text


def test_the_request_codex_sends_is_held_to_the_runs_whole():
    probe = codex_probe_body("m")
    assert shape_differences(codex_probe_body("n"), probe, exact=True) == []
    sent = {**codex_probe_body("m"), "text": {"verbosity": "low"}}
    assert shape_differences(sent, probe, exact=True) == [
        "Codex sends `text`, which the run's request leaves out"]
    sent = {**codex_probe_body("m"), "include": []}
    assert shape_differences(sent, probe, exact=True) == [
        'Codex sends `include` as [] and the run\'s request as ["reasoning.encrypted_content"]']
    sent = codex_probe_body("m")
    sent["tools"] = sent["tools"] + [{"type": "custom", "name": "apply_patch"}]
    diff = shape_differences(sent, probe, exact=True)
    assert any("of kind ['custom', 'function', 'namespace']" in d for d in diff)

    sent = codex_probe_body("m")
    flat, namespace = sent["tools"]
    sent["tools"] = [flat, {**namespace, "tools": [{"type": "custom", "name": "edit"}]}]
    assert any(d.startswith("Inside a namespace: Codex offers tools of kind")
               for d in shape_differences(sent, probe, exact=True))


def test_an_older_codex_is_held_only_to_asking_nothing_the_run_leaves_out():
    probe = codex_probe_body("m", legacy_instructions=True)
    older = {k: v for k, v in probe.items() if k != "prompt_cache_key"}
    older.update(parallel_tool_calls=False, reasoning=None, include=[])
    assert shape_differences(older, probe, exact=False) == []
    assert shape_differences(older, codex_probe_body("m"), exact=False) != []
    assert shape_differences(older, probe, exact=True) != []
    assert shape_differences({**older, "service_tier": "flex"}, probe, exact=False) == [
        "Codex sends `service_tier`, which the run's request leaves out"]


TCP = """  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid
   0: 0100007F:0FA0 00000000:0000 0A 00000000:00000000 00:00000000 00000000  1000
   1: 00000000:1F90 00000000:0000 0A 00000000:00000000 00:00000000 00000000  1000
   2: 0100007F:0FA0 0100007F:D431 01 00000000:00000000 00:00000000 00000000  1000
"""
TCP6 = """  sl  local_address                         remote_address                        st
   0: 00000000000000000000000001000000:0FA0 00000000000000000000000000000000:0000 0A
"""


def test_a_port_is_read_as_listened_on_where_its_listener_is():
    assert listening(4000, [TCP]) == {"127.0.0.1"}
    assert listening(8080, [TCP]) == {"0.0.0.0"}
    assert listening(4000, [TCP, TCP6]) == {"127.0.0.1", "::1"}
    assert listening(5000, [TCP, TCP6]) == set()


SHELL = {"type": "function", "function": {"name": "exec_command", "parameters": {
    "type": "object", "properties": {"cmd": {"type": "string"}}}}}


def test_the_lane_calls_the_shell_then_reads_its_output_back():
    first, finish = _chat_answer({"messages": [{"role": "user", "content": "go"}],
                                  "tools": [SHELL]})
    call = first["tool_calls"][0]["function"]
    assert finish == "tool_calls" and call["name"] == "exec_command"
    assert json.loads(call["arguments"]) == {"cmd": "cat note.txt"}
    second, finish = _chat_answer({"tools": [SHELL], "messages": [
        {"role": "user", "content": "go"},
        {"role": "tool", "tool_call_id": "call_1", "content": "the note says hi"}]})
    assert finish == "stop" and second["content"] == "The file says: the note says hi"
    plain, _ = _chat_answer({"messages": [{"role": "user", "content": "hi"}]})
    assert plain["content"] == "pong"


def test_the_summary_leads_with_what_failed_and_counts_it():
    text = summary([Finding("run", "ok", "LiteLLM 1.98.0", "every entry answered"),
                    Finding("flag", "violation", "LiteLLM 1.99.0", "the flag | reached a lane")],
                   ["1.98.0", "1.99.0"], ["0.134.0"])
    assert "**1 of 2 checks failed.**" in text
    rows = [line for line in text.splitlines() if line.startswith("| ✓") or line.startswith("| ✗")]
    assert rows[0].startswith("| ✗ violation") and rows[1].startswith("| ✓")
    assert "the flag \\| reached a lane" in rows[0]


def test_the_summary_names_a_keyed_profiles_variable_as_var():
    """The keyed sentences match whichever variable the lane has; the summary
    prints the sentence a reader can read."""
    text = summary([Finding("key-unset", "ok", "Codex 0.158.0", "exit 1, 0 requests")],
                   ["1.98.0"], ["0.158.0"])
    assert "With $VAR unset or empty, Codex stops before it sends anything" in text
    assert "(w+)" not in text


def test_proxy_install_matches_the_requirements_used_in_ci(capsys):
    import shlex

    from freetier_radar.conformance import main

    header = (ROOT / "configs/litellm.yaml").read_text().splitlines()
    commands = [line.removeprefix("# Install: ") for line in header if line.startswith("# Install: ")]
    assert len(commands) == 1
    assert main(["requirements"]) == 0
    requirements = capsys.readouterr().out.splitlines()
    assert shlex.split(commands[0]) == ["python", "-m", "pip", "install", *requirements]
    assert {req.split(">")[0] for req in requirements} >= {"litellm[proxy]", "a2a-sdk"}


def test_the_workflow_runs_the_oldest_and_the_newest_of_both_programs():
    """The oldest from the constants the files print, the newest looked up on
    the day; every Wednesday, and on a push that changes what is checked."""
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/conformance.yml").read_text(encoding="utf-8"))
    trigger = workflow.get("on", workflow.get(True))
    assert {"schedule", "workflow_dispatch", "push"} <= set(trigger)
    assert {"configs/litellm.yaml", "configs/codex/*.config.toml",
            "src/freetier_radar/conformance.py", "src/freetier_radar/prober.py"} <= set(
        trigger["push"]["paths"])
    steps = workflow["jobs"]["conformance"]["steps"]
    run = next(s["run"] for s in steps if "freetier-conformance run" in s.get("run", ""))
    for given in ('--litellm "$LITELLM_OLDEST=', '--litellm "$LITELLM_NEWEST=',
                  '--codex "$CODEX_OLDEST=', '--codex "$CODEX_NEWEST='):
        assert given in run, given


@pytest.mark.parametrize("exit_code", [0, 17])
def test_conformance_release_step_requires_the_oldest_versions(tmp_path, monkeypatch, exit_code):
    workflow = yaml.safe_load((ROOT / ".github/workflows/conformance.yml").read_text())
    releases = next(step for step in workflow["jobs"]["conformance"]["steps"]
                    if step.get("id") == "releases")
    output = tmp_path / "outputs"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    stubs = f'''
uv() {{
  [ "$*" = "run freetier-conformance floors" ] || return 1
  [ {exit_code} = 0 ] || return {exit_code}
  printf '%s\\n' litellm=1.2.3 codex=2.3.4
}}
curl() {{ printf '%s\\n' '{{"info":{{"version":"4.5.6"}}}}'; }}
jq() {{ cat >/dev/null; printf '%s\\n' 4.5.6; }}
gh() {{ printf '%s\\n' rust-v5.6.7; }}
'''
    result = subprocess.run(["bash", "-e", "-c", stubs + releases["run"]],
                            capture_output=True, text=True)
    assert result.returncode == exit_code
    expected = ["oldest_litellm=1.2.3", "oldest_codex=2.3.4",
                "newest_litellm=4.5.6", "newest_codex=5.6.7"]
    assert output.read_text().splitlines() == (expected if exit_code == 0 else [])
