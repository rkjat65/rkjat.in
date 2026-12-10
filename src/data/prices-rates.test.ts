import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import data from './prices-rates.json';

const month = Object.fromEntries(data.months.map((m) => [m.month, m]));
const year = Object.fromEntries(data.years.map((y) => [y.fy, y]));

describe('Prices, factories and rates data', () => {
  it('runs month by month from January 2014 to April 2026 with no gaps', () => {
    expect(data.months[0].month).toBe('2014-01');
    expect(data.months.at(-1)?.month).toBe('2026-04');
    expect(data.months).toHaveLength(148);
  });

  it('works CPI inflation out from the index a year earlier', () => {
    expect(month['2025-10'].cpi_inflation).toBe(0.25);
    expect(month['2014-01'].cpi_inflation).toBe(8.6);
    expect(month['2026-04'].cpi_inflation).toBe(3.63);
    expect(data.low_cpi.month).toBe('2025-10');
    expect(data.peak_cpi.month).toBe('2014-01');
    expect(data.peak_wpi).toMatchObject({ month: '2022-05', wpi_inflation: 16.63 });
  });

  it('matches the published yearly CPI inflation for the 2012 series', () => {
    const published: Record<string, number> = {
      '2014-15': 5.9,
      '2015-16': 4.9,
      '2016-17': 4.5,
      '2017-18': 3.6,
      '2018-19': 3.4,
      '2019-20': 4.8,
      '2020-21': 6.2,
      '2021-22': 5.5,
      '2022-23': 6.7,
      '2023-24': 5.4,
      '2024-25': 4.6,
    };
    for (const [fy, value] of Object.entries(published)) expect(year[fy].cpi_inflation).toBe(value);
  });

  it('keeps only real repo rate changes since May 2011', () => {
    expect(data.repo_moves[0]).toMatchObject({ date: '2011-05-03', repo: 7.25, change_bps: null });
    for (const m of data.repo_moves.slice(1)) expect(m.change_bps).not.toBe(0);
    expect(data.repo_moves.at(-1)).toMatchObject({ date: '2025-12-05', repo: 5.25, change_bps: -25 });
    expect(data.hikes + data.cuts).toBe(data.repo_moves.length - 1);
    expect(month['2020-05'].repo).toBe(4);
    expect(month['2023-02'].repo).toBe(6.5);
  });

  it('shows the repo rate at year end only up to when the rates were saved', () => {
    expect(year['2019-20'].repo_at_year_end).toBe(4.4);
    expect(year['2025-26'].repo_at_year_end).toBe(5.25);
    expect(data.rates_as_of).toBe('2026-05-23');
  });

  it('leaves industrial growth out for a year that is not complete', () => {
    expect(year['2025-26'].iip_growth).toBeNull();
    expect(year['2020-21'].iip_growth).toBe(-8.5);
    expect(year['2021-22'].iip_growth).toBe(11.4);
    expect(data.use_based.map((u) => u.group)).toContain('Capital goods');
  });

  it('ships every year, month and repo change in the CSVs', () => {
    const read = (name: string) =>
      readFileSync(resolve(__dirname, `../../public/portfolio/prices-rates/${name}`), 'utf8').trim().split('\n');
    expect(read('prices_rates_by_year.csv')).toHaveLength(data.years.length + 1);
    expect(read('repo_rate_changes.csv')).toHaveLength(data.repo_moves.length + 1);
    const monthly = read('prices_rates_monthly.csv');
    expect(monthly[1].startsWith('2012-04,')).toBe(true);
    expect(monthly.at(-1)?.startsWith('2026-04,')).toBe(true);
  });
});
