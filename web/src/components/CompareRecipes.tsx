import { useState } from 'react';
import { ArrowUpRight, Check, ChevronDown, Link2 } from 'lucide-react';
import { coverageTotals } from '../data/v03VisualMetrics';
import { measurements } from '../data/board';
import { pageHref } from '../data/navigation';
import { modelDetailHref } from '../data/modelDetailUrl';
import { zhEnBaseName, zhEnProfileName } from '../data/zhEnProfileName';
import type { ZhEnPreviewArtifact, ZhEnPreviewProfile as Profile } from '../types/zhEnPreview';
import { useI18n } from '../i18n/I18nProvider';
import { Identity, RunCost } from './BoardFigures';
import { Modal } from './Modal';

export function CompareRecipes({ artifact, pair, onChange, onClose }: {
  artifact: ZhEnPreviewArtifact; pair: Profile[]; onChange: (ids: string[]) => void; onClose: () => void;
}) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const [copy, setCopy] = useState<'ready' | 'success' | 'fallback'>('ready');
  const url = new URL(pageHref('leaderboard', locale, !artifact.catalog), window.location.href);
  url.searchParams.set('compare', pair.map((p) => p.model_id).join(','));
  const share = async () => {
    try { await navigator.clipboard.writeText(url.href); setCopy('success'); }
    catch { setCopy('fallback'); }
  };
  const change = (pos: number, id: string) => {
    onChange(pair.map((p, i) => i === pos ? id : p.model_id));
    setCopy('ready');
  };
  const data = pair.map((p) => measurements(p, 'overall'));
  const costGap = data[0].cost !== null && data[1].cost !== null ? Math.abs(data[0].cost - data[1].cost) : null;
  const scores: [string, number[], boolean?][] = [
    [zh ? '双向综合' : 'Bilingual', data.map((r) => r.score)],
    ['ZH → EN', pair.map((p) => p.directions['zh-CN->en'].score)],
    ['EN → ZH', pair.map((p) => p.directions['en->zh-CN'].score)],
    [zh ? '软偏好' : 'Preference', data.map((r) => r.soft), true],
    [zh ? '硬可靠性' : 'Reliability', data.map((r) => r.hard), true],
  ];
  return (
    <Modal wide title={zh ? '对比翻译配方' : 'Compare recipes'} onClose={onClose}>
      <div className="pair-head">
        {pair.map((p, pos) => <div key={pos}>
          <div><Identity profile={p} version={artifact.score_version} /><ChevronDown size={15} /></div>
          <select aria-label={(zh ? '更换配方 ' : 'Change recipe ') + (pos === 0 ? 'A' : 'B')}
            value={p.model_id} onChange={(e) => change(pos, e.target.value)}>
            {artifact.profiles.map((option) => <option key={option.model_id}
              disabled={option.model_id === pair[1 - pos].model_id} value={option.model_id}>
              {zhEnProfileName(option, zh)}
            </option>)}
          </select>
        </div>)}
      </div>
      <div className="pair-gap">
        <span>{zh ? '双向分差' : 'Score gap'} <b>{Math.abs(data[0].score - data[1].score).toFixed(2)}</b></span>
        <span>{zh ? '生成费差额' : 'Cost gap'} <b>{costGap === null ? '—' :
          (pair.some((p) => p.telemetry.cost_source) ? '≈ $' : '$') + costGap.toFixed(3)}</b></span>
      </div>
      <table className="pair-metrics">
        <caption>{zh ? '分数满分 100，成本和耗时按双向整次运行计算。' : 'Scores out of 100. Cost and time cover the full bilingual run.'}</caption>
        <thead className="sr-only"><tr><th>{zh ? '指标' : 'Measure'}</th>
          {pair.map((p) => <th key={p.model_id}>{zhEnBaseName(p)}</th>)}</tr></thead>
        <tbody>
          {scores.map(([label, values, percent]) =>
            <tr key={label}>
              <th scope="row">{label}</th>
              {values.map((value, i) => <td key={i}>
                <strong>{value.toFixed(2)}{percent && '%'}</strong>
                <span aria-hidden="true"><i style={{ width: value + '%' }} /></span>
              </td>)}
            </tr>)}
          {(['soft', 'hard'] as const).map((kind) => <tr key={kind}>
            <th scope="row">{kind === 'soft' ? (zh ? '软偏好已决' : 'Soft resolved') : (zh ? '硬检查已决' : 'Hard resolved')}</th>
            {pair.map((p) => {
              const counts = coverageTotals([p], kind);
              return <td key={p.model_id}>{counts.resolved}/{counts.total}</td>;
            })}
          </tr>)}
          <tr><th scope="row">{zh ? '生成费' : 'Cost'} · USD</th>{pair.map((p) =>
            <td key={p.model_id}><RunCost profile={p} /></td>)}</tr>
          <tr><th scope="row">{zh ? '耗时' : 'Elapsed'} · min</th>{data.map((row, i) =>
            <td key={i}>{row.time ? (row.time / 60).toFixed(1) : '—'}</td>)}</tr>
          <tr><th scope="row">Tokens</th>{data.map((row, i) =>
            <td key={i}>{row.tokens?.toLocaleString(locale) ?? '—'}</td>)}</tr>
          <tr><th scope="row">{zh ? '来源' : 'Evidence'}</th>{pair.map((p) =>
            <td key={p.model_id}><a href={modelDetailHref(p.model_id, locale, undefined, undefined, p.score_version ?? artifact.score_version)}>
              {zh ? '配方档案' : 'Recipe'} <ArrowUpRight size={13} />
            </a></td>)}</tr>
        </tbody>
      </table>
      <div className="pair-foot">
        <p>{pair[0].score_version !== pair[1].score_version
          ? zh ? '两个评分版本的对手或裁判不同。分差仅供探索。' : 'Different scoring rounds. Opponents or judges vary, so gaps are exploratory.'
          : zh ? '两条配方来自同一轮。并列展示的分数不能证明差异显著。' : 'Same scoring round. Score gaps alone do not establish significance.'}</p>
        <button type="button" className="control" onClick={share}>
          {copy === 'success' ? <Check size={15} /> : <Link2 size={15} />}
          {copy === 'success' ? (zh ? '已复制' : 'Copied') : (zh ? '复制链接' : 'Copy link')}
        </button>
      </div>
      {copy === 'fallback' && <input className="sheet-search" aria-label={zh ? '对比链接' : 'Comparison URL'} value={url.href}
        readOnly onFocus={(e) => e.currentTarget.select()} />}
    </Modal>
  );
}
