"""Exercise both judge branches on synthetic, model-free exam runs."""

import json
from copy import deepcopy

import pytest

from remis_aventine.cli import main
from remis_aventine.dual_judge import (
    JudgeIdentity,
    execute_adaptive_dual_judge,
    normalize_verdict,
    plan_dual_judge,
)
from remis_aventine.exam_execution import build_execution_plan, run_execution_plan
from remis_aventine.preference_pack import build_preference_pack
from remis_aventine.preference_report import PreferenceReportError, build_preference_report
from remis_aventine.structural_judge import (
    StructuralJudgeIdentity,
    build_structural_cases,
    execute_structural_dual_judge,
    plan_structural_dual_judge,
)


def _inputs(tmp_path):
    task = {
        "id": "story",
        "case_id": "story",
        "origin": "synthetic",
        "source_lang": "en",
        "target_lang": "zh-CN",
        "source_items": [f"Synthetic {i}" for i in range(5)],
    }
    exam = {
        "exam_id": "comparison",
        "directions": ["en->zh-CN"],
        "translation_tasks": [task],
        "execution_packs": [
            {
                "id": "demo::en->zh-CN",
                "mode": "translation",
                "source_lang": "en",
                "target_lang": "zh-CN",
                "context": "The speaker is addressing a friend.",
                "task_ids": ["story"],
            }
        ],
    }
    plan = build_execution_plan(exam, repetitions=1)

    def run(model, routes):
        items = [
            {
                "item_id": f"story::{i}",
                "output": f"译文 {model} {i}" if i < 4 or model == "b" else "",
                "classification": {"route": route, "structural_review_queue": []},
            }
            for i, route in enumerate(routes)
        ]
        return run_execution_plan(
            plan,
            tmp_path / f"{model}.json",
            lambda _job: {"validation": {"items": items}, "cost_usd": 0},
            max_cost_usd=0,
            reserve_per_call_usd=0,
            execution_identity={"model_family": model, "requested_model": model},
        )

    left = run("a", ["hard_fail", "hard_fail", "pass", "pass", "hard_fail"])
    right = run("b", ["structural_judges", "hard_fail", "pass", "pass", "pass"])
    return exam, left, right


def _judge(pack, tmp_path, *, fail_first=False):
    cases = pack["soft_judge_cases"]
    plan = plan_dual_judge(
        cases, JudgeIdentity("c", "c"), JudgeIdentity("d", "d"), seed=21, audit_rate=1
    )

    def offline(call, case):
        if fail_first and case["id"] == cases[0]["id"]:
            raise TimeoutError("Synthetic timeout")
        vote = ["candidate_a", "candidate_b", "tie", "neither"][int(case["item_id"][-1])]
        return {"verdict": normalize_verdict(vote, call["orientation"]), "cost_usd": 0}

    return execute_adaptive_dual_judge(
        plan,
        cases,
        {"c": offline, "d": offline},
        tmp_path / "soft.json",
        max_cost_usd=0,
        reserve_per_call_usd=0,
    )


class _StructuralJudge:
    def evaluate_once(self, _):
        return {"evaluation": {"verdict": "pass"}}, {}

    def cost_fields(self, *_):
        return {"estimated_cost_usd": 0}


def _review(pack, tmp_path):
    cases = build_structural_cases(pack)
    plan = plan_structural_dual_judge(
        cases, StructuralJudgeIdentity("c", "c"), StructuralJudgeIdentity("d", "d")
    )
    return execute_structural_dual_judge(
        plan,
        cases,
        {"c": _StructuralJudge(), "d": _StructuralJudge()},
        tmp_path / "structural.json",
        max_cost_usd=0,
        reserve_per_call_usd=0,
    )


def test_format_changes_never_resample_or_rescore_language(tmp_path):
    exam, left, right = _inputs(tmp_path)
    pack = build_preference_pack(exam, left, right)
    votes = _judge(pack, tmp_path)
    review = _review(pack, tmp_path)
    before = build_preference_report(pack, soft_report=votes)
    assert before["groups"][0]["format"]["right"]["pending"] == 1
    after = build_preference_report(pack, soft_report=votes, structural_report=review)
    group = after["groups"][0]
    assert group["language"] == before["groups"][0]["language"]
    assert group["format"]["right"]["pending"] == 0
    assert group["format"]["right"]["passed"] == 4
    assert group["format"]["left"]["failed"] == 3
    assert group["language"]["planned"] == 5
    assert group["language"]["eligible"] == group["language"]["submitted"] == 4
    assert group["language"]["resolved"] == 4
    assert group["language"]["coverage"] == 0.8
    assert group["language"]["preference"] == {"left": 0.375, "right": 0.375}
    assert group["language"]["unresolved_reasons"] == {"empty_output": 1}
    assert after["occurrences"][0]["language"] == "candidate_a"
    assert after["occurrences"][1]["language"] == "candidate_b"

    left["results"][0]["validation"]["items"][0]["classification"]["route"] = "pass"
    changed = build_preference_pack(exam, left, right)
    assert changed["soft_judge_cases"] == pack["soft_judge_cases"]
    replay = build_preference_report(changed, soft_report=votes)
    assert replay["groups"][0]["language"] == group["language"]
    assert replay["groups"][0]["format"]["left"]["failed"] == 2


