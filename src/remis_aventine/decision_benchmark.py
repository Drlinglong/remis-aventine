"""Small frozen Decisions API pilot, separate from the v0.3 leaderboard.

Gold and provenance stay local. No retries, no model fallbacks, no text repair.
Run with python -m remis_aventine.decision_benchmark --help.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from remis_aventine.decisions import (
    CATEGORIES as CATEGORIES,
)
from remis_aventine.decisions import (
    ENDPOINT as ENDPOINT,
)
from remis_aventine.decisions import (
    MODEL_SNAPSHOTS as MODEL_SNAPSHOTS,
)
from remis_aventine.decisions import (
    MODELS as MODELS,
)
from remis_aventine.decisions import (
    POLICY as POLICY,
)
from remis_aventine.decisions import (
    api_key as api_key,
)
from remis_aventine.decisions import (
    call_once as call_once,
)
from remis_aventine.decisions import (
    digest as digest,
)
from remis_aventine.decisions import (
    parse_response as parse_response,
)
from remis_aventine.decisions import (
    questions as questions,
)
from remis_aventine.decisions import (
    request_body as request_body,
)


def load_exam(path: Path, manifest_path: Path) -> tuple[dict, dict]:
    raw = path.read_bytes()
    exam = json.loads(raw)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if hashlib.sha256(raw).hexdigest() != manifest["sha256"]:
        raise ValueError("Exam hash mismatch; freeze a new version, never silently alter gold.")
    cases = exam["cases"]
    if len(cases) != manifest["case_count"] or len({c["id"] for c in cases}) != len(cases):
        raise ValueError("Invalid case count or duplicate IDs.")
    for case in cases:
        gold = case["gold"]
        if gold["verdict"] not in {"clean", "issue", "insufficient"}:
            raise ValueError("Invalid gold verdict.")
        if not set(gold["categories"]) <= CATEGORIES.keys():
            raise ValueError("Invalid gold category.")
        if bool(gold["categories"]) != (gold["verdict"] == "issue"):
            raise ValueError("Gold verdict/categories inconsistent.")
        request_body(case, "dry-run")
    return exam, manifest



def ratio(numerator: int | float, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def summarize(exam: dict, records: list[dict], models: list[str], repeats: int) -> dict:
    gold = {c["id"]: c["gold"] for c in exam["cases"]}
    output = {}
    for model in models:
        rows = [r for r in records if r["model"] == model]
        valid = [r for r in rows if r["status"] == "ok"]
        matrix = {
            g: dict.fromkeys(("clean", "issue", "insufficient", "failure", "not_run"), 0)
            for g in ("clean", "issue", "insufficient")
        }
        indexed = {(r["case_id"], r["repeat"]): r for r in rows}
        for case in exam["cases"]:
            for repeat in range(repeats):
                row = indexed.get((case["id"], repeat))
                predicted = (
                    row["prediction"]["verdict"]
                    if row and row["status"] == "ok"
                    else "failure"
                    if row
                    else "not_run"
                )
                matrix[case["gold"]["verdict"]][predicted] += 1
        correct = sum(matrix[g][g] for g in matrix)
        issues = sum(matrix["issue"].values())
        clean = sum(matrix["clean"].values())
        predicted_issues = sum(matrix[g]["issue"] for g in matrix)
        category_metrics = {}
        for category in CATEGORIES:
            tp = fp = fn = 0
            for row in valid:
                expected = category in gold[row["case_id"]]["categories"]
                predicted = category in row["prediction"]["categories"]
                tp += expected and predicted
                fp += not expected and predicted
                fn += expected and not predicted
            total_support = repeats * sum(category in g["categories"] for g in gold.values())
            category_metrics[category] = {
                "tp": tp,
                "fp": fp,
                "fn_valid": fn,
                "support_all": total_support,
                "precision_valid": ratio(tp, tp + fp),
                "recall_valid": ratio(tp, tp + fn),
                "recall_all": ratio(tp, total_support),
                "f1_valid": ratio(2 * tp, 2 * tp + fp + fn),
            }
        costs = [r["cost_usd"] for r in rows if r.get("cost_usd") is not None]
        latencies = sorted(r["latency_seconds"] for r in valid)
        exact = sum(
            r["prediction"]["verdict"] == gold[r["case_id"]]["verdict"]
            and set(r["prediction"]["categories"]) == set(gold[r["case_id"]]["categories"])
            for r in valid
        )
        pairs: dict[str, list[str]] = {}
        for case in exam["cases"]:
            if case.get("pair_id"):
                pairs.setdefault(case["pair_id"], []).append(case["id"])
        matched_pairs = [ids for ids in pairs.values() if len(ids) == 2]
        pairs_correct = sum(
            all(
                (row := indexed.get((cid, rep))) is not None
                and row["status"] == "ok"
                and row["prediction"]["verdict"] == gold[cid]["verdict"]
                for cid in ids
            )
            for ids in matched_pairs
            for rep in range(repeats)
        )
        failures: dict[str, int] = {}
        for row in rows:
            if row["status"] != "ok":
                failures[row["status"]] = failures.get(row["status"], 0) + 1
        output[model] = {
            "planned": len(gold) * repeats,
            "attempted": len(rows),
            "valid": len(valid),
            "failures": failures,
            "confusion_matrix": matrix,
            "verdict_accuracy_all": ratio(correct, len(gold) * repeats),
            "verdict_accuracy_valid": ratio(correct, len(valid)),
            "issue_recall_all": ratio(matrix["issue"]["issue"], issues),
            "issue_precision_valid": ratio(matrix["issue"]["issue"], predicted_issues),
            "false_alarm_rate_all_clean": ratio(matrix["clean"]["issue"], clean),
            "false_pass_count": matrix["issue"]["clean"],
            "abstentions_on_decidable": matrix["clean"]["insufficient"]
            + matrix["issue"]["insufficient"],
            "exact_verdict_and_labels_all": ratio(exact, len(gold) * repeats),
            "paired_verdict_accuracy_all": ratio(pairs_correct, len(matched_pairs) * repeats),
            "inconsistent_answers": sum(r["prediction"]["inconsistent"] for r in valid),
            "category_metrics": category_metrics,
            "observed_cost_usd": sum(costs) if costs else None,
            "unknown_cost_attempts": len(rows) - len(costs),
            "latency_p50_seconds": statistics.median(latencies) if latencies else None,
            "latency_p95_seconds": latencies[math.ceil(len(latencies) * 0.95) - 1]
            if latencies
            else None,
        }
    return output


def markdown(summary: dict) -> str:
    def pct(value):
        return "—" if value is None else f"{value:.1%}"

    lines = [
        "# 判别器诊断试卷结果",
        "",
        "本地自编英译繁中小样本；答案未经独立人工全面复核。不能当作通用排行榜。",
        "总分分母包含失败及未执行题；有效响应准确率、弃答、分类另见 JSON。",
        "",
        "| 模型 | 有效/计划 | 判定正确率（全题） | 错误检出率（全错误题） | "
        "正常题误报率 | 错误放行数 | 观察费用 USD | p50秒 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for model, s in summary.items():
        cost = "未知" if s["observed_cost_usd"] is None else f"{s['observed_cost_usd']:.6f}"
        latency = "—" if s["latency_p50_seconds"] is None else f"{s['latency_p50_seconds']:.2f}"
        lines.append(
            f"| {model} | {s['valid']}/{s['planned']} | "
            f"{pct(s['verdict_accuracy_all'])} | {pct(s['issue_recall_all'])} | "
            f"{pct(s['false_alarm_rate_all_clean'])} | {s['false_pass_count']} | "
            f"{cost} | {latency} |"
        )
    lines += [
        "",
        "未知费用不按零计。误报率为零但覆盖为零，不表示可靠。延迟是本地HTTP耗时（并发数见计划），包含网络。",
        "分类阈值预先固定为0.5；不会用本试卷结果调参后重报同卷成绩。",
        "",
    ]
    lines += [
        "## 分类命中",
        "",
        "以下为有效响应上的分类指标 P/R/F1。全题类别召回率另存 JSON。",
        "",
        "| 模型 | 标签 | 原意 | 新增 | 词典 | 变量 | 语气 |",
        "|---|---|---|---|---|---|---|",
    ]
    for model, item in summary.items():
        cells = []
        for category in CATEGORIES:
            scores = item["category_metrics"][category]
            cells.append(
                " / ".join(pct(scores[k]) for k in ("precision_valid", "recall_valid", "f1_valid"))
            )
        lines.append("| " + model + " | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## 弃答与一致性",
        "",
        "| 模型 | 可判题弃答 | 信息不足题判对 | 总判断/分类矛盾 | "
        "全题判定及分类全对 | 对照组两题都判对 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for model, item in summary.items():
        matrix = item["confusion_matrix"]
        lines.append(
            f"| {model} | {item['abstentions_on_decidable']} | "
            f"{matrix['insufficient']['insufficient']}/{sum(matrix['insufficient'].values())}"
            f" | {item['inconsistent_answers']} | "
            f"{pct(item['exact_verdict_and_labels_all'])} | "
            f"{pct(item['paired_verdict_accuracy_all'])} |"
        )
    lines += [
        "",
        "## 执行与耗时",
        "",
        "| 模型 | 各类失败 | 未执行 | 未知费用请求 | p95秒 |",
        "|---|---|---:|---:|---:|",
    ]
    for model, item in summary.items():
        latency = item["latency_p95_seconds"]
        latency_text = "—" if latency is None else f"{latency:.2f}"
        lines.append(
            f"| {model} | {json.dumps(item['failures'])} | "
            f"{item['planned'] - item['attempted']} | "
            f"{item['unknown_cost_attempts']} | {latency_text} |"
        )
    lines.append("")
    return "\n".join(lines)


def item_report(exam: dict, records: list[dict], models: list[str]) -> str:
    """Local review view; never publish gold or candidate text automatically."""
    lines = ["# 逐题复核", "", "答案为预设暂定标签，不是独立人工金标准。", ""]
    for case in exam["cases"]:
        item, gold = case["input"], case["gold"]
        lines += [
            f"## {case['id']}",
            "",
            "原文：",
            "```text",
            item["source"],
            "```",
            "译文：",
            "```text",
            item["translation"],
            "```",
            f"上下文：{item['context']}",
            f"词典：`{json.dumps(item['glossary'], ensure_ascii=False)}`",
            "",
            f"暂定答案：{gold['verdict']} / {', '.join(gold['categories']) or '无'}",
            f"理由：{gold['rationale']}",
            "",
            "| 模型 | 轮次 | 总判定 | 分类 | 总判定与答案一致 | 分类矛盾 |",
            "|---|---:|---|---|---|---|",
        ]
        for model in models:
            rows = [r for r in records if r["model"] == model and r["case_id"] == case["id"]]
            if not rows:
                lines.append(f"| {model} | — | 未执行 | — | — | — |")
            for row in rows:
                prediction = row.get("prediction", {})
                verdict = prediction.get("verdict", row["status"])
                categories = ", ".join(prediction.get("categories", [])) or "无"
                match = "是" if verdict == gold["verdict"] else "否"
                conflict = "是" if prediction.get("inconsistent") else "否"
                lines.append(
                    f"| {model} | {row['repeat'] + 1} | {verdict} | "
                    f"{categories} | {match} | {conflict} |"
                )
        lines.append("")
    return "\n".join(lines)


def atomic_json(path: Path, value: Any) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)



def run(args: argparse.Namespace) -> dict:
    exam, manifest = load_exam(args.exam, args.manifest)
    models = args.models or list(MODELS)
    if len(set(models)) != len(models) or args.repeats < 1:
        raise ValueError("Models must be unique and repeats positive.")
    if any(
        not math.isfinite(v) or v <= 0
        for v in (args.max_cost_usd, args.reserve_per_call_usd, args.timeout)
    ):
        raise ValueError("Budget, reserve, timeout must be finite and positive.")
    plan = {
        "protocol": "decision-qa-v1-independent-questions",
        "workers": getattr(args, "workers", 8),
        "exam_sha256": manifest["sha256"],
        "questions_sha256": digest(questions()),
        "shared_policy_sha256": digest(POLICY),
        "models": models,
        "repeats": args.repeats,
        "seed": 20261009,
        "threshold": 0.5,
        "endpoint": ENDPOINT,
        "max_cost_usd": args.max_cost_usd,
        "reserve_per_call_usd": args.reserve_per_call_usd,
        "timeout_seconds": args.timeout,
        "planned_calls": len(exam["cases"]) * args.repeats * len(models),
    }
    if getattr(args, "report_only", False):
        report = json.loads((args.output / "checkpoint.json").read_text(encoding="utf-8"))
        if report["plan"] != plan:
            raise ValueError("Checkpoint plan mismatch; cannot rescore a different exam/protocol.")
        summary = summarize(exam, report["records"], models, args.repeats)
        atomic_json(args.output / "summary.json", summary)
        (args.output / "report.md").write_text(markdown(summary), encoding="utf-8")
        (args.output / "item-review.md").write_text(
            item_report(exam, report["records"], models), encoding="utf-8"
        )
        return {"mode": "report-only", "attempted": len(report["records"])}
    if not args.execute:
        return {"mode": "dry-run", "plan": plan, "gold_status": exam["gold_status"]}
    key = api_key(args.env_file)
    args.output.mkdir(parents=True, exist_ok=True)
    checkpoint = args.output / "checkpoint.json"
    if checkpoint.exists():
        report = json.loads(checkpoint.read_text(encoding="utf-8"))
        if report["plan"] != plan:
            raise ValueError("Checkpoint plan mismatch; use a new output directory.")
        if report.get("inflight"):
            raise ValueError(
                "Interrupted request may have been billed; inspect before starting anew."
            )
    else:
        report = {
            "plan": plan,
            "started_at": datetime.now(UTC).isoformat(),
            "records": [],
            "inflight": None,
            "stopped_models": {},
            "status": "running",
        }
    # Repair adapter-only identity rejection using retained bytes, never a paid retry.
    for row in report["records"]:
        if row["status"] == "model_mismatch" and row.get("returned_model") == MODEL_SNAPSHOTS.get(
            row["model"]
        ):
            row["initial_adapter_status"] = row["status"]
            row["prediction"] = parse_response(json.loads(row["raw_response"]))
            row["status"] = "ok"
            row["adapter_correction"] = (
                "Public endpoints verified canonical snapshot; offline reparse"
            )
    report["verified_model_snapshots"] = MODEL_SNAPSHOTS
    completed = {(r["model"], r["case_id"], r["repeat"]) for r in report["records"]}
    schedule = [(case, repeat) for repeat in range(args.repeats) for case in exam["cases"]]
    random.Random(plan["seed"]).shuffle(schedule)
    jobs = []
    for case, repeat in schedule:
        order = list(models)
        random.Random(case["id"] + str(repeat)).shuffle(order)
        jobs.extend(
            (case, repeat, model) for model in order if (model, case["id"], repeat) not in completed
        )
    stop = False
    next_job = 0
    pending = {}
    report["status"] = "running"
    report["inflight"] = []
    with ThreadPoolExecutor(max_workers=plan["workers"]) as pool:
        while next_job < len(jobs) or pending:
            while not stop and next_job < len(jobs) and len(pending) < plan["workers"]:
                case, repeat, model = jobs[next_job]
                if model in report["stopped_models"]:
                    next_job += 1
                    continue
                reserved = sum(
                    r["cost_usd"] if r["cost_usd"] is not None else args.reserve_per_call_usd
                    for r in report["records"]
                )
                if reserved + (len(pending) + 1) * args.reserve_per_call_usd > args.max_cost_usd:
                    if pending:
                        break  # wait for observed usage to release reservations
                    report["status"] = "budget_stopped"
                    stop = True
                    break
                if (
                    args.max_calls is not None
                    and len(report["records"]) + len(pending) >= args.max_calls
                ):
                    report["status"] = "call_limit_stopped"
                    stop = True
                    break
                body = request_body(case, model)
                identity = {"model": model, "case_id": case["id"], "repeat": repeat}
                report["inflight"].append(identity)
                atomic_json(checkpoint, report)
                metadata = {
                    **identity,
                    "request_sha256": digest(body),
                    "request": body,
                    "started_at": datetime.now(UTC).isoformat(),
                }
                pending[pool.submit(call_once, body, key, args.timeout)] = metadata
                next_job += 1
            if not pending:
                break
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                metadata = pending.pop(future)
                row = {**metadata, **future.result()}
                model = row["model"]
                report["records"].append(row)
                identity = {k: row[k] for k in ("model", "case_id", "repeat")}
                report["inflight"].remove(identity)
                previous = [r for r in report["records"] if r["model"] == model]
                if row.get("http_status") in {400, 401, 402, 403, 404, 422}:
                    report["stopped_models"][model] = f"HTTP {row['http_status']}"
                elif len(previous) >= 3 and all(r["status"] != "ok" for r in previous[-3:]):
                    report["stopped_models"][model] = "three consecutive failures"
                atomic_json(checkpoint, report)
                print(
                    json.dumps(
                        {
                            "completed": len(report["records"]),
                            "model": model,
                            "case": row["case_id"],
                            "status": row["status"],
                        }
                    ),
                    flush=True,
                )
            if stop and not pending:
                break
    if not stop:
        report["status"] = "completed" if not report["stopped_models"] else "completed_with_blocks"
    report["summary"] = summarize(exam, report["records"], models, args.repeats)
    atomic_json(checkpoint, report)
    atomic_json(args.output / "summary.json", report["summary"])
    (args.output / "report.md").write_text(markdown(report["summary"]), encoding="utf-8")
    return {
        "status": report["status"],
        "attempted": len(report["records"]),
        "stopped_models": report["stopped_models"],
        "output": str(args.output.resolve()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--exam", type=Path, default=Path("benchmark_data/decision-qa-v1/exam.json")
    )
    parser.add_argument(
        "--manifest", type=Path, default=Path("calibration-packs/decision-qa-v1.manifest.json")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("benchmark_results/decision-qa-v1-prompt2-20261009")
    )
    parser.add_argument("--models", nargs="+")
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument("--execute", action="store_true")
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Rebuild local reports from saved bytes; no credentials or network",
    )
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--max-cost-usd", type=float, default=1.0)
    parser.add_argument("--reserve-per-call-usd", type=float, default=0.01)
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()
    if args.workers < 1 or args.workers > 16:
        parser.error("workers must be between 1 and 16")
    if args.max_calls is not None and args.max_calls < 1:
        parser.error("max-calls must be positive")
    try:
        print(json.dumps(run(args), ensure_ascii=False, indent=2))
    except ValueError as exc:
        parser.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    main()
