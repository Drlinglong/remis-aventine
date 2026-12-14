import { lazy, Suspense, useEffect, useMemo, useState } from 'react';
import { Footer } from './components/Footer';
import { Header } from './components/Header';
import { ResultsExplorer } from './components/ResultsExplorer';
import { loadZhEnPreview } from './data/zhEnPreview';
import { buildZhEnCatalog } from './data/zhEnCatalog';
import { publishedVersions, zhEnSource } from './data/zhEnSource';
import { pageHref, readView } from './data/navigation';
import type { ZhEnPreviewArtifact } from './types/zhEnPreview';
import { useI18n } from './i18n/I18nProvider';

const Methodology = lazy(async () => ({ default: (await import('./components/MethodologyView')).MethodologyView }));
const Details = lazy(async () => ({ default: (await import('./components/ModelDetailPage')).ModelDetailPage }));
const Archive = lazy(async () => ({ default: (await import('./components/PairwiseHeatmap')).PairwiseHeatmap }));
const Changes = lazy(async () => ({ default: (await import('./components/ChangelogTimeline')).ChangelogTimeline }));

function usePublication() {
  const [sources, setSources] = useState<ZhEnPreviewArtifact[] | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const requests = publishedVersions.map(async (score_version) => {
      const file = zhEnSource({ score_version }).filename;
      const artifact = await loadZhEnPreview(controller.signal, file);
      return artifact?.score_version === score_version ? artifact : null;
    });
    Promise.allSettled(requests).then((results) => {
      if (!controller.signal.aborted) {
        setSources(results.flatMap((row) => row.status === 'fulfilled' && row.value ? [row.value] : []));
      }
    });
    return () => controller.abort();
  }, []);
  // A missing early round could otherwise silently promote rechecks into official rows.
  const catalog = useMemo(() => sources?.length === publishedVersions.length
    ? buildZhEnCatalog(sources[0], ...sources.slice(1)) : null, [sources]);
  return { sources, catalog };
}

export default function App() {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const query = new URLSearchParams(window.location.search);
  const { page, historical } = readView(query);
  const modelId = query.get('model');
  const version = query.get('score_version');
  const { sources, catalog } = usePublication();
  const original = sources?.find((source) => source.score_version === publishedVersions[0]);
  const result = historical ? original : catalog;
  const versions = sources?.filter((source) => source.profiles.some((p) => p.model_id === modelId)) ?? [];
  const detail = version ? versions.find((source) => source.score_version === version) : catalog && versions[0];
  const loading = <p className="notice" role="status">{zh ? '正在读取公开成绩…' : 'Loading published results…'}</p>;
  const back = pageHref('leaderboard', locale, historical);

  useEffect(() => {
    const titles = zh
      ? { leaderboard: '游戏本地化翻译榜', analysis: '数据分析', methodology: '评测方法', arena: '试点评测', changelog: '更新日志' }
      : { leaderboard: 'Game localization leaderboard', analysis: 'Analysis', methodology: 'Methodology', arena: 'Pilot archive', changelog: 'Changelog' };
    document.title = (modelId || titles[page]) + ' · Aventine';
  }, [zh, page, modelId]);

  function content() {
    if (!modelId && page === 'arena') return <Archive />;
    if (!modelId && page === 'changelog') return <Changes />;
    if (!sources) return loading;
    if (modelId && detail) return (
      <Details artifact={detail} versions={versions}
        profile={detail.profiles.find((p) => p.model_id === modelId)!}
        onBack={() => window.location.assign(back)} />
    );
    if (!modelId && page === 'methodology') return <Methodology sources={sources} />;
    if (modelId || !result) return (
      <div className="notice" role="alert">
        <h1>{modelId ? (zh ? '未找到指定版本的配方' : 'Recipe or version unavailable')
          : (zh ? '公开数据不完整，暂不显示排名' : 'Rankings unavailable while source files are missing')}</h1>
        <p>{publishedVersions.filter((id) => !sources.some((s) => s.score_version === id))
          .map((id) => zhEnSource({ score_version: id }).filename).join(' · ')}</p>
        <a href={window.location.href}>{zh ? '重试' : 'Retry'}</a>
        <a href={pageHref('methodology', locale)}>{zh ? '查看数据来源' : 'View sources'}</a>
        {modelId && <a href={back}>{zh ? '返回榜单' : 'Leaderboard'}</a>}
        {original && !historical && <a href={pageHref('leaderboard', locale, true)}>{zh ? '8 月快照' : 'August snapshot'}</a>}
      </div>
    );
    return <ResultsExplorer artifact={result} analysis={page === 'analysis'} />;
  }

  return (
    <>
      <a className="skip" href="#main">{zh ? '跳至正文' : 'Skip to content'}</a>
      <Header page={page} historical={historical} profiles={catalog?.profiles ?? original?.profiles ?? []} />
      <main id="main" className="container"><Suspense fallback={loading}>{content()}</Suspense></main>
      <Footer sources={sources ?? []} />
    </>
  );
}
