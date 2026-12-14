import { readFileSync } from 'node:fs';
import { describe, it, expect } from 'vitest';
import { boardRows, changeSort, comparisonIds, defaultSort, directions, measurements } from './board';
import { buildZhEnCatalog } from './zhEnCatalog';
import { parseZhEnPreview } from './zhEnPreview';
import { publishedVersions, zhEnSource } from './zhEnSource';
import { defaultModelIds } from './modelSelection';
import { pageHref, readView } from './navigation';
import { recordedPair, PILOT_MODEL_IDS } from './pairwiseData';

const sources = publishedVersions.map((score_version) => {
  const file = zhEnSource({ score_version }).filename;
  const raw = JSON.parse(readFileSync(new URL('../../public/data/' + file, import.meta.url), 'utf8'));
  return parseZhEnPreview(raw);
});
const catalog = buildZhEnCatalog(sources[0], ...sources.slice(1));
const all = catalog.profiles;
const ids = defaultModelIds(all);
const visible = all.filter((p) => ids.includes(p.model_id));

describe('published leaderboard', () => {
  it('loads the five expected score versions in order and retains initial placements', () => {
    expect(sources.map((s) => s.score_version)).toEqual(publishedVersions);
    expect(sources.map((s) => s.profiles.length)).toEqual([17, 6, 2, 2, 3]);
    expect(all).toHaveLength(28);
    expect(visible).toHaveLength(23);
    expect(visible.slice(0, 4).map((p) => p.model_id)).toEqual([
      'openai/gpt-5.6-sol-pro', 'openai/gpt-6.2-sol', 'openai/gpt-6.1-terra', 'openai/gpt-6.2-astra',
    ]);
    expect(all.find((p) => p.model_id === 'openai/gpt-5.6-luna')?.score_version).toBe(sources[0].score_version);
  });

  it.each(directions)('takes every %s score directly from its first published file', (dir) => {
    const original = sources.flatMap((s) => s.profiles);
    const sorted = boardRows(all, dir, defaultSort);
    sorted.forEach(({ profile, score, rank }, i) => {
      const raw = original.find((p) => p.model_id === profile.model_id)!;
      expect(score).toEqual(dir === 'overall' ? raw.zh_en_score : raw.directions[dir].score);
      expect(rank).toBe(i + 1);
      if (i) expect(score).toBeLessThanOrEqual(sorted[i - 1].score);
    });
  });

  it('weights directions equally even when the resolved counts differ', () => {
    const sol = visible[1];
    expect(measurements(sol, 'overall')).toMatchObject({ score: 90.9298, resolved: 37, total: 60 });
    expect(measurements(sol, 'overall').soft).toBeCloseTo((84.2105 + 88.8889) / 2, 4);
    expect(measurements(sol, 'zh-CN->en')).toMatchObject({ score: 90.5263, resolved: 19, total: 30 });
    expect(measurements(sol, 'en->zh-CN').cost).toBe(sol.telemetry.cost_usd);
  });

  it('keeps missing costs at the end and never renumbers the score ranks on sort or search', () => {
    const low = changeSort(defaultSort, 'cost');
    const high = changeSort(low, 'cost');
    expect(boardRows(visible, 'overall', low)[0].profile.model_id).toBe('upstage/solar-pro4');
    for (const sort of [low, high]) {
      const rows = boardRows(visible, 'overall', sort);
      expect(rows.slice(-2).every((r) => r.cost === null)).toBe(true);
      expect(rows.slice(0, -2).every((r) => r.cost !== null)).toBe(true);
      expect(boardRows(visible, 'overall', sort, '  TerRa ')[0].rank).toBe(3);
      expect(boardRows(visible, 'overall', sort, 'absent')).toHaveLength(0);
    }
  });

  it('sorts coverage by resolved fraction, and breaks ties by score rank', () => {
    const rows = boardRows(visible, 'overall', changeSort(defaultSort, 'coverage'));
    for (const [i, current] of rows.entries()) {
      if (!i) continue;
      expect(current.coverage).toBeLessThanOrEqual(rows[i - 1].coverage!);
      if (current.coverage === rows[i - 1].coverage) expect(current.rank).toBeGreaterThan(rows[i - 1].rank);
    }
  });

  it('accepts exactly two distinct published identities', () => {
    expect(comparisonIds(ids.slice(0, 2).join(','), all)).toEqual(ids.slice(0, 2));
    for (const invalid of [null, ids[0], ids.join(','), ids[0] + ',unknown', ids[0] + ',' + ids[0]]) {
      expect(comparisonIds(invalid, all)).toEqual([]);
    }
  });
});

describe('public navigation and pilot boundaries', () => {
  it('round-trips the old snapshot and the analysis view inside a Pages subdirectory', () => {
    for (const page of ['leaderboard', 'analysis'] as const) for (const historical of [true, false]) {
      const url = new URL(pageHref(page, 'zh-CN', historical), 'https://example.com/remis-aventine/');
      expect(url.pathname).toBe('/remis-aventine/');
      expect(url.searchParams.get('lang')).toBe('zh-CN');
      expect(readView(url.searchParams)).toEqual({ page, historical });
    }
    expect(readView(new URLSearchParams('view=results')).page).toBe('leaderboard');
    expect(readView(new URLSearchParams('view=history')).historical).toBe(true);
  });

  it('leaves the 21 undocumented pairings empty and mirrors real counts only', () => {
    let count = 0;
    PILOT_MODEL_IDS.forEach((a, i) => PILOT_MODEL_IDS.slice(i + 1).forEach((b) => {
      const forward = recordedPair(a, b);
      const reverse = recordedPair(b, a);
      if (forward) count++;
      expect(forward?.left_wins).toBe(reverse?.right_wins);
      expect(forward?.right_wins).toBe(reverse?.left_wins);
      expect(forward?.cases?.[0].candidate_a).toBe(reverse?.cases?.[0].candidate_b);
    }));
    expect(count).toBe(15);
  });
});
