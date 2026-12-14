import type { ZhEnPreviewArtifact } from '../types/zhEnPreview';

export const NOVEMBER_SCORE_VERSION = 'v0.3-zh-en-anchors-20261125-v1';
export const NOVEMBER_REPORT = 'https://github.com/Drlinglong/remis-aventine/blob/main/docs/zh-en-fixed-anchor-panel-20261125.md';
export const OPENAI_COST_METHOD = 'https://github.com/Drlinglong/remis-aventine/blob/main/docs/zh/developer/openai-generation-cost-estimates.md';

export function zhEnSource(artifact?: Pick<ZhEnPreviewArtifact, 'score_version'> | null) {
  switch (artifact?.score_version) {
    case NOVEMBER_SCORE_VERSION:
      return { filename: 'v03-zh-en-anchors-20261125.json', date: '2026-11-25' };
    case 'v0.3-zh-en-anchors-20261009-v1':
      return { filename: 'v03-zh-en-anchors-20261009.json', date: '2026-10-09' };
    case 'v0.3-zh-en-anchors-local-20261001-v1':
      return { filename: 'v03-zh-en-anchors-local-20261001.json', date: '2026-10-01' };
    case 'v0.3-zh-en-anchors-20260925-v1':
      return { filename: 'v03-zh-en-anchors-20260925.json', date: '2026-09-25' };
    default:
      return { filename: 'v03-zh-en-results.json', date: '2026-08-30' };
  }
}

/** The order matters. A recheck must never replace a published placement. */
export const publishedVersions: ZhEnPreviewArtifact['score_version'][] = [
  'v0.3-zh-en-60soft-40hard',
  'v0.3-zh-en-anchors-20260925-v1',
  'v0.3-zh-en-anchors-local-20261001-v1',
  'v0.3-zh-en-anchors-20261009-v1',
  NOVEMBER_SCORE_VERSION,
];
