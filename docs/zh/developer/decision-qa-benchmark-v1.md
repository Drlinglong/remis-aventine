# 廉价判别器翻译检查试卷 v1

日期：2026-10-09。目标是验证专用判别器能否承担 Remis/Aventine 既有完整 LLM
结构复核中的窄判断，并补充语义检查。本试验不改生产路由，也不修改 v0.3 历史成绩。

## 试卷与证据边界

- 56 题，英译繁体中文：25 题正常、27 题有错、4 题明确缺少关键语境。
- 其中有 24 组正确/错误对照；另有 1 题无语境 Explorer、4 题歧义及 3 题多重错误。
- 六类标签：tag（标签）、meaning（原意改变或遗漏）、addition（无依据新增）、
  glossary（实际提供的术语约束）、variable（变量）、tone（语气）。允许多标签。
- 踩坑报告仅提供案例线索。多数题是新编对照，部分为报告改编，并非原始响应的逐字重放。
  每题保留出处、改编标记、答案与理由。新增上下文用于明确考点，不能反过来指责历史模型
  没有遵守当时未收到的上下文。
- 答案由当前 Codex 编写，未经独立人工全面复核；这是可审阅的诊断试卷，不是人工金标准。
  出题者与被测 OpenAI 模型可能具有同厂商偏差。单语言方向、小样本、单次运行不支持
  通用能力排序或统计显著性结论。
- SHA-256 manifest 在任何付费请求前生成。查阅结果后不修改本版题目、答案或阈值；
  若发现答案争议，单独登记，修改须新版本，历史结果保留。
- 题目和答案存于 Git 忽略的 `benchmark_data/decision-qa-v1/`；原始响应存于
  `benchmark_results/decision-qa-v1-prompt2-20261009/`。不发布密封题面和原始输出。

## 必须包含的反误报案例

- `<em>` 六对变四对：省略中文不需要的两个泛指玩家的 you，连同纯显示标签一起省略。
- 重复姓名变量两次变一次：保留人物身份，并合并相同主语。
- 变量顺序变化但施事/受事关系不变。
- 无词典、无载具背景的 `Explorer → 探險者` 为正常译法；不强求模型猜中隐藏背景。
- 相同 Explorer 译法在另题明确给出载具背景及固定词典后才是术语违规。
- 明确不够的信息可选 insufficient；普通词的合理翻译不会仅因没有词典就变成信息不足。

## 请求与分类规则

每题独立请求，输入包含统一评审规则、原文、译文、语言方向、上下文、词典。禁止发送答案、理由、
来源、配对标记及题号。不向模型给出机械检查结论，避免其直接复述机械误报。

使用 OpenRouter `POST /api/alpha/decisions`。每题同时询问 7 个问题：

1. verdict：clean / issue / insufficient 的 choice。
2. 六个类别分别用 noul 返回错误存在的概率。

类别阈值在测试前固定为 0.5。保留各项概率、原始判定和分类；若 verdict=clean 却有
高于阈值的错误类别，不自动改写结果，单独统计矛盾。变量导致的角色/单位错误只计
variable；纯语气问题只计 tone，避免所有错误都泛化成 meaning 或 addition。

模型名单：

- perplexity/pplx-decider-v1.1-27b
- upstage/solar-decide-flash
- openai/gpt-6-luna-decisions
- liquid/d1
- upstage/solar-decide
- inception/mercury-decide
- cloudflare/clef
- typesafe/jev-1.13

每模型 56 次，合计 448 次。题目顺序固定随机种子，各题轮换模型顺序。
固定最多8个并发请求，避免单个慢请求阻塞整个试卷。无自动重试、无模型降级或替换。每次请求前后落盘；中断时无法确定是否完成的请求不自动重发。
认证/模型/协议等明确错误停止该模型，连续三次失败也停止该模型，其余模型继续。

## 指标与成本

