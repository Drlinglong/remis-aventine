import copy
import json
from argparse import Namespace

import pytest

from remis_aventine import decision_benchmark as db
from remis_aventine import decisions


def case(verdict="clean", labels=None):
    return {
        "id": "a",
        "pair_id": "secret-pair",
        "provenance": "SECRET",
        "input": {
            "source_language": "en",
            "target_language": "zh-Hant",
            "source": "Hello",
            "translation": "你好",
            "context": "",
            "glossary": {},
        },
        "gold": {"verdict": verdict, "categories": labels or [], "rationale": "SECRET"},
    }


def response():
    return {
        "answers": {
            "verdict": {
                "type": "choice",
                "choice": "clean",
                "probabilities": {"clean": 0.9, "issue": 0.05, "insufficient": 0.05},
            },
            **{key: {"type": "noul", "noul": 0.1} for key in db.CATEGORIES},
        }
    }


def test_gold_pair_and_provenance_never_sent():
    item = case()
    body = db.request_body(item, "model")
    item["gold"] = {"verdict": "issue", "categories": ["tag"]}
    assert body == db.request_body(item, "model")
    assert "SECRET" not in json.dumps(body)
    assert "secret-pair" not in json.dumps(body)
    assert body["state"]["review_policy"] == db.POLICY
    for category in db.CATEGORIES:
        assert "verdict问题" not in body["questions"][category]["instructions"]
        assert "state.review_policy" in body["questions"][category]["instructions"]


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), -0.1, 1.1, "0.9"])
def test_bad_probabilities_rejected(value):
    payload = response()
    payload["answers"]["tag"]["noul"] = value
    with pytest.raises(ValueError):
        db.parse_response(payload)


def test_missing_answers_rejected_and_conflicts_preserved():
    payload = response()
    del payload["answers"]["tone"]
    with pytest.raises(ValueError):
        db.parse_response(payload)
    payload = response()
    payload["answers"]["tag"]["noul"] = 0.8
    prediction = db.parse_response(payload)
    assert prediction["verdict"] == "clean"
    assert prediction["categories"] == ["tag"]
    assert prediction["inconsistent"]


def test_failures_not_run_and_abstention_cannot_inflate_accuracy():
    cases = [case("issue", ["tag"]) for _ in range(4)]
    for i, item in enumerate(cases):
        item["id"] = str(i)
    rows = [
        {
            "model": "m",
            "case_id": "0",
            "repeat": 0,
            "status": "ok",
            "prediction": {"verdict": "issue", "categories": ["tag"], "inconsistent": False},
            "cost_usd": 0.01,
            "latency_seconds": 1,
        },
        {
            "model": "m",
            "case_id": "1",
            "repeat": 0,
            "status": "http_failure",
            "cost_usd": None,
            "latency_seconds": 2,
        },
    ]
    row = copy.deepcopy(rows[0])
    row.update(
        case_id="2", prediction={"verdict": "insufficient", "categories": [], "inconsistent": False}
    )
    rows.append(row)
    summary = db.summarize({"cases": cases}, rows, ["m"], 1)["m"]
    assert summary["verdict_accuracy_all"] == 0.25
    assert summary["verdict_accuracy_valid"] == 0.5
    assert summary["issue_recall_all"] == 0.25
    assert summary["category_metrics"]["tag"]["recall_all"] == 0.25
    assert summary["unknown_cost_attempts"] == 1
    assert summary["confusion_matrix"]["issue"]["not_run"] == 1
    assert summary["abstentions_on_decidable"] == 1


