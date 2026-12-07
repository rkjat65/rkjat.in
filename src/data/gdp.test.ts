import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import data from './gdp.json';

const byYear = Object.fromEntries(data.years.map((y) => [y.year, y]));

describe('75 years of GDP data', () => {
  it('has one row for every year from 1950-51 to 2025-26', () => {
    expect(data.years).toHaveLength(76);
    expect(data.years[0].year).toBe('1950-51');
    expect(data.years.at(-1)?.year).toBe('2025-26');
    data.years.forEach((y, i) => expect(Number(y.year.slice(0, 4))).toBe(1950 + i));
  });

  it('joins the two series at 2022-23, at the new base level', () => {
    expect(byYear['2022-23'].gdp).toBeCloseTo(261.176, 3);
    expect(byYear['2022-23'].pci).toBe(159557);
    for (const y of data.years) expect(y.series).toBe(Number(y.year.slice(0, 4)) >= 2023 ? '2022-23 base' : '2011-12 base');
  });

  it('keeps the growth rates NSO published', () => {
    const headline: Record<string, number> = {
      '1979-80': -5.2, '1991-92': 1.1, '2008-09': 3.1, '2019-20': 3.9, '2020-21': -5.8, '2021-22': 9.7,
      '2022-23': 7.6, '2023-24': 7.2, '2024-25': 7.1, '2025-26': 7.7,
    };
    for (const [year, growth] of Object.entries(headline)) expect(Math.abs((byYear[year].growth ?? 0) - growth)).toBeLessThan(0.06);
  });

  it('makes each growth rate match the levels', () => {
    for (let i = 1; i < data.years.length; i += 1) {
      const implied = (data.years[i].gdp / data.years[i - 1].gdp - 1) * 100;
      expect(Math.abs(implied - (data.years[i].growth ?? 0))).toBeLessThan(0.05);
    }
  });

  it('has population rising every year, from 359 million to 1,421 million', () => {
    for (let i = 1; i < data.years.length; i += 1) expect(data.years[i].pop).toBeGreaterThan(data.years[i - 1].pop);
    expect(data.years[0].pop).toBe(359);
    expect(data.years.at(-1)?.pop).toBe(1421);
  });

  it('covers every growth year exactly once across the eras', () => {
    expect(data.eras.reduce((n, e) => n + e.years, 0)).toBe(75);
    for (let i = 1; i < data.eras.length; i += 1) {
      expect(Number(data.eras[i].first.slice(0, 4))).toBe(Number(data.eras[i - 1].last.slice(0, 4)) + 1);
    }
  });

  it('has sector shares that add to 100', () => {
    for (const s of data.sectors) expect(s.agri + s.industry + s.services).toBeCloseTo(100, 5);
    expect(data.sectors[0].agri).toBeGreaterThan(50);
    expect(data.sectors.at(-1)?.services).toBeGreaterThan(50);
  });

  it('draws one bar per growth year and ships a full CSV', () => {
    const svg = readFileSync(resolve(__dirname, '../components/gdp-growth-chart.hbs'), 'utf8');
    expect(svg.match(/data-year="/g)).toHaveLength(75);
    expect(svg).not.toContain('{{');
    const csv = readFileSync(resolve(__dirname, '../../public/portfolio/india-gdp/india_gdp_1950_2026.csv'), 'utf8').trim().split('\n');
    expect(csv).toHaveLength(77);
    expect(csv[1]).toMatch(/^1950-51,/);
  });
});
