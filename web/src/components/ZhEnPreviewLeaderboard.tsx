import { useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import {
  ArrowDown, ArrowDownUp, ArrowRight, ArrowUp, ChartNoAxesCombined, Check,
  ChevronDown, Columns2, Info, Plus, Search, X,
} from 'lucide-react';
import { boardRows, changeSort, comparisonIds, defaultSort, directions,
  type Direction, type SortKey } from '../data/board';
import { zhEnBaseName } from '../data/zhEnProfileName';
import { zhEnSource } from '../data/zhEnSource';
import { pageHref } from '../data/navigation';
import { defaultModelIds } from '../data/modelSelection';
import { useI18n } from '../i18n/I18nProvider';
import type { ZhEnPreviewArtifact, ZhEnPreviewProfile as Profile } from '../types/zhEnPreview';
import { Distribution, Identity, RowDetails, RunCost } from './BoardFigures';
import { Modal } from './Modal';
import { CompareRecipes } from './CompareRecipes';

function useReorder(order: string, layout: string) {
  const ref = useRef<HTMLTableElement>(null);
  const last = useRef(new Map<string, number>());
  const previous = useRef(order);
  useLayoutEffect(() => {
    const table = ref.current;
    const animate = order !== previous.current && !matchMedia('(prefers-reduced-motion: reduce)').matches;
    previous.current = order;
    const next = new Map<string, number>();
    if (table) {
      const top = table.getBoundingClientRect().top;
      const rows = Array.from(table.tBodies);
      for (const row of rows) {
        const id = row.dataset.model!;
        if (animate) row.getAnimations().forEach((animation) => animation.cancel());
        next.set(id, row.getBoundingClientRect().top - top);
      }
      if (animate) for (const row of rows) {
        const id = row.dataset.model!;
        const before = last.current.get(id);
        if (before === undefined || !row.animate) continue;
        const dy = before - next.get(id)!;
        if (dy) row.animate(
          [{ transform: 'translateY(' + dy + 'px)' }, { transform: 'none' }],
          { duration: 380, easing: 'cubic-bezier(.22, .7, .24, 1)' },
        );
      }
    }
    last.current = next;
  }, [order, layout]);
  return ref;
}

interface Props {
  artifact: ZhEnPreviewArtifact;
  profiles: Profile[];
  selector: ReactNode;
  reset: ReactNode;
}

export function ZhEnPreviewLeaderboard({ artifact, profiles, selector, reset }: Props) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const history = !artifact.catalog;
  const [direction, setDirection] = useState<Direction>('overall');
  const [sort, setSort] = useState(defaultSort);
  const [showChart, setShowChart] = useState(false);
  const [query, setQuery] = useState('');
  const [active, setActive] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [ids, setIds] = useState(() => comparisonIds(new URLSearchParams(location.search).get('compare'), artifact.profiles));
  const [comparing, setComparing] = useState(ids.length === 2);
  const pair = ids.map((id) => artifact.profiles.find((p) => p.model_id === id)!);
  const rows = boardRows(profiles, direction, sort, query);
  const table = useReorder(rows.map((r) => r.profile.model_id).join('|'), [expanded, locale, sort.key].join('|'));
  const count = artifact.profiles.length;
  const defaults = defaultModelIds(artifact.profiles);
  const isDefault = defaults.length === profiles.length && profiles.every((p) => defaults.includes(p.model_id));
  const date = zhEnSource(artifact).date;
  const analysis = pageHref('analysis', locale, history);
  const method = pageHref('methodology', locale);
  const labels: Record<Direction, string> = {
    overall: zh ? '双向综合' : 'Bilingual', 'zh-CN->en': zh ? '中 → 英' : 'ZH → EN', 'en->zh-CN': zh ? '英 → 中' : 'EN → ZH',
  };
  const headings: Record<SortKey, string> = {
    score: zh ? '得分' : 'Score', soft: zh ? '软偏好' : 'Preference', hard: zh ? '硬可靠性' : 'Reliability',
    coverage: zh ? '软裁决覆盖' : 'Coverage', cost: zh ? '生成费' : 'Cost', time: zh ? '耗时' : 'Time', tokens: 'Tokens',
  };
  const descriptions: Record<SortKey, string> = {
    score: zh ? '按未舍入分数排序，满分 100' : 'Out of 100, sorted before rounding',
    soft: zh ? '已裁决对比的偏好得分，权重 60%' : 'Preference over resolved comparisons, weighted 60%',
    hard: zh ? '已判定的硬检查通过率，权重 40%' : 'Pass rate of resolved hard checks, weighted 40%',
    coverage: zh ? '已裁决 / 全部软偏好对比，按比例排序' : 'Resolved / total soft comparisons, sorted by fraction',
    cost: zh ? '双向整次运行生成费，美元，不含裁判费' : 'Generation in USD for the full bilingual run, excluding judges',
    time: zh ? '双向整次运行耗时，分钟' : 'Minutes for the full bilingual run',
    tokens: zh ? '双向输入与输出 token 总数' : 'Bilingual input and output tokens',
  };

  function heading(key: SortKey, unit?: string) {
    const sorted = sort.key === key;
    const Arrow = sorted ? sort.ascending ? ArrowUp : ArrowDown : ArrowDownUp;
    return <th scope="col" className={'col-' + key}
      aria-sort={sorted ? sort.ascending ? 'ascending' : 'descending' : undefined}>
      <button type="button" onClick={() => setSort(changeSort(sort, key))} title={descriptions[key]}>
        {(key === 'soft' || key === 'hard') && <i aria-hidden="true" />}
        {headings[key]}{unit && <small>{unit}</small>}<Arrow size={14} aria-hidden="true" />
      </button>
    </th>;
  }

  function compare(selected: string[]) {
    const candidates = [...selected, ...rows.map((row) => row.profile.model_id), ...artifact.profiles.map((p) => p.model_id)];
    const next = [...new Set(candidates)].slice(0, 2);
    setIds(next);
    setComparing(next.length === 2);
  }
  function togglePair(id: string) {
    if (ids.includes(id)) setIds(ids.filter((value) => value !== id));
    else if (ids.length === 0) setIds([id]);
    else compare([ids[0], id]);
  }
  function closeComparison() {
    setComparing(false);
    const url = new URL(window.location.href);
    if (url.searchParams.has('compare')) {
      url.searchParams.delete('compare');
      window.history.replaceState({}, '', url);
    }
  }
  const compareText = zh ? '对比' : 'Compare';
  return (
    <section className="board">
      <header className="board-intro">
        <div>
          <div className="kicker">
            <span className="rule" />{zh ? 'AI 翻译评测' : 'AI translation benchmark'}
            <span className="version">v0.3</span>
          </div>
          <h1>{zh ? '游戏本地化翻译榜' : 'Game localization leaderboard'}</h1>
          <div className="scope-line">
            <span>{zh ? '简体中文 ↔ 英语' : 'Simplified Chinese ↔ English'}</span>
            <span>{profiles.length} / {count} {zh ? '条配方' : 'recipes'}</span>
            <label className="edition">
              <span>{history ? (zh ? '原始快照' : 'Original snapshot') : (zh ? '更新于' : 'Updated')} {' '}
                <time dateTime={date}>{new Date(date + 'T00:00:00').toLocaleDateString(zh ? 'zh-CN' : 'en-GB',
                  { year: 'numeric', month: 'short', day: 'numeric' })}</time> <ChevronDown size={13} /></span>
              <select value={history ? 'history' : 'current'} aria-label={zh ? '榜单版本' : 'Leaderboard edition'}
                onChange={(e) => window.location.assign(pageHref('leaderboard', locale, e.target.value === 'history'))}>
                <option value="current">{zh ? '合并目录 · 全批次' : 'Combined catalog · all releases'}</option>
                <option value="history">{zh ? '原始快照 · 2026 年 8 月' : 'Original snapshot · Aug 2026'}</option>
              </select>
            </label>
            <button type="button" className="mobile-chart" onClick={() => setShowChart(true)}>
              <ChartNoAxesCombined size={14} />{zh ? '得分分布' : 'Distribution'}
            </button>
          </div>
        </div>
        <Distribution rows={rows} active={active} />
      </header>
      {showChart && <Modal title={zh ? '得分分布' : 'Score distribution'} onClose={() => setShowChart(false)}>
        <div className="strip-dialog">
          <Distribution rows={rows} active={null} />
          <p>{labels[direction]} · {zh ? '每个点代表一条配方，满分 100。' : 'One dot per recipe, out of 100.'}</p>
          <a href={analysis}>{zh ? '查看分析' : 'Explore analysis'} <ArrowRight size={14} /></a>
        </div>
      </Modal>}
      <div className="toolbar">
        <div className="segmented" role="group" aria-label={zh ? '语言方向' : 'Translation direction'}>
          {directions.map((value) => <button type="button" key={value} aria-pressed={direction === value}
            onClick={() => { setDirection(value); setSort(defaultSort); }}>{labels[value]}</button>)}
        </div>
        <div className="board-controls">
          <label className="control search-control">
            <Search size={16} aria-hidden="true" />
            <input type="search" aria-label={zh ? '搜索当前榜单' : 'Search this leaderboard'}
              placeholder={zh ? '搜索模型' : 'Search models'} value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
          {selector}
          <button type="button" className="control solid compare" onClick={() => compare(ids)} disabled={count < 2}>
            <Columns2 size={16} />{compareText}<span>{ids.length}/2</span>
          </button>
        </div>
      </div>
      <div className="reading-note">
        <div><Info size={14} /><span>
          {query.trim() ? (zh ? '找到 ' + rows.length + ' 条。' : rows.length + ' matching. ') :
            isDefault && !history ? (zh ? '各产品线最新版本。' : 'Latest per product line. ') : ''}
          {history ? (zh ? '8 月原始赛程。' : 'Original August schedule. ') :
            (zh ? '跨版本排序仅供参考。' : 'Cross-version ranks are exploratory. ')}
          {direction !== 'overall' && (zh ? '费用和耗时为双向总计。' : 'Cost and time cover both directions. ')}
          <a href={method}>{zh ? '计分方法' : 'How scoring works'}</a>
        </span></div>
        <a className="analysis-link" href={analysis}><ChartNoAxesCombined size={15} />{zh ? '查看分析' : 'Explore analysis'}<ArrowRight size={14} /></a>
        <label className="compact-sort">
          <ArrowDownUp size={14} /> {headings[sort.key]} {sort.ascending ? '↑' : '↓'}
          <select aria-label={zh ? '排序方式' : 'Sort by'} value={sort.key + (sort.ascending ? '-asc' : '-desc')}
            onChange={(e) => {
              const [key, order] = e.target.value.split('-');
              setSort({ key: key as SortKey, ascending: order === 'asc' });
            }}>
            {(Object.keys(headings) as SortKey[]).map((key) => <optgroup key={key} label={headings[key]}>
              <option value={key + '-desc'}>{headings[key]} ↓</option><option value={key + '-asc'}>{headings[key]} ↑</option>
            </optgroup>)}
          </select>
        </label>
      </div>
      <div role="status" className="sr-only">{labels[direction]} · {rows.length} · {headings[sort.key]}
        {sort.ascending ? zh ? '升序' : ' ascending' : zh ? '降序' : ' descending'}</div>
      <table className="ranking" ref={table}>
        <caption className="sr-only">{zh ? '翻译配方排名，点按模型名展开，选择两条配方进行比较。' :
          'Translation recipes. Open a model for details or select two to compare.'}</caption>
        <thead><tr>
          <th className="col-rank" scope="col" title={zh ? '所选方向的分数名次' : 'Score rank for this direction'}>#</th>
          <th className="col-name" scope="col">{zh ? '模型与配置' : 'Model & settings'}</th>
          {heading('score', '/100')}{heading('soft')}{heading('hard')}{heading('coverage')}
          {heading('cost', 'USD')}{heading('time', 'min')}{heading('tokens')}
          <th scope="col" className="col-pick"><Columns2 size={15} /><span className="sr-only">{compareText}</span></th>
        </tr></thead>
        {rows.map((row) => {
          const p = row.profile;
          const id = p.model_id;
          const open = id === expanded;
          const extra = {
            time: row.time ? (row.time / 60).toFixed(1) + ' min' : '—',
            tokens: row.tokens?.toLocaleString(locale) ?? '—',
            coverage: row.resolved + '/' + row.total,
            hard: row.hard.toFixed(1) + '%', soft: row.soft.toFixed(1) + '%',
            cost: null, score: null,
          }[sort.key];
          const checked = ids.includes(id);
          const toggle = () => setExpanded(open ? null : id);
          return (
            <tbody key={id} data-model={id} className={(open ? 'opened ' : '') + (checked ? 'picked' : '')}
              onPointerEnter={() => setActive(id)} onPointerLeave={() => setActive(null)}
              onFocus={() => setActive(id)} onBlur={() => setActive(null)}>
              <tr className="entry" onClick={(e) => {
                if ((e.target as Element).closest('button') || window.getSelection()?.toString()) return;
                toggle();
              }}>
                <td className={'col-rank' + (row.rank === 1 ? ' leading first-score' : row.rank <= 3 ? ' leading' : '')}>{row.rank}</td>
                <th className="col-name" scope="row">
                  <button type="button" className="entry-toggle" onClick={toggle} aria-expanded={open}>
                    <Identity profile={p} version={artifact.score_version} sortKey={sort.key}
                      observation={extra ? headings[sort.key] + ' ' + extra : undefined} />
                    <ChevronDown size={15} aria-hidden="true" />
                  </button>
                </th>
                <td className="col-score">
                  <div className="score-figure">
                    <strong>{row.score.toFixed(2)}</strong>
                    <span className="score-track" aria-hidden="true">
                      <i style={{ width: (row.soft * 0.6) + '%' }} /><i style={{ width: (row.hard * 0.4) + '%' }} />
                    </span>
                  </div>
                </td>
                <td className="col-soft">{row.soft.toFixed(1)}<small>%</small></td>
                <td className="col-hard">{row.hard.toFixed(1)}<small>%</small></td>
                <td className="col-coverage">
                  <span title={row.coverage === null ? undefined : (100 * row.coverage).toFixed(1) + '%'}>
                    {row.resolved}<small>/{row.total}</small>
                  </span>
                </td>
                <td className="col-cost"><RunCost profile={p} /></td>
                <td className="col-time">{row.time ? (row.time / 60).toFixed(1) : '—'}</td>
                <td className="col-tokens">{row.tokens?.toLocaleString(locale) ?? '—'}</td>
                <td className="col-pick">
                  <button className="pick" type="button" aria-pressed={checked}
                    aria-label={compareText + ' ' + zhEnBaseName(p)} onClick={() => togglePair(id)}
                    title={checked ? (zh ? '从对比中移除' : 'Remove from comparison') : (zh ? '加入对比' : 'Add to comparison')}>
                    {checked ? <Check size={15} /> : <Plus size={15} />}
                  </button>
                </td>
              </tr>
              {open && <tr className="details-row"><td colSpan={10}>
                <RowDetails row={row} version={artifact.score_version} />
              </td></tr>}
            </tbody>
          );
        })}
      </table>
      {!rows.length && <div className="notice">
        <p>{zh ? '当前选择中没有匹配的配方。' : 'No matching recipes in this selection.'}</p>
        {query && <button className="control" onClick={() => setQuery('')}>{zh ? '清除搜索' : 'Clear search'}</button>}
        {reset}
      </div>}
      <div className="board-notes">
        <div>
          <h2>{zh ? '如何读榜' : 'Reading the table'}</h2>
          <p>{zh ? '分数条由软偏好（60%）和硬可靠性（40%）构成。双向分取两个方向的平均值。覆盖列显示已裁决的软偏好对比数和总数。'
            : 'Bars show preference (60%) and reliability (40%). Bilingual scores weight both directions equally. Coverage counts resolved soft comparisons out of all eligible comparisons.'}</p>
          <p>{zh ? '名次按所选配方和方向的分数计算。搜索或按列排序不会改变名次。默认配置表示请求未指定推理强度。'
            : 'Rank follows the score in this selection and direction. Search and column sorts keep that rank. Default means the request left reasoning unspecified.'}</p>
          <a href={method}>{zh ? '查看样本与局限' : 'Samples and limitations'} <ArrowRight size={14} /></a>
        </div>
        <div>
          <h2>{zh ? '成本与证据' : 'Costs and evidence'}</h2>
          <p>{zh ? '美元列为双向整次生成费用。OpenAI 直连按用量估算，本地未计量成本不参与排序。'
            : 'USD covers the full bilingual generation run. Direct OpenAI estimates use token receipts. Unmeasured local costs are unranked.'}</p>
          <p>{zh ? '本视图各批次的裁判费用合计 ' : 'Judging across full source releases '}
            {(artifact.judge_cost_missing_calls ?? 0) > 0 ? '≥ ' : ''}${artifact.judge_cost_usd.toFixed(3)}
            {(artifact.judge_cost_missing_calls ?? 0) > 0 &&
              (zh ? '，另有 ' + artifact.judge_cost_missing_calls + ' 次费用未知' : ' with ' + artifact.judge_cost_missing_calls + ' unverified calls')}{zh ? '。' : '.'}</p>
          <a href={analysis}>{zh ? '质量与成本分析' : 'Quality and cost analysis'} <ArrowRight size={14} /></a>
        </div>
      </div>
      {ids.length > 0 && !comparing && <div className="pair-tray">
        <span>{pair.map((p) => zhEnBaseName(p)).join(' / ')}</span>
        <button className="control" type="button" onClick={() => compare(ids)}>{compareText} {ids.length}/2</button>
        <button type="button" className="icon" aria-label={zh ? '清空对比' : 'Clear comparison'} onClick={() => setIds([])}><X size={16} /></button>
      </div>}
      {comparing && <CompareRecipes artifact={artifact} pair={pair} onChange={setIds} onClose={closeComparison} />}
    </section>
  );
}