def test_context_survives_batching_and_unreviewable_empty_drafts_are_missing(tmp_path):
    exam, left, right = _inputs(tmp_path)
    left["results"][0]["validation"]["items"][-1]["classification"]["route"] = "structural_judges"
    pack = build_preference_pack(exam, left, right)
    assert pack["soft_judge_cases"][0]["input"]["context"] == exam["execution_packs"][0]["context"]
    assert len(build_structural_cases(pack)) == 1
    report = build_preference_report(pack)
    assert report["occurrences"][-1]["left_route"] == "structural_judges"
    assert report["occurrences"][-1]["left_format"] == "missing"
    assert report["groups"][0]["format"]["left"]["pending"] == 0
    assert report["groups"][0]["format"]["left"]["missing"] == 1


def test_missing_or_uncertain_votes_do_not_count_as_losses(tmp_path):
    pack = build_preference_pack(*_inputs(tmp_path))
    empty = build_preference_report(pack)["groups"][0]["language"]
    assert empty["submitted"] == 0 and empty["preference"]["left"] is None
    votes = _judge(pack, tmp_path)
    votes["summary"]["decisions"][0].update(resolved=False, verdict="unresolved")
    votes["summary"]["decisions"][1]["verdict"] = "uncertain"
    summary = build_preference_report(pack, soft_report=votes)["groups"][0]["language"]
    assert summary["resolved"] == 2
    assert summary["preference"] == {"left": 0.25, "right": 0.25}
    assert summary["unresolved_reasons"] == {
        "uncertain": 1,
        "judge_unresolved": 1,
        "empty_output": 1,
    }


def test_failed_judge_and_inconsistent_positions_stay_out_of_scores(tmp_path):
    pack = build_preference_pack(*_inputs(tmp_path))
    votes = _judge(pack, tmp_path, fail_first=True)
    votes["summary"]["decisions"][1].update(
        resolved=False, verdict="unresolved", judge_position_consistency={"c": False, "d": True}
    )
    language = build_preference_report(pack, soft_report=votes)["groups"][0]["language"]
    assert language["submitted"] == 4 and language["resolved"] == 2
    assert language["unresolved_reasons"] == {
        "judge_failed": 1,
        "judge_position_inconsistent": 1,
        "empty_output": 1,
    }


def test_reports_require_matching_unique_evidence(tmp_path):
    pack = build_preference_pack(*_inputs(tmp_path))
    votes = _judge(pack, tmp_path)
    for key in ("status", "cases_sha256", "protocol"):
        with pytest.raises(PreferenceReportError, match="exact cases"):
            build_preference_report(pack, soft_report={**votes, key: "different"})
    broken = deepcopy(votes)
    broken["summary"]["decisions"][0]["verdict"] = "pass"
    with pytest.raises(PreferenceReportError, match="language verdict"):
        build_preference_report(pack, soft_report=broken)
    for summary in (["wrong shape"], {"decisions": [None] * len(pack["soft_judge_cases"])}):
        with pytest.raises(PreferenceReportError, match="one decision"):
            build_preference_report(pack, soft_report={**votes, "summary": summary})
    decisions = votes["summary"]["decisions"]
    decisions[0] = decisions[1]
    with pytest.raises(PreferenceReportError, match="duplicate"):
        build_preference_report(pack, soft_report=votes)
    decisions.pop()
    with pytest.raises(PreferenceReportError, match="one decision"):
        build_preference_report(pack, soft_report=votes)

    review = _review(pack, tmp_path)
    review["summary"]["decisions"][0]["decisions"] = ["lost_or_added", "acceptable"]
    result = build_preference_report(pack, structural_report=review)
    assert result["groups"][0]["format"]["right"]["pending"] == 1
    review["summary"]["decisions"][0]["decisions"] = ["acceptable"]
    with pytest.raises(PreferenceReportError, match="structural votes"):
        build_preference_report(pack, structural_report=review)


def test_preference_cli_runs_without_keys_and_protects_inputs(tmp_path, capsys):
    exam, _, _ = _inputs(tmp_path)
    source = tmp_path / "exam.json"
    source.write_text(json.dumps(exam), encoding="utf-8")
    pack_path = tmp_path / "pack.json"
    build = [
        "build-preference-pack",
        str(source),
        str(tmp_path / "a.json"),
        str(tmp_path / "b.json"),
        str(pack_path),
        "--seed",
        "3",
        "--json",
    ]
    assert main(build) == 0
    assert json.loads(capsys.readouterr().out)["soft_planned"] == 5
    assert main(build) == 2
    assert main(["report-preference", str(pack_path), str(pack_path)]) == 2
    assert "separate" in capsys.readouterr().err
    pack = json.loads(pack_path.read_text(encoding="utf-8"))
    _judge(pack, tmp_path)
    _review(pack, tmp_path)
    report = tmp_path / "report.json"
    assert (
        main(
            [
                "report-preference",
                str(pack_path),
                str(report),
                "--soft-report",
                str(tmp_path / "soft.json"),
                "--structural-report",
                str(tmp_path / "structural.json"),
                "--json",
            ]
        )
        == 0
    )
    summary = json.loads(capsys.readouterr().out)
    assert summary["groups"][0]["language"]["resolved"] == 4
    assert json.loads(report.read_text(encoding="utf-8"))["groups"] == summary["groups"]
    sample = tmp_path / "sample.json"
    build[4] = str(sample)
    assert main([*build, "--per-direction", "2"]) == 0
    assert json.loads(capsys.readouterr().out)["soft_planned"] == 2
    assert main(["report-preference", str(sample), str(tmp_path / "preview.json")]) == 0
    invalid = tmp_path / "invalid.json"
    invalid.write_text("[]", encoding="utf-8")
    assert main(["report-preference", str(invalid), str(tmp_path / "invalid-output.json")]) == 2
