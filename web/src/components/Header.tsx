import { useEffect, useState } from 'react';
import { ArrowUpRight, Globe2, Menu, Moon, Search, Sun } from 'lucide-react';
import { modelDetailHref } from '../data/modelDetailUrl';
import { zhEnProfileName } from '../data/zhEnProfileName';
import { pageHref, type Page } from '../data/navigation';
import { useI18n } from '../i18n/I18nProvider';
import type { ZhEnPreviewProfile } from '../types/zhEnPreview';
import { VendorLogo } from './VendorLogo';
import { Modal } from './Modal';

export function Header({ page, historical, profiles }: {
  page: Page; historical: boolean; profiles: ZhEnPreviewProfile[];
}) {
  const { locale, setLocale, t } = useI18n();
  const zh = locale === 'zh-CN';
  const [overlay, setOverlay] = useState<'search' | 'menu' | null>(null);
  const [query, setQuery] = useState('');
  const [dark, setDark] = useState(() => {
    try { return localStorage.getItem('aventine-theme') === 'dark'; }
    catch { return false; }
  });
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light';
    try { localStorage.setItem('aventine-theme', dark ? 'dark' : 'light'); }
    catch { /* The current tab still supports both themes. */ }
  }, [dark]);
  useEffect(() => {
    const search = (e: KeyboardEvent) => {
      if (e.key !== '/' || e.altKey || e.metaKey || e.ctrlKey ||
          document.querySelector('dialog[open]') ||
          (e.target instanceof HTMLElement && e.target.matches('input, textarea, select, [contenteditable]'))) return;
      e.preventDefault();
      setOverlay('search');
    };
    window.addEventListener('keydown', search);
    return () => window.removeEventListener('keydown', search);
  }, []);
  const items: [Page, string][] = [
    ['leaderboard', zh ? '排行榜' : 'Leaderboard'],
    ['analysis', zh ? '数据分析' : 'Analysis'],
    ['methodology', zh ? '评测方法' : 'Methodology'],
    ['changelog', zh ? '更新日志' : 'Changelog'],
    ['arena', zh ? '9×9 试点存档' : '9×9 pilot archive'],
  ];
  const links = items.map(([id, label]) =>
    <a key={id} aria-current={page === id ? 'page' : undefined}
      href={pageHref(id, locale, historical && (id === 'analysis' || id === 'leaderboard'))}>{label}</a>);
  const matches = profiles.filter((profile) =>
    [zhEnProfileName(profile, zh), profile.model_family, profile.model_id]
      .some((name) => name.toLowerCase().includes(query.trim().toLowerCase())));
  const github = <a className="icon github" href="https://github.com/Drlinglong/remis-aventine"
    aria-label={t('a11y.github')} target="_blank" rel="noreferrer">
    <svg viewBox="0 0 16 16" width="19" height="19" fill="currentColor" aria-hidden="true">
      <path d="M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z" />
    </svg>
  </a>;
  return (
    <header className="mast">
      <div className="container mast-inner">
        <a className="wordmark" href={pageHref('leaderboard', locale)}>
          <img src={import.meta.env.BASE_URL + 'brand/aventine-mark-gold.svg'} width="52" height="52" alt="" />
          Aventine
        </a>
        <nav className="mast-links" aria-label={zh ? '主导航' : 'Main'}>{links.slice(0, 4)}</nav>
        <div className="mast-actions">
          <button type="button" className="icon" aria-label={t('search.label')} title={t('search.label') + ' (/)'}
            onClick={() => setOverlay('search')}><Search size={18} /></button>
          <button type="button" className="icon lang" aria-label={t('nav.language') + (zh ? ' · English' : ' · 简体中文')}
            onClick={() => setLocale(zh ? 'en' : 'zh-CN')}><Globe2 size={17} />{zh ? 'EN' : '中文'}</button>
          <button type="button" className="icon" aria-label={t('a11y.theme')} aria-pressed={dark}
            onClick={() => setDark((value) => !value)}>{dark ? <Sun size={18} /> : <Moon size={18} />}</button>
          <span className="mast-repo">{github}</span>
          <button type="button" className="icon menu-trigger" aria-label={zh ? '导航' : 'Menu'}
            onClick={() => setOverlay('menu')}><Menu size={21} /></button>
        </div>
      </div>
      {overlay === 'menu' && <Modal title={zh ? '导航' : 'Explore Aventine'} onClose={() => setOverlay(null)}>
        <nav className="menu-links">{links}{github}</nav>
      </Modal>}
      {overlay === 'search' && <Modal title={zh ? '搜索全部评测配方' : 'Find a recipe'}
        onClose={() => { setOverlay(null); setQuery(''); }}>
        <input className="sheet-search" data-focus type="search" aria-label={t('search.label')}
          value={query} placeholder={t('search.placeholder')} onChange={(event) => setQuery(event.target.value)} />
        <div className="recipe-list">{matches.map((profile) =>
          <a key={profile.model_id} href={modelDetailHref(profile.model_id, locale, undefined, undefined, profile.score_version ?? null)}>
            <VendorLogo signals={[profile.model_family, profile.model_id]} fallback={zhEnProfileName(profile)} />
            <span>{zhEnProfileName(profile, zh)}<small>{profile.model_id}</small></span>
            <ArrowUpRight size={16} />
          </a>)}
          {!matches.length && <p>{t('search.empty')}</p>}
        </div>
      </Modal>}
    </header>
  );
}
