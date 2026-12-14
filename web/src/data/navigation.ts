import type { Locale } from '../i18n/I18nProvider';

export type Page = 'leaderboard' | 'analysis' | 'methodology' | 'arena' | 'changelog';

export function readView(query: URLSearchParams) {
  const view = query.get('view');
  const page: Page = view === 'analysis' || view === 'methodology' || view === 'changelog' || view === 'arena'
    ? view : 'leaderboard';
  return { page, historical: view === 'history' || query.get('cohort') === 'history' };
}

// Keep the current document path. Both Pages subdirectories and index.html work.
export function pageHref(page: Page, lang: Locale, historical = false) {
  const params = new URLSearchParams({ lang });
  if (page !== 'leaderboard') params.set('view', page);
  if (historical) params.set(page === 'leaderboard' ? 'view' : 'cohort', 'history');
  return '?' + params.toString();
}
