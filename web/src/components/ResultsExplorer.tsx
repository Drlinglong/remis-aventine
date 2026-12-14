import { lazy, useEffect, useState } from 'react';
import { useI18n } from '../i18n/I18nProvider';
import { restoreSelection } from '../data/modelSelection';
import { pageHref } from '../data/navigation';
import { zhEnSource } from '../data/zhEnSource';
import type { ZhEnPreviewArtifact } from '../types/zhEnPreview';
import { ModelSelection } from './ModelSelection';
import { ZhEnPreviewLeaderboard } from './ZhEnPreviewLeaderboard';
import './board.css';

const Analysis = lazy(async () => ({ default: (await import('./V03Visualizations')).V03Visualizations }));

export function ResultsExplorer({ artifact, analysis }: { artifact: ZhEnPreviewArtifact; analysis: boolean }) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const history = !artifact.catalog;
  const storageKey = 'aventine-model-selection:' + (history ? artifact.score_version : 'unified-catalog');
  const [selected, setSelected] = useState(() => {
    try { return restoreSelection(localStorage.getItem(storageKey), artifact.profiles); }
    catch { return restoreSelection(null, artifact.profiles); }
  });
  useEffect(() => {
    try { localStorage.setItem(storageKey, JSON.stringify({ selected, known: artifact.profiles.map((p) => p.model_id) })); }
    catch { /* Selection still works when browser storage is unavailable. */ }
  }, [selected, storageKey, artifact.profiles]);

  const profiles = artifact.profiles.filter((p) => selected.includes(p.model_id));
  const selector = <ModelSelection profiles={artifact.profiles} selected={selected} onChange={setSelected} />;
  const reset = <button className="control" onClick={() => setSelected(restoreSelection(null, artifact.profiles))}>
    {zh ? '恢复默认' : 'Reset to default'}
  </button>;
  if (!analysis) return <ZhEnPreviewLeaderboard artifact={artifact} profiles={profiles} selector={selector} reset={reset} />;

  return <>
    <header className="analysis-header">
      <div>
        <p className="kicker">v0.3 <span /> {zhEnSource(artifact).date} <span /> {history ? (zh ? '原始快照' : 'Original snapshot') : (zh ? '合并目录' : 'Combined catalog')}</p>
        <h1>{zh ? '翻译质量与成本' : 'Translation quality and cost'}</h1>
        <p>{zh ? '简体中文 ↔ 英语' : 'Simplified Chinese ↔ English'} · {profiles.length} / {artifact.profiles.length} {zh ? '条配方' : 'recipes'}
          {' · '}<a href={pageHref('leaderboard', locale, history)}>{zh ? '查看榜单' : 'View leaderboard'}</a></p>
      </div>
      <div>
        <a href={pageHref('analysis', locale, !history)}>{history ? (zh ? '合并目录' : 'Combined catalog') : (zh ? '8 月快照' : 'August snapshot')}</a>
        {selector}
      </div>
    </header>
    {profiles.length > 0 ? <Analysis artifact={{ ...artifact, profiles }} /> :
      <div className="notice">{zh ? '未选择配方。' : 'No recipes selected.'} {reset}</div>}
  </>;
}
