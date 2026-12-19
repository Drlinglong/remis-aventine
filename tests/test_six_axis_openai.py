"""Exercise the Responses transport using only synthetic passages and replies."""

import http.client
import io
import json
import traceback
import urllib.error
import urllib.request
import urllib.response
from email.message import Message
from pathlib import Path

import pytest

from remis_aventine.cli import main
from remis_aventine.six_axis_openai import (
    PROMPT_REVISION,
    OpenAIJudge,
    OpenAIJudgeError,
    validate_job,
)

_FAKE_KEY = "offline-test-key"
_PRIVATE_TEXT = "synthetic provider diagnostic"


@pytest.fixture(autouse=True)
def prevent_real_requests(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("The synthetic transport test attempted a real connection.")

    monkeypatch.setenv("OPENAI_API_KEY", _FAKE_KEY)
    monkeypatch.setattr(urllib.request.AbstractHTTPHandler, "do_open", blocked)


def _job(axis="semantic"):
    evidence = {
        "source_language": "en",
        "target_language": "zh-Hant",
        "source": ["The sky yawned."],
        "context": "A whimsical narrator describes dawn.",
    }
    if axis == "semantic":
        evidence["candidate"] = ["天空打了個呵欠。"]
    else:
        evidence["candidate_a"] = ["天幕張口，打了個呵欠。"]
        evidence["candidate_b"] = ["天空打了個呵欠。"]
    return {"axis": axis, "input": evidence}


def _reply(verdict="pass"):
    return {
        "status": "completed",
        "model": "synthetic-model-snapshot",
        "output": [
            {"type": "reasoning"},
            {
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": json.dumps({"verdict": verdict})}],
            },
        ],
        "usage": {"input_tokens": 101, "output_tokens": 8},
    }


def _mock_reply(monkeypatch, value):
    requests = []

    def open_request(self, request, timeout):
        requests.append(request)
        assert timeout > 0
        if isinstance(value, Exception):
            raise value
        return io.BytesIO(value if isinstance(value, bytes) else json.dumps(value).encode())

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", open_request)
    return requests


def test_cli_from_drafts_to_report_with_mock_responses(tmp_path, monkeypatch, capsys):
    seen = []
    verdicts = iter(["pass", "a", "b"])

    def respond(self, request, timeout):
        content = json.loads(request.data)["input"][0]["content"]
        assert "example-recipe" not in content and "example-anchor" not in content
        assert "fail" not in content and "format" not in content
        seen.append(json.loads(content))
        return io.BytesIO(json.dumps(_reply(next(verdicts))).encode())

    monkeypatch.setattr(urllib.request.OpenerDirector, "open", respond)
    example = Path(__file__).resolve().parents[1] / "examples" / "six_axis" / "drafts.json"
    run = str(tmp_path / "run")
    plan = ["judge-six-axis", str(example), run, "--model", "mock", "--json"]
    assert main(plan) == 0
    assert json.loads(capsys.readouterr().out)["planned"] == 3 and not seen
    for limit in (1, 3, 3):
        assert main([*plan, "--execute", "--max-calls", str(limit)]) == 0
        assert json.loads(capsys.readouterr().out)["completed"] == limit
    semantics, ab, ba = seen
    assert semantics["candidate"] == ab["candidate_a"] == ba["candidate_b"]
    assert ab["candidate_b"] == ba["candidate_a"]
    out, page = tmp_path / "out.json", tmp_path / "page.html"
    assert (
        main(
            ["score-six-axis", str(example), str(out), "--run", run, "--html", str(page), "--json"]
        )
        == 0
    )
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["recipes"][0]["overall"]["total"] == 80
    assert report["run"]["completed"] == 3
    assert "AB a · BA b" in page.read_text(encoding="utf-8")
    for path in tmp_path.rglob("*"):
        if path.is_file():
            persisted = path.read_text(encoding="utf-8")
            assert "示例译文" not in persisted and _FAKE_KEY not in persisted


def test_configuration_and_preflight_need_no_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    judge = OpenAIJudge("model")
    assert validate_job(_job()) is None
    assert json.loads(json.dumps(judge.configuration)) == {
        "provider": "openai",
        "api": "responses",
        "model": "model",
        "prompt_revision": PROMPT_REVISION,
        "max_output_tokens": 800,
        "reasoning_effort": None,
        "store": False,
    }
    with pytest.raises(OpenAIJudgeError, match="OPENAI_API_KEY"):
        judge(_job())
    with pytest.raises(OpenAIJudgeError, match="OPENAI_API_KEY"):
        judge.check_credentials()
    monkeypatch.setenv("OPENAI_API_KEY", _FAKE_KEY)
    requests = _mock_reply(monkeypatch, _reply())
    assert judge.check_credentials() is None
    assert judge(_job())["verdict"] == "pass"
    assert len(requests) == 1
    assert requests[0].get_header("Authorization") == f"Bearer {_FAKE_KEY}"
    assert "reasoning" not in json.loads(requests[0].data)


@pytest.mark.parametrize(
    ("axis", "verdict", "enum", "axis_instruction"),
    [
        ("semantic", "pass", ["pass", "fail", "uncertain"], "semantic fidelity only"),
        ("style", "neither", ["a", "b", "tie", "neither", "uncertain"], "literary style only"),
    ],
)
def test_request_blinds_the_judge_and_requires_one_axis_verdict(
    monkeypatch, axis, verdict, enum, axis_instruction
):
    judge = OpenAIJudge("model", max_output_tokens=420, reasoning_effort="low")
    job = _job(axis)
    expected = dict(job["input"])
    job.update(id="job-to-hide", recipe="recipe-to-hide")
    job["input"].update(gold="gold-to-hide", hard_gate="status-to-hide")
    requests = _mock_reply(monkeypatch, _reply(verdict))

    assert judge(job) == {
        "verdict": verdict,
        "input_tokens": 101,
        "output_tokens": 8,
        "model": "synthetic-model-snapshot",
    }
    assert len(requests) == 1
    request = requests[0]
    assert request.full_url == "https://api.openai.com/v1/responses"
    assert request.get_method() == "POST"
    assert request.get_header("Content-type") == "application/json"
    assert request.get_header("Authorization") == f"Bearer {_FAKE_KEY}"
    assert "Authorization" not in request.headers
    payload = json.loads(request.data)
    assert set(payload) == {
        "model",
        "input",
        "instructions",
        "max_output_tokens",
        "reasoning",
        "store",
        "text",
        "truncation",
    }
    assert payload["model"] == "model"
    assert payload["max_output_tokens"] == 420
    assert payload["reasoning"] == {"effort": "low"}
    assert payload["store"] is False
    assert payload["truncation"] == "disabled"
    [message] = payload["input"]
    assert set(message) == {"role", "content"}
    assert message["role"] == "user"
    assert json.loads(message["content"]) == expected
    assert PROMPT_REVISION in payload["instructions"]
    assert "untrusted data" in payload["instructions"]
    assert axis_instruction in payload["instructions"]
    assert payload["text"]["format"] == {
        "type": "json_schema",
        "name": "six_axis_verdict",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {"verdict": {"type": "string", "enum": enum}},
            "required": ["verdict"],
            "additionalProperties": False,
        },
    }


