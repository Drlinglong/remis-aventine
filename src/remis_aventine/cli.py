"""Command-line interface for Aventine."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from remis_aventine import __version__
from remis_aventine.adapters.aces import ACESAdapterError, build_aces_pack
from remis_aventine.adapters.google_ai_studio import (
    GoogleAIStudioAdapterError,
    run_remis_google_ai_studio_isolated,
)
from remis_aventine.adapters.mt_metrics_eval import (
    MTMetricsEvalAdapterError,
    build_mtme_mqm_pack,
)
from remis_aventine.adapters.remis import RemisCompatibilityError, adapt_remis_result
from remis_aventine.adapters.riva_lm_studio import (
    DEFAULT_BASE_URL as RIVA_DEFAULT_BASE_URL,
)
from remis_aventine.adapters.riva_lm_studio import (
    RivaLMStudioAdapterError,
    run_remis_riva_lm_studio_isolated,
)
from remis_aventine.calibration import CalibrationFixtureError, summarize_calibration_fixture
from remis_aventine.calibration_pack import CalibrationPackError, build_calibration_pack
from remis_aventine.doctor import build_doctor_report
from remis_aventine.evidence_alignment import (
    EvidenceAlignmentError,
    write_evidence_alignment_report,
)
from remis_aventine.external_metrics import ExternalMetricError, run_external_metric
from remis_aventine.judge import JudgeRunError, judge_from_environment, run_judge_pack
from remis_aventine.metric_calibration import (
    MetricCalibrationError,
    build_metric_pack_from_calibration,
    write_metric_calibration_report,
)
from remis_aventine.pilot_aggregate import PilotAggregateError, write_pilot_aggregate
from remis_aventine.preference_pack import build_preference_pack
from remis_aventine.preference_report import build_preference_report
from remis_aventine.remis_pairwise import (
    RemisPairwiseError,
    build_remis_pairwise_pack,
    write_remis_pairwise_report,
)
from remis_aventine.v03_aggregate import V03AggregateError, build_v03_leaderboard
from remis_aventine.v03_budget import V03BudgetError, estimate_v03_campaign
from remis_aventine.validation import DocumentValidationError, validate_document


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aventine",
        description="Validate and inspect reproducible translation-recipe artifacts.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Inspect the local environment without downloading data or running models.",
    )
    doctor_parser.add_argument(
        "--remis-root",
        type=Path,
        help="Optional path to a Remis checkout used by the compatibility adapter.",
    )
    doctor_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    recipe_parser = subparsers.add_parser(
        "validate-recipe",
        help="Validate a translation recipe manifest.",
    )
    recipe_parser.add_argument("path", type=Path)
    recipe_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    result_parser = subparsers.add_parser(
        "validate-result",
        help="Validate an Aventine run-result artifact.",
    )
    result_parser.add_argument("path", type=Path)
    result_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    judge_parser = subparsers.add_parser(
        "validate-judge",
        help="Validate a structured judge result.",
    )
    judge_parser.add_argument("path", type=Path)
    judge_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    summary_parser = subparsers.add_parser(
        "summarize-calibration",
        help="Calculate deterministic metrics for a calibration fixture.",
    )
    summary_parser.add_argument("path", type=Path)
    summary_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    adapter_parser = subparsers.add_parser(
        "adapt-remis-result",
        help="Convert a Remis translation-quality artifact into an Aventine run result.",
    )
    adapter_parser.add_argument("input", type=Path)
    adapter_parser.add_argument("output", type=Path)
    adapter_parser.add_argument(
        "--recipe-id",
        help="Override the deterministic compatibility recipe id.",
    )
    adapter_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    google_parser = subparsers.add_parser(
        "run-remis-google-ai-studio",
        help="Run the frozen Remis benchmark through a versioned Google AI Studio adapter.",
    )
    google_parser.add_argument("fixture", type=Path)
    google_parser.add_argument("raw_output", type=Path)
    google_parser.add_argument("run_output", type=Path)
    google_parser.add_argument("--remis-root", type=Path, required=True)
    google_parser.add_argument("--runtime-python", type=Path, required=True)
    google_parser.add_argument("--model", required=True)
    google_parser.add_argument("--label")
    google_parser.add_argument(
        "--reasoning-effort",
        choices=("minimal", "low", "medium", "high"),
        default="high",
    )
    google_parser.add_argument("--max-output-tokens", type=int, default=16_000)
    google_parser.add_argument("--track", choices=("all", "translation", "repair"), default="all")
    google_parser.add_argument("--case-id", action="append", dest="case_ids")
    google_parser.add_argument("--env-file", type=Path, default=Path(".env"))
    google_parser.add_argument("--recipe-id")
    google_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    riva_parser = subparsers.add_parser(
        "run-remis-riva-lm-studio",
        help="Run the frozen Remis benchmark with native Riva Translate v2 prompts in LM Studio.",
    )
    riva_parser.add_argument("fixture", type=Path)
    riva_parser.add_argument("raw_output", type=Path)
    riva_parser.add_argument("run_output", type=Path)
    riva_parser.add_argument("--remis-root", type=Path, required=True)
    riva_parser.add_argument("--runtime-python", type=Path, required=True)
    riva_parser.add_argument("--model", default="auto")
    riva_parser.add_argument("--label", default="Riva Translate 4B Instruct v2")
    riva_parser.add_argument("--base-url", default=RIVA_DEFAULT_BASE_URL)
    riva_parser.add_argument("--max-output-tokens", type=int, default=2_048)
    riva_parser.add_argument("--temperature", type=float, default=0.0)
    riva_parser.add_argument("--request-timeout-seconds", type=int, default=300)
    riva_parser.add_argument("--quantization", default="unknown")
    riva_parser.add_argument("--track", choices=("all", "translation", "repair"), default="all")
    riva_parser.add_argument("--case-id", action="append", dest="case_ids")
    riva_parser.add_argument("--recipe-id")
    riva_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    remis_pairwise_parser = subparsers.add_parser(
        "build-remis-pairwise-pack",
        help="Compare the language of aligned Remis outputs independently of format checks.",
    )
    remis_pairwise_parser.add_argument("left", type=Path)
    remis_pairwise_parser.add_argument("right", type=Path)
    remis_pairwise_parser.add_argument("output", type=Path)
    remis_pairwise_parser.add_argument(
        "--legacy-hard-veto",
        action="store_true",
        help="Reproduce historical v1 packs that excluded failed format checks.",
    )
    remis_pairwise_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    remis_report_parser = subparsers.add_parser(
        "report-remis-pairwise",
        help="Write JSON and Markdown reports from a Remis pairwise pack or judge run.",
    )
    remis_report_parser.add_argument("input", type=Path)
    remis_report_parser.add_argument("output_json", type=Path)
    remis_report_parser.add_argument("output_markdown", type=Path)
    remis_report_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    preference_pack = subparsers.add_parser(
        "build-preference-pack",
        help="Plan independent language and format checks for two completed exam runs.",
    )
    preference_pack.add_argument("exam", type=Path)
    preference_pack.add_argument("left", type=Path)
    preference_pack.add_argument("right", type=Path)
    preference_pack.add_argument("output", type=Path)
    preference_pack.add_argument(
        "--per-direction", type=int, help="Cap planned comparisons per direction and stage."
    )
    preference_pack.add_argument("--seed", type=int, default=0)
    preference_pack.add_argument("--json", action="store_true")

    preference_report = subparsers.add_parser(
        "report-preference",
        help="Report independent preference and format coverage, including unjudged cases.",
    )
    preference_report.add_argument("pack", type=Path)
    preference_report.add_argument("output", type=Path)
    preference_report.add_argument("--soft-report", type=Path)
    preference_report.add_argument("--structural-report", type=Path)
    preference_report.add_argument("--json", action="store_true")

    pilot_parser = subparsers.add_parser(
        "build-pilot-aggregate",
        help="Reproduce the historical Pilot Score from runs and legacy v1 pairwise reports.",
    )
    pilot_parser.add_argument("manifest", type=Path)
    pilot_parser.add_argument("output_json", type=Path)
    pilot_parser.add_argument("output_markdown", type=Path)
    pilot_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    v03_parser = subparsers.add_parser(
        "build-v03-leaderboard",
        help="Build the 18-direction v0.3 website artifact from run and judge evidence.",
    )
    v03_parser.add_argument("manifest", type=Path)
    v03_parser.add_argument("output", type=Path)
    v03_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    budget_parser = subparsers.add_parser(
        "estimate-v03-campaign",
        help="Estimate contestant and dual-judge call volume before any paid request.",
    )
    budget_parser.add_argument("--contestants", type=int, required=True)
    budget_parser.add_argument(
        "--topology",
        choices=("full-round-robin", "single-anchor", "double-anchor"),
        default="full-round-robin",
    )
    budget_parser.add_argument("--contestant-calls-each", type=int, default=370)
    budget_parser.add_argument("--judgeable-items-per-pair", type=int, default=598)
    budget_parser.add_argument("--audit-rate", type=float, default=0.2)
    budget_parser.add_argument("--disagreement-rate", type=float, default=0.1)
    budget_parser.add_argument("--structural-rate", type=float, default=0.02)
    budget_parser.add_argument("--contestant-call-usd", type=float, default=0.0065)
    budget_parser.add_argument("--judge-call-usd", type=float, default=0.0025)
    budget_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    pack_parser = subparsers.add_parser(
        "build-calibration-pack",
        help="Build the fixed 48-case pack from an already-downloaded external source cache.",
    )
    pack_parser.add_argument("source_root", type=Path)
    pack_parser.add_argument("output", type=Path)
    pack_parser.add_argument(
        "--remis-fixture",
        type=Path,
        default=Path("examples/calibration/remis-synthetic-v1.json"),
    )
    pack_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    mtme_parser = subparsers.add_parser(
        "build-mtme-mqm-pack",
        help="Build a bounded MQM judge pack from an installed mt-metrics-eval dataset.",
    )
    mtme_parser.add_argument("test_set", help="EvalSet name, for example wmt23.")
    mtme_parser.add_argument("language_pair", help="EvalSet language pair, for example en-de.")
    mtme_parser.add_argument("rating_set", help="Exact EvalSet rating name.")
    mtme_parser.add_argument("dataset_revision", help="Pinned external dataset revision label.")
    mtme_parser.add_argument("output", type=Path)
    mtme_parser.add_argument("--data-root", type=Path)
    mtme_parser.add_argument("--limit", type=int, default=50)
    mtme_parser.add_argument("--system", action="append", dest="systems")
    mtme_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    aces_parser = subparsers.add_parser(
        "build-aces-pack",
        help="Build a bounded pairwise pack from a pinned ACES or SPAN-ACES JSONL file.",
    )
    aces_parser.add_argument("input", type=Path)
    aces_parser.add_argument("output", type=Path)
    aces_parser.add_argument("--kind", choices=("aces", "span-aces"), required=True)
    aces_parser.add_argument("--dataset-revision", required=True)
    aces_parser.add_argument("--expected-sha256", required=True)
    aces_parser.add_argument("--limit", type=int, default=50)
    aces_parser.add_argument("--language-pair", action="append", dest="language_pairs")
    aces_parser.add_argument("--phenomenon", action="append", dest="phenomena")
    aces_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    judge_run_parser = subparsers.add_parser(
        "run-judge",
        help="Run a bounded remote judge over a calibration pack.",
    )
    judge_run_parser.add_argument("input", type=Path)
    judge_run_parser.add_argument("output", type=Path)
    judge_run_parser.add_argument("--limit", type=int)
    judge_run_parser.add_argument("--case-id", action="append", dest="case_ids")
    judge_run_parser.add_argument(
        "--max-calls",
        type=int,
        default=None,
        help="Legacy cap for both logical results and HTTP attempts.",
    )
    judge_run_parser.add_argument(
        "--logical-result-budget",
        "--max-logical-results",
        "--max-results",
        dest="logical_result_budget",
        type=int,
        help="Maximum new logical results to schedule in this invocation.",
    )
    judge_run_parser.add_argument(
        "--http-attempt-budget",
        "--max-http-attempts",
        dest="http_attempt_budget",
        type=int,
        help="Maximum HTTP attempts, including retries, in this invocation.",
    )
    judge_run_parser.add_argument(
        "--result-retry-budget",
        "--max-result-retries",
        dest="result_retry_budget",
        type=int,
        help="Maximum retries for each logical result after its first attempt.",
    )
    judge_run_parser.add_argument("--workers", type=int, default=1)
    judge_run_parser.add_argument(
        "--provider",
        choices=(
            "deepseek",
            "deepseek-flash",
            "xai",
            "google",
            "openrouter",
            "openrouter-gemini",
            "openrouter-gemini-high",
            "openrouter-luna",
            "openrouter-deepseek-flash",
        ),
        default="deepseek",
    )
    judge_run_parser.add_argument("--resume-from", type=Path)
    judge_run_parser.add_argument(
        "--checkpoint",
        "--journal",
        dest="checkpoint_path",
        type=Path,
        help="Atomic incremental checkpoint path; defaults to OUTPUT.",
    )
    judge_run_parser.add_argument("--env-file", type=Path, default=Path(".env"))
    judge_run_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    metric_parser = subparsers.add_parser(
        "run-metric",
        help="Run MetricX-24 or xCOMET in an isolated, caller-supplied Python runtime.",
    )
    metric_parser.add_argument("input", type=Path)
    metric_parser.add_argument("output", type=Path)
    metric_parser.add_argument("--metric", choices=("metricx-24", "xcomet"), required=True)
    metric_parser.add_argument("--runtime-python", type=Path, required=True)
    metric_parser.add_argument("--model-path", type=Path, required=True)
    metric_parser.add_argument("--model-id", required=True)
    metric_parser.add_argument("--model-sha256", required=True)
    metric_parser.add_argument("--mode", choices=("qe", "reference"), default="reference")
    metric_parser.add_argument("--batch-size", type=int, default=1)
    metric_parser.add_argument("--timeout-seconds", type=int, default=1800)
    metric_parser.add_argument("--tokenizer-path", type=Path)
    metric_parser.add_argument("--metricx-source", type=Path)
    metric_parser.add_argument("--hf-home", type=Path)
    metric_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    metric_pack_parser = subparsers.add_parser(
        "build-metric-pack",
        help="Flatten reference-bearing calibration cases for MetricX or xCOMET.",
    )
    metric_pack_parser.add_argument("input", type=Path)
    metric_pack_parser.add_argument("output", type=Path)
    metric_pack_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    metric_report_parser = subparsers.add_parser(
        "report-metric-calibration",
        help="Summarize metric scores against calibration gold labels.",
    )
    metric_report_parser.add_argument("pack", type=Path)
    metric_report_parser.add_argument("result", type=Path)
    metric_report_parser.add_argument("output_json", type=Path)
    metric_report_parser.add_argument("output_markdown", type=Path)
    metric_report_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    alignment_parser = subparsers.add_parser(
        "report-evidence-alignment",
        help="Align calibration gold with judge and one or more automatic metrics.",
    )
    alignment_parser.add_argument("calibration_pack", type=Path)
    alignment_parser.add_argument("judge_result", type=Path)
    alignment_parser.add_argument("output_json", type=Path)
    alignment_parser.add_argument("output_markdown", type=Path)
    alignment_parser.add_argument(
        "--metric",
        nargs=2,
        action="append",
        metavar=("PACK", "RESULT"),
        required=True,
    )
    alignment_parser.add_argument("--json", action="store_true", help="Emit structured JSON.")

    return parser


def _emit(payload: dict[str, Any], *, as_json: bool, stream: Any | None = None) -> None:
    output = stream if stream is not None else sys.stdout
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), file=output)
        return

    if payload.get("valid") is True:
        print(f"valid: {payload['path']} ({payload['schema']})", file=output)
        return

    if "checks" in payload:
        print(f"Aventine core ready: {str(payload['ready']).lower()}", file=output)
        for name, check in payload["checks"].items():
            print(f"- {name}: {check['status']} - {check['detail']}", file=output)
        return

    if "error" in payload:
        print(f"error: {payload['error']}", file=output)
        for issue in payload.get("issues", []):
            print(f"- {issue}", file=output)
        return

    for key, value in payload.items():
        rendered = (
            json.dumps(value, ensure_ascii=False, sort_keys=True)
            if isinstance(value, (dict, list))
            else str(value)
        )
        print(f"{key.replace('_', ' ')}: {rendered}", file=output)


def _validate(path: Path, schema_name: str, *, as_json: bool) -> int:
    try:
        validate_document(path, schema_name)
    except (DocumentValidationError, OSError) as exc:
        issues = list(exc.issues) if isinstance(exc, DocumentValidationError) else []
        payload = {
            "valid": False,
            "path": str(path),
            "schema": schema_name,
            "error": str(exc),
            "issues": issues,
        }
        _emit(payload, as_json=as_json, stream=sys.stderr)
        return 2

    _emit(
        {"valid": True, "path": str(path), "schema": schema_name},
        as_json=as_json,
    )
    return 0


def _emit_command_error(exc: Exception, *, as_json: bool) -> int:
    payload = {"error": str(exc)}
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), file=sys.stderr)
    else:
        print(f"error: {exc}", file=sys.stderr)
    return 2


def _summarize_calibration(path: Path, *, as_json: bool) -> int:
    try:
        summary = summarize_calibration_fixture(path)
    except (CalibrationFixtureError, OSError) as exc:
        return _emit_command_error(exc, as_json=as_json)
    if as_json:
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"calibration: {summary['fixture_id']} ({summary['suite']})")
        print(f"- valid judge outputs: {summary['valid_judge_count']}/{summary['case_count']}")
        print(f"- verdict accuracy: {summary['verdict_accuracy']}")
        print(f"- major error recall: {summary['major_error_recall']}")
        print(f"- false-good rate: {summary['false_good_rate']}")
    return 0


def _adapt_remis(
    input_path: Path,
    output_path: Path,
    *,
    recipe_id: str | None,
    as_json: bool,
) -> int:
    try:
        converted = adapt_remis_result(input_path, output_path, recipe_id=recipe_id)
    except (DocumentValidationError, RemisCompatibilityError, OSError) as exc:
        return _emit_command_error(exc, as_json=as_json)
    payload = {
        "converted": True,
        "input": str(input_path),
        "output": str(output_path),
        "run_id": converted["run_id"],
        "case_count": converted["summary"]["case_count"],
    }
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"converted: {input_path} -> {output_path}")
        print(f"- run: {payload['run_id']}")
        print(f"- cases: {payload['case_count']}")
    return 0


def _run_remis_google(args: argparse.Namespace) -> int:
    try:
        payload = run_remis_google_ai_studio_isolated(
            args.runtime_python,
            args.remis_root,
            args.fixture,
            args.raw_output,
            args.run_output,
            model=args.model,
            label=args.label,
            reasoning_effort=args.reasoning_effort,
            max_output_tokens=args.max_output_tokens,
            track=args.track,
            case_ids=tuple(args.case_ids or ()),
            env_file=args.env_file,
            recipe_id=args.recipe_id,
        )
    except (GoogleAIStudioAdapterError, DocumentValidationError, OSError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"Google AI Studio run: {payload['run_id']}")
        print(f"- cases: {payload['case_count']}")
        print(f"- raw: {payload['raw_output']}")
        print(f"- Aventine: {payload['run_output']}")
    return 0


def _run_remis_riva(args: argparse.Namespace) -> int:
    try:
        payload = run_remis_riva_lm_studio_isolated(
            args.runtime_python,
            args.remis_root,
            args.fixture,
            args.raw_output,
            args.run_output,
            model=args.model,
            label=args.label,
            base_url=args.base_url,
            max_output_tokens=args.max_output_tokens,
            temperature=args.temperature,
            request_timeout_seconds=args.request_timeout_seconds,
            quantization=args.quantization,
            track=args.track,
            case_ids=tuple(args.case_ids or ()),
            recipe_id=args.recipe_id,
        )
    except (RivaLMStudioAdapterError, DocumentValidationError, OSError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"Riva LM Studio run: {payload['run_id']}")
        print(f"- model: {payload['model_id']}")
        print(f"- cases: {payload['case_count']}")
        print(f"- raw: {payload['raw_output']}")
        print(f"- Aventine: {payload['run_output']}")
    return 0


def _build_remis_pairwise(args: argparse.Namespace) -> int:
    try:
        pack = build_remis_pairwise_pack(
            args.left, args.right, args.output, legacy_hard_veto=args.legacy_hard_veto
        )
    except (RemisPairwiseError, OSError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    payload = {
        "built": True,
        "output": str(args.output),
        "judge_case_count": len(pack["cases"]),
        "hard_policy_case_count": len(pack.get("policy_cases", [])),
    }
    if "comparisons" in pack:
        payload["planned_count"] = len(pack["comparisons"])
        payload["missing_count"] = len(pack["comparisons"]) - len(pack["cases"])
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    elif "comparisons" in pack:
        print(
            f"Remis pairwise pack: {payload['judge_case_count']} judge cases, "
            f"{payload['missing_count']} missing of {payload['planned_count']} planned"
        )
    else:
        print(
            f"Remis pairwise pack: {payload['judge_case_count']} judge cases, "
            f"{payload['hard_policy_case_count']} hard-policy cases"
        )
    return 0


def _report_remis_pairwise(args: argparse.Namespace) -> int:
    try:
        report = write_remis_pairwise_report(args.input, args.output_json, args.output_markdown)
    except (CalibrationFixtureError, RemisPairwiseError, OSError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    payload = {
        "reported": True,
        "output_json": str(args.output_json),
        "output_markdown": str(args.output_markdown),
        **report["summary"],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(
            f"Remis pairwise report: left {payload['left_win_count']}, "
            f"right {payload['right_win_count']}, unresolved {payload['unresolved_count']}"
        )
    return 0


def _preference(args: argparse.Namespace) -> int:
    def read(path: Path) -> dict[str, Any]:
        if path.resolve() == args.output.resolve():
            raise ValueError("The output must be separate from the input evidence.")
        doc = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(doc, dict):
            raise ValueError(f"Expected a JSON object in {path}.")
        return doc

    try:
        if args.command == "build-preference-pack":
            artifact = build_preference_pack(
                read(args.exam),
                read(args.left),
                read(args.right),
                per_direction=args.per_direction,
                seed=args.seed,
            )
            details = artifact["counts"]
        else:
            artifact = build_preference_report(
                read(args.pack),
                soft_report=read(args.soft_report) if args.soft_report else None,
                structural_report=read(args.structural_report) if args.structural_report else None,
            )
            details = {"groups": artifact["groups"]}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(artifact, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    _emit(
        {"output": str(args.output), "protocol": artifact["protocol"], **details}, as_json=args.json
    )
    return 0


def _build_v03_leaderboard(args: argparse.Namespace) -> int:
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        root = args.manifest.resolve().parent

        def load(relative: str) -> dict[str, Any]:
            return json.loads((root / relative).read_text(encoding="utf-8"))

        runs = [load(path) for path in manifest.get("runs", [])]
        matches = [
            {
                "pack": load(match["pack"]),
                "judge_report": load(match["judge_report"]),
            }
            for match in manifest.get("matches", [])
        ]
        structural_path = manifest.get("structural_resolutions")
        structural = load(structural_path).get("resolutions", []) if structural_path else []
        aggregate = build_v03_leaderboard(runs, matches, structural_resolutions=structural)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_suffix(args.output.suffix + ".tmp")
        temporary.write_text(
            json.dumps(aggregate, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(args.output)
    except (V03AggregateError, OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    _emit(
        {
            "built": True,
            "output": str(args.output),
            "status": aggregate["status"],
            "score_version": aggregate["score_version"],
            "profile_count": len(aggregate["profiles"]),
        },
        as_json=args.json,
    )
    return 0


def _build_pack(args: argparse.Namespace) -> int:
    try:
        pack = build_calibration_pack(args.source_root, args.output, args.remis_fixture)
    except (CalibrationPackError, OSError, json.JSONDecodeError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    payload = {
        "built": True,
        "id": pack["id"],
        "output": str(args.output),
        "case_count": len(pack["cases"]),
        "calibration_count": sum(case["partition"] == "calibration" for case in pack["cases"]),
        "holdout_count": sum(case["partition"] == "holdout" for case in pack["cases"]),
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"built: {payload['id']} -> {payload['output']}")
        print(f"- cases: {payload['case_count']}")
        print(f"- calibration/holdout: {payload['calibration_count']}/{payload['holdout_count']}")
    return 0


def _build_mtme_pack(args: argparse.Namespace) -> int:
    try:
        pack = build_mtme_mqm_pack(
            args.test_set,
            args.language_pair,
            args.rating_set,
            args.dataset_revision,
            args.output,
            data_root=args.data_root,
            limit=args.limit,
            systems=args.systems,
        )
    except (MTMetricsEvalAdapterError, OSError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    payload = {
        "built": True,
        "id": pack["id"],
        "output": str(args.output),
        "case_count": len(pack["cases"]),
        "available_rated_case_count": pack["adapter"]["available_rated_case_count"],
        "content_sha256": pack["adapter"]["content_sha256"],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"built: {payload['id']} -> {payload['output']}")
        print(f"- selected cases: {payload['case_count']}/{payload['available_rated_case_count']}")
        print(f"- content SHA-256: {payload['content_sha256']}")
    return 0


def _build_aces_pack(args: argparse.Namespace) -> int:
    try:
        pack = build_aces_pack(
            args.input,
            args.output,
            args.kind,
            args.dataset_revision,
            args.expected_sha256,
            limit=args.limit,
            language_pairs=args.language_pairs,
            phenomena=args.phenomena,
        )
    except (ACESAdapterError, OSError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    payload = {
        "built": True,
        "id": pack["id"],
        "output": str(args.output),
        "case_count": len(pack["cases"]),
        "matching_row_count": pack["adapter"]["matching_row_count"],
        "content_sha256": pack["adapter"]["content_sha256"],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"built: {payload['id']} -> {payload['output']}")
        print(f"- selected cases: {payload['case_count']}/{payload['matching_row_count']}")
        print(f"- content SHA-256: {payload['content_sha256']}")
    return 0


def _run_judge(args: argparse.Namespace) -> int:
    def report_progress(event: dict[str, Any]) -> None:
        if args.json:
            print(
                json.dumps({"judge_progress": event}, ensure_ascii=False, sort_keys=True),
                file=sys.stderr,
            )
        else:
            print(f"judge progress: {event}", file=sys.stderr)

    try:
        judge = judge_from_environment(args.env_file, args.provider)
        result = run_judge_pack(
            args.input,
            args.output,
            judge,
            limit=args.limit,
            case_ids=args.case_ids,
            max_calls=args.max_calls,
            workers=args.workers,
            resume_from=args.resume_from,
            logical_result_budget=args.logical_result_budget,
            http_attempt_budget=args.http_attempt_budget,
            result_retry_budget=args.result_retry_budget,
            checkpoint_path=args.checkpoint_path,
            progress=report_progress,
        )
    except (CalibrationFixtureError, JudgeRunError, OSError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    payload = {
        "completed": result["run"].get("completed", True),
        "output": str(args.output),
        "case_count": len(result["cases"]),
        **result["run"],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"judge run: {payload['case_count']} cases, {payload['planned_call_count']} calls")
        print(f"- failures: {payload['failure_count']}")
        if "exact_cost_usd" in payload:
            print(f"- exact cost: USD {payload['exact_cost_usd']}")
        else:
            print(f"- estimated cost: RMB {payload['estimated_cost_rmb']}")
    return 0


def _run_metric(args: argparse.Namespace) -> int:
    try:
        result = run_external_metric(
            args.input,
            args.output,
            metric=args.metric,
            runtime_python=args.runtime_python,
            model_path=args.model_path,
            model_id=args.model_id,
            model_sha256=args.model_sha256,
            mode=args.mode,
            batch_size=args.batch_size,
            timeout_seconds=args.timeout_seconds,
            tokenizer_path=args.tokenizer_path,
            metricx_source=args.metricx_source,
            hf_home=args.hf_home,
        )
    except (DocumentValidationError, ExternalMetricError, OSError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    payload = {
        "completed": True,
        "output": str(args.output),
        "metric": result["metric"]["name"],
        "mode": result["metric"]["mode"],
        **result["summary"],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"metric run: {payload['metric']} ({payload['mode']})")
        print(f"- cases: {payload['case_count']}")
        print(f"- mean score: {payload['mean_score']}")
        print(f"- output: {payload['output']}")
    return 0


def _build_metric_pack(args: argparse.Namespace) -> int:
    try:
        pack = build_metric_pack_from_calibration(args.input, args.output)
    except (
        CalibrationFixtureError,
        MetricCalibrationError,
        DocumentValidationError,
        OSError,
    ) as exc:
        return _emit_command_error(exc, as_json=args.json)
    adapter = pack["adapter"]
    payload = {
        "built": True,
        "output": str(args.output),
        "id": pack["id"],
        "source_case_count": adapter["source_case_count"],
        "selected_source_case_count": adapter["selected_source_case_count"],
        "hypothesis_count": len(pack["cases"]),
        "skipped_case_counts": adapter["skipped_case_counts"],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"metric pack: {payload['id']}")
        print(
            f"- source cases: "
            f"{payload['selected_source_case_count']}/{payload['source_case_count']}"
        )
        print(f"- hypotheses: {payload['hypothesis_count']}")
        print(f"- output: {payload['output']}")
    return 0


def _report_metric_calibration(args: argparse.Namespace) -> int:
    try:
        report = write_metric_calibration_report(
            args.pack,
            args.result,
            args.output_json,
            args.output_markdown,
        )
    except (MetricCalibrationError, DocumentValidationError, OSError) as exc:
        return _emit_command_error(exc, as_json=args.json)
    payload = {
        "reported": True,
        "output_json": str(args.output_json),
        "output_markdown": str(args.output_markdown),
        "hypothesis_count": report["hypothesis_count"],
        "single_case_count": report["single"]["case_count"],
        "pairwise_case_count": report["pairwise"]["case_count"],
        "pairwise_accuracy": report["pairwise"]["accuracy"],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"metric calibration: {payload['hypothesis_count']} hypotheses")
        print(f"- single/pairwise: {payload['single_case_count']}/{payload['pairwise_case_count']}")
        if payload["pairwise_accuracy"] is not None:
            print(f"- pairwise accuracy: {payload['pairwise_accuracy']}")
    return 0


def _report_evidence_alignment(args: argparse.Namespace) -> int:
    try:
        report = write_evidence_alignment_report(
            args.calibration_pack,
            args.judge_result,
            [(Path(pack), Path(result)) for pack, result in args.metric],
            args.output_json,
            args.output_markdown,
        )
    except (
        EvidenceAlignmentError,
        CalibrationFixtureError,
        DocumentValidationError,
        OSError,
    ) as exc:
        return _emit_command_error(exc, as_json=args.json)
    payload = {
        "reported": True,
        "output_json": str(args.output_json),
        "output_markdown": str(args.output_markdown),
        "case_count": report["judge"]["case_count"],
        "judge_effective_accuracy": report["judge"]["effective_accuracy"],
        "review_queue_count": len(report["review_queue"]),
        "metrics": report["metrics"],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(f"evidence alignment: {payload['case_count']} cases")
        print(f"- judge effective accuracy: {payload['judge_effective_accuracy']}")
        print(f"- review queue: {payload['review_queue_count']}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "doctor":
        report = build_doctor_report(args.remis_root)
        _emit(report, as_json=args.json)
        return 0 if report["ready"] else 1
    if args.command == "validate-recipe":
        return _validate(args.path, "recipe-manifest.schema.json", as_json=args.json)
    if args.command == "validate-result":
        return _validate(args.path, "run-result.schema.json", as_json=args.json)
    if args.command == "validate-judge":
        return _validate(args.path, "judge-result.schema.json", as_json=args.json)
    if args.command == "summarize-calibration":
        return _summarize_calibration(args.path, as_json=args.json)
    if args.command == "adapt-remis-result":
        return _adapt_remis(
            args.input,
            args.output,
            recipe_id=args.recipe_id,
            as_json=args.json,
        )
    if args.command == "run-remis-google-ai-studio":
        return _run_remis_google(args)
    if args.command == "run-remis-riva-lm-studio":
        return _run_remis_riva(args)
    if args.command == "build-remis-pairwise-pack":
        return _build_remis_pairwise(args)
    if args.command == "report-remis-pairwise":
        return _report_remis_pairwise(args)
    if args.command in {"build-preference-pack", "report-preference"}:
        return _preference(args)
    if args.command == "build-pilot-aggregate":
        try:
            aggregate = write_pilot_aggregate(args.manifest, args.output_json, args.output_markdown)
        except (PilotAggregateError, OSError) as exc:
            return _emit_command_error(exc, as_json=args.json)
        payload = {
            "built": True,
            "output_json": str(args.output_json),
            "output_markdown": str(args.output_markdown),
            "score_version": aggregate["score_version"],
            "profile_count": len(aggregate["entries"]),
        }
        _emit(payload, as_json=args.json)
        return 0
    if args.command == "build-v03-leaderboard":
        return _build_v03_leaderboard(args)
    if args.command == "estimate-v03-campaign":
        try:
            estimate = estimate_v03_campaign(
                contestants=args.contestants,
                contestant_calls_each=args.contestant_calls_each,
                judgeable_items_per_pair=args.judgeable_items_per_pair,
                topology=args.topology,
                audit_rate=args.audit_rate,
                disagreement_rate=args.disagreement_rate,
                structural_rate=args.structural_rate,
                contestant_call_usd=args.contestant_call_usd,
                judge_call_usd=args.judge_call_usd,
            )
        except V03BudgetError as exc:
            return _emit_command_error(exc, as_json=args.json)
        _emit(estimate, as_json=args.json)
        return 0
    if args.command == "build-calibration-pack":
        return _build_pack(args)
    if args.command == "build-mtme-mqm-pack":
        return _build_mtme_pack(args)
    if args.command == "build-aces-pack":
        return _build_aces_pack(args)
    if args.command == "run-judge":
        return _run_judge(args)
    if args.command == "run-metric":
        return _run_metric(args)
    if args.command == "build-metric-pack":
        return _build_metric_pack(args)
    if args.command == "report-metric-calibration":
        return _report_metric_calibration(args)
    if args.command == "report-evidence-alignment":
        return _report_evidence_alignment(args)

    raise AssertionError(f"Unhandled command: {args.command}")  # pragma: no cover