def test_checkpoint_no_duplicate_paid_calls_and_plan_mismatch(tmp_path, monkeypatch):
    import hashlib

    exam = tmp_path / "exam.json"
    manifest = tmp_path / "manifest.json"
    exam.write_text(json.dumps({"gold_status": "provisional", "cases": [case()]}))
    manifest.write_text(
        json.dumps({"sha256": hashlib.sha256(exam.read_bytes()).hexdigest(), "case_count": 1})
    )
    args = Namespace(
        exam=exam,
        manifest=manifest,
        models=["m"],
        repeats=1,
        max_cost_usd=1.0,
        reserve_per_call_usd=0.01,
        timeout=30,
        execute=True,
        env_file=tmp_path / "missing",
        output=tmp_path / "output",
        max_calls=None,
    )
    calls = []
    monkeypatch.setattr(db, "api_key", lambda _: "secret")

    def call(*_):
        calls.append(1)
        return {
            "status": "ok",
            "cost_usd": 0.001,
            "latency_seconds": 1,
            "prediction": db.parse_response(response()),
        }

    monkeypatch.setattr(db, "call_once", call)
    db.run(args)
    db.run(args)
    assert len(calls) == 1
    args.repeats = 2
    with pytest.raises(ValueError, match="plan mismatch"):
        db.run(args)
    exam.write_text(exam.read_text() + " ")
    with pytest.raises(ValueError, match="hash mismatch"):
        db.load_exam(exam, manifest)


def test_interrupted_request_is_not_automatically_reissued(tmp_path, monkeypatch):
    import hashlib

    exam = tmp_path / "exam.json"
    manifest = tmp_path / "manifest.json"
    exam.write_text(json.dumps({"gold_status": "provisional", "cases": [case()]}))
    manifest.write_text(
        json.dumps({"sha256": hashlib.sha256(exam.read_bytes()).hexdigest(), "case_count": 1})
    )
    args = Namespace(
        exam=exam,
        manifest=manifest,
        models=["m"],
        repeats=1,
        max_cost_usd=1.0,
        reserve_per_call_usd=0.01,
        timeout=30,
        execute=True,
        env_file=tmp_path / "none",
        output=tmp_path / "out",
        max_calls=None,
    )
    monkeypatch.setattr(db, "api_key", lambda _: "secret")

    def interrupt(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(db, "call_once", interrupt)
    with pytest.raises(KeyboardInterrupt):
        db.run(args)
    with pytest.raises(ValueError, match="may have been billed"):
        db.run(args)


def test_concurrent_reservations_and_unknown_costs_bound_dispatch(tmp_path, monkeypatch):
    import hashlib

    cases = [case() for _ in range(8)]
    for i, item in enumerate(cases):
        item["id"] = str(i)
    exam = tmp_path / "exam.json"
    manifest = tmp_path / "manifest.json"
    exam.write_text(json.dumps({"gold_status": "provisional", "cases": cases}))
    manifest.write_text(
        json.dumps({"sha256": hashlib.sha256(exam.read_bytes()).hexdigest(), "case_count": 8})
    )
    args = Namespace(
        exam=exam,
        manifest=manifest,
        models=["m"],
        repeats=1,
        workers=8,
        max_cost_usd=0.025,
        reserve_per_call_usd=0.01,
        timeout=30,
        execute=True,
        env_file=tmp_path / "none",
        output=tmp_path / "out",
        max_calls=None,
    )
    calls = []
    monkeypatch.setattr(db, "api_key", lambda _: "secret")

    def call(*_):
        calls.append(1)
        return {
            "status": "ok",
            "cost_usd": None,
            "latency_seconds": 1,
            "prediction": db.parse_response(response()),
        }

    monkeypatch.setattr(db, "call_once", call)
    result = db.run(args)
    assert len(calls) == 2
    assert result["status"] == "budget_stopped"
    saved = json.loads((args.output / "checkpoint.json").read_text(encoding="utf-8"))
    assert saved["inflight"] == []


def test_canonical_snapshot_is_accepted_without_fallback(monkeypatch):
    payload = response()
    payload["model"] = db.MODEL_SNAPSHOTS[db.MODELS[0]]

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self):
            return json.dumps(payload).encode()

    monkeypatch.setattr(decisions.urllib.request, "urlopen", lambda *a, **kw: Response())
    result = db.call_once(db.request_body(case(), db.MODELS[0]), "secret", 1)
    assert result["status"] == "ok"
    assert result["returned_model"] == payload["model"]
    payload["model"] = "unexpected-provider/model"
    assert (
        db.call_once(db.request_body(case(), db.MODELS[0]), "secret", 1)["status"]
        == "model_mismatch"
    )
