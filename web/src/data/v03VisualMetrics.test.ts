import { describe, expect, it } from 'vitest';
import { componentScore, coverageTotals, directionalReliability, median, observedThroughput, paretoFrontier, paretoValue } from './v03VisualMetrics';
import type { ZhEnPreviewProfile } from '../types/zhEnPreview';

function profile(id: string, score: number, cost: number, tokens = 100, seconds = 10): ZhEnPreviewProfile {
  const measure = { coverage: 1, points: score, resolved: 1, score, total: 1 };
  return {
    directions: {
      'en->zh-CN': { hard: measure, score, soft: measure },
      'zh-CN->en': { hard: measure, score, soft: measure },
    },
    execution_identity_sha256: id,
    model_family: 'test',
    model_id: id,
    telemetry: { cost_rank_eligible: true, cost_usd: cost, elapsed_seconds: seconds, total_tokens: tokens },
    zh_en_score: score,
  };
}

describe('v0.3 visual metrics', () => {
  it('derives observed throughput from the published telemetry', () => {
    expect(observedThroughput(profile('fast', 80, 1, 420, 12))).toBe(35);
  });

  it('keeps only profiles that improve quality as cost rises', () => {
    const profiles = [profile('cheap', 60, 0.1), profile('dominated', 55, 0.2), profile('best', 80, 0.3)];
    expect(paretoFrontier(profiles, 'cost').map((item) => item.model_id)).toEqual(['cheap', 'best']);
  });

  it('keeps exact frontier ties and excludes dominated scores at equal cost', () => {
    const profiles = [profile('low', 55, 0.1), profile('high', 60, 0.1), profile('same', 60, 0.1), profile('expensive', 60, 0.2)];
    expect(paretoFrontier(profiles, 'cost').map((item) => item.model_id)).toEqual(['high', 'same']);
  });

  it('uses rankable USD costs and valid telemetry only', () => {
    const local = profile('local', 80, 0);
    local.telemetry.cost_rank_eligible = false;
    const missing = profile('missing', 90, 1, 0, 0);
    missing.telemetry.cost_usd = null;
    const free = profile('free', 20, 0);
    expect(paretoFrontier([local, missing, free], 'cost')).toEqual([free]);
    expect(paretoFrontier([local], 'cost')).toEqual([]);
    expect(paretoValue(missing, 'tokens')).toBeNull();
    expect(paretoValue(missing, 'latency')).toBeNull();
  });

  it('uses equally weighted direction scores and counts published resolved entries', () => {
    const uneven = profile('uneven', 80, 1);
    uneven.directions['en->zh-CN'].hard = { coverage: 1, score: 100, total: 4, resolved: 4, points: 4 };
    const missing = profile('missing', 40, 1);
    missing.directions['en->zh-CN'].hard = { coverage: 0, score: 0, total: 3, resolved: 0, points: 0 };
    expect(componentScore(uneven, 'hard')).toBe(90);
    expect(coverageTotals([uneven, missing], 'hard')).toEqual({ resolved: 6, total: 9 });
    expect(directionalReliability([uneven, missing]).map(({ gap }) => gap)).toEqual([20]);
    expect(median([20, 4, 6, 8])).toBe(7);
    expect(median([])).toBeUndefined();
  });
});
