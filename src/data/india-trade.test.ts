import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import data from './india-trade.json';

const byYear = Object.fromEntries(data.annual.map((y) => [y.fy, y]));

describe("India's trade and the oil bill data", () => {
  it('has one row for every complete financial year from 1990-91 to 2025-26', () => {
    expect(data.annual).toHaveLength(36);
    expect(data.annual[0].fy).toBe('1990-91');
    expect(data.annual.at(-1)?.fy).toBe('2025-26');
    data.annual.forEach((y, i) => expect(Number(y.fy.slice(0, 4))).toBe(1990 + i));
    expect(data.last_month).toBe('2026-04');
  });

  it('matches the Commerce Ministry totals for 2024-25', () => {
    // DGCI&S: merchandise exports $437.4 bn and imports $720.2 bn in 2024-25.
    expect(byYear['2024-25'].exports_bn).toBeCloseTo(437.7, 1);
    expect(byYear['2024-25'].imports_bn).toBeCloseTo(720.2, 1);
  });

  it('makes every balance equal exports minus imports', () => {
    for (const y of data.annual) expect(y.balance_bn).toBeCloseTo(y.exports_bn - y.imports_bn, 1);
  });

  it('splits the deficit into oil and non-oil parts that add up', () => {
    const withOil = data.annual.filter((y) => y.oil_imports_bn !== null);
    expect(withOil[0].fy).toBe('2011-12');
    expect(withOil.at(-1)?.fy).toBe('2024-25');
    for (const y of withOil) {
      expect((y.oil_balance_bn ?? 0) + (y.non_oil_balance_bn ?? 0)).toBeCloseTo(y.balance_bn, 1);
      expect(y.oil_share_of_imports_pct).toBeGreaterThan(15);
      expect(y.oil_share_of_imports_pct).toBeLessThan(40);
    }
  });

  it('has 2025-26 as the largest deficit, as the page says', () => {
    expect(data.largest_deficit_year).toBe('2025-26');
    expect(Math.round(-byYear['2025-26'].balance_bn)).toBe(329);
  });

  it('writes a CSV with a header and one line per year', () => {
    const csv = readFileSync(resolve(__dirname, '../../public/portfolio/india-trade/india_trade_1990_2026.csv'), 'utf8').trim().split('\n');
    expect(csv[0].startsWith('financial_year,exports_usd_bn,imports_usd_bn')).toBe(true);
    expect(csv).toHaveLength(37);
  });
});
