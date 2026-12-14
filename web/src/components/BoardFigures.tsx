import { ArrowUpRight, Download } from 'lucide-react';
import { reasoningLabel } from '../data/executionSettings';
import { modelDetailHref } from '../data/modelDetailUrl';
import { zhEnBaseName } from '../data/zhEnProfileName';
import { zhEnSource } from '../data/zhEnSource';
import { median, observedThroughput, paretoValue } from '../data/v03VisualMetrics';
import type { BoardRow } from '../data/board';
import type { ZhEnPreviewProfile as Profile, ZhEnPreviewArtifact } from '../types/zhEnPreview';
import { useI18n } from '../i18n/I18nProvider';
import { VendorLogo } from './VendorLogo';

export function Distribution({ rows, active }: { rows: BoardRow[]; active: string | null }) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const mid = median(rows.map((r) => r.score));
  // Preserve the measured x position. Lift collisions only in the vertical direction.
  const ends: number[] = [];
  const points = [...rows].sort((a, b) => a.score - b.score).map((row) => {
    const firstFree = ends.findIndex((x) => row.score - x >= 3.5);
    const lane = firstFree < 0 ? ends.length : firstFree;
    ends[lane] = row.score;
    return { ...row, lane };
  });
  const highlighted = points.find((r) => r.profile.model_id === active);
  const marker = highlighted?.score ?? mid;
  return <figure className="distribution">
    <figcaption>
      <span>{zh ? '得分分布' : 'Score distribution'} <small>{zh ? rows.length + ' 条配方' : rows.length + (rows.length === 1 ? ' recipe' : ' recipes')}</small></span>
      <span className="strip-reading">
        <span>{highlighted ? zhEnBaseName(highlighted.profile) : zh ? '中位数' : 'Median'}</span>
        <b>{marker?.toFixed(2) ?? '—'}</b>
      </span>
    </figcaption>
    <div className="strip" aria-hidden="true">
      {[0, 25, 50, 75, 100].map((v) => <span key={v} style={{ left: v + '%' }}>{v}</span>)}
      {marker !== undefined && <div className="strip-marker" style={{ left: marker + '%' }} />}
      {points.map(({ profile, score, lane }) => <i key={profile.model_id}
        className={profile.model_id === active ? 'active' : ''}
        title={zhEnBaseName(profile) + ' · ' + score.toFixed(2)}
        style={{ left: score + '%', bottom: (9 + lane * Math.min(16, 72 / ends.length)) + 'px' }} />)}
    </div>
  </figure>;
}

export function Identity({ profile, version, observation, sortKey }: { profile: Profile; observation?: string; sortKey?: string; version: ZhEnPreviewArtifact['score_version'] }) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const score_version = profile.score_version ?? version;
  const date = zhEnSource({ score_version }).date;
  const month = new Date(date + 'T00:00:00').toLocaleDateString(locale, { month: 'short', day: 'numeric' });
  return <>
    <VendorLogo signals={[profile.model_family, profile.model_id]} size={28} fallback={zhEnBaseName(profile)} />
    <span className="identity">
      <strong>{zhEnBaseName(profile)}</strong>
      <small>{reasoningLabel(profile, zh)} <i>·</i> <time title={score_version} dateTime={date}>{month}</time></small>
      {observation && <small className={'sort-observation by-' + sortKey}>{observation}</small>}
    </span>
  </>;
}

export function RunCost({ profile, precise = false }: { profile: Profile; precise?: boolean }) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const { cost_source, generation_cost_upper_bound_usd: bound, verified_cost: verified } = profile.telemetry;
  const cost = paretoValue(profile, 'cost');
  if (cost === null) {
    if (verified) return <span className="money">¥{verified.amount.toFixed(2)} <small>CNY</small></span>;
    if (bound !== undefined) return <span className="money">≤ ${bound.toFixed(4)} <small>{zh ? '上界' : 'bound'}</small></span>;
    return <span className="money"><small>{zh ? '未计量' : 'Unmeasured'}</small></span>;
  }
  return <span className="money">
    <span>${cost.toFixed(precise ? 5 : 3)}</span>
    {cost_source && <small>{zh ? '估算' : 'est.'}</small>}
    {verified && <small>¥{verified.amount.toFixed(2)} {zh ? '已核实' : 'verified'}</small>}
  </span>;
}

export function RowDetails({ row, version }: { row: BoardRow; version: ZhEnPreviewArtifact['score_version'] }) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const { profile: p, time, tokens } = row;
  const score_version = p.score_version ?? version;
  const { filename, date } = zhEnSource({ score_version });
  return (
    <div className="row-details">
      <section>
        <p>{p.model_id} · {reasoningLabel(p, zh)}</p>
        <table>
          <thead><tr>
            <th>{zh ? '方向' : 'Direction'}</th><th>{zh ? '分数' : 'Score'}</th>
            <th>{zh ? '软偏好' : 'Preference'}</th><th>{zh ? '硬可靠性' : 'Reliability'}</th>
          </tr></thead>
          <tbody>{Object.entries(p.directions).map(([id, d]) =>
            <tr key={id}>
              <th scope="row">{id === 'zh-CN->en' ? 'ZH → EN' : 'EN → ZH'}</th>
              <td>{d.score.toFixed(2)}</td>
              {[d.soft, d.hard].map((m, i) => <td key={i}>
                {m.score.toFixed(1)}% <small>{m.resolved}/{m.total}</small>
              </td>)}
            </tr>)}</tbody>
        </table>
        <small>{zh ? '各项计数为已决数 / 总数。' : 'Counts show resolved / total for each measure.'}</small>
      </section>
      <section>
        <p>{zh ? '双向生成 · 整次运行' : 'Full bilingual run'} · {date}</p>
        <dl>
          <div><dt>{zh ? '生成费' : 'Generation'}</dt><dd><RunCost profile={p} precise /></dd></div>
          <div><dt>{zh ? '总耗时' : 'Elapsed'}</dt><dd>{time ? (time / 60).toFixed(1) + ' min' : '—'}</dd></div>
          <div><dt>Tokens</dt><dd>{tokens?.toLocaleString(locale) ?? '—'}</dd></div>
          <div><dt>{zh ? '端到端吞吐' : 'Throughput'}</dt><dd>{time && tokens ? observedThroughput(p).toFixed(1) + ' tok/s' : '—'}</dd></div>
        </dl>
        <div className="row-links">
          <a href={modelDetailHref(p.model_id, locale, undefined, undefined, score_version)}>{zh ? '完整参数与来源' : 'Recipe & evidence'} <ArrowUpRight size={14} /></a>
          <a href={import.meta.env.BASE_URL + 'data/' + filename} download>{zh ? '本批 JSON' : 'Source JSON'} <Download size={14} /></a>
        </div>
      </section>
    </div>
  );
}
