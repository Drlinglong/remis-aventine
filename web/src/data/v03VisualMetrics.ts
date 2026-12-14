import type { ZhEnPreviewProfile } from '../types/zhEnPreview';

export type ParetoMetric = 'cost' | 'latency' | 'tokens';

export function componentScore(profile: ZhEnPreviewProfile, kind: 'soft' | 'hard'): number {
  const left = profile.directions['zh-CN->en'][kind].score;
  const right = profile.directions['en->zh-CN'][kind].score;
  return (left + right) / 2;
}

export function coverageTotals(profiles: ZhEnPreviewProfile[], kind: 'soft' | 'hard') {
  return profiles.flatMap((profile) => Object.values(profile.directions)).reduce(
    (sum, direction) => ({
      resolved: sum.resolved + direction[kind].resolved,
      total: sum.total + direction[kind].total,
    }),
    { resolved: 0, total: 0 },
  );
}

export function directionalReliability(profiles: ZhEnPreviewProfile[]) {
  return profiles.flatMap((profile) => {
    const zhEn = profile.directions['zh-CN->en'].hard;
    const enZh = profile.directions['en->zh-CN'].hard;
    if (!zhEn.resolved || !enZh.resolved) return [];
    return [{ profile, zhEn, enZh, gap: Math.abs(zhEn.score - enZh.score) }];
  }).sort((left, right) => right.gap - left.gap);
}

export function median(values: number[]): number | undefined {
  if (values.length === 0) return undefined;
  const ordered = [...values].sort((left, right) => left - right);
  const middle = Math.floor(ordered.length / 2);
  return ordered.length % 2 ? ordered[middle] : (ordered[middle - 1] + ordered[middle]) / 2;
}

export function observedThroughput(profile: ZhEnPreviewProfile): number {
  return profile.telemetry.elapsed_seconds > 0
    ? profile.telemetry.total_tokens / profile.telemetry.elapsed_seconds
    : 0;
}

export function paretoValue(profile: ZhEnPreviewProfile, metric: ParetoMetric): number | null {
  const telemetry = profile.telemetry;
  if (metric === 'cost') {
    const cost = telemetry.cost_usd;
    return telemetry.cost_rank_eligible && cost !== null && Number.isFinite(cost) && cost >= 0 ? cost : null;
  }
  const value = metric === 'latency' ? telemetry.elapsed_seconds : telemetry.total_tokens;
  return Number.isFinite(value) && value > 0 ? value : null;
}

export function paretoFrontier(profiles: ZhEnPreviewProfile[], metric: ParetoMetric): ZhEnPreviewProfile[] {
  const eligible = profiles
    .map((profile) => ({ profile, value: paretoValue(profile, metric) }))
    .filter((point): point is { profile: ZhEnPreviewProfile; value: number } => point.value !== null)
    .sort((left, right) => left.value - right.value || right.profile.zh_en_score - left.profile.zh_en_score);

  let bestScore = -Infinity;
  let bestValue = -Infinity;
  return eligible.flatMap(({ profile, value }) => {
    // Exact ties share a frontier coordinate. A higher resource use at the same score is dominated.
    if (profile.zh_en_score < bestScore || (profile.zh_en_score === bestScore && value !== bestValue)) return [];
    bestScore = profile.zh_en_score;
    bestValue = value;
    return [profile];
  });
}
