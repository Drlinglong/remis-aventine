from __future__ import annotations

import json

import pytest

from remis_aventine.remis_pairwise import (
    RemisPairwiseError,
    build_remis_pairwise_pack,
    render_remis_pairwise_markdown,
    summarize_remis_pairwise,
    write_remis_pairwise_report,
)


def _case(case_id: str, *, track: str, passed: bool, unchanged: bool | None = None) -> dict:
    metrics = {"hard_pass": passed}
    if unchanged is not None:
        metrics.update(valid_items_unchanged=unchanged, reference_exact_match=unchanged)
    case = {
        "id": case_id,
        "track": track,
        "execution_status": "completed",
        "hard_validation": {"enabled": True, "passed": passed, "findings": []},
        "automatic_metrics": metrics,
        "candidate_outputs": [f"{case_id}-output"],
        "source_inputs": [f"{case_id}-source"],
        "source_metadata": {"source_language": "en", "target_language": "zh-CN"},
    }
    if track == "repair":
        case["repair_evidence"] = {
            "broken_translation": ["broken"],
            "reference_translation": ["fixed"],
            "injected_errors": [{"code": "test"}],
        }
    return case


def _run(
    recipe: str,
    sha: str,
    cases: list[dict],
    *,
    reasoning_label: str | None = None,
) -> dict:
    recipe_payload = {"id": recipe, "sha256": sha}
    if reasoning_label is not None:
        recipe_payload["snapshot"] = {
            "request_profile": {
                "reasoning_label": reasoning_label,
                "reasoning": {"effort": reasoning_label, "exclude": True},
            }
        }
    return {
        "schema_version": 1,
        "run_id": f"run-{recipe}",
        "suite": "remis",
        "recipe": recipe_payload,
        "started_at": "2026-07-15T00:00:00Z",
        "finished_at": "2026-07-15T00:00:01Z",
        "environment": {"model_label": recipe},
        "cases": cases,
        "summary": {},
    }


def _judge(case_id: str, verdict: str) -> dict:
    return {
        "schema_version": 1,
        "case_id": case_id,
        "judge": {
            "profile": "test",
            "model": "fake",
            "prompt_revision": "test-v1",
            "calibration_revision": "test-pack",
        },
        "evaluation": {
            "mode": "pairwise",
            "verdict": verdict,
            "confidence": "high",
            "errors": [],
            "rationale": "Synthetic decision.",
            "limitations": [],
        },
    }


def _write(path, value) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")


def test_build_pack_applies_hard_veto_and_summarizes_repair(tmp_path) -> None:
    left_path = tmp_path / "left.json"
    right_path = tmp_path / "right.json"
    output = tmp_path / "pack.json"
    _write(
        left_path,
        _run(
            "left",
            "a" * 64,
            [
                _case("hard", track="translation", passed=True),
                _case("soft", track="repair", passed=True, unchanged=False),
            ],
        ),
    )
    _write(
        right_path,
        _run(
            "right",
            "b" * 64,
            [
                _case("hard", track="translation", passed=False),
                _case("soft", track="repair", passed=True, unchanged=True),
            ],
        ),
    )

    pack = build_remis_pairwise_pack(left_path, right_path, output, legacy_hard_veto=True)

    assert pack["policy_cases"][0]["winner"] == "left"
    assert [case["id"] for case in pack["cases"]] == ["soft"]
    assert pack["cases"][0]["evaluation_mode"] == "pairwise"
    assert "gold" not in pack["cases"][0]
    assert pack["repair_over_editing"]["left"]["over_editing_count"] == 1
    assert pack["repair_over_editing"]["right"]["over_editing_count"] == 0
    report = summarize_remis_pairwise(output)
    assert report["schema_version"] == 1
    assert report["summary"]["hard_validation_decision_count"] == 1
    assert "Historical hard-veto results" in render_remis_pairwise_markdown(report)


