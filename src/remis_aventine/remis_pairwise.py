"""Pairwise recipe comparison and repair restraint reporting for Remis artifacts."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from remis_aventine.calibration import load_calibration_fixture
from remis_aventine.validation import DocumentValidationError, validate_payload

LEGACY_PAIRWISE_REVISION = "remis-recipe-pairwise-v1"
PAIRWISE_REVISION = "remis-recipe-pairwise-v2"


class RemisPairwiseError(ValueError):
    """Raised when two adapted Remis runs cannot be compared safely."""


def _load_run(path: Path) -> dict[str, Any]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RemisPairwiseError(
            f"Invalid run JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ) from exc
    try:
        result = validate_payload(document, "run-result.schema.json")
    except DocumentValidationError as exc:
        raise RemisPairwiseError("Invalid Aventine run result: " + "; ".join(exc.issues)) from exc
    if result["suite"] != "remis":
        raise RemisPairwiseError(f"Expected suite 'remis', received {result['suite']!r}.")
    return result


def _recipe(run: dict[str, Any]) -> dict[str, str]:
    request_profile = run.get("recipe", {}).get("snapshot", {}).get("request_profile", {})
    reasoning = request_profile.get("reasoning", {}) if isinstance(request_profile, dict) else {}
    label = request_profile.get("reasoning_label") if isinstance(request_profile, dict) else None
    if not isinstance(label, str) or not label:
        effort = reasoning.get("effort") if isinstance(reasoning, dict) else None
        enabled = reasoning.get("enabled") if isinstance(reasoning, dict) else None
        if isinstance(effort, str) and effort:
            label = effort
        elif enabled is True:
            label = "reasoning"
        elif enabled is False:
            label = "none"
        else:
            label = "unknown"
    return {
        "id": run["recipe"]["id"],
        "sha256": run["recipe"]["sha256"],
        "run_id": run["run_id"],
        "model_label": str(run.get("environment", {}).get("model_label") or run["recipe"]["id"]),
        "reasoning_label": label,
    }


def _eligible(case: dict[str, Any]) -> bool:
    return case.get("execution_status") == "completed" and (
        case.get("hard_validation", {}).get("passed") is True
    )


def _repair_summary(run: dict[str, Any]) -> dict[str, Any]:
    repair_cases = [case for case in run["cases"] if case.get("track") == "repair"]
    completed = [case for case in repair_cases if case.get("execution_status") == "completed"]
    unchanged = [
        case
        for case in completed
        if case.get("automatic_metrics", {}).get("valid_items_unchanged") is True
    ]
    over_edited = [
        case
        for case in completed
        if case.get("automatic_metrics", {}).get("valid_items_unchanged") is False
    ]
    exact = [
        case
        for case in completed
        if case.get("automatic_metrics", {}).get("reference_exact_match") is True
    ]
    return {
        "case_count": len(repair_cases),
        "completed_count": len(completed),
        "hard_pass_count": sum(_eligible(case) for case in repair_cases),
        "valid_items_unchanged_count": len(unchanged),
        "over_editing_count": len(over_edited),
        "over_editing_case_ids": [case["id"] for case in over_edited],
        "reference_exact_match_count": len(exact),
        "over_editing_rate": round(len(over_edited) / len(completed), 6) if completed else None,
    }


def build_remis_pairwise_pack(
    left_path: Path, right_path: Path, output_path: Path, *, legacy_hard_veto: bool = False
) -> dict[str, Any]:
    """Plan soft-language comparisons independently of hard validation."""
    if output_path.resolve() in {left_path.resolve(), right_path.resolve()}:
        raise RemisPairwiseError("The comparison pack must be separate from the input runs.")
    left = _load_run(left_path)
    right = _load_run(right_path)
    left_recipe = _recipe(left)
    right_recipe = _recipe(right)
    if left_recipe["sha256"] == right_recipe["sha256"]:
        raise RemisPairwiseError("Pairwise comparison requires two distinct recipe hashes.")

    recipes = {"left": left_recipe, "right": right_recipe}
    left_cases = _case_index(left["cases"])
    right_cases = _case_index(right["cases"])
    if legacy_hard_veto:
        pack = _legacy_pack(left_cases, right_cases, recipes)
    else:
        pack = _independent_pack(left_cases, right_cases, recipes)
    pack["repair_over_editing"] = {"left": _repair_summary(left), "right": _repair_summary(right)}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(pack, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return pack


def _case_index(cases: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for case in cases:
        if not isinstance(case, dict) or not isinstance(case.get("id"), str) or not case["id"]:
            raise RemisPairwiseError("Every comparison case must have a non-empty id.")
        if case["id"] in indexed:
            raise RemisPairwiseError(f"Duplicate comparison case id {case['id']!r}.")
        indexed[case["id"]] = case
    return indexed


def _legacy_pack(
    left_cases: dict[str, dict[str, Any]],
    right_cases: dict[str, dict[str, Any]],
    recipes: dict[str, dict[str, str]],
) -> dict[str, Any]:
    if left_cases.keys() != right_cases.keys():
        left_only = sorted(left_cases.keys() - right_cases.keys())
        right_only = sorted(right_cases.keys() - left_cases.keys())
        raise RemisPairwiseError(
            f"Runs must contain identical case ids; left_only={left_only}, right_only={right_only}."
        )

    soft_cases: list[dict[str, Any]] = []
    policy_cases: list[dict[str, Any]] = []
    for case_id in left_cases:
        left_case = left_cases[case_id]
        right_case = right_cases[case_id]
        left_eligible = _eligible(left_case)
        right_eligible = _eligible(right_case)
        common = {
            "id": case_id,
            "track": left_case.get("track"),
            "left_eligible": left_eligible,
            "right_eligible": right_eligible,
        }
        if not (left_eligible and right_eligible):
            winner = "left" if left_eligible else "right" if right_eligible else "neither"
            policy_cases.append({**common, "winner": winner, "decision_source": "hard_validation"})
            continue

        left_outputs = left_case.get("candidate_outputs")
        right_outputs = right_case.get("candidate_outputs")
        if not isinstance(left_outputs, list) or not isinstance(right_outputs, list):
            policy_cases.append(
                {**common, "winner": "neither", "decision_source": "missing_candidate_output"}
            )
            continue
        input_payload: dict[str, Any] = {
            "task": left_case.get("track"),
            "source_language": left_case.get("source_metadata", {}).get("source_language"),
            "target_language": left_case.get("source_metadata", {}).get("target_language"),
            "source": left_case.get("source_inputs", []),
            "candidate_a": left_outputs,
            "candidate_b": right_outputs,
            "focus": left_case.get("source_metadata", {}).get("focus", []),
        }
        if left_case.get("track") == "repair":
            evidence = left_case.get("repair_evidence") or {}
            input_payload.update(
                broken_translation=evidence.get("broken_translation"),
                injected_errors=evidence.get("injected_errors", []),
                instruction=(
                    "Prefer a candidate that fixes the stated defects while preserving "
                    "already-valid items. "
                    "Penalize unnecessary rewrites as over_editing."
                ),
            )
        soft_cases.append(
            {
                **common,
                "origin_suite": "remis",
                "evaluation_mode": "pairwise",
                "ab_swap": True,
                "input": input_payload,
                "candidate_mapping": {
                    "candidate_a": recipes["left"]["id"],
                    "candidate_b": recipes["right"]["id"],
                },
            }
        )

    identity = hashlib.sha256(
        f"{recipes['left']['sha256']}:{recipes['right']['sha256']}".encode()
    ).hexdigest()[:16]
    return {
        "schema_version": 1,
        "id": f"remis-pairwise-{identity}",
        "suite": "remis-pairwise",
        "description": "Operational Remis recipe comparison; judge outputs are not human gold.",
        "adapter": {"revision": LEGACY_PAIRWISE_REVISION},
        "recipes": recipes,
        "policy_cases": policy_cases,
        "cases": soft_cases,
    }


def _nonblank_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _text_items(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(map(_nonblank_text, value))


def _source_metadata(case: dict[str, Any]) -> dict[str, Any]:
    metadata = case.get("source_metadata")
    return metadata if isinstance(metadata, dict) else {}


def _input_issues(
    left: dict[str, Any] | None, right: dict[str, Any] | None
) -> dict[str, list[str]]:
    issues: dict[str, list[str]] = {}
    for side, case in (("left", left), ("right", right)):
        if case is None:
            issues.setdefault("missing_case", []).append(side)
            continue
        source = case.get("source_inputs")
        outputs = case.get("candidate_outputs")
        metadata = _source_metadata(case)
        if not _text_items(source) or not all(
            _nonblank_text(value)
            for value in (
                case.get("track"),
                metadata.get("source_language"),
                metadata.get("target_language"),
            )
        ):
            issues.setdefault("missing_source_evidence", []).append(side)
        if outputs is None or outputs == []:
            issues.setdefault("missing_candidate_output", []).append(side)
        elif not isinstance(outputs, list) or not any(map(_nonblank_text, outputs)):
            issues.setdefault("malformed_candidate_output", []).append(side)
        elif _text_items(source) and len(outputs) != len(source):
            issues.setdefault("candidate_count_mismatch", []).append(side)

    if left is None or right is None or "missing_source_evidence" in issues:
        return issues

    left_metadata = _source_metadata(left)
    right_metadata = _source_metadata(right)
    left_hash = left_metadata.get("source_sha256")
    right_hash = right_metadata.get("source_sha256")
    if (
        left.get("track") != right.get("track")
        or left_metadata["source_language"] != right_metadata["source_language"]
        or left_metadata["target_language"] != right_metadata["target_language"]
        or left["source_inputs"] != right["source_inputs"]
        or (left_hash and right_hash and left_hash != right_hash)
    ):
        issues["source_mismatch"] = ["left", "right"]
    if left.get("track") == right.get("track") == "repair":
        for side, case in (("left", left), ("right", right)):
            evidence = case.get("repair_evidence")
            if (
                not isinstance(evidence, dict)
                or not _text_items(evidence.get("broken_translation"))
                or len(evidence["broken_translation"]) != len(case["source_inputs"])
            ):
                issues.setdefault("missing_repair_input", []).append(side)
        if "missing_repair_input" not in issues and (
            left["repair_evidence"]["broken_translation"]
            != right["repair_evidence"]["broken_translation"]
        ):
            issues["repair_input_mismatch"] = ["left", "right"]
    return issues


def _hard_evidence(case: dict[str, Any] | None) -> dict[str, Any] | None:
    if case is None:
        return None
    return {**case["hard_validation"], "execution_status": case["execution_status"]}


def _independent_pack(
    left_cases: dict[str, dict[str, Any]],
    right_cases: dict[str, dict[str, Any]],
    recipes: dict[str, dict[str, str]],
) -> dict[str, Any]:
    comparisons: list[dict[str, Any]] = []
    soft_cases: list[dict[str, Any]] = []
    for case_id in sorted(left_cases.keys() | right_cases.keys()):
        left = left_cases.get(case_id)
        right = right_cases.get(case_id)
        track = (left or right or {}).get("track")
        issues = _input_issues(left, right)
        comparison: dict[str, Any] = {
            "id": case_id,
            "track": track,
            "hard_validation": {"left": _hard_evidence(left), "right": _hard_evidence(right)},
            "input_issues": issues,
        }
        comparisons.append(comparison)
        if issues or left is None or right is None:
            continue

        # Remis supplies parallel arrays. Empty slots preserve the positions of
        # their neighbours. Never zip shortened lists or compact the two sides
        # independently, which could pair unrelated strings.
        sources = left["source_inputs"]
        a, b = left["candidate_outputs"], right["candidate_outputs"]
        indices = [i for i in range(len(sources)) if _nonblank_text(a[i]) and _nonblank_text(b[i])]
        if len(indices) != len(sources):
            comparison["partial_input"] = {
                "source_count": len(sources),
                "compared_indices": indices,
                "left_missing_indices": [i for i, text in enumerate(a) if not _nonblank_text(text)],
                "right_missing_indices": [
                    i for i, text in enumerate(b) if not _nonblank_text(text)
                ],
            }
        if not indices:
            issues["no_shared_output"] = ["left", "right"]
            continue

        metadata = _source_metadata(left)
        soft_cases.append(
            {
                "id": case_id,
                "origin_suite": "remis",
                "evaluation_mode": "pairwise",
                "ab_swap": True,
                "input": {
                    "source_language": metadata["source_language"],
                    "target_language": metadata["target_language"],
                    "source": [sources[i] for i in indices],
                    "candidate_a": [a[i] for i in indices],
                    "candidate_b": [b[i] for i in indices],
                },
                "candidate_mapping": {
                    "candidate_a": recipes["left"]["id"],
                    "candidate_b": recipes["right"]["id"],
                },
            }
        )

    identity_input = {
        "recipes": [recipes["left"]["sha256"], recipes["right"]["sha256"]],
        "planned_ids": [case["id"] for case in comparisons],
        "judge_cases": soft_cases,
    }
    identity = hashlib.sha256(
        json.dumps(identity_input, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]
    return {
        "schema_version": 1,
        "id": f"remis-pairwise-v2-{identity}",
        "suite": "remis-pairwise",
        "description": "Independent language comparison with separate hard-validation evidence.",
        "adapter": {"revision": PAIRWISE_REVISION},
        "recipes": recipes,
        "comparisons": comparisons,
        "cases": soft_cases,
    }


def _evaluation(case: dict[str, Any], field: str, *, strict: bool = False) -> dict[str, Any] | None:
    value = case.get(field)
    if not isinstance(value, dict) or "benchmark_failure" in value:
        return None
    try:
        payload = validate_payload(value, "judge-result.schema.json")
    except DocumentValidationError:
        return None
    evaluation = payload["evaluation"]
    if strict and (payload["case_id"] != case["id"] or evaluation["mode"] != "pairwise"):
        return None
    return evaluation


def _normalized_verdict(verdict: str, *, swapped: bool = False) -> str:
    if swapped:
        return {"candidate_a": "candidate_b", "candidate_b": "candidate_a"}.get(verdict, verdict)
    return verdict


def _judge_decision(case: dict[str, Any], *, independent: bool = False) -> dict[str, Any]:
    base = _evaluation(case, "judge_output", strict=independent)
    swap = _evaluation(case, "swap_judge_output", strict=independent)
    if base is None or swap is None:
        if independent:
            missing_votes = {
                field: _vote_issue(case.get(field))
                for field, evaluation in (("judge_output", base), ("swap_judge_output", swap))
                if evaluation is None
            }
            return {
                "winner": "unresolved",
                "decision_source": "judge_incomplete",
                "vote_issues": missing_votes,
                "unresolved_reasons": sorted(set(missing_votes.values())),
            }
        return {"winner": "unresolved", "decision_source": "judge_missing_or_invalid"}
    base_verdict = str(base["verdict"])
    swap_verdict = _normalized_verdict(str(swap["verdict"]), swapped=True)
    if independent and "uncertain" in (base_verdict, swap_verdict):
        return {
            "winner": "unresolved",
            "decision_source": "insufficient_language_evidence",
            "unresolved_reasons": ["insufficient_language_evidence"],
            "base_verdict": base_verdict,
            "swap_verdict_normalized": swap_verdict,
        }
    if base_verdict != swap_verdict:
        return {
            "winner": "unresolved",
            "decision_source": "judge_position_inconsistent",
            "base_verdict": base_verdict,
            "swap_verdict_normalized": swap_verdict,
        }
    winner = {"candidate_a": "left", "candidate_b": "right"}.get(base_verdict, base_verdict)
    return {
        "winner": winner,
        "decision_source": "judge_position_consistent",
        "verdict": base_verdict,
        "confidence": base.get("confidence"),
    }


def _vote_issue(value: Any) -> str:
    if value is None:
        return "judge_vote_missing"
    failure = value.get("benchmark_failure") if isinstance(value, dict) else None
    if isinstance(failure, dict):
        return "judge_budget" if failure.get("failure_type") == "budget" else "judge_failed"
    return "judge_vote_invalid"


def _submitted_vote(value: Any) -> bool:
    if value is None:
        return False
    failure = value.get("benchmark_failure") if isinstance(value, dict) else None
    if isinstance(failure, dict) and failure.get("failure_type") == "budget":
        return bool(failure.get("attempt_count"))
    return True


def _hard_status(evidence: dict[str, Any] | None) -> str:
    if evidence is None:
        return "missing"
    if not evidence["enabled"]:
        return "disabled"
    if evidence["passed"] is None:
        return "pending"
    return "passed" if evidence["passed"] else "failed"


def _independent_report(fixture: dict[str, Any]) -> dict[str, Any]:
    comparisons = fixture.get("comparisons")
    if not isinstance(comparisons, list):
        raise RemisPairwiseError("Independent Remis pairwise artifacts require comparisons.")
    planned = _case_index(comparisons)
    judged = _case_index(fixture["cases"])
    invalid = judged.keys() - planned.keys()
    if invalid:
        raise RemisPairwiseError(
            f"Judge cases outside the planned comparison scope: {sorted(invalid)}."
        )

    hard_counts: dict[str, Counter[str]] = {"left": Counter(), "right": Counter()}
    run = fixture.get("run") or {}
    attempted = {
        state["case_id"]
        for state in run.get("task_state", {}).values()
        if state.get("attempts") or state.get("status") == "reused"
    }
    decisions: list[dict[str, Any]] = []
    for case_id, comparison in planned.items():
        issues = comparison.get("input_issues")
        hard_validation = comparison.get("hard_validation")
        if not isinstance(issues, dict) or not isinstance(hard_validation, dict):
            raise RemisPairwiseError(f"Invalid Remis comparison {case_id!r}.")
        if issues and case_id in judged:
            raise RemisPairwiseError(f"Judge case {case_id!r} has unresolved input issues.")
        for side, counts in hard_counts.items():
            counts[_hard_status(hard_validation.get(side))] += 1

        result = judged.get(case_id, {})
        submitted = case_id in attempted or any(
            _submitted_vote(result.get(field)) for field in ("judge_output", "swap_judge_output")
        )
        if issues:
            soft = {
                "winner": "unresolved",
                "decision_source": "input_unavailable",
                "unresolved_reasons": sorted(issues),
            }
        elif not submitted and not any(
            result.get(field) is not None for field in ("judge_output", "swap_judge_output")
        ):
            soft = {
                "winner": "unresolved",
                "decision_source": "not_submitted",
                "unresolved_reasons": ["not_submitted"],
            }
        else:
            soft = _judge_decision(result, independent=True)
        decisions.append({**comparison, **soft, "submitted": submitted})

    counts = Counter(case["winner"] for case in decisions)
    reasons = Counter(
        reason
        for case in decisions
        if case["winner"] == "unresolved"
        for reason in case.get("unresolved_reasons", [case["decision_source"]])
    )
    return {
        "schema_version": 2,
        "id": f"{fixture['id']}.report",
        "suite": "remis-pairwise-report",
        "adapter": fixture["adapter"],
        "recipes": fixture["recipes"],
        "summary": {
            "case_count": len(decisions),
            "planned_count": len(decisions),
            "partial_input_count": sum("partial_input" in case for case in decisions),
            "judge_eligible_count": sum(not case["input_issues"] for case in decisions),
            "submitted_count": sum(case["submitted"] for case in decisions),
            "decided_count": len(decisions) - counts["unresolved"],
            "left_win_count": counts["left"],
            "right_win_count": counts["right"],
            "tie_count": counts["tie"],
            "neither_count": counts["neither"],
            "unresolved_count": counts["unresolved"],
            "unresolved_reason_counts": dict(reasons),
            "judge_position_inconsistent_count": reasons["judge_position_inconsistent"],
        },
        "hard_summary": {side: dict(counts) for side, counts in hard_counts.items()},
        "repair_over_editing": fixture["repair_over_editing"],
        "cases": decisions,
        "judge_run": fixture.get("run"),
    }


def summarize_remis_pairwise(input_path: Path) -> dict[str, Any]:
    """Report the comparison policy recorded in a pack or judge run."""
    fixture = load_calibration_fixture(input_path)
    recipes = fixture.get("recipes")
    repair = fixture.get("repair_over_editing")
    if not isinstance(recipes, dict) or not isinstance(repair, dict):
        raise RemisPairwiseError("Input is not a Remis pairwise pack or judge result.")
    adapter = fixture.get("adapter")
    revision = adapter.get("revision") if isinstance(adapter, dict) else None
    if revision == PAIRWISE_REVISION:
        return _independent_report(fixture)
    policy_cases = fixture.get("policy_cases")
    if revision not in (None, LEGACY_PAIRWISE_REVISION) or not isinstance(policy_cases, list):
        raise RemisPairwiseError("Input is not a Remis pairwise pack or judge result.")
    decisions = [dict(case) for case in policy_cases]
    for case in fixture["cases"]:
        decisions.append(
            {
                "id": case["id"],
                "track": case.get("track"),
                "left_eligible": True,
                "right_eligible": True,
                **_judge_decision(case),
            }
        )
    counts = Counter(decision["winner"] for decision in decisions)
    return {
        "schema_version": 1,
        "id": f"{fixture['id']}.report",
        "suite": "remis-pairwise-report",
        "recipes": recipes,
        "summary": {
            "case_count": len(decisions),
            "left_win_count": counts["left"],
            "right_win_count": counts["right"],
            "tie_count": counts["tie"],
            "neither_count": counts["neither"],
            "unresolved_count": counts["unresolved"],
            "hard_validation_decision_count": sum(
                case.get("decision_source") == "hard_validation" for case in decisions
            ),
            "judge_position_inconsistent_count": sum(
                case.get("decision_source") == "judge_position_inconsistent" for case in decisions
            ),
        },
        "repair_over_editing": repair,
        "cases": decisions,
        "judge_run": fixture.get("run"),
    }


def render_remis_pairwise_markdown(report: dict[str, Any]) -> str:
    """Render the compact human-facing form of a pairwise JSON report."""
    left = report["recipes"]["left"]
    right = report["recipes"]["right"]
    summary = report["summary"]
    lines = [
        "# Remis recipe pairwise report",
        "",
        f"- Left: `{left['id']}` (`{left['sha256'][:12]}`)",
        f"- Left reasoning: `{left['reasoning_label']}`",
        f"- Right: `{right['id']}` (`{right['sha256'][:12]}`)",
        f"- Right reasoning: `{right['reasoning_label']}`",
    ]
    independent = report["schema_version"] == 2
    if independent:
        lines.extend(_independent_markdown_summary(report))
    else:
        lines.extend(
            [
                "",
                "## Historical hard-veto results",
                "",
                "The original decision totals combine hard-validator outcomes and language votes.",
                "Hard-vetoed comparisons have no language vote.",
                "",
                f"- Cases: {summary['case_count']}",
                f"- Wins: left {summary['left_win_count']}, right {summary['right_win_count']}",
                "- Tie / neither / unresolved: "
                f"{summary['tie_count']} / {summary['neither_count']} / "
                f"{summary['unresolved_count']}",
                f"- Hard-validator decisions: {summary['hard_validation_decision_count']}",
                "- Position-inconsistent judge decisions: "
                f"{summary['judge_position_inconsistent_count']}",
            ]
        )
    lines.extend(
        [
            "",
            "## Repair restraint",
            "",
            "| Recipe | Completed | Hard pass | Over-editing | Rate | Reference exact |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for side in ("left", "right"):
        item = report["repair_over_editing"][side]
        rate = "n/a" if item["over_editing_rate"] is None else f"{item['over_editing_rate']:.1%}"
        lines.append(
            f"| {side} | {item['completed_count']} | {item['hard_pass_count']} | "
            f"{item['over_editing_count']} | {rate} | {item['reference_exact_match_count']} |"
        )
    lines.extend(["", "## Case decisions", ""])
    if independent:
        lines.extend(
            [
                "| Case | Track | Language outcome | Evidence | "
                "Left hard status | Right hard status |",
                "|---|---|---|---|---|---|",
            ]
        )
    else:
        lines.extend(["| Case | Track | Winner | Source |", "|---|---|---|---|"])
    for case in report["cases"]:
        prefix = f"| `{case['id']}` | {case.get('track') or ''} | {case['winner']} | "
        if independent:
            reasons = case.get("unresolved_reasons", [case["decision_source"]])
            evidence = ", ".join(reasons)
            if partial := case.get("partial_input"):
                evidence += (
                    f" ({len(partial['compared_indices'])}/{partial['source_count']} aligned items)"
                )
            left_status = _hard_status(case["hard_validation"]["left"])
            right_status = _hard_status(case["hard_validation"]["right"])
            lines.append(f"{prefix}{evidence} | {left_status} | {right_status} |")
        else:
            lines.append(f"{prefix}{case['decision_source']} |")
    return "\n".join(lines) + "\n"


def _independent_markdown_summary(report: dict[str, Any]) -> list[str]:
    summary = report["summary"]
    lines = [
        "",
        "## Language preference",
        "",
        f"- Planned comparisons: {summary['planned_count']}",
        f"- Cases with partially missing arrays: {summary['partial_input_count']}",
        f"- Eligible for judging: {summary['judge_eligible_count']}",
        f"- Submitted to a judge, at least one A/B order: {summary['submitted_count']}",
        f"- Decided in both A/B orders: {summary['decided_count']}",
        f"- Language wins: left {summary['left_win_count']}, right {summary['right_win_count']}",
        f"- Ties: {summary['tie_count']}",
        f"- Both need substantial retranslation: {summary['neither_count']}",
        f"- Unresolved: {summary['unresolved_count']}",
    ]
    if reasons := summary["unresolved_reason_counts"]:
        lines.append("- Unresolved reasons (a comparison may have several):")
        lines.extend(f"  - `{reason}`: {count}" for reason, count in sorted(reasons.items()))
    lines.extend(
        [
            "",
            "## Hard validation",
            "",
            "| Recipe | Passed | Failed | Pending | Disabled | Missing case |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for side, counts in report["hard_summary"].items():
        values = " | ".join(
            str(counts.get(status, 0))
            for status in ("passed", "failed", "pending", "disabled", "missing")
        )
        lines.append(f"| {side} | {values} |")
    return lines


def write_remis_pairwise_report(
    input_path: Path, json_path: Path, markdown_path: Path
) -> dict[str, Any]:
    if len({path.resolve() for path in (input_path, json_path, markdown_path)}) != 3:
        raise RemisPairwiseError("The input pack and both report paths must be separate.")
    report = summarize_remis_pairwise(input_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    markdown_path.write_text(render_remis_pairwise_markdown(report), encoding="utf-8")
    return report
