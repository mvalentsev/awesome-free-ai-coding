"""Only a complete terminal data event can stop a streaming read."""

import pytest

from freetier_radar.prober import _codex_ended


@pytest.mark.parametrize("text", [
    "event: response.completed\n",
    'data: {"type":"response.completed","response":',
    'data: {"type":"response.completed"}\n',
    'data: {"type":"response.output_text.delta","delta":"response.completed"}\n\n',
])
def test_header_partial_json_and_assistant_words_do_not_end_stream(text):
    assert not _codex_ended(text)


@pytest.mark.parametrize("kind", ["response.completed", "response.failed", "response.incomplete", "error"])
def test_complete_terminal_data_event_ends_stream(kind):
    assert _codex_ended(f'event: {kind}\ndata: {{"type":"{kind}"}}\n\n')