def test_report_requires_position_consistency(tmp_path) -> None:
    left = _run("left", "a" * 64, [_case("soft", track="repair", passed=True, unchanged=True)])
    right = _run("right", "b" * 64, [_case("soft", track="repair", passed=True, unchanged=True)])
    left_path = tmp_path / "left.json"
    right_path = tmp_path / "right.json"
    pack_path = tmp_path / "pack.json"
    _write(left_path, left)
    _write(right_path, right)
    pack = build_remis_pairwise_pack(left_path, right_path, pack_path)
    pack["cases"][0]["judge_output"] = _judge("soft", "candidate_a")
    pack["cases"][0]["swap_judge_output"] = _judge("soft", "candidate_b")
    _write(pack_path, pack)

    report = summarize_remis_pairwise(pack_path)

    assert report["summary"]["left_win_count"] == 1
    assert report["summary"]["unresolved_count"] == 0
    assert "Repair restraint" in render_remis_pairwise_markdown(report)
    assert report["recipes"]["left"]["reasoning_label"] == "unknown"

    pack["cases"][0]["swap_judge_output"] = _judge("soft", "candidate_a")
    _write(pack_path, pack)
    inconsistent = summarize_remis_pairwise(pack_path)
    assert inconsistent["summary"]["judge_position_inconsistent_count"] == 1
    assert inconsistent["summary"]["unresolved_count"] == 1

    json_path = tmp_path / "nested" / "report.json"
    markdown_path = tmp_path / "nested" / "report.md"
    written = write_remis_pairwise_report(pack_path, json_path, markdown_path)
    assert json.loads(json_path.read_text(encoding="utf-8")) == written
    assert markdown_path.read_text(encoding="utf-8").startswith("# Remis recipe pairwise report")


def test_pairwise_report_preserves_explicit_reasoning_label(tmp_path) -> None:
    left = _run(
        "left",
        "a" * 64,
        [_case("soft", track="translation", passed=True)],
        reasoning_label="high",
    )
    right = _run(
        "right",
        "b" * 64,
        [_case("soft", track="translation", passed=True)],
        reasoning_label="reasoning",
    )
    left_path = tmp_path / "left.json"
    right_path = tmp_path / "right.json"
    pack_path = tmp_path / "pack.json"
    _write(left_path, left)
    _write(right_path, right)

    pack = build_remis_pairwise_pack(left_path, right_path, pack_path)

    assert pack["recipes"]["left"]["reasoning_label"] == "high"
    assert pack["recipes"]["right"]["reasoning_label"] == "reasoning"


def test_pairwise_rejects_mismatched_case_sets(tmp_path) -> None:
    left_path = tmp_path / "left.json"
    right_path = tmp_path / "right.json"
    _write(
        left_path,
        _run("left", "a" * 64, [_case("left-only", track="translation", passed=True)]),
    )
    _write(
        right_path,
        _run("right", "b" * 64, [_case("right-only", track="translation", passed=True)]),
    )

    with pytest.raises(RemisPairwiseError, match="identical case ids"):
        build_remis_pairwise_pack(
            left_path, right_path, tmp_path / "pack.json", legacy_hard_veto=True
        )


