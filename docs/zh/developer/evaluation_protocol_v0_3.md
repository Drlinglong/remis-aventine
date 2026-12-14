# Aventine v0.3 多语言执行与裁判协议

## 固定拓扑

v0.3 使用 18 个方向：中英互译 2 个，中文或英文到日、韩、德、俄、法、西、巴葡、土耳其语
各 8 个。不做小语种之间互译。综合智力是 18 个方向的等权平均；缺失方向使结果不完整，绝不把
剩余方向重新归一化。

东亚分数先分别计算中文源与英文源到日/韩的平均，再合并两个源语言组；欧陆分数同理，目标为
德/俄/法/西/巴葡/土。单语言能力是中文和英文到该语言的平均。中英互译、Hard Format 与 Soft
Preference 独立报告。

## 参赛 recipe 执行

`exam_execution.py` 把私密冻结卷展开为内容寻址的 job plan：

- 默认两次 repeat；
- 一个 execution pack 对应一次参赛模型调用；
- plan、exam 和每个 checkpoint 都有 SHA-256 身份；
- 每次响应后原子保存，恢复时不会重复已经付费的调用；
- 调用前以 reserve cost 做保守预算闸门，调用后记录 observed provider cost；
- 完整考卷内容不进入公共仓库，公共层只拥有中立调度协议。

## Hard Format 路由

`structural_validation.py` 不再把“token 数量不同”直接等同于翻译失败：

1. `raw_contract_pass` 记录模型是否一次遵守响应契约；
2. `normalization_operations` 记录 Remis parser/护栏做过什么；
3. `final_contract_pass` 记录 recipe 最终交付是否可用；
4. 未闭合标签、非法概念语法等确定性损坏直接 hard fail；
5. 最终语法合法、但变量出现次数变化的结果交给两名独立结构裁判；
6. 两名结构裁判同意“符合目标语言行文”才通过，同意“变量丢失/新增”才失败，分歧则 unresolved；
7. 引号混用、反斜杠加弯引号等只产生 punctuation warning。

这意味着 parser 修好 `[[ *QT*]]` 属于完整 recipe 的成功交付，同时保留模型原始 contract
violation，不会把两件事混成一个 Hard Reliability 数字。

## 自适应双裁判

软偏好裁判先忽略格式缺陷，分别判断两份译文的语言内容是否需要实质性重译。核心内容未译、
大段虚构或漏译、颠倒事件前提或玩家选项、语句无法理解等都可能达到这一门槛。普通润色、
局部瑕疵或文风偏好本身不足以判为不可用。两份都需要重译时，即使其中一份稍好也判
`neither`，并分别列出决定性错误。只有一份达标时选该份。两份均达标且没有实质优劣时判
`tie`。证据不足用 `uncertain`。双审确认的 `neither` 双方软分各得 0，`tie` 各得 0.5，
两者均计入已决覆盖率，不改变硬格式分。

`dual_judge.py` 使用固定 seed 决定初始顺序：一名裁判看 A/B，另一名看 B/A。两者映射回真实候选
后一致即 resolved；不一致时，两名裁判各补看缺失顺序。另固定抽取每个分层中 20% 的样本，无条件
做完整四裁审计。

有双顺序证据时，每位裁判必须自身 position-consistent，且两名裁判仍须一致；否则结果是
unresolved，只降低 coverage。报告必须包括 resolved coverage、unresolved、position consistency、
observed cost 和 cost per resolved decision。两个裁判必须来自不同模型家族，而且任一参赛候选的
模型家族都被禁止自判。

Gemini 3.7 Flash high 已通过资格测试，但其历史术语细错召回不足，因此默认只能与非 Google、召回
侧更强的裁判组成异构面板；Gemini/Google recipe 参赛时，Google 家族整组退出。

## 聚合边界

`multilingual_scoring.py` 只聚合已经 resolved 的方向证据，并让 coverage 与质量分开。网站的质量—
金钱、质量—速度和质量—token 散点图必须使用 observed telemetry；未知本地成本不得伪装成 `$0`，
unresolved 也不得伪装成参赛模型失败。

## 正式执行闸门

参赛 checkpoint 除 exam/plan 哈希外，还必须绑定 `execution_identity`：provider、请求模型、模型家族、
推理档、最大输出、Remis/Aventine commit 与私密 runner 哈希。任何一项变化都禁止续跑旧断点，避免
同一结果文件混入两个 recipe。

