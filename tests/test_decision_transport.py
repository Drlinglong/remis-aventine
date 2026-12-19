"""Failure handling and local reporting for the archived Decisions API runner."""

import hashlib
import io
import json
import urllib.error
from argparse import Namespace

import pytest

from remis_aventine import decision_benchmark as db
from remis_aventine import decisions
from remis_aventine.judge import OpenRouterGemini38Judge

KEY = "test-key-value"


def _case(case_id="a"):
    return {
        "id": case_id,
        "input": {
            "source_language": "en",
            "target_language": "zh-Hant",
            "source": "Hello",
            "translation": "你好",
            "context": "",
            "glossary": {},
        },
        "gold": {"verdict": "clean", "categories": [], "rationale": "ok"},
    }


def _payload(**extra):
    return {
        "model": "m",
        "answers": {
            "verdict": {
                "type": "choice",
                "choice": "clean",
                "probabilities": {"clean": 0.9, "issue": 0.05, "insufficient": 0.05},
            },
            **{key: {"type": "noul", "noul": 0.1} for key in db.CATEGORIES},
        },
        **extra,
    }


def _call(monkeypatch, reply):
    def urlopen(*_args, **_kwargs):
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(reply)

    monkeypatch.setattr(decisions.urllib.request, "urlopen", urlopen)
    return decisions.call_once(decisions.request_body(_case(), "m"), KEY, 1)


@pytest.mark.parametrize(
    ("raw", "status"),
    [
        (b"  ", "empty_response"),
        (b"{broken", "json_parse_failure"),
        (b"[]", "schema_failure"),
        (json.dumps({"model": "m", "answers": {}}).encode(), "schema_failure"),
    ],
)
def test_unusable_replies_are_classified_without_a_prediction(monkeypatch, raw, status):
    result = _call(monkeypatch, raw)
    assert result["status"] == status
    assert "prediction" not in result
    assert result["cost_usd"] is None
    assert result["latency_seconds"] >= 0


@pytest.mark.parametrize(
    ("cost", "expected"), [(0.002, 0.002), (-1, None), (True, None), ("1", None)]
)
def test_only_valid_reported_costs_are_recorded(monkeypatch, cost, expected):
    result = _call(monkeypatch, json.dumps(_payload(usage={"cost": cost})).encode())
    assert result["status"] == "ok"
    assert result["cost_usd"] == expected


def test_http_errors_keep_the_body_but_redact_the_key(monkeypatch):
    body = io.BytesIO(f"bad credential {KEY}".encode())
    result = _call(monkeypatch, urllib.error.HTTPError("https://x", 401, "no", {}, body))
    assert (result["status"], result["http_status"]) == ("http_failure", 401)
    assert result["raw_response"] == "bad credential [REDACTED]"


@pytest.mark.parametrize("error", [TimeoutError(KEY), urllib.error.URLError(KEY)])
def test_transport_errors_never_expose_exception_text(monkeypatch, error):
    result = _call(monkeypatch, error)
    assert result["status"] == "transport_failure"
    assert result["error"] == type(error).__name__
    assert KEY not in json.dumps(result)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"choice": "maybe"}, "Invalid verdict choice"),
        ({"probabilities": {"clean": 1}}, "Missing verdict probabilities"),
        (
            {"probabilities": {"clean": 0.5, "issue": 0.1, "insufficient": 0.1}},
            "do not sum to one",
        ),
        ({"choice": "issue"}, "not a most-probable choice"),
    ],
)
def test_incoherent_verdicts_are_rejected(change, message):
    payload = _payload()
    payload["answers"]["verdict"].update(change)
    with pytest.raises(ValueError, match=message):
        decisions.parse_response(payload)


def test_wrong_category_answer_type_is_rejected():
    payload = _payload()
    payload["answers"]["tag"]["type"] = "choice"
    with pytest.raises(ValueError, match="Invalid category answer type"):
        decisions.parse_response(payload)


def test_key_comes_from_environment_then_file(tmp_path, monkeypatch):
    env = tmp_path / "settings.env"
    env.write_text("# note\nOTHER=1\nOPENROUTER_API_KEY = 'from-file'\n", encoding="utf-8")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert decisions.api_key(env) == "from-file"
    with pytest.raises(ValueError, match="not configured"):
        decisions.api_key(tmp_path / "missing")
    monkeypatch.setenv("OPENROUTER_API_KEY", "from-environment")
    assert decisions.api_key(env) == "from-environment"


