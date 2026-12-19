# Aventine：愿景、目的与核心工作流

## 一句话定义

Aventine 是面向玩家、Mod 作者和汉化组的游戏本地化榜单。它用可复现的评测帮助团队
选择翻译配方，比较语言表现、格式可靠性与交付成本。

它评测的不是一个孤立的模型名称，而是一整套可以复现的翻译配方：

```text
模型 + provider/runtime + prompt + decoding settings
+ context/glossary + post-processing + repair + optional validators
```

> Remis 不是在训练翻译模型，Aventine 也不是。
> 我们是在校准和运行一个用于翻译配方回归测试的评估工具。

## 为什么要做

翻译评测领域已经有很多高质量组件：WMT/MQM 人工评测数据、ACES challenge set、
`mt-metrics-eval`、COMET/xCOMET，以及各种 MQM 风格的 LLM-as-a-Judge 方法。

缺少的是一辆可以实际使用的“成品车”：

- 把完整翻译 pipeline 视为一级评测对象；
- 同时保留确定性规则、自动 metric 和 LLM judge 的边界；
- 校准 judge，而不是默认相信 judge；
- 能记录 translation、repair、failure propagation、延迟和复现信息；
- 能在本地模型和开发者 CI 中运行；
- 不要求把数 GB 的外部数据提交进仓库。

Aventine 最初来自 Remis 的真实需求。Remis 的本地化 benchmark 是第一个垂直场景和兼容
adapter，但 Aventine 的 core 不应永久绑定 Paradox 游戏格式。

## 目标用户