`v03_tournament.py` 对齐两份完整参赛结果并生成三条互斥路径：确定性 hard fail 直接形成 hard
decision；结构可疑项进入结构双裁判；其余进入盲化 soft pairwise。hard fail 不再进入软裁判，避免
同一故障重复扣分。候选模型身份只保留在 artifact 元数据中，不进入 model-visible `input`。

双裁判执行器现可直接包装现有 schema-bound judge，并正确交换新版 `input.candidate_a/b`。正式面板
必须通过 family exclusion：默认可用 Gemini 3.7 Flash high + OpenRouter DeepSeek；Google recipe
参赛时改用 DeepSeek + Grok。所有远程裁判仍是一逻辑结果一次 HTTP attempt、逐次原子 checkpoint、
预算前置拦截，不做隐式付费重试。

## v0.3 聚合与网站合同

`v03_aggregate.py` 只接受内容哈希一致的参赛 run、pairwise pack、双裁判 checkpoint 和结构裁决。
每个方向先计算 Soft Preference 与 Hard Format，再按冻结公式合成：

`direction score = 60% × soft preference + 40% × hard format`

综合智力是 18 个 direction score 的等权平均。中英核心、东亚、欧陆、单目标语言、Hard Format 和
Soft Preference 同时独立输出；任何缺失方向、结构裁判分歧或双裁判 unresolved 都降低 coverage，
不会被当成模型失败，也不会对剩余证据重新归一化。

生成的 `v03-leaderboard.schema.json` artifact 同时携带 observed cost、elapsed time、总 token、reasoning
token、吞吐、raw contract 与 normalization 比例。网站由固定路径
`data/v03-leaderboard.json` 读取；没有正式 artifact 时必须显示“尚未发布”，不得用手填估算伪装成
v0.3 排名。命令行入口为：

```powershell
aventine build-v03-leaderboard manifest.json v03-leaderboard.json --json
```

双裁判 plan 现在还绑定完整 candidate evidence SHA-256；候选文本改变后，旧裁判 checkpoint 无法续跑。

结构复核由 `structural_judge.py` 执行：它只展开路由为 `structural_judges` 的候选，并把 judge prompt
限制为一个问题——受保护变量次数变化究竟是合法的目标语言语法重组，还是丢失、重复、重指派或新增
运行时值。两位独立家族裁判各进行一次无重试调用；同意 `acceptable` 才恢复 hard pass，同意
`lost_or_added` 才 hard fail，分歧或 uncertain 均保持 unresolved。plan 与 checkpoint 同样绑定完整
candidate evidence hash、裁判家族和美元预算。

`tests/test_v03_end_to_end.py` 以完整 18 方向、两次 repeat 的合成 artifact 覆盖全链路：36 个参赛
occurrence 经 hard/structural/soft 三路分流，结构双裁判、自适应软双裁判与 20% 分层审计执行后，
最终生成 status=complete 的网站 aggregate。该测试专门防止单遍 smoke 无法发现的 repeat identity、
candidate orientation、resolution handoff 与方向 completeness 回归。

## Campaign 预算预检

`estimate-v03-campaign` 在任何付费请求前分别估算参赛、软双裁判与结构双裁判调用。默认单位成本来自
当前 smoke 的量级假设，artifact 会明确标记 `caller-supplied-reserve-not-provider-quote`；调用者可用
实际 provider telemetry 覆盖，不能把它宣传成官方报价。

```powershell
aventine estimate-v03-campaign --contestants 4 --topology full-round-robin --json
```

以 598 个可裁 occurrence、20% 四裁审计、10% 分歧补裁、2% 结构复核、参赛调用 `$0.0065`、裁判
调用 `$0.0025` 为假设：2 名参赛者预期约 `$8.76`；4 名完整 round-robin 预期约 `$32.84`、最坏
约 `$57.46`；9 名完整 round-robin 约 `$160.07`。因此首轮建议 4 名代表 recipe、总硬上限
`$40–45`；若触顶则保留 incomplete/coverage，而不是越权继续消费。稳定基线后的新选手应使用版本化
anchor topology，避免全量 round-robin 的二次方增长；anchor 分数合同未冻结前，不把两种 topology
混成同一排行榜。
