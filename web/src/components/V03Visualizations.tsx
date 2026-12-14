import { useState, type ReactNode } from 'react';
import { ArrowUpRight } from 'lucide-react';
import { GPT6_LUNA_FOCUSED } from '../data/gpt6LunaFocused';
import { modelDetailHref } from '../data/modelDetailUrl';
import { componentScore, coverageTotals, directionalReliability, median, observedThroughput, paretoFrontier, paretoValue, type ParetoMetric } from '../data/v03VisualMetrics';
import { zhEnBaseName, zhEnProfileName } from '../data/zhEnProfileName';
import { OPENAI_COST_METHOD, zhEnSource } from '../data/zhEnSource';
import { useI18n } from '../i18n/I18nProvider';
import type { ZhEnPreviewArtifact, ZhEnPreviewProfile } from '../types/zhEnPreview';
import { VendorLogo } from './VendorLogo';
import { FrontierExport } from './FrontierExport';
import { LiveFrontierLabels } from './FrontierLabels';
import './analysis.css';

type Profile = ZhEnPreviewProfile;
type Version = ZhEnPreviewArtifact['score_version'];
type FigureData = { profiles: Profile[]; artifact: ZhEnPreviewArtifact; versions: Version[] };
type Axis = { title: string; ticks: { label: string; position: number }[]; project: (value: number) => number };
type Point = { profile: Profile; x: number; y: number; label: string; frontier?: boolean; estimated?: boolean };
type Highlight = 'score' | 'throughput' | 'cost';

