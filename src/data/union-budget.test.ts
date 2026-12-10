import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import data from './union-budget.json';

const year = Object.fromEntries(data.years.map((y) => [y.fy, y]));

describe('Union Budget data', () => {
  it('has six years, each at its latest stage', () => {
    expect(data.years.map((y) => `${y.fy} ${y.stage}`)).toEqual([
      '2021-22 A',
      '2022-23 RE',
      '2023-24 A',
      '2024-25 A',
      '2025-26 RE',
      '2026-27 BE',
    ]);
  });

  it('matches Budget at a Glance 2026-27', () => {
    const b = year['2026-27'];
    expect(b.total_expenditure).toBe(5347315);
    expect(b.revenue_receipts).toBe(3533150);
    expect(b.interest).toBe(1403972);
    expect(b.capital_expenditure).toBe(1221821);
    expect(b.fiscal_deficit).toBe(1695768);
    expect(b.fiscal_deficit_gdp_pct).toBe(4.3);
    expect(year['2021-22'].fiscal_deficit_gdp_pct).toBe(6.7);
  });

  it('keeps the fiscal deficit equal to spending less receipts other than borrowing', () => {
    for (const y of data.years) {
      const worked = y.total_expenditure - y.revenue_receipts - y.recovery_loans - y.other_receipts;
      expect(Math.abs(worked - y.fiscal_deficit)).toBeLessThanOrEqual(5);
      expect(y.non_tax).toBeCloseTo(y.revenue_receipts - y.net_tax, 0);
    }
  });

  it('records the small gaps found in the documents themselves', () => {
    expect(data.document_discrepancies.length).toBeLessThanOrEqual(3);
    for (const d of data.document_discrepancies) {
      expect(Math.abs(d.printed - d.worked_out) / d.printed).toBeLessThan(0.005);
    }
  });

  it('splits 2026-27 spending by source and by purpose into the whole', () => {
    expect(data.sources_2026_27.reduce((s, x) => s + x.crore, 0)).toBe(5347315);
    const purposes = data.spending_by_purpose_2026_27.reduce((s, x) => s + x.be_2026_27, 0);
    expect(Math.abs(purposes - 5347315)).toBeLessThanOrEqual(20);
    expect(data.spending_by_purpose_2026_27[0].purpose).toBe('Interest on debt');
  });

  it('ships every estimate in the CSV', () => {
    const csv = readFileSync(resolve(__dirname, '../../public/portfolio/union-budget/union_budget_2021_2027.csv'), 'utf8');
    const lines = csv.trim().split('\n');
    expect(lines[0].startsWith('financial_year,stage,revenue_receipts')).toBe(true);
    expect(lines).toHaveLength(Object.keys(data.estimates).length + 1);
  });
});