def test_independent_pack_keeps_failed_and_pending_candidates_blind(tmp_path) -> None:
    left_path = tmp_path / "left.json"
    right_path = tmp_path / "right.json"
    pack_path = tmp_path / "pack.json"
    left_cases = [
        _case("one-failed", track="repair", passed=True),
        _case("both-failed", track="translation", passed=False),
        _case("pending", track="translation", passed=False),
    ]
    right_cases = [_case(case["id"], track=case["track"], passed=False) for case in left_cases]
    left_cases[0]["source_metadata"]["focus"] = ["missing tag"]
    left_cases[0]["hard_validation"]["findings"] = [{"code": "synthetic_finding"}]
    left_cases[2]["hard_validation"]["passed"] = None
    left_cases[2]["execution_status"] = "structured_output_failure"
    right_cases[2]["hard_validation"] = {"enabled": False, "passed": None, "findings": []}
    left = _run("left", "a" * 64, left_cases)
    right = _run("right", "b" * 64, right_cases)
    _write(left_path, left)
    _write(right_path, right)

    pack = build_remis_pairwise_pack(left_path, right_path, pack_path)
    assert pack["id"].startswith("remis-pairwise-v2-")
    assert [case["id"] for case in pack["cases"]] == ["both-failed", "one-failed", "pending"]
    assert pack["cases"][1]["input"] == {
        "source": ["one-failed-source"],
        "source_language": "en",
        "target_language": "zh-CN",
        "candidate_a": ["one-failed-output"],
        "candidate_b": ["one-failed-output"],
    }
    assert pack["comparisons"][1]["hard_validation"]["left"]["findings"] == [
        {"code": "synthetic_finding"}
    ]

    def report_with_votes(value):
        for case in value["cases"]:
            case_id = case["id"]
            case["judge_output"] = _judge(case_id, "candidate_b")
            case["swap_judge_output"] = _judge(case_id, "candidate_a")
        _write(pack_path, value)
        return summarize_remis_pairwise(pack_path)

    report = report_with_votes(pack)
    assert report["schema_version"] == 2
    assert report["summary"]["planned_count"] == report["summary"]["right_win_count"] == 3
    assert report["hard_summary"] == {
        "left": {"passed": 1, "failed": 1, "pending": 1},
        "right": {"failed": 2, "disabled": 1},
    }

    right_cases[0]["hard_validation"]["passed"] = True
    _write(right_path, right)
    revalidated = build_remis_pairwise_pack(left_path, right_path, pack_path)
    assert revalidated["id"] == pack["id"]
    assert [case["input"] for case in revalidated["cases"]] == [
        case["input"] for case in pack["cases"]
    ]
    updated_report = report_with_votes(revalidated)
    assert updated_report["summary"] == report["summary"]
    assert updated_report["hard_summary"]["right"] == {"passed": 1, "failed": 1, "disabled": 1}


def test_independent_pack_preserves_missing_and_unalignable_comparisons(tmp_path) -> None:
    left_path = tmp_path / "left.json"
    right_path = tmp_path / "right.json"
    pack_path = tmp_path / "pack.json"
    case_ids = ["no-output", "mismatch", "bad-count", "bad-output", "bad-repair", "no-source"]
    left_cases = {
        case_id: _case(case_id, track="translation", passed=False) for case_id in case_ids
    }
    right_cases = {
        case_id: _case(case_id, track="translation", passed=True) for case_id in case_ids
    }
    right_cases["no-output"]["candidate_outputs"] = None
    left_cases["mismatch"]["source_metadata"]["target_language"] = "fr"
    left_cases["bad-count"]["candidate_outputs"].append("extra")
    left_cases["bad-output"]["candidate_outputs"] = [" "]
    left_cases["bad-repair"] = _case("bad-repair", track="repair", passed=False)
    right_cases["bad-repair"] = _case("bad-repair", track="repair", passed=True)
    right_cases["bad-repair"]["repair_evidence"]["broken_translation"] = ["different"]
    left_cases["no-source"]["source_inputs"] = []
    left_cases["absent"] = _case("absent", track="translation", passed=False)
    _write(left_path, _run("left", "a" * 64, list(left_cases.values())))
    _write(right_path, _run("right", "b" * 64, list(right_cases.values())))

    pack = build_remis_pairwise_pack(left_path, right_path, pack_path)
    assert pack["cases"] == []
    report = summarize_remis_pairwise(pack_path)
    assert report["summary"]["planned_count"] == report["summary"]["unresolved_count"] == 7
    assert report["summary"]["submitted_count"] == report["summary"]["decided_count"] == 0
    assert report["summary"]["right_win_count"] == report["summary"]["neither_count"] == 0
    assert report["summary"]["unresolved_reason_counts"] == {
        "missing_case": 1,
        "candidate_count_mismatch": 1,
        "malformed_candidate_output": 1,
        "repair_input_mismatch": 1,
        "source_mismatch": 1,
        "missing_candidate_output": 1,
        "missing_source_evidence": 1,
    }
    assert report["cases"][0]["hard_validation"]["right"] is None
    assert report["hard_summary"]["right"] == {"missing": 1, "passed": 6}
    assert "Hard validation" in render_remis_pairwise_markdown(report)


