"""Replay six independent localization measures against a shared, explicit plan."""

from __future__ import annotations

from collections import Counter, defaultdict
from fractions import Fraction
from typing import Any

from remis_aventine.exam_execution import canonical_sha256
from remis_aventine.validation import DocumentValidationError, validate_payload

WEIGHTS = {
    "semantic": 25,
    "style": 20,
    "format": 20,
    "context": 15,
    "terminology": 10,
    "repair": 10,
}
INPUT_PROTOCOL = "aventine-six-axis-input-v1"
REPORT_PROTOCOL = "aventine-six-axis-preview-v1"


class SixAxisError(ValueError):
    """The supplied evidence cannot be compared on this plan."""


def _index(rows: list[dict[str, Any]], label: str) -> dict[str, dict[str, Any]]:
    by_id = {row["id"]: row for row in rows}
    if len(by_id) != len(rows):
        raise SixAxisError(f"Duplicate {label} IDs.")
    return by_id


def _outcome(check: dict, record: dict, anchor: str) -> str:
    outcome = record.get("outcome")
    if outcome in ("missing", "unresolved"):
        return outcome
    axis = check["axis"]
    if axis == "style":
        if record.get("anchor_id") != anchor:
            raise SixAxisError("Style requires two blinded orders against the declared anchor.")
        first, second = record["ab"], record["ba"]
        if "uncertain" in (first, second):
            return "unresolved"
        if first != {"a": "b", "b": "a"}.get(second, second):
            return "position_inconsistent"
        return {"a": "win", "b": "loss"}.get(first, first)
    if axis == "repair":
        if "before" not in record:
            raise SixAxisError("Repair requires paired before/after evidence.")
        if check["mode"] == "fixed" and record["before"]:
            raise SixAxisError("A fixed repair task must start with a broken draft.")
        if record["change"] == "unchanged" and record["before"] != record["after"]:
            raise SixAxisError("An unchanged draft cannot change acceptance under the same rules.")
        if record["before"]:
            return "retained" if record["after"] else "regressed"
        return "rescued" if record["after"] else "unfixed"
    if outcome not in ("pass", "fail"):
        raise SixAxisError(f"Expected a binary check for {axis}.")
    return outcome


def _rows(checks: dict[str, dict], recipe: dict, anchor: str, fixed: dict[str, str]) -> list[dict]:
    records = _index(recipe["evidence"], "evidence")
    if not records.keys() <= checks.keys():
        raise SixAxisError("Evidence outside the planned checks.")
    rows = []
    for key, check in checks.items():
        record = records.get(key)
        row = dict(check)
        if record is None:
            row.update(outcome="missing", reason="no_record", source=None)
        else:
            outcome = _outcome(check, record, anchor)
            row.update(record, outcome=outcome)
            if "draft_id" in record:
                row["whitespace_only"] = record["change"] == "whitespace"
                draft = record["draft_id"]
                if check["mode"] == "fixed" and fixed.setdefault(key, draft) != draft:
                    raise SixAxisError("All recipes must repair the same fixed draft.")
        row["points"] = {
            "win": 1,
            "tie": 0.5,
            "neither": 0,
            "loss": 0,
            "pass": 1,
            "fail": 0,
            "rescued": 1,
            "retained": 1,
            "unfixed": 0,
            "regressed": 0,
        }.get(row["outcome"])
        rows.append(row)
    return rows


def _repair(rows: list[dict]) -> dict:
    observed = [r for r in rows if r["axis"] == "repair" and r["points"] is not None]
    outcomes = Counter(r["outcome"] for r in observed if r["mode"] == "self_check")
    return {
        "rescued": outcomes["rescued"],
        "broken": outcomes["rescued"] + outcomes["unfixed"],
        "regressed": outcomes["regressed"],
        "valid": outcomes["retained"] + outcomes["regressed"],
        "whitespace_only": sum(r["whitespace_only"] for r in observed),
        "fixed": sum(r["mode"] == "fixed" for r in observed),
        "fixed_passed": sum(r["mode"] == "fixed" and r["after"] for r in observed),
        "self_check": sum(r["mode"] == "self_check" for r in observed),
    }


