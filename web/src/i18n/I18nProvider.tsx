/* oxlint-disable react/only-export-components -- the locale registry, pure translator, provider, and hook form one public i18n module. */
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

export const LOCALES = [
  { code: 'en', label: 'English', shortLabel: 'EN', aliases: ['en'] },
  { code: 'zh-CN', label: '简体中文', shortLabel: '中', aliases: ['zh', 'zh-cn', 'zh-hans', 'zh-hans-cn'] },
] as const;

export type Locale = (typeof LOCALES)[number]['code'];

const en = {
  'nav.overview': 'Overview', 'nav.results': 'ZH–EN Results', 'nav.arena': '9×9 Arena', 'nav.methodology': 'Methodology', 'nav.changelog': 'Changelog', 'nav.language': 'Language',
  'a11y.theme': 'Toggle theme', 'a11y.github': 'GitHub Repository', 'a11y.closeManifest': 'Close recipe manifest',
  'search.placeholder': 'Search models', 'search.label': 'Search evaluated models', 'search.empty': 'No evaluated model found.',
  'common.published': 'Published', 'common.top9': 'Top 9', 'common.score': 'Score', 'common.minutes': '{value} min', 'common.notMeasured': 'Not measured',
  'hero.kicker': 'Aventine · AI-native translation benchmark', 'hero.titleBefore': 'Toward a world ', 'hero.titleEm': 'without language barriers', 'hero.period': '.',
  'hero.vision': 'Compare complete AI translation recipes for Simplified Chinese and English in both directions. Each recipe records the model and the settings used to prompt, validate, and repair translations.',
  'hero.explore': 'Explore the leaderboard', 'hero.download': 'Download the results',
  'benchmark.current': 'Current benchmark', 'benchmark.title': 'ZH–EN Core Results', 'benchmark.version': '60% soft preference · 40% hard reliability',
  'benchmark.softDefinition': 'Language quality judged by model reviewers: meaning, fluency, terminology, and style.',
  'benchmark.hardDefinition': 'Deterministic checks for format, placeholders, structure, and other non-negotiable requirements.',
  'benchmark.directions': 'Published directions', 'benchmark.contestants': 'Models evaluated', 'benchmark.lastUpdated': 'Last updated', 'benchmark.framework': 'Evaluation framework',
  'benchmark.updatedDate': '30 Aug 2026', 'benchmark.scope': 'ZH–EN · Published',
  'benchmark.judges': 'Judges:', 'benchmark.judgeNames': 'Luna + Gemini 3.7 Flash + DeepSeek V4 Flash · family exclusion on',
  'credo.hardTitle': 'Hard reliability is scored separately', 'credo.hardBody': 'Deterministic damage is scored under hard reliability. Repairable formatting is normalized; ambiguous placeholder or structural cases receive independent review. Confirmed hard failures do not enter soft judging, avoiding double penalties.',
  'credo.judgeTitle': 'Adaptive blind judging', 'credo.judgeBody': 'Each soft-quality case is independently reviewed by judges from different model families with opposite candidate order. Agreement counts toward the score; disagreement triggers additional review, and unresolved cases reduce coverage.',
  'credo.evidenceTitle': 'Results are contract-driven', 'credo.evidenceBody': 'The leaderboard reads a versioned, JSON Schema-bound public artifact exposing score policy, source commit, execution identity hashes, coverage, and unresolved counts. Sealed exam content and candidate outputs remain private by design.',
  'results.badge': 'PUBLISHED RESULTS', 'results.title': 'Chinese–English Translation Results',
  'results.description': 'Compare translation quality and reliability for Simplified Chinese → English and English → Simplified Chinese.',
  'results.unavailable': 'ZH–EN results are temporarily unavailable.',
  'arena.badge': 'ROUND-ROBIN TOURNAMENT', 'arena.title': '9×9 Head-to-Head Arena Matrix',
  'arena.description': 'Inspect every pairwise matchup across all 36 candidate pairs. Double-order swap consistency ensures robust, position-unbiased decisions.',
  'analysis.title': 'Published analysis · ZH–EN only',
  'highlight.score': 'ZH–EN Score', 'highlight.scoreSub': 'Published score · Higher is better',
  'highlight.throughput': 'End-to-end token throughput', 'highlight.throughputSub': 'Full benchmark recipe throughput · Higher is better', 'highlight.throughputDefinition': 'Total input and output tokens ÷ complete run elapsed time',
  'highlight.cost': 'Recipe Cost', 'highlight.costSub': 'Measured or estimated generation cost (USD) · Lower is better',
  'pareto.eyebrow': 'Efficiency frontier', 'pareto.title': 'Quality–efficiency Pareto frontier',
  'pareto.subtitle': 'Higher quality and lower resource use are better. Gold points define the current frontier.',
  'pareto.cost': 'Cost', 'pareto.elapsed': 'Elapsed time', 'pareto.tokens': 'Token load',
  'pareto.costAxis': 'Generation cost (USD)', 'pareto.elapsedAxis': 'Elapsed benchmark time (minutes)', 'pareto.tokensAxis': 'Observed total tokens',
  'pareto.scoreAxis': 'ZH–EN score', 'pareto.log': 'log scale',
  'pareto.inspect': 'Hover over points to inspect metrics, or click to open full recipe details.', 'pareto.current': 'Generation cost may be measured or estimated.',
  'pareto.open': 'Open recipe manifest.',
  'softhard.title': 'Soft preference vs Hard reliability', 'softhard.subtitle': 'Each point is an evaluated model. Models nearer the upper-right perform well on both language quality and deterministic checks.',
  'softhard.xAxis': 'Hard reliability (%)', 'softhard.yAxis': 'Soft preference (%)',
  'softhard.iso': 'equal final-score lines', 'softhard.isoFormula': 'Final score = 60% soft + 40% hard',
  'softhard.inspect': 'Hover over a point to compare its two score components. Click for full details.',
  'softhard.better': 'Better language quality ↑', 'softhard.reliable': 'More reliable →',
  'manifest.eyebrow': 'Published recipe details', 'manifest.back': 'Back to benchmark', 'manifest.zhEnScore': 'ZH–EN score', 'manifest.observedCost': 'Observed cost', 'manifest.estimatedCost': 'Estimated generation cost',
  'manifest.elapsed': 'Elapsed time', 'manifest.tokens': 'Total tokens', 'manifest.throughput': 'End-to-end token throughput', 'manifest.soft': 'Soft score', 'manifest.hard': 'Hard score',
  'manifest.verified': 'Provider-verified cost', 'manifest.verifiedCopy': '¥{amount} CNY, converted at {rate} CNY/USD on {date}. Source: provider dashboard.',
  'manifest.repro': 'Reproducibility', 'manifest.protocol': 'Protocol', 'manifest.source': 'Result source', 'manifest.identity': 'Execution identity', 'manifest.directions': 'Directions',
  'manifest.disclosure': 'This is the complete public manifest for the published result. Sealed exam content, prompts, and candidate outputs are intentionally excluded.',
  'leader.title': 'Published results · ZH–EN Core', 'leader.scope': 'Officially published scope: zh-CN→en and en→zh-CN.',
  'leader.policy': 'Scores combine 60% sparse soft preference and 40% hard reliability. Unresolved judgments reduce coverage; they are not counted as failures.',
  'leader.catalogPolicy': 'The catalog combines the original tournament and fixed-anchor rounds. Each row shows its scoring version and coverage. Use cross-version rankings as a rough comparison.',
  'leader.date': 'PUBLISHED · 2026-08-30', 'leader.completed': 'Directions completed', 'leader.resolved': 'Soft cases resolved', 'leader.current': 'Current leader', 'leader.coverage': '{value}% coverage',
  'leader.overall': 'ZH–EN Core', 'leader.zhEn': '中文 → English', 'leader.enZh': 'English → 中文',
  'focused.title': 'GPT-6 Luna · focused ZH–EN scores (25 Sep 2026)',
  'focused.scope': 'Hard and structural checks from {prompts} matching prompts and {entries} translation entries. These scores use resolved cases only and are separate from the 17-model 60/40 leaderboard; no overall rank is assigned.',
  'focused.resolved': '{points}/{resolved} resolved checks passed · {total} entries',
  'focused.baseline': 'GPT-5.6 Luna on the same focused check: {score}%',
  'focused.pairwise': 'Sampled soft cases vs GPT-5.6: {wins} wins · {losses} losses · {unresolved} unresolved',
  'focused.coverage': 'Independent review resolved {soft}/{softTotal} sampled soft cases and {structural}/{structuralTotal} candidate-specific structural cases. Unresolved cases are excluded from the score denominator.',
  'table.recipe': 'Recipe', 'table.score': 'Score', 'table.soft': 'Soft preference', 'table.hard': 'Hard reliability', 'table.coverage': 'Coverage',
  'table.cost': 'Generation cost', 'table.elapsed': 'Elapsed', 'table.tokens': 'Tokens', 'table.softShort': 'soft', 'table.hardShort': 'hard',
  'table.estimated': 'estimated', 'table.verified': 'verified', 'table.providerVerified': 'provider verified', 'table.notRankable': 'Not rankable', 'table.costUpperBound': 'Generation cost upper bound',
  'leader.protocol': 'Protocol:', 'leader.source': 'Source:', 'leader.judgeCost': 'Judge cost:', 'leader.download': 'Download published result JSON ↗',
  'footer.status': 'ZH–EN · PUBLISHED', 'footer.about': 'A reproducible evaluation ground for translation recipes, born from {remis}. Evaluating complete translation pipelines, not isolated model names.',
  'footer.schema': 'JSON Schema Bound', 'footer.principles': 'The 4 Hard Principles',
  'footer.p1': '1. Hard validators have veto power', 'footer.p2': '2. Judge evaluates soft quality', 'footer.p3': '3. Output is structured data', 'footer.p4': '4. External datasets stay external',
  'footer.quick': 'Quick Links', 'footer.overview': '🏆 Overview', 'footer.results': '🌐 Chinese–English results', 'footer.json': '📦 Published result JSON',
  'footer.ecosystem': 'Ecosystem & Code', 'footer.repo': 'GitHub Repository', 'footer.issue': 'Issue #6: 18-Lang Frontier Benchmark', 'footer.contracts': 'JSON Schema Contracts', 'footer.reference': 'Aesthetics Reference: Artificial Analysis',
  'footer.copyright': '© 2026 Aventine Project. Released under AGPL-3.0 License. All evaluation artifacts are cryptographic SHA-256 bound.', 'footer.source': 'Published result source:',
} as const;