function useCopy() {
  const { locale, t } = useI18n();
  const say = (en: string, zh: string) => locale === 'zh-CN' ? zh : en;
  const number = (value: number, digits = 0) => value.toLocaleString(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const usd = (value: number) => `$${number(value, value > 0 && value < 0.01 ? 4 : 3)}`;
  const name = (profile: Profile) => zhEnProfileName(profile, locale === 'zh-CN');
  return { locale, t, say, number, usd, name };
}

function makeAxis(title: string, min: number, max: number, ticks: number[], format: (value: number) => string): Axis {
  const project = (value: number) => (value - min) / (max - min) * 100;
  return { title, project, ticks: ticks.map((value) => ({ label: format(value), position: project(value) })) };
}

function resourceAxis(title: string, values: number[], format: (value: number) => string, log: boolean, unit = 1): Axis {
  const largest = Math.max(...values);
  if (!log) {
    // Choose round ticks in the displayed unit, then project the original measurements.
    const magnitude = unit * 10 ** Math.floor(Math.log10((largest || unit) / unit / 3));
    const step = ([1, 2, 2.5, 5, 10].find((factor) => factor * magnitude >= largest / 3) ?? 10) * magnitude;
    return makeAxis(title, 0, step * 3, [0, step, step * 2, step * 3], format);
  }
  const min = Math.log10(Math.min(...values)) - 0.1;
  const max = Math.log10(largest) + 0.1;
  const first = Math.ceil(min);
  const last = Math.floor(max);
  const step = Math.max(1, Math.ceil((last - first) / 3));
  const ticks = first < last ? Array.from({ length: Math.floor((last - first) / step) + 1 }, (_, index) => first + index * step) : [min, (min + max) / 2, max];
  const axis = makeAxis(title, min, max, ticks, (power) => format(10 ** power));
  return { ...axis, project: (value) => axis.project(Math.log10(value)) };
}

function Plot({ x, y, points, guides, active, select, title, components = false }: {
  x: Axis; y: Axis; points: Point[]; guides: string[]; active: Profile; select: (profile: Profile) => void; title: string; components?: boolean;
}) {
  const { say } = useCopy();
  const [inspect, setInspect] = useState<Profile>();
  function show(profile: Profile) {
    select(profile);
    if (!components) setInspect(profile);
  }
  return (
    <div className={`analysis-plot${components ? ' analysis-component-plot' : ''}`} role="group" aria-label={title}>
      <div className="analysis-axis-title">{y.title}</div>
      <div className="analysis-plot-frame">
        {y.ticks.map(({ label, position }, index) => <div className="analysis-grid-y" key={index} style={{ top: `${100 - position}%` }} aria-hidden="true"><span>{label}</span></div>)}
        {x.ticks.map(({ label, position }, index) => <div className="analysis-grid-x" key={index} style={{ left: `${position}%` }} aria-hidden="true"><span>{label}</span></div>)}
        <svg className="analysis-guides" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
          {guides.map((line, index) => <polyline key={`${index}-${line}`} points={line} vectorEffect="non-scaling-stroke" />)}
        </svg>
        {!components && <LiveFrontierLabels points={points} active={active} inspect={inspect === active ? inspect : undefined} />}
        {points.map((point) => <button
          type="button"
          key={point.profile.execution_identity_sha256}
          className="analysis-dot"
          data-frontier={point.frontier || undefined}
          data-estimated={point.estimated || undefined}
          aria-pressed={point.profile === active}
          aria-label={`${say('Inspect', '查看')} ${point.label}` + (point.frontier ? say(' · Pareto frontier', ' · 帕累托前沿') : '')}
          title={components ? point.label : undefined}
          onFocus={() => show(point.profile)}
          onBlur={() => setInspect(undefined)}
          onPointerEnter={(event) => { if (event.pointerType === 'mouse') show(point.profile); }}
          onPointerLeave={(event) => { if (event.pointerType === 'mouse') setInspect(undefined); }}
          onClick={() => show(point.profile)}
          style={{ left: `${point.x}%`, top: `${100 - point.y}%` }}
        >
          {components && point.profile === active && <span aria-hidden="true" className="analysis-annotation"
            data-near-right={point.x > 50} data-near-top={point.y > 96}>
            {zhEnBaseName(point.profile)}
          </span>}
        </button>)}
      </div>
      <div className="analysis-axis-x">{x.title}</div>
    </div>
  );
}

function ChartNotes({ versions, children, estimates = false }: { versions: Version[]; children: string; estimates?: boolean }) {
  const { say } = useCopy();
  const label = say('Result JSON', '结果 JSON');
  return <div className="analysis-figure-notes">
    <p>{children}</p>
    <div className="analysis-citations">
      <span>{label}</span>
      {versions.map((version) => {
        const { date, filename } = zhEnSource({ score_version: version });
        return <a key={version} href={`${import.meta.env.BASE_URL}data/${filename}`} title={version} aria-label={`${label} ${date}`}>{date}</a>;
      })}
      {estimates && <a href={OPENAI_COST_METHOD}>{say('Estimate method', '估算方法')}</a>}
    </div>
  </div>;
}

function RecipeLink({ profile, artifact, children }: { profile: Profile; artifact: ZhEnPreviewArtifact; children?: ReactNode }) {
  const { locale, name } = useCopy();
  return <a href={modelDetailHref(profile.model_id, locale, undefined, undefined, profile.score_version ?? artifact.score_version)}>{children ?? name(profile)}</a>;
}

function RecipeName({ profile }: { profile: Profile }) {
  const { name } = useCopy();
  return <span className="analysis-recipe"><VendorLogo signals={[profile.model_family, profile.model_id]} size={18} fallback={name(profile)} /><span>{name(profile)}</span></span>;
}

function RecipePicker({ profiles, active, select }: { profiles: Profile[]; active: Profile; select: (profile: Profile) => void }) {
  const { say, name } = useCopy();
  return <label className="analysis-picker">
    <span>{say('Inspect a recipe', '查看翻译方案')}</span>
    <select value={active.execution_identity_sha256} onChange={(event) => {
      const profile = profiles.find((item) => item.execution_identity_sha256 === event.target.value);
      if (profile) select(profile);
    }}>
      {profiles.map((profile) => <option value={profile.execution_identity_sha256} key={profile.execution_identity_sha256}>{name(profile)}</option>)}
    </select>
  </label>;
}

function Cost({ profile }: { profile: Profile }) {
  const { t, usd, number } = useCopy();
  const value = paretoValue(profile, 'cost');
  const telemetry = profile.telemetry;
  if (value !== null) return <>{usd(value)}{telemetry.cost_source && <small>{t('table.estimated')}</small>}</>;
  if (telemetry.verified_cost) return <>¥{number(telemetry.verified_cost.amount, 2)}<small>{t('table.providerVerified')}</small></>;
  if (telemetry.generation_cost_upper_bound_usd !== undefined) return <>≤ {usd(telemetry.generation_cost_upper_bound_usd)}<small>{t('table.costUpperBound')}</small></>;
  return <>{t('common.notMeasured')}</>;
}

function Efficiency({ profiles, artifact, versions }: FigureData) {
  const { t, say, name, number, usd } = useCopy();
  const [metric, setMetric] = useState<ParetoMetric>('cost');
  const [selection, setSelection] = useState('');
  const select = (profile: Profile) => setSelection(profile.execution_identity_sha256);
  const metricNames = { cost: t('pareto.cost'), latency: t('pareto.elapsed'), tokens: t('pareto.tokens') };
  const notes = {
    cost: say('Cost covers generation. Recipes without a rankable USD value are excluded, including local runs.', '成本仅计生成费用。不具备可排序美元成本的方案（含本地运行）不入图。'),
    latency: say('Elapsed time covers the recorded run and reflects provider and runtime differences.', '耗时覆盖记录中的完整运行，受服务商和运行环境影响。'),
    tokens: say('Each provider or runtime reports its own usage. Tokenisation varies across models.', 'Token 总量采用服务商或运行环境记录的用量，各模型分词方式存在差异。'),
  };
  const options = profiles.flatMap((profile) => {
    const value = paretoValue(profile, metric);
    return value === null ? [] : [{ profile, value }];
  });
  const frontier = paretoFrontier(profiles, metric);
  const active = options.find(({ profile }) => profile.execution_identity_sha256 === selection)?.profile ?? frontier.at(-1);
  const useLog = metric === 'cost' && options.every(({ value }) => value > 0);
  const hasEstimates = options.some(({ profile }) => metric === 'cost' && profile.telemetry.cost_source);
  const leader = profiles[0];
  const latestVersion = versions.at(-1) ?? artifact.score_version;
  const [panelLeader, panelRunnerUp] = profiles.flatMap((profile) => {
    const cost = paretoValue(profile, 'cost');
    return cost !== null && (profile.score_version ?? artifact.score_version) === latestVersion ? [{ profile, cost }] : [];
  });
  const comparePanelCosts = panelLeader && panelRunnerUp && panelRunnerUp.cost < panelLeader.cost;
  const selectedVersion = active?.score_version ?? artifact.score_version;
  const data = active ? axes() : undefined;
  return (
    <figure className="analysis-figure" id="efficiency-frontier" aria-labelledby="analysis-efficiency-title">
      <figcaption className="analysis-head">
        <div>
          <h2 id="analysis-efficiency-title">{say('The efficiency frontier', '质量与效率的取舍')}</h2>
          <p>{say('Moving right, each point on the line sets a new high score for the resources used.', '越靠左上，资源消耗越少、得分越高。连线标出每个投入水平下得分最高的配方。')}</p>
        </div>
        <div className="analysis-switch" role="group" aria-label={say('Resource measure', '资源指标')}>
          {(Object.keys(metricNames) as ParetoMetric[]).map((item) => <button type="button" key={item} aria-pressed={metric === item} onClick={() => setMetric(item)}>{metricNames[item]}</button>)}
        </div>
      </figcaption>
      {active && data ? <>
        <div className="analysis-efficiency-body">
          <div className="analysis-diagram">
            <Plot {...data} active={active} select={select} title={say('Efficiency scatter plot', '效率散点图')} />
            <div className="analysis-legend">
              <span><i className="analysis-legend-dot" />{say('Recipe', '翻译方案')}</span>
              <span><i className="analysis-legend-frontier" />{say('Frontier', '前沿')}</span>
              {hasEstimates && <span><i className="analysis-legend-estimate" />{say('Estimated cost', '估算成本')}</span>}
              <FrontierExport {...data} metric={metric} frontier={frontier} total={profiles.length} versions={versions} />
            </div>
          </div>
          <aside className="analysis-inspector">
            <RecipePicker profiles={options.map(({ profile }) => profile)} active={active} select={select} />
            <div aria-live="polite">
              <h3><RecipeName profile={active} /></h3>
              <time title={selectedVersion}>{zhEnSource({ score_version: selectedVersion }).date}</time>
              <dl>
                <div className="analysis-inspector-score"><dt>{say('Bilingual score', '双向得分')}</dt><dd>{number(active.zh_en_score, 2)} <small>/ 100</small></dd></div>
                <div><dt>{t('table.cost')}</dt><dd><Cost profile={active} /></dd></div>
                <div><dt>{t('table.elapsed')}</dt><dd>{paretoValue(active, 'latency') === null ? '—' : t('common.minutes', { value: number(active.telemetry.elapsed_seconds / 60, 1) })}</dd></div>
                <div><dt>{t('table.tokens')}</dt><dd>{paretoValue(active, 'tokens') === null ? '—' : number(active.telemetry.total_tokens)}</dd></div>
                <div><dt>{say('Resolved soft / hard', '已裁定软偏好 / 硬可靠性')}</dt><dd>{(['soft', 'hard'] as const).map((kind) => {
                  const counts = coverageTotals([active], kind);
                  return `${counts.resolved}/${counts.total}`;
                }).join(' · ')}</dd></div>
              </dl>
              <span className="analysis-inspector-link"><RecipeLink profile={active} artifact={artifact}>{say('Open recipe details', '查看方案详情')}</RecipeLink><ArrowUpRight size={14} aria-hidden="true" /></span>
            </div>
          </aside>
        </div>
        <ChartNotes versions={versions} estimates={hasEstimates}>{[
          say(`${options.length} of ${profiles.length} recipes plotted · ${frontier.length} on the frontier.`, `图中含 ${options.length} / ${profiles.length} 个方案，${frontier.length} 个位于前沿。`),
          notes[metric],
          versions.length > 1 ? say('Cross-version comparisons are exploratory.', '跨版本比较仅供探索。') : '',
        ].filter(Boolean).join(' ')}</ChartNotes>
      </> : <p className="analysis-empty">{say('The selected recipes have no usable values for this measure.', '所选方案没有可用于此项指标的数值。')}</p>}
      {metric === 'cost' && comparePanelCosts && <p className="analysis-takeaway">
        <span>{zhEnSource({ score_version: latestVersion }).date}</span> <RecipeLink profile={panelRunnerUp.profile} artifact={artifact} /> {say('scored', '获得')} <strong>{number(panelRunnerUp.profile.zh_en_score, 2)}</strong>{say(' at a generation cost of', '分，生成费用为')} <strong><Cost profile={panelRunnerUp.profile} /></strong>{say('. ', '。')}<RecipeLink profile={panelLeader.profile} artifact={artifact} /> {say('scored', '获得')} <strong>{number(panelLeader.profile.zh_en_score, 2)}</strong>{say(' at', '分，生成费用为')} <strong><Cost profile={panelLeader.profile} /></strong>{say('.', '。')}
      </p>}
      {metric === 'cost' && !comparePanelCosts && paretoValue(leader, 'cost') !== null && <p className="analysis-takeaway"><span>{say('In this view', '当前视图')}</span> <RecipeLink profile={leader} artifact={artifact} /> {say(`has the highest published score (${number(leader.zh_en_score, 2)} / 100). Its generation cost is`, `的已发布得分最高（${number(leader.zh_en_score, 2)} / 100），生成成本为`)} <strong><Cost profile={leader} /></strong>{say('.', '。')}</p>}
    </figure>
  );

  function axes() {
    const title = { cost: say('Generation cost (USD)', '生成成本（美元）'), latency: say('End-to-end elapsed time (min)', '端到端耗时（分钟）'), tokens: say('Total tokens', 'Token 总量') }[metric];
    const format = {
      cost: (value: number) => value >= 1 - 1e-9 ? `$${number(value, Math.abs(value - Math.round(value)) > 1e-9 ? 1 : 0)}` : usd(value),
      latency: (value: number) => number(value / 60, value % 60 ? 1 : 0),
      tokens: (value: number) => `${number(value / 1000, value % 1000 ? 1 : 0)}k`,
    }[metric];
    const x = resourceAxis(useLog ? `${title} · ${t('pareto.log')}` : title, options.map(({ value }) => value), format, useLog, metric === 'latency' ? 60 : 1);
    const lowest = Math.min(...options.map(({ profile }) => profile.zh_en_score));
    const step = lowest >= 80 ? 5 : 20;
    const min = Math.min(100 - step, Math.floor(lowest / step) * step);
    const y = makeAxis(say('Bilingual score / 100', '双向得分 / 100'), min, 100, Array.from({ length: (100 - min) / step + 1 }, (_, index) => min + index * step), number);
    const points = options.map(({ profile, value }) => {
      const estimated = Boolean(metric === 'cost' && profile.telemetry.cost_source);
      const exact = metric === 'cost' ? usd(value) : metric === 'tokens' ? number(value) : `${format(value)} min`;
      return {
        profile, x: x.project(value), y: y.project(profile.zh_en_score), frontier: frontier.includes(profile), estimated,
        label: `${name(profile)} · ${t('common.score')} ${number(profile.zh_en_score, 2)} · ${metricNames[metric]} ${exact}${estimated ? ` (${t('table.estimated')})` : ''}`,
      };
    });
    const coordinates = new Map(points.map((point) => [point.profile, `${point.x},${100 - point.y}`]));
    return { x, y, points, guides: frontier.length > 1 ? [frontier.map((profile) => coordinates.get(profile)).join(' ')] : [] };
  }
}

function DirectionReliability({ profiles, artifact, versions }: FigureData) {
  const { say, number } = useCopy();
  const [showAll, setShowAll] = useState(false);
  const data = directionalReliability(profiles);
  const shown = showAll ? data : data.slice(0, 6);
  const mid = median(data.map((row) => row.gap));
  const hard = coverageTotals(data.map(({ profile }) => profile), 'hard');
  const zhEnLabel = say('ZH → EN', '中 → 英');
  const enZhLabel = say('EN → ZH', '英 → 中');
  return (
    <figure className="analysis-figure" id="direction-reliability" aria-labelledby="analysis-directions-title">
      <figcaption className="analysis-head">
        <div>
          <h2 id="analysis-directions-title">{say('Reliability by language direction', '两个翻译方向的可靠性')}</h2>
          <p>{say('How often did a recipe pass hard checks for placeholders, formatting and structure? The widest gaps appear first.', '占位符、格式和结构等硬性检查有多少通过？下图按两个方向的通过率差距从大到小排列。')}</p>
        </div>
        {mid !== undefined && <div className="analysis-stat"><strong>{number(mid, 1)}</strong><span>{say('Median gap · percentage points', '差距中位数 · 百分点')}</span></div>}
      </figcaption>
      {data.length ? <>
        <div className="analysis-legend analysis-direction-legend">
          <span><i className="analysis-direction-zh" />{zhEnLabel}</span>
          <span><i className="analysis-direction-en" />{enZhLabel}</span>
        </div>
        <div className="analysis-direction-frame"><div className="analysis-direction-axis" aria-hidden="true">
          {[0, 25, 50, 75, 100].map((tick) => <span key={tick} style={{ left: `${tick}%` }}>{tick}%</span>)}
        </div>
        <ul className="analysis-direction-list">
          {shown.map(({ profile, zhEn, enZh, gap }) => <li key={profile.execution_identity_sha256}>
            <RecipeLink profile={profile} artifact={artifact}><RecipeName profile={profile} /></RecipeLink>
            <span className="analysis-dumbbell" aria-hidden="true">
              <i className="analysis-dumbbell-line" style={{ left: `${Math.min(zhEn.score, enZh.score)}%`, width: `${gap}%` }} />
              <i className="analysis-direction-zh" style={{ left: `${zhEn.score}%` }} />
              <i className="analysis-direction-en" style={{ left: `${enZh.score}%` }} />
            </span>
            <span className="analysis-direction-values">
              <span><span className="analysis-sr-only">{zhEnLabel} </span>{number(zhEn.score, 1)}% <small>({zhEn.resolved}/{zhEn.total})</small></span>
              <span><span className="analysis-sr-only">{enZhLabel} </span>{number(enZh.score, 1)}% <small>({enZh.resolved}/{enZh.total})</small></span>
            </span>
          </li>)}
        </ul></div>
        <ChartNotes versions={versions}>{say(`Showing ${shown.length} of ${data.length} recipes with resolved checks in both directions. These recipes had ${hard.resolved}/${hard.total} checks resolved. Parentheses show resolved / total checks.`, `${data.length} 个方案在两个方向均有已裁定检查，共已裁定 ${hard.resolved}/${hard.total} 项。这里显示 ${shown.length} 个方案，括号内为已裁定数 / 总检查数。`)}</ChartNotes>
        {data.length > 6 && <button className="analysis-show-all" type="button" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>{showAll ? say('Show the six largest gaps', '仅显示差距最大的六个方案') : say(`Show all ${data.length} recipes`, `查看全部 ${data.length} 个方案`)}</button>}
      </> : <p className="analysis-empty">{say('No selected recipe has a resolved hard check in both directions.', '所选方案中，没有同时在两个方向获得硬性检查裁定的记录。')}</p>}
    </figure>
  );
}

function ComponentScatter({ profiles, artifact, versions }: FigureData) {
  const { t, say, name, number } = useCopy();
  const [selection, setSelection] = useState('');
  const eligible = profiles.filter((profile) => Object.values(profile.directions).every((direction) => direction.soft.resolved > 0 && direction.hard.resolved > 0));
  const ticks = [0, 25, 50, 75, 100];
  const x = makeAxis(t('softhard.xAxis'), 0, 100, ticks, number);
  const y = makeAxis(t('softhard.yAxis'), 0, 100, ticks, number);
  const points = eligible.map((profile) => {
    const hard = componentScore(profile, 'hard');
    const soft = componentScore(profile, 'soft');
    return { profile, x: hard, y: soft, label: `${name(profile)} · ${t('manifest.hard')} ${number(hard, 1)}% · ${t('manifest.soft')} ${number(soft, 1)}%` };
  });
  const active = points.find(({ profile }) => profile.execution_identity_sha256 === selection) ?? points[0];
  const guides = [25, 50, 75].map((score) => {
    const left = Math.max(0, (score - 60) / 0.4);
    const right = Math.min(100, score / 0.4);
    const offset = (hard: number) => 100 - (score - 0.4 * hard) / 0.6;
    return `${left},${offset(left)} ${right},${offset(right)}`;
  });
  const soft = coverageTotals(eligible, 'soft');
  return (
    <figure className="analysis-figure" id="score-components" aria-labelledby="analysis-components-title">
      <figcaption className="analysis-head"><div>
        <h2 id="analysis-components-title">{say('What makes up the score?', '总分是怎样构成的？')}</h2>
        <p>{say('Each point represents one translation recipe. Move right for greater reliability and up for stronger soft preference.', '每个点代表一个翻译方案。向右表示硬可靠性更高，向上表示软偏好得分更高。')}</p>
      </div></figcaption>
      {active ? <>
        <Plot x={x} y={y} points={points} active={active.profile} select={(profile) => setSelection(profile.execution_identity_sha256)} guides={guides} title={say('Soft preference and hard reliability scatter plot', '软偏好与硬可靠性散点图')} components />
        <div className="analysis-legend"><span><i className="analysis-legend-iso" />{say('Equal weighted score (25, 50, 75)', '加权总分等值线（25、50、75）')}</span></div>
        <div className="analysis-component-inspector">
          <RecipePicker profiles={eligible} active={active.profile} select={(profile) => setSelection(profile.execution_identity_sha256)} />
          <div className="analysis-component-result" aria-live="polite"><RecipeLink profile={active.profile} artifact={artifact}>{say('Recipe details', '方案详情')}</RecipeLink> <span>{t('manifest.soft')} <strong>{number(active.y, 1)}%</strong> · {t('manifest.hard')} <strong>{number(active.x, 1)}%</strong></span></div>
        </div>
        <ChartNotes versions={versions}>{say(`${eligible.length} of ${profiles.length} recipes plotted · ${soft.resolved}/${soft.total} model-side soft observations resolved. The two directions carry equal weight in each component.`, `图中含 ${eligible.length} / ${profiles.length} 个方案，${soft.resolved}/${soft.total} 条模型侧软偏好记录已裁定。每项指标等权汇总两个方向。`)}</ChartNotes>
      </> : <p className="analysis-empty">{say('No selected recipe has resolved soft and hard checks in both directions.', '所选方案中，没有同时在两个方向获得软、硬两项裁定的记录。')}</p>}
    </figure>
  );
}

function RankedMeasures({ profiles, artifact, versions }: FigureData) {
  const { t, say, number, usd } = useCopy();
  const [metric, setMetric] = useState<Highlight>('score');
  const labels = { score: say('Bilingual score', '双向得分'), throughput: say('Throughput', '吞吐量'), cost: t('pareto.cost') };
  const descriptions = {
    score: say('Higher is better · published score out of 100', '越高越好 · 已发布总分，满分 100'),
    throughput: say('Higher is faster · total reported tokens per second of elapsed run time', '越高越快 · 每秒运行时间对应的已记录 Token 量'),
    cost: say('Lower is cheaper · USD generation cost, estimated where marked', '越低越便宜 · 美元计价的生成费用，估算值另作标记'),
  };
  const eligible = profiles.flatMap((profile) => {
    const throughput = observedThroughput(profile);
    const value = metric === 'cost' ? paretoValue(profile, 'cost') : metric === 'score' ? profile.zh_en_score : throughput > 0 ? throughput : null;
    return value === null ? [] : [{ profile, value }];
  }).sort((left, right) => metric === 'cost' ? left.value - right.value : right.value - left.value);
  const rows = eligible.slice(0, 9);
  const max = metric === 'score' ? 100 : Math.max(1e-9, ...rows.map(({ value }) => value));
  return (
    <figure className="analysis-figure" id="ranked-metrics" aria-labelledby="analysis-rank-title">
      <figcaption className="analysis-head"><div>
        <h2 id="analysis-rank-title">{say('Rank by one measure', '按单项指标排序')}</h2>
        <p>{descriptions[metric]}</p>
      </div></figcaption>
      <div className="analysis-switch" role="group" aria-label={say('Ranked measure', '排序指标')}>
        {(Object.keys(labels) as Highlight[]).map((item) => <button key={item} type="button" aria-pressed={metric === item} onClick={() => setMetric(item)}>{labels[item]}</button>)}
      </div>
      {rows.length ? <ol className="analysis-ranking">
        {rows.map(({ profile, value }, index) => <li key={profile.execution_identity_sha256}>
          <span className="analysis-ranking-number" aria-hidden="true">{index + 1}</span>
          <span className="analysis-ranking-main">
            <RecipeLink profile={profile} artifact={artifact}><RecipeName profile={profile} /></RecipeLink>
            <span className="analysis-ranking-track" aria-hidden="true"><i style={{ width: `${value / max * 100}%` }} /></span>
          </span>
          <span className="analysis-ranking-value">{metric === 'cost' ? usd(value) : number(value, 1)}{metric === 'throughput' && <small>tok/s</small>}{metric === 'cost' && profile.telemetry.cost_source && <small>{t('table.estimated')}</small>}</span>
        </li>)}
      </ol> : <p className="analysis-empty">{say('No selected recipes have a usable value.', '所选方案没有可用数值。')}</p>}
      <ChartNotes versions={versions}>{say(`${rows.length} of ${eligible.length} eligible recipes shown; ${profiles.length} selected.`, `已显示 ${eligible.length} 个具备此项数据的方案中的 ${rows.length} 个，共选择 ${profiles.length} 个方案。`)}</ChartNotes>
    </figure>
  );
}

function FocusedLuna() {
  const { locale, t, say, number } = useCopy();
  const focused = GPT6_LUNA_FOCUSED;
  return (
    <article className="analysis-figure analysis-focused" id="focused-luna" aria-labelledby="analysis-focused-title">
      <div className="analysis-head">
        <div><h2 id="analysis-focused-title">{say('GPT-6 Luna structural follow-up', 'GPT-6 Luna 结构检查复核')}</h2><p>{t('focused.scope', { prompts: focused.matchingPrompts, entries: focused.entries })}</p></div>
        <time dateTime="2026-09-25">{new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeZone: 'UTC' }).format(new Date('2026-09-25'))}</time>
      </div>
      <div className="analysis-focused-directions">
        {focused.directions.map((direction) => <section key={direction.id}>
          <h3>{direction.id === 'zh-CN->en' ? t('leader.zhEn') : t('leader.enZh')}</h3>
          <strong>{number(direction.score, 1)}%</strong>
          <p>{t('focused.resolved', { points: direction.points, resolved: direction.resolved, total: direction.total })}</p>
          <p>{t('focused.baseline', { score: direction.baselineScore.toFixed(2) })}</p>
          <p>{t('focused.pairwise', { wins: direction.pairwiseWins, losses: direction.pairwiseLosses, unresolved: direction.pairwiseUnresolved })}</p>
        </section>)}
      </div>
      <div className="analysis-figure-notes">
        <p>{t('focused.coverage', { soft: focused.softCasesResolved, softTotal: focused.softCasesTotal, structural: focused.structuralCasesResolved, structuralTotal: focused.structuralCasesTotal })}</p>
        <a href="https://github.com/Drlinglong/remis-aventine/blob/44c754269306eca1c82a464cb22a61125d21fb40/web/src/data/gpt6LunaFocused.ts">{say('Published focused summary', '已公开的定向复核摘要')}</a>
      </div>
    </article>
  );
}