- 全题三分类正确率：失败、未执行、弃答均不能当作正确答案。
- 有效响应三分类正确率：仅用于区别判断能力与接口可靠性，必须同时报告有效/计划数。
- 错误检出率、正常题误报率、错误直接放行数、可判题弃答数、信息不足题判断。
- 每类 precision / recall / F1，多标签完全命中率、正确/错误对照同时判对率。
- 总判断与分类矛盾数。
- 空响应、JSON 解析失败、schema 失败、HTTP 失败、网络失败、模型身份不符分开保存。
- HTTP 墙钟耗时 p50/p95 为8并发下的观测值，包含网络，不等于模型纯推理时间；没有与原完整 LLM 路由做
  同条件速度/质量对照，不能声称已证明替代性或提速倍数。
- 费用使用响应 `usage.cost`，标为 API 报告费用，不等于账单核对。缺失费用保持未知。
  预设 US$1 运行预算，每次调用预留 US$0.01，未知费用按预留消耗。它是客户端止损门槛，
  不是提供商保证的单请求硬上限。题面均很短；不发送大文件。

## 运行

在仓库根目录使用现有 Python 环境。默认仅验证文件并打印计划，不联网、不收费：

```powershell
.venv\Scripts\python.exe -m remis_aventine.decision_benchmark
```

执行全部八个模型（从进程环境或本地 `.env` 读取 `OPENROUTER_API_KEY`，不输出密钥）：

```powershell
.venv\Scripts\python.exe -m remis_aventine.decision_benchmark --execute
```

使用同一输出目录再次执行会跳过已有请求；已记录失败不自动重试。
更改模型、预算、题面、提示词、重复次数或超时须新输出目录。`--max-calls 8` 可只做首题探测，
之后去掉这个参数继续完整计划。诊断性的初跑只做一次；重复性测试应另建输出目录。

报告路径为 `benchmark_results/decision-qa-v1-prompt2-20261009/report.md`，完整统计为 `summary.json`，
逐题请求、原始响应、usage、耗时及失败证据在 `checkpoint.json`。

实现：`src/remis_aventine/decision_benchmark.py`。
与既有路由的接点：`structural_validation.py` 已将语法合法的变量数量差异送给
`structural_judges`；`structural_judge.py` 使用完整模型进行双裁判判断。
本试验先测单个候选，尚未证明可以直接替换生产双裁判或取消硬性检查。

## 官方接口参考

- [Decisions API](https://openrouter.ai/docs/api/api-reference/alphadecisions/submit-a-decisions-request)
- [Jev 接口概述](https://openrouter.ai/docs/guides/community/jev)

接口探测发现返回模型名多数为带日期的 canonical snapshot，而请求为短 ID。
已对照各模型公开 `/api/v1/models/{author}/{slug}/endpoints` 保存快照并建立精确映射。
首题的身份误拒绝只离线重解析原响应，保留初始状态记录，没有重新收费调用。

## 协议修正留痕

首批探测使用的类别问题引用了另一问题中的规则，可能受到提供商逐问题隔离处理影响。
正式协议将统一规则放在所有问题都可见的 state.review_policy 中，每个类别明确引用该共享字段。
题面、答案、阈值保持不变。这是公开记录的协议修正，不把两批结果拼成同一次考试。
正式协议为 decision-qa-v1-independent-questions，目录带 prompt2；先前不完整探测留在
benchmark_results/decision-qa-v1-20261009/，其已观察费用与中断未确定费用单独列出。
首批串行耗时也不与正式8并发结果混合。没有足够证据声称所有提供商实际隔离了问题，
这项修正是为消除跨问题指令依赖这一不必要的不确定性。

仅离线重建报告（不读取凭证、不发送请求）：

```powershell
.venv\Scripts\python.exe -m remis_aventine.decision_benchmark --report-only
```

可读试卷：benchmark_data/decision-qa-v1/exam-review.md。
正式逐题比较：benchmark_results/decision-qa-v1-prompt2-20261009/item-review.md。