def test_preserved_slots_keep_aligned_neighbours_and_do_not_shift_candidates(tmp_path) -> None:
    def batch(case_id, outputs):
        case = _case(case_id, track="translation", passed=False)
        case["source_inputs"] = ["one", "two", "three"]
        case["candidate_outputs"] = outputs
        return case

    left = [batch("partial", ["A1", "", "A3"]), batch("disjoint", ["A1", None, ""])]
    right = [batch("partial", [None, "B2", "B3"]), batch("disjoint", ["", "B2", "B3"])]
    paths = [tmp_path / name for name in ("a.json", "b.json", "pack.json")]
    _write(paths[0], _run("a", "a" * 64, left))
    _write(paths[1], _run("b", "b" * 64, right))
    pack = build_remis_pairwise_pack(*paths)

    assert [case["id"] for case in pack["cases"]] == ["partial"]
    inputs = pack["cases"][0]["input"]
    assert (inputs["source"], inputs["candidate_a"], inputs["candidate_b"]) == (
        ["three"],
        ["A3"],
        ["B3"],
    )
    report = summarize_remis_pairwise(paths[2])
    assert report["summary"]["planned_count"] == 2
    assert report["summary"]["judge_eligible_count"] == 1
    assert report["cases"][0]["input_issues"] == {"no_shared_output": ["left", "right"]}
    assert report["cases"][1]["partial_input"] == {
        "source_count": 3,
        "compared_indices": [2],
        "left_missing_indices": [1],
        "right_missing_indices": [0],
    }
    assert "1/3 aligned items" in render_remis_pairwise_markdown(report)


def test_independent_report_keeps_planned_scope_after_partial_judging(tmp_path) -> None:
    left_path = tmp_path / "left.json"
    right_path = tmp_path / "right.json"
    pack_path = tmp_path / "pack.json"
    case_ids = ["budget", "failed", "filtered", "uncertain", "wrong-id"]
    left = _run("left", "a" * 64, [_case(c, track="translation", passed=False) for c in case_ids])
    right = _run("right", "b" * 64, [_case(c, track="translation", passed=False) for c in case_ids])
    _write(left_path, left)
    _write(right_path, right)
    pack = build_remis_pairwise_pack(left_path, right_path, pack_path)
    cases = {case["id"]: case for case in pack["cases"]}
    budget = {"benchmark_failure": {"failure_type": "budget", "attempt_count": 0}}
    cases["budget"].update(judge_output=budget, swap_judge_output=budget)
    cases["failed"]["judge_output"] = {"benchmark_failure": {"failure_type": "timeout"}}
    cases["uncertain"].update(
        judge_output=_judge("uncertain", "uncertain"),
        swap_judge_output=_judge("uncertain", "uncertain"),
    )
    cases["wrong-id"].update(
        judge_output=_judge("another", "neither"),
        swap_judge_output=_judge("wrong-id", "neither"),
    )
    del cases["filtered"]
    pack["cases"] = list(cases.values())
    _write(pack_path, pack)

    summary = summarize_remis_pairwise(pack_path)["summary"]
    assert summary["planned_count"] == summary["unresolved_count"] == 5
    assert summary["submitted_count"] == 3
    assert summary["decided_count"] == summary["neither_count"] == 0
    assert summary["unresolved_reason_counts"] == {
        "judge_budget": 1,
        "judge_failed": 1,
        "judge_vote_missing": 1,
        "not_submitted": 1,
        "insufficient_language_evidence": 1,
        "judge_vote_invalid": 1,
    }


def test_pack_and_report_cannot_overwrite_their_inputs(tmp_path) -> None:
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    with pytest.raises(RemisPairwiseError, match="separate"):
        build_remis_pairwise_pack(first, second, second)
    with pytest.raises(RemisPairwiseError, match="separate"):
        write_remis_pairwise_report(first, second, first)


def test_independent_pack_rejects_duplicate_case_ids(tmp_path) -> None:
    left_path = tmp_path / "left.json"
    right_path = tmp_path / "right.json"
    case = _case("duplicate", track="translation", passed=True)
    _write(left_path, _run("left", "a" * 64, [case, case]))
    _write(right_path, _run("right", "b" * 64, [case]))
    with pytest.raises(RemisPairwiseError, match="Duplicate comparison case id"):
        build_remis_pairwise_pack(left_path, right_path, tmp_path / "pack.json")
