import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

// Labels are 12px semibold Inter; 7px a character is a safe upper bound for these names.
const CHAR_WIDTH = 7;
const LABEL_HEIGHT = 12;

const svg = readFileSync(resolve(__dirname, '../components/stm-scatter.hbs'), 'utf8');

const circles = [
  ...svg.matchAll(/<circle class="(?:gets|gives)" cx="([\d.]+)" cy="([\d.]+)" r="([\d.]+)"><title>([^:<]+):/g),
].map((m) => ({ cx: Number(m[1]), cy: Number(m[2]), r: Number(m[3]), name: m[4] }));

const labels = [
  ...svg.matchAll(/<text class="lbl" x="([\d.]+)" y="([\d.]+)" text-anchor="(start|middle|end)">([^<]+)<\/text>/g),
].map((m) => {
  const width = m[4].length * CHAR_WIDTH;
  const x = Number(m[1]);
  const left = m[3] === 'start' ? x : m[3] === 'end' ? x - width : x - width / 2;
  const bottom = Number(m[2]) + 2;
  return { name: m[4], left, right: left + width, top: bottom - LABEL_HEIGHT, bottom };
});

type Box = (typeof labels)[number];

const hitsCircle = (b: Box, c: (typeof circles)[number]) => {
  const nx = Math.max(b.left, Math.min(c.cx, b.right));
  const ny = Math.max(b.top, Math.min(c.cy, b.bottom));
  return Math.hypot(nx - c.cx, ny - c.cy) < c.r;
};

const overlap = (a: Box, b: Box) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

describe('seats, taxes and money scatter labels', () => {
  it('finds the circles and the labels', () => {
    expect(circles).toHaveLength(28);
    expect(labels.length).toBeGreaterThanOrEqual(14);
  });

  it('keeps every label off every circle', () => {
    const clashes = labels.flatMap((l) => circles.filter((c) => hitsCircle(l, c)).map((c) => `${l.name} on ${c.name}`));
    expect(clashes).toEqual([]);
  });

  it('keeps labels apart from each other', () => {
    const clashes = labels.flatMap((a, i) => labels.slice(i + 1).filter((b) => overlap(a, b)).map((b) => `${a.name} and ${b.name}`));
    expect(clashes).toEqual([]);
  });
});
