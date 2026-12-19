"""Plan blinded language comparisons independently of hard delivery routing."""

from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from remis_aventine.exam_execution import ExecutionPlan, build_execution_plan, canonical_sha256
from remis_aventine.validation import DocumentValidationError, validate_payload

PROTOCOL = "aventine-independent-preference-v1"
_LANGUAGE_SCOPE = "language-v1"
_SCHEMA = "independent-preference-pack.schema.json"
_ROUTES = ("pass", "hard_fail", "structural_judges")
_CANDIDATES = ("candidate_a", "candidate_b")


class PreferencePackError(ValueError):
    """Raised when planned occurrences and the supplied evidence disagree."""


def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _plan(exam: dict[str, Any], left: dict[str, Any], right: dict[str, Any]) -> ExecutionPlan:
    directions = left.get("directions")
    repetitions = left.get("repetitions")
    include_repairs = left.get("include_repairs")
    if (
        not isinstance(directions, list)
        or not all(_text(direction) for direction in directions)
        or type(repetitions) is not int
        or type(include_repairs) is not bool
    ):
        raise PreferencePackError("Contestant run lacks valid execution plan parameters.")
    try:
        plan = build_execution_plan(
            exam, directions=directions, repetitions=repetitions, include_repairs=include_repairs
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise PreferencePackError(
            f"Cannot rebuild the supplied exam execution plan: {exc}"
        ) from exc

    expected = {
        "schema_version": 1,
        "status": "completed",
        "exam_id": plan.exam_id,
        "exam_sha256": plan.exam_sha256,
        "plan_sha256": plan.sha256,
        "directions": list(plan.directions),
        "repetitions": plan.repetitions,
        "include_repairs": plan.include_repairs,
        "planned_call_count": len(plan.jobs),
    }
    for side, run in (("Left", left), ("Right", right)):
        for key, value in expected.items():
            if type(run.get(key)) is not type(value) or run[key] != value:
                raise PreferencePackError(f"{side} run disagrees with the exam plan on {key}.")
    return plan


def _identity(run: dict[str, Any], side: str) -> dict[str, Any]:
    identity = run.get("execution_identity")
    if (
        not isinstance(identity, dict)
        or not _text(identity.get("model_family"))
        or run.get("execution_identity_sha256") != canonical_sha256(identity)
    ):
        raise PreferencePackError(f"{side} run lacks a valid execution identity.")
    return deepcopy(identity)


def _check_direction(record: dict[str, Any], direction: str, label: str) -> None:
    source, target = direction.split("->")
    for key, value in (
        ("direction", direction),
        ("language_pair", direction),
        ("source_lang", source),
        ("target_lang", target),
    ):
        if key in record and record[key] != value:
            raise PreferencePackError(f"{label} has a conflicting direction ({key}).")


def _planned_occurrences(plan: ExecutionPlan) -> dict[str, dict[str, dict[str, Any]]]:
    jobs: dict[str, dict[str, dict[str, Any]]] = {}
    for job in plan.jobs:
        job_id = job["id"]
        if job_id in jobs:
            raise PreferencePackError(f"Exam plan contains duplicate job ID: {job_id}.")
        items: dict[str, dict[str, Any]] = {}
        for task in job["tasks"]:
            task_id = task["id"]
            _check_direction(task, job["direction"], task_id)
            if not _text(task_id) or task.get("mode", job["mode"]) != job["mode"]:
                raise PreferencePackError(f"Exam plan has an invalid task or stage: {task_id!r}.")
            source_items = task.get("source_items")
            if not isinstance(source_items, list) or not source_items:
                raise PreferencePackError(f"Task {task_id} has no source items.")
            references = task.get("clean_reference" if job["mode"] == "repair" else "reference")
            if references is not None and (
                not isinstance(references, list) or len(references) != len(source_items)
            ):
                raise PreferencePackError(f"Task {task_id} has unaligned references.")
            context = task.get("context") or ""
            if job["context"] and job["context"] != context:
                context = " | ".join(filter(None, (job["context"], context)))
            for index, source_item in enumerate(source_items):
                item_id = f"{task_id}::{index}"
                source = source_item.get("text") if isinstance(source_item, dict) else source_item
                if item_id in items or not _text(source):
                    raise PreferencePackError(
                        f"Exam plan has a duplicate or invalid item: {item_id}."
                    )
                items[item_id] = {
                    "id": f"{job_id}::{item_id}",
                    "task_id": task_id,
                    "item_id": item_id,
                    "job_id": job_id,
                    "direction": job["direction"],
                    "origin": task.get("origin") or "unknown",
                    "stage": job["mode"],
                    "repeat": job["repeat"],
                    "source": source,
                    "reference": references[index] if references is not None else None,
                    "context": context,
                }
        jobs[job_id] = items
    return jobs


def _selection(rows: list[dict[str, Any]], per_direction: int | None, seed: int) -> set[str]:
    if per_direction is not None and (type(per_direction) is not int or per_direction < 1):
        raise PreferencePackError("per_direction must be a positive integer or None.")
    if type(seed) is not int:
        raise PreferencePackError("seed must be an integer.")
    if per_direction is None:
        return {row["id"] for row in rows}
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row in rows:
        groups[row["direction"], row["stage"]].append(row["id"])
    return {
        item_id
        for group in groups.values()
        for item_id in sorted(group, key=lambda item_id: canonical_sha256([seed, item_id]))[
            :per_direction
        ]
    }


@dataclass
class _JobEvidence:
    items: dict[str, dict[str, Any]]
    failed: bool
    from_batch: set[str]


def _run_items(
    run: dict[str, Any], jobs: dict[str, dict[str, dict[str, Any]]], side: str
) -> dict[str, _JobEvidence]:
    results = run.get("results")
    if not isinstance(results, list):
        raise PreferencePackError(f"{side} run requires a results array.")
    indexed: dict[str, _JobEvidence] = {}
    for result in results:
        job_id = result.get("job_id") if isinstance(result, dict) else None
        if not isinstance(job_id, str) or job_id not in jobs or job_id in indexed:
            raise PreferencePackError(f"{side} run contains an unknown or duplicate job ID.")
        planned = jobs[job_id]
        _check_direction(result, next(iter(planned.values()))["direction"], f"{side} job {job_id}")
        validation = result.get("validation")
        if validation is not None and not isinstance(validation, dict):
            raise PreferencePackError(f"{side} job {job_id} has invalid validation evidence.")
        items = (validation or {}).get("items", [])
        if not isinstance(items, list):
            raise PreferencePackError(f"{side} job {job_id} requires an items array.")
        actual: dict[str, dict[str, Any]] = {}
        for item in items:
            item_id = item.get("item_id") if isinstance(item, dict) else None
            if not isinstance(item_id, str) or item_id not in planned or item_id in actual:
                raise PreferencePackError(
                    f"{side} job {job_id} has an unknown or duplicate item ID."
                )
            expected = planned[item_id]
            _check_direction(item, expected["direction"], f"{side} item {item_id}")
            if item.get("occurrence_id", expected["id"]) != expected["id"]:
                raise PreferencePackError(f"{side} item {item_id} has a conflicting occurrence ID.")
            actual[item_id] = item
        # A collector can reject a batch before emitting validation items.
        # Only the exact-length, ordered output array can fill those gaps.
        # Never guess positions from a shortened array or parse provider prose.
        outputs = result.get("outputs")
        from_batch = set()
        if (
            isinstance(outputs, list)
            and len(outputs) == len(planned)
            and result.get("aligned") is not False
        ):
            for item_id, output in zip(planned, outputs, strict=True):
                existing = actual.get(item_id, {})
                if existing.get("output") is None and existing.get("aligned") is not False:
                    actual[item_id] = {**existing, "output": output}
                    from_batch.add(item_id)
        indexed[job_id] = _JobEvidence(actual, bool(result.get("execution_failure")), from_batch)
    return indexed


def _evidence(
    jobs: dict[str, _JobEvidence], row: dict[str, Any]
) -> tuple[str, str | None, str | None, list[dict[str, Any]]]:
    job = jobs.get(row["job_id"])
    if job is None:
        return "missing", "missing_job", None, []
    item = job.items.get(row["item_id"])
    if item is None:
        return "missing", "execution_failure" if job.failed else "missing_item", None, []
    classification = item.get("classification")
    if classification is not None and not isinstance(classification, dict):
        raise PreferencePackError(f"Invalid structural classification for {row['id']}.")
    route = (classification or {}).get("route")
    if route is not None and route not in _ROUTES:
        raise PreferencePackError(f"Unsupported structural route for {row['id']}: {route!r}.")
    findings = (classification or {}).get("structural_review_queue", [])
    if route == "structural_judges" and (
        not isinstance(findings, list) or not all(isinstance(item, dict) for item in findings)
    ):
        raise PreferencePackError(f"Invalid structural review findings for {row['id']}.")
    output = item.get("output")
    if item.get("aligned") is False or (output is not None and not isinstance(output, str)):
        reason = "unalignable_output"
    elif output is None:
        reason = "execution_failure" if job.failed else "missing_output"
    else:
        reason = None if _text(output) else "empty_output"
    return route or "missing", reason, output if reason is None else None, deepcopy(findings)


def _missing_reason(left: str | None, right: str | None) -> str | None:
    return "multiple_missing_reasons" if left and right and left != right else left or right


def _counts(
    rows: list[dict[str, Any]], soft: list[dict[str, Any]], structural: list[dict[str, Any]]
) -> dict[str, int]:
    soft_planned = sum(row["selected"] for row in rows)
    return {
        "total": len(rows),
        "soft_planned": soft_planned,
        "soft_judge": len(soft),
        "soft_missing": soft_planned - len(soft),
        "structural_review": len(structural),
    }


def build_preference_pack(
    exam: dict[str, Any],
    left: dict[str, Any],
    right: dict[str, Any],
    *,
    per_direction: int | None = None,
    seed: int = 0,
) -> dict[str, Any]:
    """Select planned occurrences by direction and stage before reading results."""
    plan = _plan(exam, left, right)
    planned = _planned_occurrences(plan)
    rows = [row for items in planned.values() for row in items.values()]
    selected = _selection(rows, per_direction, seed)

    identities = {"candidate_a": _identity(left, "Left"), "candidate_b": _identity(right, "Right")}
    if identities["candidate_a"] == identities["candidate_b"]:
        raise PreferencePackError("Pairwise comparison requires two distinct recipes.")
    left_items = _run_items(left, planned, "Left")
    right_items = _run_items(right, planned, "Right")
    families = [identities[label]["model_family"] for label in _CANDIDATES]
    soft = []
    structural = []
    occurrences = []
    for row in rows:
        left_route, left_reason, left_text, left_findings = _evidence(left_items, row)
        right_route, right_reason, right_text, right_findings = _evidence(right_items, row)
        info = {
            key: row[key]
            for key in (
                "id",
                "task_id",
                "item_id",
                "job_id",
                "direction",
                "origin",
                "stage",
                "repeat",
            )
        }
        chosen = row["id"] in selected
        reason = _missing_reason(left_reason, right_reason)
        for side, jobs in (("left", left_items), ("right", right_items)):
            job = jobs.get(row["job_id"])
            if job is not None and row["item_id"] in job.from_batch:
                info[f"{side}_from_batch"] = True
        occurrences.append(
            {
                **info,
                "left_route": left_route,
                "right_route": right_route,
                "selected": chosen,
                "missing_reason": reason,
                "left_missing_reason": left_reason,
                "right_missing_reason": right_reason,
            }
        )
        if chosen and reason is None:
            soft.append(
                {
                    "id": row["id"],
                    "item_id": row["item_id"],
                    "job_id": row["job_id"],
                    "evaluation_mode": "pairwise",
                    "evaluation_scope": _LANGUAGE_SCOPE,
                    "stratum": f"{row['direction']}:{row['stage']}:{row['origin']}",
                    "candidate_families": families.copy(),
                    "input": {
                        "language_pair": row["direction"],
                        "task_mode": row["stage"],
                        "source": row["source"],
                        "reference": row["reference"],
                        "context": row["context"],
                        "candidate_a": left_text,
                        "candidate_b": right_text,
                    },
                }
            )
        queue_left = left_route == "structural_judges" and left_reason is None
        queue_right = right_route == "structural_judges" and right_reason is None
        if queue_left or queue_right:
            structural.append(
                {
                    "id": row["id"],
                    "direction": row["direction"],
                    "source": row["source"],
                    "left_route": left_route if left_reason is None else "missing",
                    "right_route": right_route if right_reason is None else "missing",
                    "candidate_a": left_text,
                    "candidate_b": right_text,
                    "left_review_queue": left_findings if queue_left else [],
                    "right_review_queue": right_findings if queue_right else [],
                }
            )
    pack = {
        "protocol": PROTOCOL,
        "schema_version": 1,
        "exam_sha256": plan.exam_sha256,
        "plan_sha256": plan.sha256,
        "candidate_identities": identities,
        "selection": {"per_direction": per_direction, "seed": seed},
        "occurrences": occurrences,
        "soft_judge_cases": soft,
        "structural_review_queue": structural,
        "counts": _counts(occurrences, soft, structural),
    }
    pack["sha256"] = canonical_sha256(pack)
    validate_preference_pack(pack)
    return pack


def _index(rows: list[dict[str, Any]], name: str) -> dict[str, dict[str, Any]]:
    indexed = {row["id"]: row for row in rows}
    if len(indexed) != len(rows):
        raise PreferencePackError(f"Preference pack contains duplicate {name} IDs.")
    return indexed


def validate_preference_pack(pack: dict[str, Any]) -> None:
    """Verify content address, wire format, and links between the two review tracks."""
    try:
        validate_payload(pack, _SCHEMA)
    except DocumentValidationError as exc:
        raise PreferencePackError(
            "Invalid independent preference pack schema or protocol."
        ) from exc
    if pack["sha256"] != canonical_sha256(
        {key: value for key, value in pack.items() if key != "sha256"}
    ):
        raise PreferencePackError("Preference pack fingerprint is invalid.")
    rows = pack["occurrences"]
    soft = pack["soft_judge_cases"]
    structural = pack["structural_review_queue"]
    occurrences = _index(rows, "occurrence")
    soft_by_id = _index(soft, "language case")
    structural_by_id = _index(structural, "structural review")
    selection = _selection(rows, **pack["selection"])
    identities = pack["candidate_identities"]
    if identities["candidate_a"] == identities["candidate_b"]:
        raise PreferencePackError("Pairwise comparison requires two distinct recipes.")
    families = [identities[label]["model_family"] for label in _CANDIDATES]

    if not set(soft_by_id) <= occurrences.keys() or not set(structural_by_id) <= occurrences.keys():
        raise PreferencePackError("Preference pack case refers to an unknown occurrence.")
    for row in rows:
        row_id = row["id"]
        if (
            row_id != f"{row['job_id']}::{row['item_id']}"
            or row["item_id"].rpartition("::")[0] != row["task_id"]
            or row["selected"] != (row_id in selection)
        ):
            raise PreferencePackError(
                "Preference pack occurrence or sample selection is inconsistent."
            )
        left_reason, right_reason = row["left_missing_reason"], row["right_missing_reason"]
        reason = _missing_reason(left_reason, right_reason)
        has_soft = row["selected"] and reason is None
        if row["missing_reason"] != reason or (row_id in soft_by_id) != has_soft:
            raise PreferencePackError("Preference pack language coverage is inconsistent.")
        if has_soft:
            case = soft_by_id[row_id]
            inputs = case["input"]
            if (
                case["item_id"] != row["item_id"]
                or case["job_id"] != row["job_id"]
                or case["candidate_families"] != families
                or case["stratum"] != f"{row['direction']}:{row['stage']}:{row['origin']}"
                or inputs["language_pair"] != row["direction"]
                or inputs["task_mode"] != row["stage"]
                or not all(_text(inputs[label]) for label in _CANDIDATES)
            ):
                raise PreferencePackError("Preference pack language case is inconsistent.")
        queue_routes = {
            "left_route": row["left_route"] if left_reason is None else "missing",
            "right_route": row["right_route"] if right_reason is None else "missing",
        }
        has_structural = "structural_judges" in queue_routes.values()
        if (row_id in structural_by_id) != has_structural:
            raise PreferencePackError("Preference pack structural coverage is inconsistent.")
        if has_structural:
            queued = structural_by_id[row_id]
            if (
                queued["direction"] != row["direction"]
                or any(queued[key] != route for key, route in queue_routes.items())
                or (left_reason is None) != _text(queued["candidate_a"])
                or (right_reason is None) != _text(queued["candidate_b"])
                or (
                    has_soft and any(queued[key] != inputs[key] for key in ("source", *_CANDIDATES))
                )
            ):
                raise PreferencePackError("Preference pack structural review is inconsistent.")
    if pack["counts"] != _counts(rows, soft, structural):
        raise PreferencePackError("Preference pack counts are inconsistent.")


__all__ = ["PROTOCOL", "PreferencePackError", "build_preference_pack", "validate_preference_pack"]
