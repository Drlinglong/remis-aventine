import { ArrowDownToLine, ArrowRight, ArrowUpRight } from 'lucide-react';
import { pageHref } from '../data/navigation';
import { NOVEMBER_REPORT, NOVEMBER_SCORE_VERSION, OPENAI_COST_METHOD, publishedVersions, zhEnSource } from '../data/zhEnSource';
import { useI18n } from '../i18n/I18nProvider';
import type { ZhEnPreviewArtifact } from '../types/zhEnPreview';
import './evidence.css';

const repository = 'https://github.com/Drlinglong/remis-aventine';
const docs = repository + '/blob/main/docs';
const scoringGuide = docs + '/zh/developer/benchmark_scoring_quick_reference.md';
const protocol = docs + '/zh/developer/evaluation_protocol_v0_3.md';
const fixedAnchorReport = docs + '/zh-en-fixed-anchor-panel-20260925.md';
const base = import.meta.env.BASE_URL;

const releases: Record<ZhEnPreviewArtifact['score_version'], { en: string; zh: string; report: string }> = {
  'v0.3-zh-en-60soft-40hard': {
    en: 'Original tournament',
    zh: '原始配对赛',
    report: repository + '/blob/main/examples/v03/README.md#已发布的中英结果切片',
  },
  'v0.3-zh-en-anchors-20260925-v1': {
    en: 'Fixed-anchor launch',
    zh: '首轮固定锚点',
    report: fixedAnchorReport,
  },
  'v0.3-zh-en-anchors-local-20261001-v1': {
    en: 'Local recipes',
    zh: '本地翻译配方',
    report: docs + '/local-model-evaluation-2026-10-01.md',
  },
  'v0.3-zh-en-anchors-20261009-v1': {
    en: 'October fixed anchors',
    zh: '10 月固定锚点',
    report: docs + '/zh-en-fixed-anchor-panel-20261009.md',
  },
  [NOVEMBER_SCORE_VERSION]: {
    en: 'November fixed anchors',
    zh: '11 月固定锚点',
    report: NOVEMBER_REPORT,
  },
};

