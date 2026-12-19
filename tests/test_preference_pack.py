from copy import deepcopy
from pathlib import Path

import pytest

from remis_aventine.dual_judge import JudgeIdentity, plan_dual_judge
from remis_aventine.exam_execution import (
    build_execution_plan,
    canonical_sha256,
    run_execution_plan,
)
from remis_aventine.preference_pack import (
    PROTOCOL,
    PreferencePackError,
    build_preference_pack,
    validate_preference_pack,
)
from remis_aventine.structural_judge import build_structural_cases


@pytest.fixture
def artifacts(tmp_path: Path) -> tuple[dict, dict, dict]:
    directions = ["en->zh-CN", "en->tr"]
    tasks = []
    packs = []
    for mode, direction in [("translation", value) for value in directions] + [
        ("repair", directions[0])
    ]:
        source_lang, target_lang = direction.split("->")
        task_id = f"{mode}::{direction}"
        tasks.append(
            {
                "id": task_id,
                "mode": mode,
                "origin": "synthetic",
                "source_lang": source_lang,
                "target_lang": target_lang,
                "source_items": [{"text": "Wait here."}, {"text": "Go now."}],
                "context": "Short orders.",
                "injected_errors": ["remove tag"],
                "broken": ["draft one", "draft two"],
            }
        )
        packs.append(
            {
                "id": f"pack::{task_id}",
                "mode": mode,
                "source_lang": source_lang,
                "target_lang": target_lang,
                "task_ids": [task_id],
            }
        )
    exam = {
        "exam_id": "synthetic",
        "directions": directions,
        "policy": {"contestant_repetitions": 2},
        "translation_tasks": tasks[:2],
        "repair_tasks": tasks[2:],
        "execution_packs": packs,
    }
    plan = build_execution_plan(exam, include_repairs=True)

    def transport(job: dict) -> dict:
        return {
            "validation": {
                "items": [
                    {
                        "item_id": f"{task['id']}::{index}",
                        "output": f"Aligned draft {index}.",
                        "classification": {"route": "pass"},
                    }
                    for task in job["tasks"]
                    for index, _ in enumerate(task["source_items"])
                ]
            }
        }

    def run(label: str) -> dict:
        return run_execution_plan(
            plan,
            tmp_path / f"{label}.json",
            transport,
            max_cost_usd=0,
            reserve_per_call_usd=0,
            execution_identity={"requested_model": label, "model_family": label},
        )

    return exam, run("left-model"), run("right-model")


def _items(run: dict, index: int = 0) -> list[dict]:
    return run["results"][index]["validation"]["items"]


def test_language_cases_ignore_hard_routes_and_review_is_independent(artifacts) -> None:
    exam, left, right = artifacts
    original = build_preference_pack(exam, left, right)
    _items(left)[0]["classification"]["route"] = "hard_fail"
    _items(right)[0]["classification"] = {
        "route": "structural_judges",
        "structural_review_queue": [{"code": "format-review"}],
    }
    _items(left)[1]["classification"]["route"] = "hard_fail"
    _items(right)[1]["classification"]["route"] = "hard_fail"
    _items(left, 1)[0].pop("classification")

    pack = build_preference_pack(exam, left, right)

    assert pack["protocol"] == PROTOCOL
    assert pack["soft_judge_cases"] == original["soft_judge_cases"]
    assert pack["counts"] == {
        "total": 12,
        "soft_planned": 12,
        "soft_judge": 12,
        "soft_missing": 0,
        "structural_review": 1,
    }
    assert pack["occurrences"][2]["left_route"] == "missing"
    assert {(row["stage"], row["repeat"]) for row in pack["occurrences"]} == {
        ("translation", 1),
        ("translation", 2),
        ("repair", 1),
        ("repair", 2),
    }
    assert len({row["id"] for row in pack["occurrences"]}) == 12
    cases = pack["soft_judge_cases"]
    assert all(case["evaluation_scope"] == "language-v1" for case in cases)
    assert all(
        set(case["input"])
        == {
            "language_pair",
            "task_mode",
            "source",
            "reference",
            "context",
            "candidate_a",
            "candidate_b",
        }
        for case in cases
    )
    assert (
        plan_dual_judge(cases, JudgeIdentity("a", "a"), JudgeIdentity("b", "b"), seed=0)[
            "case_count"
        ]
        == 12
    )
    structural = build_structural_cases(pack)
    assert [case["candidate_label"] for case in structural] == ["candidate_b"]
    assert structural[0]["input"]["structural_findings"] == [{"code": "format-review"}]