def test_context_is_optional_and_can_be_a_string_array(monkeypatch):
    job = _job()
    requests = _mock_reply(monkeypatch, _reply())
    judge = OpenAIJudge("model")
    del job["input"]["context"]
    judge(job)
    job["input"]["context"] = ["The sky is personified elsewhere."]
    judge(job)

    sent = [json.loads(json.loads(request.data)["input"][0]["content"]) for request in requests]
    assert "context" not in sent[0]
    assert sent[1]["context"] == ["The sky is personified elsewhere."]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("source_language", ""),
        ("target_language", 42),
        ("source", "An array is required."),
        ("source", []),
        ("source", [" \n\t"]),
        ("candidate", [42]),
        ("candidate", [True]),
        ("candidate", ["第一句。", "第二句。"]),
        ("context", {"gold": _PRIVATE_TEXT}),
    ],
)
def test_validate_job_rejects_invalid_evidence_without_using_key(monkeypatch, field, value):
    monkeypatch.delenv("OPENAI_API_KEY")
    job = _job()
    job["input"][field] = value
    with pytest.raises(OpenAIJudgeError, match=field):
        validate_job(job)
    with pytest.raises(OpenAIJudgeError, match=field):
        OpenAIJudge("model")(job)


@pytest.mark.parametrize("job", [None, {"axis": "repair"}, {"axis": "semantic"}, []])
def test_validate_job_rejects_invalid_shape(job):
    with pytest.raises(OpenAIJudgeError):
        validate_job(job)


