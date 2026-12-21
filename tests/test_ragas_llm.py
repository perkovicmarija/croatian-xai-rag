import pytest

from croer.evaluation.ragas_llm import parse_json_reply


def test_parse_plain_and_fenced():
    assert parse_json_reply('{"a": 1}') == {"a": 1}
    assert parse_json_reply('```json\n{"a": [1, 2]}\n```') == {"a": [1, 2]}
    assert parse_json_reply('Output: {"a": "ž"} done') == {"a": "ž"}


def test_parse_failure_raises():
    with pytest.raises(ValueError):
        parse_json_reply("no json here")