用户首先可以在[公开榜单](https://drlinglong.github.io/remis-aventine/)上按游戏需求、语言方向
和预算选择候选配方。下一步希望让汉化组带少量项目文本试译。即使没有参考译文，
第一份报告也应让人看懂哪一稿语言更好、哪些条目无法直接交付，以及还缺什么证据。
区分榜单已有证据和本项目实测，避免把榜单排名当作新项目的测试结果。

底层工具也面向以下使用者。

- 维护本地或私有翻译 pipeline 的开发者；
- 比较 prompt、模型、repair 和后处理策略的研究人员；
- 需要为领域术语、结构安全和回归测试建立 frozen suite 的工具作者；
- 希望在自己的硬件上运行 judge 或 xCOMET 的本地模型使用者。

项目评测结果按版本留存，便于从报告追到具体译文和判定。其他领域可通过适配器扩展。

## 软偏好与硬格式的设计契约

**适用范围**　Remis 成对比较 v2 和多语言独立评测包 v1 已按以下规则分开送审和统计。
[v0.3 协议](evaluation_protocol_v0_3.md)和[固定锚点赛制](../../zh-en-fixed-anchor-panel-20260925.md)
保留原口径。历史记录缺少的语言票标为缺测，不能用硬判决补票。

团队可以让擅长文风的模型初译，再让成本较低的模型修格式。要判断这样做是否划算，
必须看得见格式出错的初稿写得怎样，修复后又保住了多少原意和语气。

1. **先确定软评范围。** 全评时纳入全部译文。若按预算抽样，先固定题目、对手、方向和
   稿件阶段。范围内凡有可对应原文的译文都进入软评，含单方或双方硬失败、结构待复核、
   被整批拒收或未写回的译文。硬结果不得改变配对、替换样本或取消送审。
2. **独立判断语言。** 裁判只看匿名译文和必要的任务资料，不看硬判决、错误码或交付状态。
   忽略仅修格式就会消失的缺陷。修好标签后仍存在的主客颠倒、漏译或语气错误照常评价。
   双方硬失败也可以分出语言胜负。只有两份译文本身都需要实质性重译时才判语言双败。
   软分只取语言证据，不乘硬通过率，不根据格式错误折扣。综合分的权重只在分项计算完后应用。
3. **保留缺口。** 无返回、无法可靠对齐、证据不足或裁判失败时分别记录原因，保留原定比较位置。
   报告计划数、实际送审数、已决数和未决原因。缺票不记负、平或双败，有译文但写得差仍要判。
4. **单独验收每一版稿件。** 硬失败阻止该稿直接交付，软胜不能解除阻断。保留初稿，
   对修复稿重新校验，另记语言变化。修复成功不能回填初稿成绩。分别报告逐条通过、
   批次接收和文件写回，避免把同批受牵连的条目算作新的翻译错误。

**验收例**　固定两份译文和同一组语言票，只切换校验器版本。即使一方从硬失败变成通过，
软评配对、分母和得分都应保持不变。若改动的是译文本身，保留前后两份证据，再判断语言有无变化。

### 离线检查与报告

**Remis 成对比较**　用 `build-remis-pairwise-pack` 读取两份已转换的 Remis 结果。
默认生成 v2 包。每案比较一次语言，换序复核。两边的数组都与原文等长时，
只比较同一位置均有译文的条目，报告注明比较范围和双方缺项。数量不符时不能猜测错位位置。
用 `report-remis-pairwise` 查看 JSON 和 Markdown。旧包仍可读，重现旧版试赛才加
`--legacy-hard-veto`。先看新包的送审量，再确定裁判预算。

**多语言考卷**　准备同一执行计划下两份已完成的结果，指定新的输出文件。
下列命令只在本地整理证据。预览里尚未送审的偏好分为 `null`。

```bash
aventine build-preference-pack exam.json left.json right.json pairs.json --seed 7 --per-direction 20
aventine report-preference pairs.json preview.json --json
```

省略 `--per-direction` 即全评。设置后按方向和初译、修复阶段分别限定数量，先从执行计划抽样，
再对齐两份结果。若收集器没有留下逐条校验结果，仍可从按原顺序、完整等长的 `outputs`
数组取回译文，记录来源。无法确定位置时保留缺口。没有逐条硬判据时，格式一栏记为缺测。

有裁判结果时可独立追加任一份报告。语言裁判消费 `soft_judge_cases`，结构裁判消费
`build_structural_cases(pack)`。两者复用现有双裁判 Python 接口，见
[不调用模型的完整示例](../../../tests/test_preference_report.py)。只接收与输入案例匹配的完整报告。

```bash
aventine report-preference pairs.json report.json --soft-report soft.json --structural-report structural.json
```

语言偏好按已决数计算，胜得 1，平得 0.5，负或语言双败得 0。语言覆盖率用已决数除以计划数。
硬通过率用通过数除以已确定通过或失败的条数，另报硬校验覆盖率。分母为零时不填分。
这些数值只说明对应阶段的表现。整批接收、文件写回和修复成本仍需各自的生产记录。

## 核心原则

### 1. 评测 recipe，而不是只排模型

相同模型在不同 prompt、上下文、采样参数、repair 策略和 validator 配置下可能表现完全不同。
排行榜条目的主键必须最终指向一个可复现 recipe manifest，而不只是 `model_name`。

### 2. 硬校验只否决当前稿件的直接交付

若启用了硬校验，`hard_pass=false` 的译文仍可赢得软偏好比较。交付时必须满足项目硬约束，
硬项待复核时不能当作已通过。硬通过也不能替代语言质量判断。

当 validator 被禁用时，Aventine 可以评测普通翻译文本；这属于明确记录的 recipe policy，
不能在运行时悄悄关闭。

Hard validators 负责可确定的安全约束，例如：

- placeholder/protected token parity；
- 变量、标签、转义换行和 key/YAML 结构；
- 项目定义的 glossary hard violation；
- 其他可以用确定性程序判断的格式安全问题。

### 3. 软偏好裁判只负责语言质量

Judge 主要评价：

- semantic accuracy；
- terminology；
- fluency/naturalness；
- style/register/locale；
- context and discourse consistency；
- repair track 中的 unnecessary changes / over-editing。

Judge 必须输出符合 schema 的 JSON。非 JSON、缺字段和无法解析的输出都是可统计失败。

### 4. Judge 必须先校准

外部标准的作用是校准评估工具，不是替代项目自己的 benchmark：

- MQM 小样本检查严重错误召回、false-good 和类别/严重程度判断；
- ACES/SPAN-ACES 检查 fluent-but-wrong、实体、数字、否定、遗漏和添加；
- Remis frozen benchmark 检查游戏本地化、结构安全、术语和 repair over-editing；
- xCOMET/MetricX 等只作为可选 baseline，不拥有最终真理。

LLM judge 的结果永远不能伪装成人类金标。

### 5. 复现信息属于结果的一部分

每次运行应记录：

- recipe manifest 及其 SHA-256；
- suite、sample revision 和 adapter revision；
- provider、model、模型 revision 和关键 decoding 参数；
- prompt revision；
- validator policy；
- judge profile 和 calibration revision；
- optional metric versions；
- latency、execution failure 和 parse failure；
- Python、OS、硬件等必要环境信息。

## 下一版核心工作流

```mermaid
flowchart TD
    R["Recipe manifest"] --> A["Recipe adapter"]
    S["Frozen suite / project samples"] --> A
    A --> O["Drafts and revisions with execution metadata"]
    O --> H["Hard checks and delivery status per stage"]
    O --> J["Blind language comparison"]
    S --> J
    O --> M["Optional automatic metrics"]
    C["MQM / ACES calibration profiles"] --> J
    J --> G["Separate scores, coverage and delivery outcomes"]
    H --> G
    M --> G
    G --> P["Versioned JSON result + report"]
```

### 阶段 1：声明 recipe

Recipe manifest 是可复现入口。当前 schema 位于：

```text
src/remis_aventine/schemas/recipe-manifest.schema.json
```

V0 已经区分：

- provider 和 model；
- translate/repair/post-process stages；
- prompt revision；
- validator `veto` 或 `disabled` policy；
- reference access policy；
- 自由 metadata。

### 阶段 2：adapter 执行 pipeline

Adapter 把通用 manifest 映射到具体实现。第一个 adapter 将复用 Remis 当前模块和
`evaluate_translation_quality.py` 产生的 artifact。

过渡期允许 `remis_compat` 直接依赖 Remis checkout。长期依赖方向应逐渐反转：通用
schema、aggregation 和 calibration 进入 Aventine core，Remis 只保留产品特定执行与 validator。

当前阶段明确采用“复用优先”：Provider factory、生产 Prompt/Glossary 组装、
`PostProcessValidator`、`TranslationFixerAgent` 和 benchmark runner 继续以 Remis 实现为准。
Aventine 不复制这些模块的平行版本，而是在兼容层消费其 artifact；后续执行型 adapter 也应优先
通过受控 checkout/import seam 调用 Remis。只有被证明通用、合同稳定且不再依赖 Remis 产品状态的
部分，才逐步迁入 Aventine core。

### 阶段 3：确定性校验

校验结果至少包含 `enabled`、`passed` 和结构化 findings。校验可以先执行，软评不依赖其结论。
两边都硬失败时，报告两份原稿均无法直接交付，同时保留独立的语言判决。

### 阶段 4：自动 metric 与 calibrated judge

自动 metric 和 LLM judge 都是证据来源。它们可以被比较、校准和质疑。

Judge calibration profile 应记录：

- schema/prompt revision；
- calibration sample revision；
- major/critical false-negative 指标；
- JSON parse failure；
- category confusion；
- position bias / swap consistency；
- 格式缺陷是否干扰语言判决的对照结果。软胜且硬失败本身不构成裁判错误。

### 阶段 5：聚合与报告

聚合层分别汇总软偏好、硬通过、覆盖率和交付结果。比较初译、自动修复和另一模型修复时，
复用相同初稿，记录修复触发条件、修复者版本、救回与改坏、增量耗时和费用。报告应允许读者回答：

- 哪个 recipe 更可靠，而不只是平均分更高；
- 严重错误主要来自哪些 phenomenon；
- repair 是否修复问题，还是进行了不必要改写；
- judge 自己在哪些类别上不可信；
- 结果能否在相同 recipe 和 sample revision 下复现。

## 初始 suite

### `mqm`

用少量人工 MQM 样本校准严重错误检测，优先降低 false-good。

核心指标包括 `major_error_recall`、`critical_error_recall`、`false_good_rate`、
`severity_agreement_loose`、`category_confusion_counts` 和 `json_parse_failure_count`。

### `aces`

使用 contrastive good/bad translation 测试流畅但错误的译文。

核心指标包括 `bad_candidate_detection_accuracy`、`major_false_negative_rate`、
`phenomenon_accuracy_by_type`、`low_confidence_rate` 和 source evidence coverage。

### `remis`

使用 Remis frozen benchmark 的真实模型输出测试 translation/repair recipe。

核心指标包括硬通过率、严重语义错误、术语和文风问题、修复过度改写、语言偏好和裁判置信度分布。

## 仓库与数据边界

仓库提交：

- schema；
- prompt/profile revision；
- 小型、许可证明确的 example fixture；
- adapter 和 summary code；
- tests、docs 和 CI。

仓库不提交：

```text
benchmark_data/
benchmark_results/
.cache/aventine/
外部 WMT/ACES 原始大数据
模型权重
真实 provider key
```

外部数据必须保留来源、许可证和 citation metadata。不同数据集的许可证不能被 Aventine 的
AGPL 许可证覆盖或替代。

## 当前代码结构

```text
src/remis_aventine/
  cli.py                 # CLI entry point
  doctor.py              # read-only environment probe
  validation.py          # JSON Schema validation
  calibration.py         # deterministic calibration summaries
  calibration_pack.py    # reproducible multilingual pack builder
  judge.py               # bounded remote judge adapters and resume path
  external_metrics.py    # isolated MetricX/xCOMET worker protocol
  metric_calibration.py  # metric/gold/judge alignment reports
  evidence_alignment.py  # cross-signal agreement and disagreement
  remis_pairwise.py      # hard-veto-aware pairwise tournament reports
  adapters/
    remis.py             # Remis artifact compatibility adapter
    mt_metrics_eval.py   # bounded WMT MQM adapter
    aces.py              # ACES/SPAN-ACES pairwise adapter
  metric_workers/        # isolated metric-specific runtime workers
  schemas/               # versioned public contracts
examples/calibration/    # synthetic MQM/ACES fixtures
examples/recipes/        # small, safe manifests
tests/                   # model-free unit tests
docs/zh/developer/       # Chinese developer documentation
```

## 历史实施记录

1. **V0**：CLI、recipe/run/judge schema、fake fixtures、summary metrics、Remis result adapter，
   不下载大数据。首批零件已经落地；尚缺 Aventine-native runner/aggregator。
2. **V1**：整理 20–50 条 MQM/ACES 小样本，运行 calibrated judge。首轮 48 条多语言样本及
   DeepSeek、Grok、Gemma 三方远程对照已经完成。
3. **V2**：接入 `mt-metrics-eval` / WMT MQM adapter。首个 bounded adapter 已落地；真实 WMT
   数据仍由使用者在仓外安装和下载。
4. **V3**：接入 ACES/SPAN-ACES adapter。首个 bounded pairwise adapter 已落地，支持固定
   source hash、language-pair/phenomenon coverage、A/B swap 与独立 span gold。
5. **V4**：接入 Remis recipe pairwise report 和 repair over-editing。已落地：兼容 adapter
   保留安全的 source/repair 证据；hard fail 先由确定性 policy 裁决；仅对双方均合格的 case
   复用现有 schema-bound judge 做 A/B 与 swap；位置不一致时保持 unresolved；JSON/Markdown
   报告直接汇总 Remis 的 `valid_items_unchanged` 与 `reference_exact_match`。
6. **V5**：可选 MetricX-24 / xCOMET baseline。已落地 schema-bound metric pack/result、
   隔离 runtime worker 和统一 CLI；MetricX reference/QE 与 xCOMET reference 的本地真实权重
   smoke 已通过。xCOMET 已进一步跑完 50 条 WMT23 MQM 与 50 对 ACES：MQM 的 gold severity
   均分单调下降，ACES winner accuracy 为 76%。相同 case 已与 DeepSeek V4 Pro judge 对齐：
   ACES base/swap accuracy 为 84%/88%，position consistency 为 86%；严格一致的 43 对中
   Judge-only correct 7、xCOMET-only correct 0、双方都错 2。MQM 则暴露出 Judge 对 minor/no-error
   边界不稳。Judge 层校准闭环已经可以运行，下一步进入小规模真实 Remis recipe 选手试跑。
7. **V6**：真实选手 pilot 已完成。首届比赛复用 7 个 Remis frozen translation/repair case 和
   四份生产路径 artifact；Qwen 3.6 获得第一，Gemma 4、TranslateGemma、Nemotron 依次随后。
   结果同时验证了 hard-validator 先行与 position-consistent judge policy，也暴露出 high-thinking
   长文本裁判的 retry、吞吐与 checkpoint 问题。详见
   [`first_remis_tournament_2026-07-16.md`](first_remis_tournament_2026-07-16.md)。下一步先修正
   logical-call/HTTP-attempt 预算语义并增加增量进度，再扩大选手或样本；实现与验收统一由
   [issue #5](https://github.com/Drlinglong/remis-aventine/issues/5) 跟踪。

## 明确不做

- 不实现完整 WMT leaderboard；
- 不把外部大数据或模型权重提交进 Git；
- 不把 judge 接入自动批准或生产写入路径；
- 不让 judge 自动修改 prompt、glossary 或 model defaults；
- 不做 learned router 或 self-improving harness；
- 不让 judge 重复评价 deterministic validator 已经可以确定的问题；
- 不把一堆模型分数包装成学术结论，却不报告 judge 自身的校准失败。

先把这辆车开起来，能刹车、能复现、仪表盘不撒谎。之后它要不要变成论文，是后面的事。
