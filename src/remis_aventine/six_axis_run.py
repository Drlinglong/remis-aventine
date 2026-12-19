"""Plan, checkpoint and join optional language judgments for a six-axis replay."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from remis_aventine.exam_execution import canonical_sha256
from remis_aventine.six_axis import SixAxisError, score_six_axis
from remis_aventine.six_axis_openai import OpenAIJudge, OpenAIJudgeError, validate_job

_RUN = "aventine-six-axis-judge-v1"


def _draft_jobs(manifest: dict, drafts: list) -> dict:
    """Expand aligned drafts into anonymous jobs. Hard outcomes never select the pairs."""
    manifest = deepcopy(manifest)
    score_six_axis(manifest)
    if not isinstance(drafts, list):
        raise SixAxisError("Expected a drafts array.")
    cases = {(c["direction"], c["case_id"]) for c in manifest["checks"]}
    anchor = manifest["anchor_id"]
    allowed = {anchor, *(recipe["id"] for recipe in manifest["recipes"])}
    by_case = {}
    fields = {"case_id", "direction", "source", "translations"}
    for item in drafts:
        if not isinstance(item, dict) or not fields <= item.keys() <= fields | {"context"}:
            raise SixAxisError("Invalid draft fields.")
        if not all(isinstance(item[k], str) for k in ("direction", "case_id")):
            raise SixAxisError("Invalid draft identity.")
        key = item["direction"], item["case_id"]
        if key not in cases or key in by_case:
            raise SixAxisError("Unknown or repeated draft case.")
        translations = item["translations"]
        if not isinstance(translations, dict) or not translations.keys() <= allowed:
            raise SixAxisError("Unknown draft recipe or anchor.")
        by_case[key] = item

    jobs = []
    for recipe in manifest["recipes"]:
        done = {record["id"] for record in recipe["evidence"]}
        for check in manifest["checks"]:
            axis = check["axis"]
            if axis not in ("style", "semantic") or check["id"] in done:
                continue
            draft = by_case.get((check["direction"], check["case_id"]))
            translations = draft["translations"] if draft else {}
            candidate = translations.get(recipe["id"])
            reference = translations.get(anchor)
            if candidate is None or (axis == "style" and reference is None):
                recipe["evidence"].append(
                    dict(
                        id=check["id"],
                        source="drafts",
                        outcome="missing",
                        reason="no_candidate" if candidate is None else "no_anchor",
                    )
                )
                continue
            source, target = check["direction"].split("->")
            payload = dict(source_language=source, target_language=target, source=draft["source"])
            if "context" in draft:
                payload["context"] = draft["context"]
            job = dict(recipe_id=recipe["id"], check_id=check["id"], axis=axis)
            if axis == "semantic":
                jobs.append(dict(job, order="single", input=dict(payload, candidate=candidate)))
            else:
                for order, a, b in (("ab", candidate, reference), ("ba", reference, candidate)):
                    pair = dict(payload, candidate_a=a, candidate_b=b)
                    jobs.append(dict(job, order=order, input=pair))
    return {"manifest": manifest, "jobs": jobs}


def _expand(bundle: dict) -> dict:
    if isinstance(bundle, dict) and set(bundle) == {"manifest", "drafts"}:
        return _draft_jobs(bundle["manifest"], bundle["drafts"])
    return bundle


def _validate(bundle: dict) -> dict[tuple[str, str], dict[str, int]]:
    if not isinstance(bundle, dict) or set(bundle) != {"manifest", "jobs"}:
        raise SixAxisError("Expected a manifest and a jobs array.")
    manifest, jobs = bundle["manifest"], bundle["jobs"]
    score_six_axis(manifest)
    if not isinstance(jobs, list):
        raise SixAxisError("Expected a jobs array.")
    checks = {check["id"]: check for check in manifest["checks"]}
    existing = {r["id"]: {e["id"] for e in r["evidence"]} for r in manifest["recipes"]}
    grouped: dict[tuple[str, str], dict[str, int]] = defaultdict(dict)
    sources, anchors, drafts, targets = {}, {}, {}, {}
    for index, job in enumerate(jobs):
        validate_job(job)
        recipe, key, order = job.get("recipe_id"), job.get("check_id"), job.get("order")
        if not isinstance(recipe, str) or recipe not in existing or not isinstance(key, str):
            raise SixAxisError("Unknown recipe or check ID.")
        check = checks.get(key)
        if not check or check["axis"] != job["axis"] or key in existing[recipe]:
            raise SixAxisError("Job must match an unscored check on its own axis.")
        inputs = job["input"]
        if f"{inputs['source_language']}->{inputs['target_language']}" != check["direction"]:
            raise SixAxisError("Job and check have different translation directions.")
        expected = ("single",) if check["axis"] == "semantic" else ("ab", "ba")
        group = grouped[recipe, key]
        if order not in expected or order in group:
            raise SixAxisError("Duplicate or invalid judge order.")
        group[order] = index
        case = (check["direction"], check["case_id"])
        if targets.setdefault((recipe, case, check["axis"]), key) != key:
            raise SixAxisError("Only one whole-draft judgment per case and axis is allowed.")
        source = inputs["source"], inputs.get("context")
        if sources.setdefault(case, source) != source:
            raise SixAxisError("All jobs for a case must share source and context.")
        if order == "single":
            candidate = inputs["candidate"]
        else:
            a, b = inputs["candidate_a"], inputs["candidate_b"]
            candidate, anchor = (a, b) if order == "ab" else (b, a)
            if anchors.setdefault(case, anchor) != anchor:
                raise SixAxisError("All style jobs must share the same anchor draft.")
        if drafts.setdefault((recipe, case), candidate) != candidate:
            raise SixAxisError("A recipe must use the same draft in every order and axis.")
    if any(set(orders) not in ({"single"}, {"ab", "ba"}) for orders in grouped.values()):
        raise SixAxisError("Both style orders are required.")
    return dict(grouped)


def _write_new(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def _read(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise SixAxisError("Invalid judge checkpoint.")
    return value


def _plan(bundle: dict, config: dict) -> dict:
    return {"protocol": _RUN, "bundle_sha256": canonical_sha256(bundle), "judge": config}


def _record_path(directory: Path, index: int) -> Path:
    return directory / f"call-{index:06d}.json"


def _records(directory: Path, plan: dict, jobs: list[dict]) -> list[dict]:
    if _read(directory / "plan.json") != plan:
        raise SixAxisError("Checkpoint belongs to different data or judge configuration.")
    plan_id = canonical_sha256(plan)
    rows = []
    for index, job in enumerate(jobs):
        path = _record_path(directory, index)
        if not path.exists():
            continue
        record = _read(path)
        if (
            record.get("plan_sha256") != plan_id
            or record.get("job_sha256") != canonical_sha256(job)
            or index != len(rows)
            or record.get("status") not in ("started", "failed", "completed")
        ):
            raise SixAxisError("Invalid or non-contiguous judge checkpoint.")
        if record["status"] == "completed":
            valid = (
                ("pass", "fail", "uncertain")
                if job["axis"] == "semantic"
                else ("a", "b", "tie", "neither", "uncertain")
            )
            if record.get("verdict") not in valid or any(
                type(record.get(k)) is not int or record[k] < 0
                for k in ("input_tokens", "output_tokens")
            ):
                raise SixAxisError("Invalid recorded verdict or usage.")
        rows.append(record)
    return rows


def run_six_axis_jobs(
    bundle: dict,
    directory: Path,
    judge: OpenAIJudge,
    *,
    execute: bool = False,
    max_calls: int | None = None,
) -> dict:
    """Preview by default. Every attempted call consumes one place in the lifetime cap."""
    bundle = _expand(bundle)
    _validate(bundle)
    jobs = bundle["jobs"]
    plan = _plan(bundle, judge.configuration)
    if execute and (type(max_calls) is not int or max_calls <= 0):
        raise SixAxisError("Paid execution needs a positive --max-calls.")
    rows = _records(directory, plan, jobs) if directory.exists() else []
    limit = min(len(jobs), max_calls or 0)
    if execute and len(rows) < limit:
        if rows and rows[-1]["status"] != "completed":
            raise SixAxisError(
                "Last attempt failed or was interrupted. Inspect it before a new run."
            )
        judge.check_credentials()
        if not directory.exists():
            directory.mkdir(parents=True)
            _write_new(directory / "plan.json", plan)
        for index in range(len(rows), limit):
            job = jobs[index]
            path = _record_path(directory, index)
            # Claim the slot durably before dispatch. Never replay a possibly paid request.
            record = {
                "plan_sha256": canonical_sha256(plan),
                "job_sha256": canonical_sha256(job),
                "status": "started",
            }
            _write_new(path, record)
            try:
                result = judge(job)
                record.update(result, status="completed")
            except OpenAIJudgeError:
                record["status"] = "failed"
            temporary = path.with_suffix(".tmp")
            _write_new(temporary, record)
            temporary.replace(path)
            rows.append(record)
            if record["status"] == "failed":
                raise SixAxisError(f"Judge call {index + 1} failed. No automatic retry.")
    return {
        **plan,
        "preview": not execute,
        "requests": dict(Counter(job["axis"] for job in jobs)),
        "planned": len(jobs),
        "attempted": len(rows),
        "completed": sum(r["status"] == "completed" for r in rows),
        "input_tokens": sum(r.get("input_tokens", 0) for r in rows),
        "output_tokens": sum(r.get("output_tokens", 0) for r in rows),
    }


def score_bundle(bundle: dict, directory: Path | None = None) -> dict:
    """Join only votes bound to this queue. An unfinished order leaves a gap."""
    bundle = _expand(bundle)
    groups = _validate(bundle)
    manifest = deepcopy(bundle["manifest"])
    if directory is None:
        return score_six_axis(manifest)
    config = _read(directory / "plan.json").get("judge")
    if not isinstance(config, dict):
        raise SixAxisError("Missing judge configuration.")
    plan = _plan(bundle, config)
    rows = _records(directory, plan, bundle["jobs"])
    recipes = {r["id"]: r["evidence"] for r in manifest["recipes"]}
    for (recipe, key), orders in groups.items():
        votes = {name: rows[i] if i < len(rows) else {} for name, i in orders.items()}
        record = {"id": key, "source": ", ".join(f"call-{i:06d}" for i in orders.values())}
        if any(v.get("status") != "completed" for v in votes.values()):
            failed = any(v.get("status") in ("failed", "started") for v in votes.values())
            record.update(
                outcome="unresolved", reason="judge_failed" if failed else "not_submitted"
            )
        elif "single" in votes:
            verdict = votes["single"]["verdict"]
            if verdict == "uncertain":
                record.update(outcome="unresolved", reason="uncertain")
            else:
                record.update(outcome=verdict)
        else:
            record.update(
                anchor_id=manifest["anchor_id"],
                ab=votes["ab"]["verdict"],
                ba=votes["ba"]["verdict"],
            )
        recipes[recipe].append(record)
    result = score_six_axis(manifest)
    result["run"] = {
        **plan,
        "attempted": len(rows),
        "completed": sum(r["status"] == "completed" for r in rows),
        "planned": len(bundle["jobs"]),
        "records_sha256": canonical_sha256(rows),
    }
    return result
