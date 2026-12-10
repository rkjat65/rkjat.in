import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import data from './rupee-reserves.json';

const byYear = Object.fromEntries(data.years.map((y) => [y.year, y]));

describe('The rupee and the reserves data', () => {
  it('covers the reference rates and the weekly reserves to their last dates', () => {
    expect(data.rates_first_day).toBe('1998-08-25');
    expect(data.rates_last_day).toBe('2025-11-13');
    expect(data.reserves_first_week).toBe('2001-04-06');
    expect(data.reserves_last_week).toBe('2026-05-15');
    expect(data.years.map((y) => y.year)).toEqual(Array.from({ length: 29 }, (_, i) => 1998 + i));
  });

  it('matches known RBI reference rates and reserves', () => {
    expect(data.rate_first).toBeCloseTo(42.5007, 4);
    expect(data.rate_last).toBeCloseTo(88.716, 3);
    expect(data.weakest).toEqual({ date: '2025-11-03', usd: 88.7932 });
    expect(data.largest_day_fall.date).toBe('2013-08-28');
    expect(data.reserves_peak).toEqual({ date: '2026-02-27', bn: 728.5 });
    expect(data.reserves_2022_low).toEqual({ date: '2022-10-21', bn: 524.5 });
  });

  it('marks the part years and keeps every full year of rates whole', () => {
    expect(byYear[1998].rate_part_year).toBe(true);
    expect(byYear[2025].rate_part_year).toBe(true);
    expect(byYear[2026].reserves_part_year).toBe(true);
    for (const y of data.years.filter((r) => r.year > 1998 && r.year < 2025)) {
      expect(y.rate_part_year).toBe(false);
      expect(y.rate_days).toBeGreaterThan(230);
      expect(y.usd_low).toBeLessThanOrEqual(y.usd_avg!);
      expect(y.usd_avg).toBeLessThanOrEqual(y.usd_high!);
    }
  });

  it('keeps gold and foreign currency assets inside the total', () => {
    for (const y of data.years.filter((r) => r.reserves_end_bn !== undefined)) {
      expect(y.fca_end_bn! + y.gold_end_bn!).toBeLessThanOrEqual(y.reserves_end_bn! + 0.2);
      expect(y.gold_share_pct).toBeCloseTo((y.gold_end_bn! / y.reserves_end_bn!) * 100, 0);
    }
  });

  it('works out import cover from the trade story for every year with both', () => {
    expect(data.import_cover[0].fy).toBe('2001-02');
    expect(data.import_cover.at(-1)?.fy).toBe('2025-26');
    for (const c of data.import_cover) {
      expect(Math.abs(c.months - c.reserves_bn / (c.imports_bn / 12))).toBeLessThan(0.1);
      expect(c.week.slice(5, 7)).toBe('03');
    }
  });

  it('compares every currency over the same years', () => {
    expect(new Set(data.currencies_since.map((c) => `${c.from_year}-${c.to_year}`)).size).toBe(1);
    expect(data.currencies_since.find((c) => c.key === 'usd')?.rise_pct).toBeCloseTo(93, 0);
  });

  it('ships the yearly CSV with one row a year', () => {
    const csv = readFileSync(resolve(__dirname, '../../public/portfolio/rupee-reserves/rupee_reserves_by_year.csv'), 'utf8');
    const lines = csv.trim().split('\n');
    expect(lines[0].startsWith('year,rupees_per_usd_average')).toBe(true);
    expect(lines).toHaveLength(data.years.length + 1);
  });
});