export function V03Visualizations({ artifact }: { artifact: ZhEnPreviewArtifact }) {
  const { locale, say } = useCopy();
  const profiles = [...artifact.profiles].sort((left, right) => right.zh_en_score - left.zh_en_score);
  const date = (version: Version) => zhEnSource({ score_version: version }).date;
  const versions = [...new Set(profiles.map((profile) => profile.score_version ?? artifact.score_version))].sort((left, right) => date(left).localeCompare(date(right)));
  const props = { profiles, artifact, versions };
  return (
    <section className="analysis-page" aria-label={say('Benchmark figures', '评测图表')}>
      <div className="analysis-intro">
        <p>{say('The frozen exam is shared across releases. Opponents, judges and coverage can differ.', '各批次使用同一份冻结试卷，对手、裁判和覆盖率可能不同。')}</p>
        <a href={`?view=methodology&lang=${locale}`}>{say('Read the methodology', '查看评测方法')} <ArrowUpRight size={15} aria-hidden="true" /></a>
      </div>
      {profiles.length ? <>
        <Efficiency {...props} />
        <DirectionReliability {...props} />
        <div className="analysis-secondary"><ComponentScatter {...props} /><RankedMeasures {...props} /></div>
      </> : <p className="analysis-empty">{say('Select recipes to show their published scores and telemetry.', '选择翻译方案后即可查看已发布得分和运行数据。')}</p>}
      <FocusedLuna />
    </section>
  );
}
