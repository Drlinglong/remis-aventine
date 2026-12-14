import { useRef } from 'react';
import { Download } from 'lucide-react';
import { FrontierLabels } from './FrontierLabels';
import { useI18n } from '../i18n/I18nProvider';
import type { ZhEnPreviewProfile as Profile, ZhEnPreviewArtifact } from '../types/zhEnPreview';
import { zhEnSource } from '../data/zhEnSource';
import { zhEnBaseName } from '../data/zhEnProfileName';
import { reasoningLabel } from '../data/executionSettings';
import { paretoValue, type ParetoMetric } from '../data/v03VisualMetrics';

type Axis = { title: string; ticks: { position: number; label: string }[] };
type ExportProps = {
  x: Axis; y: Axis;
  points: { profile: Profile; x: number; y: number; label: string; frontier: boolean; estimated: boolean }[];
  metric: ParetoMetric; frontier: Profile[];
  versions: ZhEnPreviewArtifact['score_version'][]; total: number;
};

// Use the exact same projected coordinates and eligible points as the interactive plot.
// Text nodes are serialized by the browser. The file has no external dependencies.
export function FrontierExport({ x, y, points, metric, frontier, total, versions }: ExportProps) {
  const ref = useRef<SVGSVGElement>(null);
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const releaseDates = versions.map((score_version) => zhEnSource({ score_version }).date);
  const title = {
    cost: zh ? '翻译质量与生成费用' : 'Translation quality and generation cost',
    latency: zh ? '翻译质量与耗时' : 'Translation quality and elapsed time',
    tokens: zh ? '翻译质量与 Token 用量' : 'Translation quality and token usage',
  }[metric];
  const ink = '#22251f', muted = '#575c53', gold = '#ac7c29', teal = '#14685c', paper = '#fcfaf4';
  const px = (v: number) => 90 + v * 6.8;
  const py = (v: number) => 575 - v * 3.85;
  const edge = frontier.map((p) => points.find((dot) => dot.profile === p)!);
  const estimates = points.some((dot) => dot.estimated);
  const footer = Math.max(674, 208 + edge.length * 54);
  const download = () => {
    const blob = new Blob([new XMLSerializer().serializeToString(ref.current!)], { type: 'image/svg+xml;charset=utf-8' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'aventine-v03-' + metric + '-' + locale + '.svg';
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  return <>
    <button type="button" className="analysis-download" onClick={download}>
      <Download size={14} aria-hidden="true" />{zh ? '下载 SVG 图表' : 'Download SVG'}
    </button>
    <div hidden>
      <svg ref={ref} xmlns="http://www.w3.org/2000/svg" viewBox={'0 0 1200 ' + (footer + 106)}
        width="1200" height={footer + 106} role="img" fontFamily="Arial, Microsoft YaHei, sans-serif"
        fontSize="15" fill={ink}>
        <title>{title} · Aventine v0.3</title>
        <desc>{points.map((dot) => dot.label).join(' | ')}</desc>
        <rect width="100%" height="100%" fill={paper} />
        <path d="M48 36H89" stroke={gold} strokeWidth="3" />
        <text x="103" y="41" fontSize="14" fontWeight="bold" letterSpacing="2" fill="#805816">AVENTINE   /   v0.3</text>
        <text x="1150" y="41" textAnchor="end" fill={muted}>
          {zh ? '游戏本地化 · 简体中文 ↔ 英语' : 'Game localization   ·   Simplified Chinese ↔ English'}
        </text>
        <text x="46" y="98" fontFamily="Georgia, SimSun, serif" fontSize="43">{title}</text>
        <text x={px(0)} y="155" fontWeight="bold">{y.title}</text>
        <circle cx="384" cy="150" r="5" fill={gold} />
        <text x="398" y="155">{zh ? '配方' : 'Recipe'}</text>
        <path d="M489 150H515" stroke={teal} strokeWidth="3" />
        <text x="524" y="155">{zh ? '前沿' : 'Frontier'}</text>
        {estimates && <>
          <circle cx="620" cy="150" r="5" fill={paper} stroke={gold} strokeWidth="2" />
          <text x="634" y="155">{zh ? '估算费用' : 'Estimated cost'}</text>
        </>}
        {y.ticks.map((tick) => <g key={tick.position}>
          <path d={'M90 ' + py(tick.position) + 'h680'} stroke="#d7d2c6" />
          <text x="74" y={py(tick.position) + 5} textAnchor="end" fill={muted}>{tick.label}</text>
        </g>)}
        {x.ticks.map((tick) => <g key={tick.position}>
          <path d={'M' + px(tick.position) + ' 190v385'} stroke="#e6dfd2" />
          <text x={px(tick.position)} y="603" textAnchor="middle" fill={muted}>{tick.label}</text>
        </g>)}
        <text x="430" y="641" textAnchor="middle" fontWeight="bold">{x.title}</text>
        <polyline points={edge.map((p) => px(p.x) + ',' + py(p.y)).join(' ')} fill="none" stroke={teal} strokeWidth="2.5" />
        <g transform="translate(90 190)"><FrontierLabels points={points} width={680} height={385} print /></g>
        {points.map((dot) => <circle key={dot.profile.model_id} cx={px(dot.x)} cy={py(dot.y)}
          r={dot.frontier ? 6 : 4.5} stroke={dot.frontier ? teal : gold}
          strokeWidth="2" fill={dot.estimated ? paper : dot.frontier ? teal : gold}><title>{dot.label}</title></circle>)}
        <text x="826" y="155" fontWeight="bold" fill={teal}>{zh ? '前沿配方 · 按资源用量排列' : 'Frontier recipes by resource use'}</text>
        {edge.map(({ profile, estimated }, i) => {
          const value = paretoValue(profile, metric)!;
          const usage = metric === 'cost' ? '$' + value.toFixed(4) :
            metric === 'latency' ? (value / 60).toFixed(1) + ' min' : value.toLocaleString(locale) + ' tok';
          const name = zhEnBaseName(profile);
          return <g key={profile.model_id} transform={'translate(826 ' + (179 + i * 54) + ')'}>
            <path d="M0 0H325" stroke="#d7d2c6" />
            <text y="21" fontWeight="bold" fontSize={name.length > 28 ? 13 : 15}>{name}</text>
            <text y="41" fontSize="14" fill={muted}>{reasoningLabel(profile, zh)} · {estimated && '≈ '}{usage}</text>
            <text x="325" y="40" textAnchor="end" fontFamily="Consolas, monospace" fontSize="18" fontWeight="bold" fill={teal}>{profile.zh_en_score.toFixed(2)}</text>
          </g>;
        })}
        <path d={'M48 ' + footer + 'h1104'} stroke={ink} />
        <g transform={'translate(48 ' + (footer + 29) + ')'} fill={muted} fontSize="14">
          <text>{zh ? '入图配方 ' : 'Recipes plotted '}{points.length}/{total} · {zh ? '整次双向运行' : 'Full bilingual run'}
            {versions.length > 1 && (zh ? ' · 不同版本的对手和裁判可能不同，跨版本比较仅供参考。' : ' · Cross-version results are exploratory. Opponents and judges can differ.')}</text>
          <text y="26">{zh ? '来源' : 'Source'} · drlinglong.github.io/remis-aventine/ · {releaseDates.join('  /  ')}</text>
        </g>
      </svg>
    </div>
  </>;
}
