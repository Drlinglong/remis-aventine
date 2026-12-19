<p align="center">
  <img src="docs/assets/brand/aventine-logo-on-light.svg" width="112" alt="Aventine beacon seal">
</p>

<h1 align="center">Aventine</h1>

<p align="center">
  <strong>AI translation benchmarks for game localization</strong> · From <a href="https://drlinglong.github.io/Remis/">Remis</a><br>
  Simplified Chinese ↔ English · v0.3 · 28 published recipes
</p>

<p align="center">
  <a href="https://drlinglong.github.io/remis-aventine/"><strong>Leaderboard</strong></a> ·
  <a href="https://drlinglong.github.io/remis-aventine/?view=analysis">Analysis</a> ·
  <a href="https://drlinglong.github.io/remis-aventine/?view=methodology">Methodology &amp; data</a> ·
  <a href="https://drlinglong.github.io/remis-aventine/?lang=zh-CN">中文榜单</a>
</p>

[![Aventine leaderboard showing the leading recipes with scores, resolved comparisons and generation costs](docs/assets/site/leaderboard.png)](https://drlinglong.github.io/remis-aventine/)

Aventine measures complete translation recipes. Each result belongs to a model revision
with a particular prompt, glossary, decoding strategy and validation setup. Select two
rows to compare direction scores, resolved judgments and cost. Open a recipe to find its
execution identity and the exact release behind it.

## Read the results

In the **25 November 2026** round, GPT-6.2 Sol scored **90.93** and GPT-6.1 Terra
scored **90.75** on the same frozen exam. Estimated generation costs per bilingual
run were **$0.245** and **$0.137**, respectively. Judges resolved 37 of 60 soft
comparisons for Sol and 38 of 60 for Terra. The published aggregates do not
establish whether this small score gap is significant.
[Compare these two recipes](https://drlinglong.github.io/remis-aventine/?compare=openai%2Fgpt-6.2-sol%2Copenai%2Fgpt-6.1-terra)
or inspect the [November results](web/public/data/v03-zh-en-anchors-20261125.json).

- **Coverage** — The [August snapshot](https://drlinglong.github.io/remis-aventine/?view=history)
  contains 17 models. Four fixed-anchor releases added 11 distinct models. The default
  view shows the latest release in each product line, currently 23 recipes. Choose
  **Filters → Select all** for all 28.
- **Scores** — Each direction combines 60% preference and 40% hard reliability.
  Both directions carry equal weight. Earlier scores survive rechecks. Different
  opponent and judge panels make cross-version ordering exploratory.
- **Costs** — The chart uses full-run generation costs in USD, including labeled token
  estimates. The two unmetered local runs stay out of the cost frontier. Judge fees
  are reported separately.

[![Generation cost and bilingual score for 21 of the 23 default recipes, including the seven recipes on the frontier](docs/assets/site/cost-frontier.svg)](https://drlinglong.github.io/remis-aventine/?view=analysis)

[All public JSON](web/public/data) ·
[Latest round and judge routes (中文)](docs/zh-en-fixed-anchor-panel-20261125.md) ·
[Generation cost accounting (中文)](docs/zh/developer/openai-generation-cost-estimates.md) ·
[Scoring guide (中文)](docs/zh/developer/benchmark_scoring_quick_reference.md)

<details>
<summary>See the Chinese leaderboard, comparison, mobile view and analysis</summary>

[![Aventine 中文榜单与得分分布](docs/assets/site/leaderboard-zh.png)](https://drlinglong.github.io/remis-aventine/?lang=zh-CN)

<p>
  <img src="docs/assets/site/compare.png" width="75%" alt="Two recipes with their bilingual and directional scores, costs and resolved counts">
  <img src="docs/assets/site/mobile-zh.png" width="23%" alt="Chinese leaderboard on a phone">
</p>

[![Interactive quality and cost plot with a selected recipe and release links](docs/assets/site/analysis.png)](https://drlinglong.github.io/remis-aventine/?view=analysis)

</details>

## Build and evaluate

[![CI](https://github.com/Drlinglong/remis-aventine/actions/workflows/ci.yml/badge.svg)](https://github.com/Drlinglong/remis-aventine/actions/workflows/ci.yml)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)

The evaluation tools grew out of [Remis](https://github.com/Drlinglong/Remis).
For the read-only website, start with [local development](web/README.md) and the
[design and data contract](web/DESIGN.md). The Python workflow below handles
evaluation, validation and artifact generation.

## Why Aventine?

Translation evaluation already has strong individual components: WMT/MQM data,
`mt-metrics-eval`, COMET/xCOMET, ACES, and LLM judges. Aventine connects those components into a
developer-oriented regression workflow with explicit trust boundaries and reproducible artifacts.

The project follows four rules:

1. **Hard checks govern delivery.** A language preference cannot clear a failed format check.
2. **Language preference measures the writing.** Judge meaning, terminology, voice, fluency
   and over-editing independently of technical validity.
3. **Judge output is structured data.** Parse failures are benchmark failures, not prose to guess at.
4. **External datasets stay external.** Large WMT/ACES downloads and generated results do not enter Git.

## Core workflow

The [independent preference protocol](docs/zh/developer/vision_and_workflow.md#软偏好与硬格式的设计契约)
keeps every aligned translation in its planned language comparisons, even when both drafts
fail format checks. This lets a team assess whether a lower-cost repair step preserves a
translator's voice. The Remis pairwise builder uses this policy by default. For multilingual
exam runs, use `build-preference-pack`. The published v0.3 leaderboard and its historical
scoring commands retain their original definitions.

```text
recipe manifest
    -> adapter retains each draft and repair
       -> hard checks record delivery constraints for each version
       -> blind judges compare language on the planned pairs
       -> optional metrics provide additional evidence
    -> versioned report separates preference, hard reliability, coverage and delivery
```

The judge is calibrated against small samples derived from professional human evaluation and
contrastive challenge sets. Those external resources calibrate the evaluation tool; they do not
replace project-specific frozen benchmarks or user preference data.

## Quick start

Use Python 3.11 or later. In a POSIX shell:

```bash
git clone https://github.com/Drlinglong/remis-aventine.git
cd remis-aventine
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"

aventine doctor --json
aventine validate-recipe examples/recipes/remis-lm-studio.example.json
aventine summarize-calibration examples/calibration/fake-mqm-v1.json --json
pytest --cov
```

In PowerShell, create the environment with `py -3 -m venv .venv` and activate it with
`.venv\Scripts\Activate.ps1`. You can also invoke `.venv\Scripts\python.exe` and
`.venv\Scripts\aventine.exe` directly.

## CLI

```text
aventine doctor [--remis-root PATH] [--json]
aventine validate-recipe PATH [--json]
aventine validate-result PATH [--json]
aventine validate-judge PATH [--json]
aventine summarize-calibration PATH [--json]
aventine adapt-remis-result INPUT OUTPUT [--recipe-id ID] [--json]
aventine build-remis-pairwise-pack LEFT_RUN RIGHT_RUN OUTPUT [--legacy-hard-veto] [--json]
aventine report-remis-pairwise INPUT OUTPUT_JSON OUTPUT_MARKDOWN [--json]
aventine build-preference-pack EXAM LEFT_RUN RIGHT_RUN OUTPUT [--per-direction N] [--seed N] [--json]
aventine report-preference PACK OUTPUT [--soft-report FILE] [--structural-report FILE] [--json]
aventine build-pilot-aggregate MANIFEST OUTPUT_JSON OUTPUT_MARKDOWN [--json]
aventine build-v03-leaderboard MANIFEST OUTPUT [--json]
aventine estimate-v03-campaign --contestants N
  [--topology full-round-robin|single-anchor|double-anchor] [--json]
aventine build-calibration-pack SOURCE_ROOT OUTPUT [--remis-fixture PATH] [--json]
aventine build-mtme-mqm-pack TEST_SET LANGUAGE_PAIR RATING_SET DATASET_REVISION OUTPUT
  [--data-root PATH] [--limit N] [--system NAME] [--json]
aventine build-aces-pack INPUT OUTPUT --kind aces|span-aces --dataset-revision REVISION
  --expected-sha256 SHA256 [--limit N] [--language-pair PAIR] [--phenomenon NAME] [--json]
aventine run-judge INPUT OUTPUT [--case-id ID] [--max-calls N] [--workers N]
  [--logical-result-budget N] [--http-attempt-budget N] [--result-retry-budget N]
  [--provider deepseek|deepseek-flash|xai|google|openrouter] [--resume-from PATH] [--checkpoint PATH]
  [--env-file PATH] [--json]
aventine run-metric INPUT OUTPUT --metric metricx-24|xcomet --runtime-python PATH
  --model-path PATH --model-id ID --model-sha256 SHA256 [--mode qe|reference]
  [--tokenizer-path PATH] [--metricx-source PATH] [--hf-home PATH] [--json]
aventine build-metric-pack CALIBRATION_PACK OUTPUT [--json]
aventine report-metric-calibration METRIC_PACK METRIC_RESULT OUTPUT_JSON OUTPUT_MARKDOWN
  [--json]
aventine report-evidence-alignment CALIBRATION_PACK JUDGE_RESULT OUTPUT_JSON OUTPUT_MARKDOWN
  --metric METRIC_PACK METRIC_RESULT [--metric METRIC_PACK METRIC_RESULT ...] [--json]
aventine --version
```

`doctor` is read-only. It does not download datasets or run models. The validation commands check
documents against the packaged, versioned JSON Schemas. The calibration command counts malformed
judge output as benchmark failure and reports recall, false-good, pairwise, confidence, phenomenon,
and confusion metrics. The Remis adapter converts existing
`evaluate_translation_quality.py` artifacts without copying raw provider responses.

The Remis V4 path stays artifact-first. Adapt two production-backed benchmark outputs, build the
pairwise pack, reuse the existing judge, then render JSON and Markdown reports:

```text
aventine adapt-remis-result remis-a.json a.json
aventine adapt-remis-result remis-b.json b.json
aventine build-remis-pairwise-pack a.json b.json pairwise.json
aventine run-judge pairwise.json judged.json --provider deepseek --max-calls 100
aventine report-remis-pairwise judged.json report.json report.md
```

Google AI Studio contestant runs can reuse a pinned Remis checkout without routing Gemini through
OpenRouter. The adapter requires an explicit model, reasoning effort, and output budget, then writes
both the raw Remis artifact and a validated Aventine run result. See the
[Chinese adapter guide](docs/zh/developer/google_ai_studio_contestant_adapter.md).

NVIDIA Riva Translate v2 can run locally through LM Studio with its model-native language-pair
prompt, per-string requests, glossary few-shots, deterministic JSON wrapping, and explicitly labeled
source-retranslation repair. See the
[Chinese Riva adapter guide](docs/zh/developer/riva_translate_v2_lm_studio_adapter.md).

Remis v2 keeps one blind comparison per case. If a slot is empty in an otherwise aligned
batch, both sides are compared on the same remaining positions. The report lists the gaps
and separates language decisions from format status. Inconsistent A/B orders stay unresolved.
Check the new case count before budgeting judge calls. Use `--legacy-hard-veto` only to
reproduce a v1 pilot. Existing v1 reports remain readable.

For two completed runs of the same exam, preview the planned coverage without a model call:

```bash
aventine build-preference-pack exam.json left.json right.json pairs.json --per-direction 20 --seed 7
aventine report-preference pairs.json preview.json --json
```

The cap applies separately to each translation direction and stage. Omit it to include every
planned occurrence. The optional judge reports come from the existing dual-judge Python
interfaces. See the [offline example](tests/test_preference_report.py) for both branches.
Use fresh output paths. Neither command calls a model or updates the public leaderboard.

The real multilingual pack is rebuilt from SHA-256-pinned external MQM/ACES files. Raw upstream
text and generated judge results remain outside Git. `run-judge` reads the selected provider's
`DEEPSEEK_API_KEY`, `XAI_API_KEY`, `GEMINI_API_KEY`, or `OPENROUTER_API_KEY` from the process environment or a Git-ignored
project `.env`, strips reasoning content, and records timeout, rate-limit, provider, truncation, JSON,
schema, budget, and unknown failures without changing the aggregate schema. `--max-calls` retains its
legacy meaning: it caps both planned logical results and total HTTP attempts. New runs can instead use
`--logical-result-budget`, `--http-attempt-budget`, and `--result-retry-budget`; retries are scheduled
fairly across logical results. Each result atomically updates the output (or `--checkpoint` path), and
resume rejects a mismatched configuration fingerprint while reusing only schema-valid results. With
`--json`, final JSON is emitted on stdout and progress/diagnostics are emitted on stderr. See the
[multilingual calibration guide](docs/zh/developer/multilingual_calibration.md).

`build-mtme-mqm-pack` reads an already-installed, already-downloaded `mt-metrics-eval` EvalSet. It
never downloads the multi-gigabyte WMT bundle itself. The adapter skips unrated segments, preserves
MQM spans and provenance, applies deterministic severity-balanced selection capped at 50 cases by
default, and writes external text/results only to the caller-selected path.

`build-aces-pack` reads a SHA-256-pinned ACES or SPAN-ACES JSONL file and produces pairwise cases
with deterministic candidate order and language-pair/phenomenon coverage. SPAN-ACES annotations are
stored only as human gold and never included in the judge input.

`run-metric` keeps heavyweight and mutually incompatible ML dependencies outside Aventine's core
environment. It launches a caller-selected Python runtime without a shell, uses only local pinned
weights/cache, verifies the model SHA-256, records runtime package versions, and validates both input and
output. MetricX-24 supports reference and QE modes; xCOMET currently requires references. See the
[isolated metric runtime guide](docs/zh/developer/external_metric_runtimes.md).

`build-metric-pack` preserves gold/provenance metadata while flattening a single case to one
hypothesis and a pairwise case to two hypotheses. It excludes missing-reference cases explicitly.
`report-metric-calibration` then reports score distributions for MQM-style single cases and
threshold-free winner accuracy for ACES-style pairs. Raw external text and per-case scores remain in
Git-ignored `benchmark_results`; a hash-only aggregate manifest may be committed.

`report-evidence-alignment` joins the same calibration cases across human gold, a structured judge,
and one or more automatic metrics. It does not invent a pass/fail threshold for continuous MQM
scores. For pairwise cases it reports both-correct, judge-only, metric-only, both-wrong, position
inconsistency, and a review queue.

## Remis compatibility

During the early phases, Aventine intentionally reuses Remis production behavior instead of
reimplementing it. Remis remains the source of truth for provider calls, prompt and glossary
assembly, deterministic validators, and repair execution. The compatibility adapter creates a
validated Aventine result envelope around Remis benchmark artifacts and records a
`compatibility_snapshot` recipe hash. General schemas, calibration, aggregation, and reporting stay
in Aventine core so the dependency can be inverted gradually when those boundaries stabilize.

## Scope

Evaluation suites:

- `mqm`: calibrate severe-error detection against professional MQM annotations.
- `aces`: test whether a judge detects fluent but meaningfully wrong translations.
- `remis`: compare real game-localization recipes, including translation and repair tracks.

Optional metric baselines include MetricX-24 and xCOMET. The CLI handles evaluation and
artifact generation. The website provides a read-only explorer for published results.

## Non-goals

Aventine is not a WMT leaderboard implementation, a translation model trainer, a production
translation approval system, or a self-improving prompt router. It never presents LLM judgments as
human gold labels.

**Aventine is not training a translation model. Aventine is calibrating and running an evaluation
tool for regression testing translation recipes.**

## Documentation

- [中文速查：各项评分标准在评价什么能力](docs/zh/developer/benchmark_scoring_quick_reference.md)
- [中文开发者文档：愿景、边界与核心工作流](docs/zh/developer/vision_and_workflow.md)
- [中文开发者文档：Judge 校准与 Remis 兼容层](docs/zh/developer/calibration_and_remis_compat.md)
- [中文开发者文档：多语言小样本与远程 Judge](docs/zh/developer/multilingual_calibration.md)
- [中文开发者文档：mt-metrics-eval / WMT MQM adapter](docs/zh/developer/mt_metrics_eval_adapter.md)
- [中文开发者文档：ACES / SPAN-ACES adapter](docs/zh/developer/aces_adapter.md)
- [中文开发者文档：MetricX / xCOMET 隔离 runtime](docs/zh/developer/external_metric_runtimes.md)
- [固定锚点评测与裁判配置（2026-09-25）](docs/zh-en-fixed-anchor-panel-20260925.md)
- [10 月增量评测与裁判路由（2026-10-09）](docs/zh-en-fixed-anchor-panel-20261009.md)
- [本地模型评测（2026-10-01）](docs/local-model-evaluation-2026-10-01.md)
- [项目历史 · 首届四配方 Remis 试点](docs/zh/developer/first_remis_tournament_2026-07-16.md)
- [Web development and deployment](web/README.md)
- [Leaderboard design and data contract](web/DESIGN.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)

## Name

In the Roman foundation myth, Remus observes the augury from the Aventine Hill. The name connects
this evaluation ground to Remis without making it a Remis-only component.

## License

Code and repository-authored content are licensed under the
[GNU Affero General Public License v3.0](LICENSE). External datasets, model weights, and imported
annotations retain their upstream licenses and must not be committed to this repository.
