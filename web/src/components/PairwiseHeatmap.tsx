import { useState } from 'react';
import { Swords, X } from 'lucide-react';
import { PILOT_MODEL_IDS, pilotLabels, recordedPair } from '../data/pairwiseData';
import type { PairwiseCell } from '../types/benchmark';
import { useI18n } from '../i18n/I18nProvider';
import './archive.css';

const recordedCount = PILOT_MODEL_IDS.reduce((n, left, index) =>
  n + PILOT_MODEL_IDS.slice(index + 1).filter((right) => recordedPair(left, right)).length, 0);

export function PairwiseHeatmap() {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const [selectedCell, setSelectedCell] = useState<PairwiseCell | null>(null);
  const possibleCount = (PILOT_MODEL_IDS.length * (PILOT_MODEL_IDS.length - 1)) / 2;

  const closeLabel = zh ? '关闭对阵详情' : 'Close matchup details';
  const selectedCases = selectedCell?.cases ?? [];

  return (
    <section className="archive-page pairwise-archive">
      <header className="archive-heading">
        <p className="archive-kicker">{zh ? '历史试点 · 单独归档' : 'Historical pilot · archive'}</p>
        <h1>{zh ? '九模型对阵记录' : 'Nine-model matchup record'}</h1>
        <p className="archive-deck">
          {zh
            ? '这份早期静态矩阵与当前中英排行榜分开。它只保留了部分明确记录的对阵，不代表完整循环赛或当前模型排名。'
            : 'This early static matrix is separate from the current ZH–EN leaderboard. Only some matchups are explicitly recorded; it is not a complete round robin or a current model ranking.'}
        </p>
        <div className="archive-metadata" aria-label={zh ? '归档说明' : 'Archive notes'}>
          <span>{zh ? '9 个历史配方' : '9 archived recipes'}</span>
          <span>{recordedCount} / {possibleCount} {zh ? '组对阵有明确记录' : 'pairings explicitly recorded'}</span>
          <span>{possibleCount - recordedCount} {zh ? '组未记录' : 'unrecorded pairings'}</span>
        </div>
      </header>

      <div className="archive-notice" role="note">
        <strong>{zh ? '数据边界' : 'Evidence boundary'}</strong>
        <p>
          {zh
            ? '源码只显式写入前两行对应的 15 组唯一对阵；其余 21 组数值由旧代码按列表顺序生成，现统一显示为“未记录”。每组标为 7 个案例。只有 Gemini 3.6 Flash 对 HY3 保留了可查看的案例文本。'
            : 'The first two rows document 15 pairs with seven cases each. The other 21 pairs have no recorded results. Only Gemini 3.6 Flash vs. HY3 includes sample text.'}
        </p>
      </div>

      <div className="archive-matrix-scroll" role="region" aria-label={zh ? '历史对阵矩阵，可横向滚动' : 'Archived matchup matrix, horizontally scrollable'} tabIndex={0}>
        <table className="archive-matrix">
          <thead>
            <tr>
              <th scope="col">{zh ? '配方' : 'Recipe'}</th>
              {PILOT_MODEL_IDS.map((id, index) => (
                <th scope="col" key={id} title={pilotLabels[id]}>
                  <span className="archive-matrix-index">{String(index + 1).padStart(2, '0')}</span>
                  <span>{pilotLabels[id].split('(')[0].trim()}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {PILOT_MODEL_IDS.map((leftId, rowIndex) => (
              <tr key={leftId}>
                <th scope="row">
                  <span className="archive-matrix-index">{String(rowIndex + 1).padStart(2, '0')}</span>
                  <span>{pilotLabels[leftId].split('(')[0].trim()}</span>
                </th>
                {PILOT_MODEL_IDS.map((rightId) => {
                  if (leftId === rightId) {
                    return <td className="archive-matrix-self" key={rightId} aria-label={zh ? '同一配方' : 'Same recipe'}>·</td>;
                  }
                  const recordedCell = recordedPair(leftId, rightId);
                  const recorded = Boolean(recordedCell);
                  const selected = selectedCell?.left_id === leftId && selectedCell?.right_id === rightId;
                  const label = recordedCell
                    ? `${pilotLabels[leftId]} ${zh ? '对阵' : 'vs.'} ${pilotLabels[rightId]}: ${recordedCell.left_wins}-${recordedCell.right_wins}, ${recordedCell.ties} ${zh ? '平' : 'ties'}, ${recordedCell.unresolved} ${zh ? '未决' : 'unresolved'}, ${recordedCell.total_cases} ${zh ? '个案例' : 'cases'}`
                    : `${pilotLabels[leftId]} ${zh ? '对阵' : 'vs.'} ${pilotLabels[rightId]}: ${zh ? '未记录' : 'not recorded'}`;
                  return (
                    <td key={rightId}>
                      <button
                        type="button"
                        className={`archive-matrix-cell${recorded ? ' is-recorded' : ' is-unrecorded'}${selected ? ' is-selected' : ''}`}
                        disabled={!recorded}
                        aria-label={label}
                        aria-pressed={recorded ? selected : undefined}
                        title={label}
                        onClick={() => {
                          setSelectedCell(recordedCell ?? null);
                          requestAnimationFrame(() => document.getElementById('pairwise-detail-title')?.focus());
                        }}
                      >
                        {recordedCell ? <><span>{recordedCell.left_wins}–{recordedCell.right_wins}</span><small>{zh ? '记录' : 'recorded'}</small></> : <span>{zh ? '未记录' : '—'}</span>}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="archive-caption">
        {zh
          ? '已记录格显示行配方胜数–列配方胜数；平局和未决数见对阵详情。灰色格表示没有可用记录。'
          : 'Recorded cells show row-recipe wins – column-recipe wins; ties and unresolved cases appear in matchup details. Muted cells have no available record.'}
      </p>

      {selectedCell && (
        <section className="archive-detail" aria-live="polite" aria-labelledby="pairwise-detail-title">
          <div className="archive-detail-heading">
            <div>
              <p className="archive-kicker"><Swords size={14} aria-hidden="true" /> {zh ? '已记录对阵' : 'Recorded matchup'}</p>
              <h2 id="pairwise-detail-title" tabIndex={-1}>{pilotLabels[selectedCell.left_id]} <span>vs.</span> {pilotLabels[selectedCell.right_id]}</h2>
            </div>
            <button type="button" className="archive-icon-button" aria-label={closeLabel} onClick={() => setSelectedCell(null)}><X size={18} /></button>
          </div>
            <dl className="archive-result-line">
              <div><dt>{zh ? '行配方胜' : 'Row wins'}</dt><dd>{selectedCell.left_wins}</dd></div>
              <div><dt>{zh ? '列配方胜' : 'Column wins'}</dt><dd>{selectedCell.right_wins}</dd></div>
              <div><dt>{zh ? '平局' : 'Ties'}</dt><dd>{selectedCell.ties}</dd></div>
              <div><dt>{zh ? '未决' : 'Unresolved'}</dt><dd>{selectedCell.unresolved}</dd></div>
              <div><dt>{zh ? '案例数' : 'Cases'}</dt><dd>{selectedCell.total_cases}</dd></div>
            </dl>
            {selectedCases.length ? <div className="archive-case-list">
              <h3>{zh ? '归档案例样本' : 'Archived case sample'}</h3>
              {selectedCases.map((sample) => <article className="archive-case" key={sample.case_id}>
                <h4>{sample.title}</h4>
                <p>{({ left_win: zh ? '行配方胜' : 'Row wins', right_win: zh ? '列配方胜' : 'Column wins',
                  tie: zh ? '平局' : 'Tie', unresolved: zh ? '未决' : 'Unresolved' })[sample.verdict]}
                  {' · '}{sample.swap_consistent ? (zh ? '换序一致' : 'Swap consistent') : (zh ? '换序不一致' : 'Swap inconsistent')}</p>
                <p><strong>{zh ? '原文' : 'Source'}</strong><span>{sample.source_text}</span></p>
                <p><strong>{zh ? '候选 A（行）' : 'Candidate A (row)'}</strong><span>{sample.candidate_a}</span></p>
                <p><strong>{zh ? '候选 B（列）' : 'Candidate B (column)'}</strong><span>{sample.candidate_b}</span></p>
                <p><strong>{zh ? '原始裁决说明（A 为 Gemini）' : 'Original rationale (A is Gemini)'}</strong><span>{sample.reason}</span></p>
              </article>)}
            </div> : <p className="archive-missing-copy">{zh ? '本组只保留汇总计数；逐案例文本与裁决说明未记录。' : 'Only aggregate counts are retained for this pair; case-level text and rationale are not recorded.'}</p>}
        </section>
      )}
    </section>
  );
}
