import type { ZhEnDirection, ZhEnPreviewProfile as Profile } from '../types/zhEnPreview';
import { componentScore, coverageTotals, paretoValue } from './v03VisualMetrics';
import { zhEnProfileName } from './zhEnProfileName';

export type Direction = 'overall' | ZhEnDirection;
export const directions: Direction[] = ['overall', 'zh-CN->en', 'en->zh-CN'];
export type SortKey = 'score' | 'soft' | 'hard' | 'coverage' | 'cost' | 'time' | 'tokens';
export type Sort = { key: SortKey; ascending: boolean };
export const defaultSort: Sort = { key: 'score', ascending: false };

export function changeSort(current: Sort, key: SortKey): Sort {
  return { key, ascending: key === current.key ? !current.ascending : ['cost', 'time', 'tokens'].includes(key) };
}

export function measurements(profile: Profile, direction: Direction) {
  const result = direction === 'overall' ? null : profile.directions[direction];
  const { resolved, total } = result?.soft ?? coverageTotals([profile], 'soft');
  return {
    score: result?.score ?? profile.zh_en_score,
    soft: result?.soft.score ?? componentScore(profile, 'soft'),
    hard: result?.hard.score ?? componentScore(profile, 'hard'),
    coverage: total ? resolved / total : null,
    resolved, total,
    cost: paretoValue(profile, 'cost'),
    time: paretoValue(profile, 'latency'),
    tokens: paretoValue(profile, 'tokens'),
  };
}

/** Rank within the chosen direction and selection. Searching and re-sorting
 * never alter that rank. The incoming order breaks exact ties as on the original site. */
export function boardRows(profiles: Profile[], direction: Direction, sort: Sort, search = '') {
  const needle = search.trim().toLowerCase();
  return profiles
    .map((profile) => ({ profile, ...measurements(profile, direction) }))
    .sort((a, b) => b.score - a.score)
    .map((row, i) => ({ ...row, rank: i + 1 }))
    .filter(({ profile }) => !needle ||
      [profile.model_id, profile.model_family, zhEnProfileName(profile), zhEnProfileName(profile, true)]
        .some((value) => value.toLowerCase().includes(needle)))
    .sort((a, b) => {
      const left = a[sort.key];
      const right = b[sort.key];
      if (left === null || right === null) return Number(left === null) - Number(right === null);
      return (sort.ascending ? left - right : right - left) || a.rank - b.rank;
    });
}

export type BoardRow = ReturnType<typeof boardRows>[number];

export function comparisonIds(value: string | null, profiles: Profile[]) {
  const ids = value?.split(',') ?? [];
  return ids.length === 2 && new Set(ids).size === 2 && ids.every((id) => profiles.some((p) => p.model_id === id))
    ? ids : [];
}