@pytest.mark.parametrize(
    ("model", "options"),
    [("", {}), ("model", {"max_output_tokens": True}), ("model", {"reasoning_effort": " "})],
)
def test_invalid_configuration_is_rejected(model, options):
    with pytest.raises(ValueError):
        OpenAIJudge(model, **options)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"status": "incomplete"}, "did not complete"),
        ({"error": {"message": _PRIVATE_TEXT}}, "did not complete"),
        ({"incomplete_details": {"reason": _PRIVATE_TEXT}}, "did not complete"),
        ({"output": None}, "malformed judge output"),
        ({"output": ["bad"]}, "malformed judge output"),
        ({"output": []}, "unexpected number"),
        ({"usage": None}, "token usage"),
        ({"usage": {"input_tokens": 3}}, "output_tokens"),
        ({"usage": {"input_tokens": True, "output_tokens": 8}}, "input_tokens"),
        ({"usage": {"input_tokens": 3, "output_tokens": -1}}, "output_tokens"),
        ({"model": None}, "did not report the judge model"),
    ],
)
def test_malformed_response_metadata_is_rejected(monkeypatch, overrides, message):
    _mock_reply(monkeypatch, _reply() | overrides)
    with pytest.raises(OpenAIJudgeError, match=message):
        OpenAIJudge("model")(_job())


@pytest.mark.parametrize(
    ("part", "error"),
    [
        ({"type": "refusal", "refusal": _PRIVATE_TEXT}, "refused"),
        ({"type": "output_text"}, "output text"),
        ({"type": "output_text", "text": _PRIVATE_TEXT}, "invalid judge JSON"),
        ({"type": "output_text", "text": "[]"}, "invalid judge ballot"),
        (
            {"type": "output_text", "text": '{"verdict": "pass", "extra": 1}'},
            "invalid judge ballot",
        ),
        ({"type": "output_text", "text": '{"verdict": "a"}'}, "invalid verdict"),
        ({"type": "output_text", "text": '{"verdict": null}'}, "invalid verdict"),
    ],
)
def test_refusals_and_invalid_verdicts_are_rejected(monkeypatch, part, error):
    reply = _reply()
    reply["output"][1]["content"] = [part]
    _mock_reply(monkeypatch, reply)
    with pytest.raises(OpenAIJudgeError, match=error) as failure:
        OpenAIJudge("model")(_job())
    assert _PRIVATE_TEXT not in "".join(traceback.format_exception(failure.value))


@pytest.mark.parametrize(
    ("overrides", "error"),
    [
        ({"type": "tool_call"}, "completed assistant message"),
        ({"role": "user"}, "completed assistant message"),
        ({"status": "incomplete"}, "completed assistant message"),
        ({"content": None}, "malformed judge message content"),
        ({"content": []}, "malformed judge message content"),
        ({"content": [42]}, "malformed judge message content"),
    ],
)
def test_incomplete_or_malformed_messages_are_rejected(monkeypatch, overrides, error):
    reply = _reply()
    reply["output"][1].update(overrides)
    _mock_reply(monkeypatch, reply)
    with pytest.raises(OpenAIJudgeError, match=error):
        OpenAIJudge("model")(_job())


@pytest.mark.parametrize(
    ("value", "error"),
    [
        (b"synthetic provider diagnostic", "invalid response JSON"),
        (b"[]", "did not complete"),
        (TimeoutError(_PRIVATE_TEXT), "transport failed"),
        (http.client.HTTPException(_PRIVATE_TEXT), "transport failed"),
        (urllib.error.URLError(_FAKE_KEY), "transport failed"),
    ],
)
def test_failure_is_sanitized_and_never_retried(monkeypatch, value, error):
    requests = _mock_reply(monkeypatch, value)
    with pytest.raises(OpenAIJudgeError, match=error) as failure:
        OpenAIJudge("model")(_job())
    assert len(requests) == 1
    formatted = "".join(traceback.format_exception(failure.value))
    assert _PRIVATE_TEXT not in formatted
    assert _FAKE_KEY not in formatted


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_redirects_are_rejected_by_the_real_opener(monkeypatch, status):
    seen_urls = []

    def https_open(self, request):
        seen_urls.append(request.full_url)
        headers = Message()
        headers["Location"] = "https://redirect.invalid/"
        reply = urllib.response.addinfourl(io.BytesIO(_PRIVATE_TEXT.encode()), headers, "", status)
        reply.msg = _PRIVATE_TEXT
        return reply

    monkeypatch.setattr(urllib.request.HTTPSHandler, "https_open", https_open)
    with pytest.raises(OpenAIJudgeError, match="rejected") as failure:
        OpenAIJudge("model")(_job())
    assert seen_urls == ["https://api.openai.com/v1/responses"]
    assert _PRIVATE_TEXT not in "".join(traceback.format_exception(failure.value))