type TranslationKey = keyof typeof en;
const zh: Record<TranslationKey, string> = {
  'nav.overview': '概览', 'nav.results': '中英结果', 'nav.arena': '9×9 对战矩阵', 'nav.methodology': '方法论', 'nav.changelog': '更新日志', 'nav.language': '语言',
  'a11y.theme': '切换明暗主题', 'a11y.github': 'GitHub 代码仓库', 'a11y.closeManifest': '关闭翻译配方清单',
  'search.placeholder': '搜索模型', 'search.label': '搜索已评测模型', 'search.empty': '没有找到已评测模型。',
  'common.published': '已发布', 'common.top9': '前 9 名', 'common.score': '得分', 'common.minutes': '{value} 分钟', 'common.notMeasured': '未测量',
  'hero.kicker': 'Aventine · AI 原生翻译基准', 'hero.titleBefore': '迈向一个', 'hero.titleEm': '没有语言壁垒的世界', 'hero.period': '。',
  'hero.vision': '比较简体中文与英语双向翻译的完整 AI 翻译配方。每个配方记录实际使用的模型与提示、校验及修复设置。',
  'hero.explore': '查看排行榜', 'hero.download': '下载结果',
  'benchmark.current': '当前基准', 'benchmark.title': '中英核心结果', 'benchmark.version': '60% 软偏好 · 40% 硬可靠性',
  'benchmark.softDefinition': '由评审模型判断译文的含义、流畅度、术语与风格等语言质量。',
  'benchmark.hardDefinition': '通过确定性规则检查格式、占位符、结构以及其他不可妥协的要求。',
  'benchmark.directions': '已发布语言方向', 'benchmark.contestants': '已评测模型', 'benchmark.lastUpdated': '最后更新时间', 'benchmark.framework': '测评框架',
  'benchmark.updatedDate': '2026-08-30', 'benchmark.scope': '中英 · 已发布',
  'benchmark.judges': '评审模型：', 'benchmark.judgeNames': 'Luna + Gemini 3.7 Flash + DeepSeek V4 Flash · 已启用模型家族排除',
  'credo.hardTitle': '硬可靠性独立计分', 'credo.hardBody': '确定性损坏单独计入硬可靠性。可修复的格式问题先规范化；结构与占位符歧义进入独立复核。明确硬失败不再进入软评审，避免重复扣分。',
  'credo.judgeTitle': '自适应盲评', 'credo.judgeBody': '每个软评测案例由不同模型家族的评审以相反候选顺序独立裁决。意见一致才计分；分歧进入补裁，仍不一致则记为未决并降低覆盖率。',
  'credo.evidenceTitle': '结果由公开契约驱动', 'credo.evidenceBody': '排行榜直接读取受 JSON Schema 约束的版本化结果产物，公开评分策略、来源提交、执行身份哈希、覆盖率与未决数；密封试题和候选输出按设计不公开。',
  'results.badge': '已发布结果', 'results.title': '中英双向翻译评测',
  'results.description': '比较简体中文→英语和英语→简体中文两个方向的翻译质量与可靠性。',
  'results.unavailable': '中英结果暂时无法加载。',
  'arena.badge': '循环赛', 'arena.title': '9×9 两两对战矩阵',
  'arena.description': '检查全部 36 个候选配对的每一场对决。双顺序换位裁决保证位置无偏、结果稳健。',
  'analysis.title': '已发布分析 · 仅中英方向',
  'highlight.score': '中英综合得分', 'highlight.scoreSub': '已发布得分 · 越高越好',
  'highlight.throughput': '端到端 Token 吞吐', 'highlight.throughputSub': '完整 benchmark recipe 的处理吞吐 · 越高越好', 'highlight.throughputDefinition': '总输入与输出 Token ÷ 完整运行耗时',
  'highlight.cost': '翻译配方成本', 'highlight.costSub': '实测或估算生成成本（美元）· 越低越好',
  'pareto.eyebrow': '效率前沿', 'pareto.title': '质量—效率帕累托前沿',
  'pareto.subtitle': '质量越高、资源消耗越低越好；金色点构成当前前沿。',
  'pareto.cost': '成本', 'pareto.elapsed': '耗时', 'pareto.tokens': 'Token 用量',
  'pareto.costAxis': '翻译配方成本（美元）', 'pareto.elapsedAxis': '基准测试耗时（分钟）', 'pareto.tokensAxis': '实测 Token 总量',
  'pareto.scoreAxis': '中英得分', 'pareto.log': '对数刻度',
  'pareto.inspect': '悬停在点位上查看指标，或点击打开完整的翻译配方详情。', 'pareto.current': '生成费用包含实测值和估算值。',
  'pareto.open': '打开翻译配方清单。',
  'softhard.title': '软偏好 × 硬可靠性', 'softhard.subtitle': '每个点代表一个已评测模型。越靠近右上角，说明语言质量和确定性校验表现越均衡。',
  'softhard.xAxis': '硬可靠性（%）', 'softhard.yAxis': '软偏好（%）',
  'softhard.iso': '相同总分线', 'softhard.isoFormula': '总分 = 60% 软偏好 + 40% 硬可靠性',
  'softhard.inspect': '悬停在点位上比较两项得分；点击可查看完整详情。',
  'softhard.better': '语言质量更好 ↑', 'softhard.reliable': '可靠性更高 →',
  'manifest.eyebrow': '已发布翻译配方详情', 'manifest.back': '返回基准结果', 'manifest.zhEnScore': '中英得分', 'manifest.observedCost': '实测成本', 'manifest.estimatedCost': '估算生成费用',
  'manifest.elapsed': '总耗时', 'manifest.tokens': 'Token 总量', 'manifest.throughput': '端到端 Token 吞吐', 'manifest.soft': '软偏好得分', 'manifest.hard': '硬可靠性得分',
  'manifest.verified': '厂商后台核验成本', 'manifest.verifiedCopy': '¥{amount} CNY，按 {rate} CNY/USD 于 {date} 换算。来源：厂商后台。',
  'manifest.repro': '可复现信息', 'manifest.protocol': '评测协议', 'manifest.source': '结果来源', 'manifest.identity': '执行身份哈希', 'manifest.directions': '翻译方向',
  'manifest.disclosure': '这里展示已发布结果的完整公开清单。密封试题、提示词和候选输出按设计不对外公开。',
  'leader.title': '已发布结果 · 中英核心', 'leader.scope': '正式发布范围：zh-CN→en 与 en→zh-CN。',
  'leader.policy': '总分由 60% 稀疏软偏好和 40% 硬可靠性组成。未决评审会降低覆盖率，但不会被视为失败。',
  'leader.catalogPolicy': '榜单汇集原始循环赛和固定锚点增量成绩。每行均标明评分版本与覆盖率。跨版本排序仅供参考。',
  'leader.date': '已发布 · 2026-08-30', 'leader.completed': '已完成方向', 'leader.resolved': '已判定软评测', 'leader.current': '当前第一名', 'leader.coverage': '覆盖率 {value}%',
  'leader.overall': '中英综合', 'leader.zhEn': '中文 → English', 'leader.enZh': 'English → 中文',
  'focused.title': 'GPT-6 Luna · 中英定向评测分数（2026-09-25）',
  'focused.scope': '复用 {prompts} 个完全相同的提示词，覆盖 {entries} 个译文条目。下列硬性与结构检查分数只统计已裁定项，与现有 17 模型的 60/40 总榜分开，不赋予综合名次。',
  'focused.resolved': '已裁定检查通过 {points}/{resolved} · 共 {total} 条',
  'focused.baseline': 'GPT-5.6 Luna 同口径分数：{score}%',
  'focused.pairwise': '对旧版的软性抽样：胜 {wins} · 负 {losses} · 未裁定 {unresolved}',
  'focused.coverage': '独立复核已裁定软性抽样 {soft}/{softTotal} 项、候选专属结构争议 {structural}/{structuralTotal} 项。未裁定项不计入分数分母。',
  'table.recipe': '翻译配方', 'table.score': '得分', 'table.soft': '软偏好', 'table.hard': '硬可靠性', 'table.coverage': '覆盖率',
  'table.cost': '生成费用', 'table.elapsed': '耗时', 'table.tokens': 'Token 数', 'table.softShort': '软评测', 'table.hardShort': '硬评测',
  'table.estimated': '估算', 'table.verified': '已核验', 'table.providerVerified': '厂商已核验', 'table.notRankable': '不参与成本排名', 'table.costUpperBound': '生成费用上界',
  'leader.protocol': '评测协议：', 'leader.source': '来源提交：', 'leader.judgeCost': '评审成本：', 'leader.download': '下载已发布结果 JSON ↗',
  'footer.status': '中英 · 已发布', 'footer.about': '源自 {remis}、面向完整翻译配方的可复现评测场。我们评测完整翻译流水线，而不是孤立的模型名称。',
  'footer.schema': 'JSON Schema 约束', 'footer.principles': '四项硬原则',
  'footer.p1': '1. 硬校验器拥有否决权', 'footer.p2': '2. 评审模型只评价软质量', 'footer.p3': '3. 输出必须是结构化数据', 'footer.p4': '4. 外部数据集始终保持外部引用',
  'footer.quick': '快捷入口', 'footer.overview': '🏆 概览', 'footer.results': '🌐 中英双向结果', 'footer.json': '📦 已发布结果 JSON',
  'footer.ecosystem': '生态与代码', 'footer.repo': 'GitHub 代码仓库', 'footer.issue': 'Issue #6：18 语言方向前沿基准', 'footer.contracts': 'JSON Schema 契约', 'footer.reference': '视觉参考：Artificial Analysis',
  'footer.copyright': '© 2026 Aventine Project。基于 AGPL-3.0 许可证发布。所有评测产物均通过 SHA-256 加密哈希绑定。', 'footer.source': '已发布结果来源：',
};