export function MethodologyView({ sources }: { sources: ZhEnPreviewArtifact[] }) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const number = new Intl.NumberFormat(locale);
  const percent = new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 1 });
  const usd = new Intl.NumberFormat(locale, { style: 'currency', currency: 'USD', currencyDisplay: 'code', minimumFractionDigits: 4 });
  const expectedSources = publishedVersions.length;
  const sections = [
    ['scoring', zh ? '计分' : 'Scoring'],
    ['experiment', zh ? '样本与裁判' : 'Samples & judges'],
    ['sources', zh ? '发布记录' : 'Releases'],
    ['limits', zh ? '适用范围' : 'Limitations'],
  ];

  return (
    <article className="evidence-page evidence-method">
      <header className="evidence-page-intro">
        <div>
          <h1>{zh ? '评测方法与数据' : 'Methodology & data'}</h1>
          <p>{zh
            ? 'Aventine 评测游戏本地化的完整翻译配方，包括模型、提示词、术语表、解码和校验设置。'
            : 'Aventine evaluates complete game localization recipes, including the model, prompts, glossary, decoding, and validation settings.'}</p>
        </div>
        <dl className="evidence-scope">
          <div>
            <dt>{zh ? '公开语言方向' : 'Published directions'}</dt>
            <dd>{zh ? '简体中文 ↔ 英语' : 'Simplified Chinese ↔ English'}</dd>
          </div>
          <div>
            <dt>{zh ? '公开范围' : 'Benchmark scope'}</dt>
            <dd>{zh ? 'v0.3 计划中的 2 / 18 个方向' : '2 of 18 directions planned for v0.3'}</dd>
          </div>
        </dl>
      </header>

      <nav className="evidence-nav" aria-label={zh ? '本页目录' : 'On this page'}>
        {sections.map(([id, label]) => <a key={id} href={'#' + id}>{label}</a>)}
        <a className="evidence-nav-end" href={pageHref('analysis', locale)}>{zh ? '数据分析' : 'Analysis'} <ArrowRight size={15} aria-hidden="true" /></a>
      </nav>

      <section className="evidence-section" id="scoring">
        <div className="evidence-section-head">
          <h2>{zh ? '综合分从何而来' : 'How scores are built'}</h2>
          <p>{zh ? '中英综合分是两个方向的等权平均。每个方向都使用下列权重，满分 100。' : 'The bilingual score averages the two directions equally. Each direction is scored out of 100 with the weights below.'}</p>
        </div>
        <div className="evidence-score-weights">
          <div>
            <span>60%</span>
            <h3>{zh ? '软偏好' : 'Soft preference'}</h3>
            <p>{zh
              ? '裁判匿名比较两份译文的语义、术语、风格和自然度。胜得 1 分，平局得 0.5 分，负或两者均不合格得 0 分。得分为已裁决案例的平均分乘 100。'
              : 'Judges compare anonymized translations for meaning, terminology, style, and fluency. A win earns 1 point, a tie 0.5, and a loss or neither 0. The score scales the average across resolved cases to 100.'}</p>
          </div>
          <div>
            <span>40%</span>
            <h3>{zh ? '硬可靠性' : 'Hard reliability'}</h3>
            <p>{zh
              ? '统计已裁决条目通过执行、结构、格式和占位符要求的比例。明确的硬性失败计入分母，并排除在软偏好对比之外。'
              : 'Measures the share of resolved entries that met execution, structure, format, and placeholder requirements. Deterministic failures count in the denominator and are ineligible for soft comparisons.'}</p>
          </div>
        </div>
        <p className="evidence-note">{zh
          ? '覆盖率为已裁决数 ÷ 总数，软偏好和硬可靠性各自报告。未决项降低覆盖率。'
          : 'Coverage is resolved cases divided by total cases, reported separately for soft preference and hard reliability. Unresolved cases lower coverage.'}</p>
      </section>

      <section className="evidence-section" id="experiment">
        <div className="evidence-section-head">
          <h2>{zh ? '样本与裁判' : 'Samples & judges'}</h2>
          <p>{zh
            ? '每套配方使用同一份冻结试卷，双向各运行两次。44 次计划生成调用覆盖 76 个预期译文条目，中译英 36 个，英译中 40 个。'
            : 'Every recipe uses the same frozen exam with two runs per direction. The 44 scheduled generation calls cover 76 expected translation entries, 36 Chinese-to-English and 40 English-to-Chinese.'}</p>
        </div>
        <div className="evidence-split">
          <div>
            <h3>{zh ? '8 月原始评测' : 'The original August tournament'}</h3>
            <p>{zh
              ? '软偏好评测按平衡赛程配对。发布文件对每个配对案例只计一次，双方档案分别保留自己的对比记录。'
              : 'Recipes meet on a balanced schedule for soft preference comparisons. The release counts each paired case once, and each contestant keeps its side of the comparison in its profile.'}</p>
            <a href={pageHref('leaderboard', locale, true)}>{zh ? '查看原始榜单' : 'View original standings'} <ArrowRight size={14} aria-hidden="true" /></a>
          </div>
          <div>
            <h3>{zh ? '固定锚点增量评测' : 'Fixed-anchor rounds'}</h3>
            <p>{zh
              ? '每套配方与 Qwen 3.8 Max、Muse Spark 1.2、Solar Pro 4 的冻结译文对比。每方向每个锚点最多抽取 10 个合格案例，每套配方最多 60 个。裁判匿名双审，20% 案例换序复核，两张有效同票才能裁定。'
              : 'Each recipe is compared with frozen translations from Qwen 3.8 Max, Muse Spark 1.2, and Solar Pro 4. Up to 10 eligible cases per anchor and direction give a maximum of 60 per recipe. Two judges compare anonymous outputs, 20% of cases receive swap audits, and resolution requires two matching valid votes.'}</p>
            <a href={fixedAnchorReport}>{zh ? '查看锚点与裁判协议' : 'Read the anchor and judging protocol'} <ArrowUpRight size={14} aria-hidden="true" /></a>
          </div>
        </div>
      </section>

      <section className="evidence-section" id="sources">
        <div className="evidence-section-head">
          <h2>{zh ? '公开发布记录' : 'Published releases'}</h2>
          <p>{zh
            ? '各批次的 JSON 保留原始评分、覆盖率、使用量和来源提交。9 月包括两项原配方的锚点复核，综合榜沿用这些配方的原始成绩。'
            : 'Each JSON file retains its published scores, coverage, telemetry, and source commit. September includes two anchor rechecks whose original scores remain in the combined leaderboard.'}</p>
        </div>
        {sources.length < expectedSources && <p className="evidence-note" role="status">
          {zh ? '本页已载入 ' + sources.length + ' / ' + expectedSources + ' 份结果文件。' : sources.length + ' of ' + expectedSources + ' result files available on this page.'}
          {' '}<a href={repository + '/tree/main/web/public/data'}>{zh ? '仓库中的源文件' : 'Source files in the repository'} <ArrowUpRight size={13} aria-hidden="true" /></a>
        </p>}
        {sources.length > 0 && <ol className="evidence-releases">
          {sources.map((source) => {
            const { filename, date } = zhEnSource(source);
            const release = releases[source.score_version];
            const unresolvedCost = source.judge_cost_missing_calls ?? 0;
            const coverage = source.soft_case_count ? percent.format(source.soft_resolved_count / source.soft_case_count) : '—';
            const label = zh ? release.zh : release.en;
            return (
              <li key={source.score_version}>
                <div className="evidence-release-title">
                  <time dateTime={date}>{date}</time>
                  <h3>{label}</h3>
                  <code>{source.score_version}</code>
                  <code title={source.source_commit}>{zh ? '提交 ' : 'Commit '}{source.source_commit.slice(0, 12)}</code>
                </div>
                <dl className="evidence-release-metrics">
                  <div>
                    <dt>{zh ? '批次配方' : 'Recipes'}</dt>
                    <dd>{number.format(source.contestant_count)}</dd>
                  </div>
                  <div>
                    <dt>{zh ? '软评测已决 / 总数' : 'Soft cases resolved / total'}</dt>
                    <dd>{number.format(source.soft_resolved_count)} / {number.format(source.soft_case_count)} <small>({coverage})</small></dd>
                  </div>
                  <div>
                    <dt>{zh ? '已记录裁判费用' : 'Recorded judging cost'}</dt>
                    <dd>{unresolvedCost > 0 && '≥ '}{usd.format(source.judge_cost_usd)}</dd>
                    {unresolvedCost > 0 && <dd className="evidence-cost-note">{zh ? unresolvedCost + ' 次调用的费用待核实' : unresolvedCost + ' calls with unverified cost'}</dd>}
                  </div>
                </dl>
                <div className="evidence-release-links">
                  <a href={base + 'data/' + filename} download={filename} aria-label={label + (zh ? '结果 JSON 下载' : ' result JSON download')}>JSON <ArrowDownToLine size={14} aria-hidden="true" /></a>
                  <a href={release.report} aria-label={label + (zh ? '说明' : ' report')}>{zh ? '说明' : 'Notes'} <ArrowUpRight size={14} aria-hidden="true" /></a>
                </div>
              </li>
            );
          })}
        </ol>}
        <p className="evidence-note">{zh
          ? '裁判费用以美元列出，独立于榜单上的生成费用。11 月发布 JSON 的裁判金额仅计正式裁决，预检费用另见本轮说明。'
          : 'Judging costs are shown in USD, separate from leaderboard generation costs. November’s published JSON includes formal judging. Its report also lists preflight costs.'}</p>
      </section>

      <section className="evidence-section" id="limits">
        <div className="evidence-section-head">
          <h2>{zh ? '适用范围与局限' : 'Limitations'}</h2>
        </div>
        <div className="evidence-split">
          <div>
            <h3>{zh ? '横向比较' : 'Comparing scores'}</h3>
            <p>{zh
              ? '8 月赛程与后续锚点评测使用不同对手和裁判配置，分数尺度尚未统一。固定锚点按已裁决案例合并计分，覆盖率差异会改变各锚点的实际权重。'
              : 'The August tournament and later anchor rounds use different opponents and judging setups. Cross-version rankings are exploratory. Fixed-anchor scores pool resolved cases, so differing coverage changes the effective weight of each anchor.'}</p>
            <p>{zh
              ? '公开文件只提供聚合结果，没有置信区间或显著性检验。分数接近时，请一并查看评分版本、覆盖率和样本量。'
              : 'The releases provide aggregate results. Confidence intervals and significance tests are unpublished. Read small score gaps alongside the version, coverage, and sample size.'}</p>
          </div>
          <div>
            <h3>{zh ? '公开证据与费用' : 'Evidence and costs'}</h3>
            <p>{zh
              ? '试题、提示词、候选译文、原始收据及裁判理由留在私有语料库。公开文件提供配方标识、执行哈希和来源提交。'
              : 'The sealed exam, prompts, translations, raw receipts, and judge rationales stay in the private corpus. The public files identify recipes, execution hashes, and source commits.'}</p>
            <p>{zh
              ? '生成费用区分账单观测和按 token 估算。两套本地配方未测硬件与电力费用，不参加成本排名。'
              : 'Generation costs distinguish observed billing from token-based estimates. Hardware and electricity costs for the two local recipes are unmeasured, so they are excluded from cost rankings.'}</p>
            <a href={OPENAI_COST_METHOD}>{zh ? 'OpenAI 生成费用估算' : 'OpenAI generation cost estimates'} <ArrowUpRight size={14} aria-hidden="true" /></a>
          </div>
        </div>
        <ul className="evidence-references">
          <li><a href={repository + '/blob/main/src/remis_aventine/schemas/v03-zh-en-public-result.schema.json'}>{zh ? '结果 JSON Schema' : 'Result JSON Schema'} <ArrowUpRight size={14} aria-hidden="true" /></a></li>
          <li><a href={base + 'data/v03-execution-settings.json'}>{zh ? '运行参数记录' : 'Execution settings'} <ArrowUpRight size={14} aria-hidden="true" /></a></li>
          <li><a href={scoringGuide}>{zh ? '评分与校准速查' : 'Scoring and calibration guide (Chinese)'} <ArrowUpRight size={14} aria-hidden="true" /></a></li>
          <li><a href={protocol}>{zh ? 'v0.3 多语言评测协议' : 'v0.3 multilingual protocol (Chinese)'} <ArrowUpRight size={14} aria-hidden="true" /></a></li>
          <li><a href={repository + '/issues/6'}>{zh ? 'Issue #6 · 多语言能力权重与阶段规则' : 'Issue #6 · Multilingual capability weights and stages'} <ArrowUpRight size={14} aria-hidden="true" /></a></li>
        </ul>
      </section>
    </article>
  );
}