def _group(rows: list[dict], directions: list[str]) -> dict:
    axes = {}
    complete = True
    total = Fraction(0)
    for axis, weight in WEIGHTS.items():
        planned = [r for r in rows if r["axis"] == axis]
        known = [r for r in planned if r["points"] is not None]
        means = []
        for direction in directions:
            # A long event can have many requirements. It should not crowd out other families.
            families: dict[str, list] = defaultdict(list)
            for row in known:
                if row["direction"] == direction:
                    families[row["family"]].append(row["points"])
            if families:
                scores = [Fraction(sum(points)) / len(points) for points in families.values()]
                means.append(sum(scores) / len(scores))
        score = sum(means) / len(directions) if len(means) == len(directions) else None
        if score is None or len(known) != len(planned):
            complete = False
        else:
            total += score * weight
        axes[axis] = {
            "score": round(float(score * 100), 4) if score is not None else None,
            "planned": len(planned),
            "resolved": len(known),
            "coverage": round(len(known) / len(planned), 6) if planned else None,
            "outcomes": dict(Counter(row["outcome"] for row in planned)),
        }
    return {
        "total": round(float(total), 4) if complete else None,
        "axes": axes,
        "repair": _repair(rows),
    }


def _summary(rows: list[dict], directions: list[str]) -> dict:
    return {
        "overall": _group(rows, directions),
        "directions": {
            d: _group([r for r in rows if r["direction"] == d], [d]) for d in directions
        },
    }


def score_six_axis(manifest: dict[str, Any]) -> dict[str, Any]:
    """Calculate a diagnostic profile. No model, network, or leaderboard writes."""
    try:
        validate_payload(manifest, "six-axis-input.schema.json")
    except DocumentValidationError as exc:
        path = exc.issues[0].split(":")[0] if exc.issues else "$"
        raise SixAxisError(f"Invalid six-axis input at {path}.") from exc

    directions = manifest["directions"]
    anchor = manifest["anchor_id"]
    checks = _index(manifest["checks"], "check")
    recipes = _index(manifest["recipes"], "recipe")
    if anchor in recipes:
        raise SixAxisError("The fixed anchor cannot also be a competing recipe.")
    facts = set()
    types = {}
    families = {}
    for check in checks.values():
        if check["direction"] not in directions:
            raise SixAxisError("Check outside the planned directions.")
        fact = check["direction"], check["case_id"], check["requirement"]
        if fact in facts:
            raise SixAxisError("The same requirement cannot count twice, even on different axes.")
        facts.add(fact)
        case = check["direction"], check["case_id"]
        if families.setdefault(case, check["family"]) != check["family"]:
            raise SixAxisError("All checks for the same case must share a family.")
        text_type = check.get("text_type")
        if types.setdefault(case, text_type) != text_type:
            raise SixAxisError("All checks for the same case must share a text type.")

    text_types = list(dict.fromkeys(types.values()))
    if None in text_types:
        if len(text_types) != 1:
            raise SixAxisError("Supply text types for every case or omit them throughout.")
        text_types = []

    results = []
    fixed: dict[str, str] = {}
    for label, recipe in recipes.items():
        rows = _rows(checks, recipe, anchor, fixed)
        results.append(
            {
                "id": label,
                **_summary(rows, directions),
                "evidence": rows,
                "by_text_type": {
                    t: _summary([r for r in rows if r["text_type"] == t], directions)
                    for t in text_types
                },
            }
        )
    return {
        "schema_version": 1,
        "protocol": REPORT_PROTOCOL,
        "input_sha256": canonical_sha256(manifest),
        "plan_sha256": canonical_sha256({k: v for k, v in manifest.items() if k != "recipes"}),
        "dataset_id": manifest["dataset_id"],
        "anchor_id": anchor,
        "directions": directions.copy(),
        "text_types": text_types,
        "weights": WEIGHTS.copy(),
        "recipes": results,
    }