def _args(tmp_path, case_count=1, **changes):
    exam, manifest = tmp_path / "exam.json", tmp_path / "manifest.json"
    cases = [_case(str(index)) for index in range(case_count)]
    exam.write_text(json.dumps({"gold_status": "provisional", "cases": cases}), encoding="utf-8")
    digest = hashlib.sha256(exam.read_bytes()).hexdigest()
    manifest.write_text(json.dumps({"sha256": digest, "case_count": case_count}), encoding="utf-8")
    values = {
        "exam": exam,
        "manifest": manifest,
        "models": ["m"],
        "repeats": 1,
        "workers": 1,
        "max_cost_usd": 1.0,
        "reserve_per_call_usd": 0.01,
        "timeout": 1,
        "execute": True,
        "report_only": False,
        "env_file": tmp_path / "missing",
        "output": tmp_path / "out",
        "max_calls": None,
    }
    return Namespace(**{**values, **changes})


@pytest.mark.parametrize(
    ("http_status", "attempts", "reason"),
    [(401, 1, "HTTP 401"), (500, 3, "three consecutive failures")],
)
def test_failing_models_stop_before_spending_the_whole_schedule(
    tmp_path, monkeypatch, http_status, attempts, reason
):
    monkeypatch.setattr(db, "api_key", lambda _: KEY)
    monkeypatch.setattr(
        db,
        "call_once",
        lambda *_: {
            "status": "http_failure",
            "http_status": http_status,
            "cost_usd": None,
            "latency_seconds": 0,
        },
    )
    result = db.run(_args(tmp_path, case_count=6))
    assert result["status"] == "completed_with_blocks"
    assert result["attempted"] == attempts
    assert result["stopped_models"] == {"m": reason}


def test_dry_run_and_report_only_need_no_key_or_network(tmp_path, monkeypatch):
    args = _args(tmp_path, case_count=2, max_calls=1)
    prediction = decisions.parse_response(_payload())
    with monkeypatch.context() as patch:
        patch.setattr(db, "api_key", lambda _: KEY)
        patch.setattr(
            db,
            "call_once",
            lambda *_: {
                "status": "ok",
                "cost_usd": 0.001,
                "latency_seconds": 0,
                "prediction": prediction,
            },
        )
        assert db.run(args)["status"] == "call_limit_stopped"

    def forbidden(*_args):
        raise AssertionError("offline modes must not read keys or call the API")

    monkeypatch.setattr(db, "api_key", forbidden)
    monkeypatch.setattr(db, "call_once", forbidden)
    args.execute = False
    assert db.run(args)["plan"]["planned_calls"] == 2
    args.report_only = True
    assert db.run(args) == {"mode": "report-only", "attempted": 1}
    review = (args.output / "item-review.md").read_text(encoding="utf-8")
    assert "| m | 1 | clean | 无 | 是 | 否 |" in review
    assert "| m | — | 未执行 | — | — | — |" in review
    args.repeats = 2
    with pytest.raises(ValueError, match="plan mismatch"):
        db.run(args)


def test_cli_dry_run_and_argument_limits(tmp_path, monkeypatch, capsys):
    args = _args(tmp_path)
    argv = ["prog", "--exam", str(args.exam), "--manifest", str(args.manifest), "--models", "m"]
    monkeypatch.setattr("sys.argv", argv)
    db.main()
    assert json.loads(capsys.readouterr().out)["mode"] == "dry-run"
    for extra in (["--workers", "17"], ["--max-calls", "0"], ["--repeats", "0"]):
        monkeypatch.setattr("sys.argv", argv + extra)
        with pytest.raises(SystemExit) as stopped:
            db.main()
        assert stopped.value.code == 2


def test_gemini38_cost_prefers_reported_usage_and_accumulates():
    usage = {
        "cache_hit_input_tokens": 1_000_000,
        "cache_miss_input_tokens": 1_000_000,
        "output_tokens": 1_000_000,
        "cost_in_usd_ticks": 0,
    }
    judge = OpenRouterGemini38Judge(KEY)
    estimated = judge.cost_fields(usage, {})
    assert estimated["cost_source"] == "token_estimate"
    assert estimated["exact_cost_usd"] == pytest.approx(4.575)
    reported = judge.cost_fields(
        {**usage, "cost_in_usd_ticks": 20_000_000_000}, {"cumulative_exact_cost_usd": 1.5}
    )
    assert reported["cost_source"] == "openrouter_usage"
    assert reported["cumulative_exact_cost_usd"] == pytest.approx(3.5)
