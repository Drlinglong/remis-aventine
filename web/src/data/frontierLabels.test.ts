import { describe, expect, it } from 'vitest';
import { frontierLabels } from './frontierLabels';

describe('efficiency chart label layout', () => {
  const points = [
    { x: 12, y: 230, frontier: true, labelWidth: 123 },
    { x: 126, y: 34, frontier: true, labelWidth: 135, stackedWidth: 84 },
    { x: 144, y: 33, frontier: true, labelWidth: 132, stackedWidth: 72 },
    { x: 223, y: 32, frontier: true, labelWidth: 136, stackedWidth: 90 },
    { x: 180, y: 120, frontier: false },
  ];

  it('does not move persistent labels when a temporary label is shown', () => {
    const fixed = frontierLabels(points, 232, 368, -56);
    const hover = frontierLabels(points.map((p) => p.frontier ? p : { ...p, labelWidth: 112 }), 232, 368, -56);
    expect(fixed).toHaveLength(4);
    expect(hover).toHaveLength(5);
    expect(hover.slice(0, 4)).toEqual(fixed);
    expect(hover.at(-1)?.point.frontier).toBe(false);
  });

  it('keeps distinct labels for coincident points, including at the plot edges', () => {
    const ties = [0, 0, 230, 230].map((x, i) => ({ id: i, x, y: x, frontier: true, labelWidth: 130, stackedWidth: 75 }));
    const labels = frontierLabels(ties, 230, 230, -56);
    expect(labels.map(({ point }) => point.id).sort()).toEqual([0, 1, 2, 3]);
    for (const [i, label] of labels.entries()) {
      expect(label.x).toBeGreaterThanOrEqual(0);
      expect(label.x + label.width).toBeLessThanOrEqual(230);
      expect(label.y).toBeGreaterThanOrEqual(-56);
      expect(label.y + label.height).toBeLessThanOrEqual(230);
      for (const other of labels.slice(i + 1)) {
        expect(label.x + label.width <= other.x || other.x + other.width <= label.x ||
          label.y + label.height <= other.y || other.y + other.height <= label.y).toBe(true);
      }
    }
  });
});
