type Position = { x: number; y: number };
type Box = Position & { width: number; height: number };
type Mark = Position & { frontier?: boolean; labelWidth?: number; stackedWidth?: number };
type Placement<T> = Box & { point: T; anchor: Position; stacked: boolean };

const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));

function intersects(a: Position, b: Position, rect: Box) {
  const left = Math.max(rect.x, Math.min(a.x, b.x));
  const right = Math.min(rect.x + rect.width, Math.max(a.x, b.x));
  if (left > right) return false;
  const atX = (x: number) => a.y + (b.y - a.y) * (x - a.x) / (b.x - a.x);
  const y1 = a.x === b.x ? a.y : atX(left);
  const y2 = a.x === b.x ? b.y : atX(right);
  return Math.max(y1, y2) >= rect.y && Math.min(y1, y2) <= rect.y + rect.height;
}

function overlaps(a: Box, b: Box) {
  return a.x < b.x + b.width + 3 && a.x + a.width + 3 > b.x &&
    a.y < b.y + b.height + 2 && a.y + a.height + 2 > b.y;
}

function crosses(a: Position, b: Position, c: Position, d: Position) {
  const side = (u: Position, v: Position, p: Position) => (v.x - u.x) * (p.y - u.y) - (v.y - u.y) * (p.x - u.x);
  return side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0;
}

function nearDot(a: Position, b: Position, dot: Position) {
  // Some models are closer together than the marker radius. Only test
  // the visible part of the leader outside the marker it starts from.
  if (Math.hypot(dot.x - a.x, dot.y - a.y) < 8) return false;
  const dx = b.x - a.x, dy = b.y - a.y;
  const t = clamp(((dot.x - a.x) * dx + (dot.y - a.y) * dy) / (dx * dx + dy * dy), 0, 1);
  return Math.hypot(a.x + dx * t - dot.x, a.y + dy * t - dot.y) < 7;
}

/** Work in rendered pixels. Move only text, never a score or a measurement.
 * Place temporary labels last so hovering cannot rearrange the frontier. */
export function frontierLabels<T extends Mark>(marks: T[], width: number, height: number, top: number) {
  const edge = marks.filter((p) => p.frontier).sort((a, b) => b.x - a.x || a.y - b.y);

  // A dense group may need the space a less constrained neighbour would take.
  function arrange(order: T[]) {
    const labels: Placement<T>[] = [];
    let score = 0;
    for (const point of order) score += place(point, labels);
    return { labels, score };
  }
  const density = (p: T) => edge.filter((q) => Math.hypot(q.x - p.x, q.y - p.y) < 80).length;
  const layouts = [arrange(edge), arrange([...edge].reverse())];
  if (edge.length > 2) layouts.push(arrange([...edge].sort((a, b) => density(b) - density(a))));
  const { labels } = layouts.sort((a, b) => a.score - b.score)[0];
  for (const point of marks) if (!point.frontier && point.labelWidth) place(point, labels);
  return labels;

  function place(point: T, labels: Placement<T>[]) {
    if (!point.labelWidth) return 0;
    const { x, y } = point;
    let best: Placement<T> | undefined;
    let bestCost = Infinity;
    // Try regular and two-line captions in the whitespace nearest to the point.
    for (const stacked of [false, true]) {
      const labelWidth = stacked ? point.stackedWidth : point.labelWidth;
      if (!labelWidth) continue;
      const w = Math.min(width, labelWidth), h = stacked ? 32 : 20;
      const columns = new Set([x - w / 2, x - w + 9, x - 9, x - w - 16, x + 16, x - w - 40, x + 40]
        .map((left) => clamp(left, 0, width - w)));
      for (let gap = 0; gap <= height - top && gap < bestCost + h; gap += 12) {
        const rows = gap === 0 ? [y - h / 2, y - h / 2 - 5, y - h / 2 + 5] : [y - gap - h, y + gap];
        for (const row of rows) for (const left of columns) {
          const rect = { x: left, y: clamp(row, top, height - h - 2), width: w, height: h };
          const endX = clamp(x, rect.x + 4, rect.x + w - 4), endY = clamp(y, rect.y, rect.y + h);
          const distance = Math.hypot(x - endX, y - endY);
          if (distance < 10 || distance >= bestCost) continue;
          let cost = Math.abs(left + w / 2 - x) * .09 + (rect.y > y ? 9 : 0) + (stacked ? 7 : 0);
          // Prefer a longer connector to covering another label, dot or frontier segment.
          if (labels.some((label) => overlaps(rect, label))) cost += 10000;
          if (marks.some((p) => p.x > left - 9 && p.x < left + w + 9 && p.y > rect.y - 8 && p.y < rect.y + h + 8)) cost += 1000;
          if (cost + distance >= bestCost) continue;
          if (edge.some((p, i) => i > 0 && intersects(edge[i - 1], p, rect))) cost += 180;
          if (labels.some((label) => intersects(label.point, label.anchor, rect))) cost += 250;
          const anchors = [endX];
          if (y !== endY) anchors.push(clamp(x - 26, left + 4, left + w - 4), clamp(x + 26, left + 4, left + w - 4));
          for (const ax of anchors) {
            const anchor = { x: ax, y: endY };
            let total = cost + Math.hypot(ax - x, endY - y);
            if (total >= bestCost) continue;
            if (labels.some((label) => intersects(point, anchor, label))) total += 250;
            if (labels.some((label) => crosses(point, anchor, label.point, label.anchor))) total += 100;
            for (const dot of marks) if (nearDot(point, anchor, dot)) total += 170;
            if (total < bestCost) {
              bestCost = total;
              best = { ...rect, point, anchor, stacked };
            }
          }
        }
      }
    }
    if (best) labels.push(best);
    return bestCost;
  }
}
