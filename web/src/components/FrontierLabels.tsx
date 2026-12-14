import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { frontierLabels } from '../data/frontierLabels';
import { reasoningLabel } from '../data/executionSettings';
import { zhEnBaseName } from '../data/zhEnProfileName';
import { useI18n } from '../i18n/I18nProvider';
import type { ZhEnPreviewProfile as Profile } from '../types/zhEnPreview';

type Point = { x: number; y: number; profile: Profile; frontier?: boolean };
type LabelProps = { points: Point[]; active?: Profile; inspect?: Profile };
const font = 'Arial, Microsoft YaHei, sans-serif';

// Share the label geometry with the standalone SVG. The unlabelled dots still
// participate in collision checks, even when the reader has not selected one.
export function FrontierLabels({ points, active, inspect, width, height, print = false }: LabelProps & {
  width: number; height: number; print?: boolean;
}) {
  const { locale } = useI18n();
  const measure = useMemo(() => document.createElement('canvas').getContext('2d')!, []);
  const size = width < 420 ? 11 : 12;
  measure.font = 'bold ' + size + 'px ' + font;
  const marks = points.map(({ x, y, profile, frontier }) => {
    const model = zhEnBaseName(profile);
    const effort = '(' + reasoningLabel(profile, locale === 'zh-CN') + ')';
    const name = model + ' ' + effort;
    const labelWidth = frontier || inspect === profile ? Math.ceil(measure.measureText(name).width) + 10 : undefined;
    const stackedWidth = labelWidth && Math.ceil(Math.max(measure.measureText(model).width, measure.measureText(effort).width)) + 10;
    return { name, model, effort, profile, frontier, labelWidth, stackedWidth, x: x * width / 100, y: (100 - y) * height / 100 };
  });
  const labels = frontierLabels(marks, width, height, print ? -15 : width < 420 ? -56 : -27);
  const paper = print ? '#fcfaf4' : 'var(--bg-card)';
  const teal = print ? '#14685c' : 'var(--analysis-teal)';
  return <g fontFamily={font} fontSize={size} fontWeight="bold" pointerEvents="none" aria-hidden="true">
    {labels.map(({ point, x, y, width: w, height: h, anchor, stacked }) => {
      const selected = !print && point.profile === active;
      const color = point.frontier ? teal : 'var(--text-primary)';
      return <g key={point.profile.execution_identity_sha256}
        className={point.frontier ? 'frontier-label' : 'inspection-label'} data-model={point.profile.model_id}>
        <line x1={point.x} y1={point.y} x2={anchor.x} y2={anchor.y} stroke={color} strokeOpacity=".65" />
        <rect x={x} y={y} width={w} height={h} fill={selected ? color : paper} rx="3" />
        {stacked
          ? <text textAnchor="middle" fill={selected ? paper : color}>
              <tspan x={x + w / 2} y={y + 13}>{point.model}</tspan>
              <tspan x={x + w / 2} y={y + 26} fontWeight="normal">{' ' + point.effort}</tspan>
            </text>
          : <text x={x + w / 2} y={y + h / 2 + size * .34} textAnchor="middle"
              fill={selected ? paper : color} textLength={w - 10} lengthAdjust="spacingAndGlyphs">{point.name}</text>}
      </g>;
    })}
  </g>;
}

export function LiveFrontierLabels(props: LabelProps) {
  const ref = useRef<SVGSVGElement>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  useLayoutEffect(() => {
    const svg = ref.current!;
    const update = () => setSize({ width: svg.clientWidth, height: svg.clientHeight });
    update();
    const observer = new ResizeObserver(update);
    observer.observe(svg);
    return () => observer.disconnect();
  }, []);
  return <svg className="analysis-labels" ref={ref} aria-hidden="true">
    {size.width > 0 && <FrontierLabels {...props} {...size} />}
  </svg>;
}
