import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import data from './delimitation.json';

const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);

describe('delimitation data', () => {
  it('has all 28 states and 8 Union Territories with 543 seats today', () => {
    expect(data.units).toHaveLength(36);
    expect(new Set(data.units.map((u) => u.id)).size).toBe(36);
    expect(sum(data.units.map((u) => u.now))).toBe(543);
  });

  it('adds exactly 50% to every allocation, 814.5 seats before any rounding', () => {
    for (const u of data.units) expect(u.after).toBe(u.now * 1.5);
    expect(sum(data.units.map((u) => u.after))).toBe(814.5);
  });

  it('matches PRS projections for seats by 2011 population (548 after rounding)', () => {
    const byId = Object.fromEntries(data.units.map((u) => [u.id, u]));
    expect(sum(data.units.map((u) => u.byPop))).toBe(548);
    expect(byId.UP.byPop).toBe(89);
    expect(byId.TN.byPop).toBe(32);
    expect(byId.KL.byPop).toBe(15);
    expect(byId.AP.byPop + byId.TG.byPop).toBe(38);
  });

  it('adds up to the 2011 Census total', () => {
    expect(sum(data.units.map((u) => u.pop2011))).toBe(1210854977);
  });

  it('covers every map unit once in the freeze series, with census totals that add up', () => {
    const members = data.freeze.units.flatMap((f) => f.members).sort();
    expect(members).toEqual(data.units.map((u) => u.id).sort());
    expect(sum(data.freeze.units.map((f) => f.seats))).toBe(543);
    for (const year of data.freeze.years) {
      const total = sum(data.freeze.units.map((f) => (f.pop as Record<string, number>)[year]));
      expect(Math.abs(total - (data.freeze.total as Record<string, number>)[year])).toBeLessThanOrEqual(5000);
    }
  });

  it('keeps regional seat totals consistent with each delimitation', () => {
    const totals = data.history.steps.map((s) => sum(Object.values(s.seats)));
    expect(totals).toEqual([503, 521, 542, 543]);
  });

  it('has a map shape for every state and UT, in both maps', () => {
    for (const file of ['delim-map-freeze.hbs', 'delim-map-seats.hbs']) {
      const svg = readFileSync(resolve(__dirname, '../components', file), 'utf8');
      for (const u of data.units) expect(svg).toContain(`<path data-st="${u.id}"`);
      expect(svg).not.toContain('{{');
    }
  });

  it('ships a CSV with one row per state and UT plus an India total', () => {
    const csv = readFileSync(resolve(__dirname, '../../public/portfolio/delimitation/delimitation_seats.csv'), 'utf8').trim().split('\n');
    expect(csv).toHaveLength(38);
    expect(csv.at(-1)).toMatch(/^All India,/);
  });
});