export function normalizeLocale(value: string | null | undefined): Locale | null {
  if (!value) return null;
  const normalized = value.toLowerCase();
  const match = LOCALES.find((locale) => locale.aliases.some((alias) => normalized === alias || normalized.startsWith(`${alias}-`)));
  if (match) return match.code;
  return null;
}

function initialLocale(): Locale {
  if (typeof window === 'undefined') return 'en';
  const fromUrl = normalizeLocale(new URLSearchParams(window.location.search).get('lang'));
  let fromStorage: Locale | null = null;
  try { fromStorage = normalizeLocale(window.localStorage.getItem('aventine-locale')); }
  catch { /* Private browsing may disable storage. */ }
  const fromBrowser = navigator.languages.map(normalizeLocale).find(Boolean) ?? normalizeLocale(navigator.language);
  return fromUrl ?? fromStorage ?? fromBrowser ?? 'en';
}

export function translate(locale: Locale, key: TranslationKey, values: Record<string, string | number> = {}): string {
  const dictionaries: Record<Locale, Partial<Record<TranslationKey, string>>> = { en, 'zh-CN': zh };
  const template = dictionaries[locale][key] ?? en[key];
  return Object.entries(values).reduce((result, [name, value]) => result.replaceAll(`{${name}}`, String(value)), template);
}

interface I18nValue { locale: Locale; setLocale: (locale: Locale) => void; t: (key: TranslationKey, values?: Record<string, string | number>) => string; }
const I18nContext = createContext<I18nValue | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>(initialLocale);
  useEffect(() => {
    document.documentElement.lang = locale;
    try { window.localStorage.setItem('aventine-locale', locale); }
    catch { /* The URL still carries the active language. */ }
    const url = new URL(window.location.href);
    url.searchParams.set('lang', locale);
    window.history.replaceState({}, '', url);
  }, [locale]);
  const value = useMemo<I18nValue>(() => ({ locale, setLocale, t: (key, values) => translate(locale, key, values) }), [locale]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  const context = useContext(I18nContext);
  if (!context) throw new Error('useI18n must be used inside I18nProvider');
  return context;
}