def test_sampling_uses_only_planned_occurrences_and_preserves_coverage(artifacts) -> None:
    exam, left, right = artifacts
    original = build_preference_pack(exam, left, right, per_direction=1, seed=7)
    selected = [row for row in original["occurrences"] if row["selected"]]
    assert {(row["direction"], row["stage"]) for row in selected} == {
        ("en->zh-CN", "translation"),
        ("en->tr", "translation"),
        ("en->zh-CN", "repair"),
    }
    assert len(selected) == 3
    lost = selected[0]
    job = next(result for result in right["results"] if result["job_id"] == lost["job_id"])
    right["results"].remove(job)
    left_job = next(result for result in left["results"] if result["job_id"] == lost["job_id"])
    for item in left_job["validation"]["items"]:
        item["classification"]["route"] = "structural_judges"
    right["results"].reverse()
    right["execution_identity"]["requested_model"] = "third-model"
    right["execution_identity_sha256"] = canonical_sha256(right["execution_identity"])

    pack = build_preference_pack(exam, left, right, per_direction=1, seed=7)
    assert [row["id"] for row in pack["occurrences"] if row["selected"]] == [
        row["id"] for row in selected
    ]
    assert pack["counts"]["total"] == 12
    assert pack["counts"]["soft_planned"] == 3
    assert pack["counts"]["soft_judge"] == 2
    assert pack["counts"]["soft_missing"] == 1
    assert pack["counts"]["structural_review"] == 2
    assert (
        next(row for row in pack["occurrences"] if row["id"] == lost["id"])["missing_reason"]
        == "missing_job"
    )
    assert {case["candidate_label"] for case in build_structural_cases(pack)} == {"candidate_a"}


def test_preserved_batch_drafts_remain_comparable_after_rejection(artifacts) -> None:
    exam, left, right = artifacts
    job = left["results"][0]
    job.update(
        execution_failure="synthetic collector rejection",
        validation={"final_contract_pass": False, "items": []},
        outputs=["Still aligned.", "Second draft."],
    )
    repeated = left["results"][3]
    repeated["outputs"] = ["Only one slot."]
    repeated["validation"]["items"] = []
    first_right, second_right = _items(right)
    first_right["aligned"] = False
    right["results"][0]["outputs"] = ["Unaligned.", "Other text."]
    pack = build_preference_pack(exam, left, right)
    assert pack["occurrences"][0]["right_missing_reason"] == "unalignable_output"
    assert pack["occurrences"][1]["left_route"] == "missing"
    assert pack["occurrences"][1]["left_from_batch"] is True
    inputs = pack["soft_judge_cases"][0]["input"]
    assert inputs["candidate_a"] == "Second draft."
    assert inputs["candidate_b"] == second_right["output"]
    assert "left_from_batch" not in inputs
    assert job["validation"]["items"] == []
    assert all(row["left_missing_reason"] == "missing_item" for row in pack["occurrences"][6:8])


def test_distinguishes_missing_empty_unalignable_and_failed_outputs(artifacts) -> None:
    exam, left, right = artifacts
    _items(left)[0]["output"] = " \n "
    _items(left)[0]["classification"]["route"] = "hard_fail"
    _items(left)[1]["aligned"] = False
    _items(left, 1).pop()
    _items(left, 2)[0].pop("output")
    left["results"][3].update(execution_failure="synthetic failure", validation=None)
    _items(right, 2)[0]["output"] = {"unmatched": "draft"}
    pack = build_preference_pack(exam, left, right)
    rows = pack["occurrences"]
    assert rows[0]["left_route"] == "hard_fail"
    assert [row["missing_reason"] for row in rows[:8]] == [
        "empty_output",
        "unalignable_output",
        None,
        "missing_item",
        "multiple_missing_reasons",
        None,
        "execution_failure",
        "execution_failure",
    ]
    assert rows[4]["left_missing_reason"] == "missing_output"
    assert rows[4]["right_missing_reason"] == "unalignable_output"
    assert pack["counts"]["soft_missing"] == 6


