"""Report language comparisons and format checks on their own denominators."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from remis_aventine.exam_execution import canonical_sha256
from remis_aventine.preference_pack import validate_preference_pack
from remis_aventine.structural_judge import build_structural_cases

_VERDICTS = {"candidate_a", "candidate_b", "tie", "neither"}
_SIDES = {"left": "candidate_a", "right": "candidate_b"}


class PreferenceReportError(ValueError):
    """The supplied evidence does not belong to this comparison."""


def _decisions(
    cases: list[dict[str, Any]], report: dict[str, Any] | None, protocol: str
) -> dict[str, dict[str, Any]]:
    if report is None:
        return {}
    if (
        report.get("protocol") != protocol
        or report.get("status") != "completed"
        or report.get("cases_sha256") != canonical_sha256(cases)
    ):
        raise PreferenceReportError(f"Expected completed {protocol} report for these exact cases.")
    summary = report.get("summary")
    records = summary.get("decisions") if isinstance(summary, dict) else None
    if (
        not isinstance(records, list)
        or len(records) != len(cases)
        or any(
            not isinstance(record, dict) or not isinstance(record.get("case_id"), str)
            for record in records
        )
    ):
        raise PreferenceReportError("Expected one decision per submitted case.")
    by_id = {record["case_id"]: record for record in records}
    if set(by_id) != {case["id"] for case in cases}:
        raise PreferenceReportError("Missing, duplicate or unknown decision IDs.")
    return by_id


def _language(row: dict[str, Any], decision: dict[str, Any] | None) -> str:
    if not row["selected"]:
        return "not_selected"
    if row["missing_reason"]:
        return row["missing_reason"]
    if decision is None:
        return "not_judged"
    if decision.get("judge_failed"):
        return "judge_failed"
    verdict = decision.get("verdict")
    if decision.get("resolved") is True and isinstance(verdict, str) and verdict in _VERDICTS:
        return verdict
    if verdict == "uncertain":
        return "uncertain"
    if decision.get("resolved") is False:
        consistency = decision.get("judge_position_consistency")
        if isinstance(consistency, dict) and False in consistency.values():
            return "judge_position_inconsistent"
        return "judge_unresolved"
    raise PreferenceReportError("Invalid language verdict.")


def _review(decision: dict[str, Any]) -> str:
    votes = decision.get("decisions")
    if (
        not isinstance(votes, list)
        or len(votes) != 2
        or any(vote not in ("acceptable", "lost_or_added", "uncertain") for vote in votes)
    ):
        raise PreferenceReportError("Expected two structural votes.")
    if votes[0] != votes[1] or "uncertain" in votes:
        return "structural_judges"
    return "pass" if votes[0] == "acceptable" else "hard_fail"


def _ratio(numerator: float, denominator: int) -> float | None:
    return round(numerator / denominator, 6) if denominator else None


def _summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    planned = [row for row in rows if row["selected"]]
    outcomes = Counter(row["language"] for row in planned)
    resolved = sum(outcomes[value] for value in _VERDICTS)
    hard = {}
    scores = {}
    for side, candidate in _SIDES.items():
        counts = Counter(row[f"{side}_format"] for row in rows)
        checked = counts["pass"] + counts["hard_fail"]
        hard[side] = {
            "total": len(rows),
            "passed": counts["pass"],
            "failed": counts["hard_fail"],
            "pending": counts["structural_judges"],
            "missing": counts["missing"],
            "pass_rate": _ratio(counts["pass"], checked),
            "coverage": _ratio(checked, len(rows)),
        }
        scores[side] = _ratio(outcomes[candidate] + 0.5 * outcomes["tie"], resolved)
    return {
        "format": hard,
        "language": {
            "planned": len(planned),
            "eligible": sum(row["missing_reason"] is None for row in planned),
            "submitted": sum(row["submitted"] for row in planned),
            "resolved": resolved,
            "coverage": _ratio(resolved, len(planned)),
            "outcomes": {key: outcomes[key] for key in sorted(_VERDICTS)},
            "unresolved_reasons": {k: v for k, v in outcomes.items() if k not in _VERDICTS},
            "preference": scores,
        },
    }


def build_preference_report(
    pack: dict[str, Any],
    *,
    soft_report: dict[str, Any] | None = None,
    structural_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Join independently bound evidence. Neither branch requires the other to finish."""
    validate_preference_pack(pack)
    soft = _decisions(pack["soft_judge_cases"], soft_report, "adaptive-dual-judge-v0.3")
    review_cases = build_structural_cases(pack)
    structural = _decisions(review_cases, structural_report, "aventine-structural-dual-judge-v0.3")
    reviewed = {
        (case["occurrence_id"], case["candidate_label"]): _review(structural[case["id"]])
        for case in review_cases
        if case["id"] in structural
    }

    groups = defaultdict(list)
    rows = []
    for item in pack["occurrences"]:
        key = item["id"]
        row = {
            **item,
            "language": _language(item, soft.get(key)),
            "submitted": key in soft,
        }
        for side, candidate in _SIDES.items():
            route = item[f"{side}_route"]
            # A structural review without an aligned draft cannot be queued.
            # Preserve the original route in the row for auditing.
            if route == "structural_judges" and item[f"{side}_missing_reason"]:
                route = "missing"
            row[f"{side}_format"] = reviewed.get((key, candidate), route)
        rows.append(row)
        groups[(item["direction"], item["stage"])].append(row)
    return {
        "schema_version": 1,
        "protocol": "aventine-independent-preference-report-v1",
        "pack_sha256": pack["sha256"],
        "soft_report_sha256": canonical_sha256(soft_report) if soft_report is not None else None,
        "structural_report_sha256": (
            canonical_sha256(structural_report) if structural_report is not None else None
        ),
        "candidate_identities": pack["candidate_identities"],
        "groups": [
            {"direction": direction, "stage": stage, **_summarize(group)}
            for (direction, stage), group in sorted(groups.items())
        ],
        "occurrences": rows,
    }