@pytest.mark.parametrize(
    "mutate,match",
    [
        (lambda run: run.update(plan_sha256="forged"), "plan_sha256"),
        (lambda run: run["directions"].reverse(), "directions"),
        (
            lambda run: run["execution_identity"].update(model_family="changed"),
            "execution identity",
        ),
        (lambda run: run["results"].append(run["results"][0]), "duplicate job ID"),
        (lambda run: run["results"][0].update(job_id="unplanned"), "unknown or duplicate job ID"),
        (lambda run: run["results"][0].update(direction="tr->en"), "conflicting direction"),
        (lambda run: _items(run).append(_items(run)[0]), "duplicate item ID"),
        (lambda run: _items(run)[0].update(item_id="unplanned"), "unknown or duplicate item ID"),
        (lambda run: _items(run)[0].update(occurrence_id="forged"), "conflicting occurrence ID"),
        (lambda run: _items(run)[0].update(target_lang="en"), "conflicting direction"),
        (lambda run: _items(run)[0]["classification"].update(route="invalid"), "Unsupported"),
    ],
)
def test_rejects_invalid_run_membership_and_identity(artifacts, mutate, match) -> None:
    exam, left, right = artifacts
    mutate(right)
    with pytest.raises(PreferencePackError, match=match):
        build_preference_pack(exam, left, right)


def test_rejects_duplicate_jobs_in_exam_even_if_run_hashes_match(artifacts) -> None:
    exam, left, right = artifacts
    exam["execution_packs"].append(exam["execution_packs"][0])
    plan = build_execution_plan(exam, include_repairs=True)
    for run in (left, right):
        run.update(
            exam_sha256=plan.exam_sha256, plan_sha256=plan.sha256, planned_call_count=len(plan.jobs)
        )
    with pytest.raises(PreferencePackError, match="duplicate job ID"):
        build_preference_pack(exam, left, right)


def test_requires_distinct_execution_identities(artifacts) -> None:
    exam, left, _ = artifacts
    with pytest.raises(PreferencePackError, match="two distinct recipes"):
        build_preference_pack(exam, left, deepcopy(left))


def test_validates_fingerprint_and_protocol(artifacts) -> None:
    pack = build_preference_pack(*artifacts, seed=7)
    validate_preference_pack(pack)

    changed = deepcopy(pack)
    changed["selection"]["seed"] = 8
    with pytest.raises(PreferencePackError, match="fingerprint"):
        validate_preference_pack(changed)

    changed = deepcopy(pack)
    changed["protocol"] = "aventine-v0.3-pairwise"
    with pytest.raises(PreferencePackError, match="protocol"):
        validate_preference_pack(changed)


@pytest.mark.parametrize(
    "mutate,match",
    [
        (lambda pack: pack["soft_judge_cases"].pop(), "language coverage"),
        (lambda pack: pack["structural_review_queue"].clear(), "structural coverage"),
        (lambda pack: pack["counts"].update(soft_judge=0), "counts"),
        (lambda pack: pack["occurrences"][0].update(selected=False), "sample selection"),
        (lambda pack: pack["soft_judge_cases"][0].update(id="unknown"), "unknown occurrence"),
        (
            lambda pack: pack["soft_judge_cases"][0].update(candidate_families=["wrong", "wrong"]),
            "language case",
        ),
        (
            lambda pack: pack["structural_review_queue"][0].update(candidate_a="different draft"),
            "structural review",
        ),
    ],
)
def test_rejects_inconsistent_pack_even_with_matching_fingerprint(artifacts, mutate, match) -> None:
    exam, left, right = artifacts
    _items(left)[0]["classification"]["route"] = "structural_judges"
    pack = build_preference_pack(exam, left, right)
    mutate(pack)
    pack.pop("sha256")
    pack["sha256"] = canonical_sha256(pack)
    with pytest.raises(PreferencePackError, match=match):
        validate_preference_pack(pack)
