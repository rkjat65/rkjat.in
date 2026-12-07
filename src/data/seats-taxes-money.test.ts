import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import data from './seats-taxes-money.json';
import delimitation from './delimitation.json';

const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
const byName = Object.fromEntries(data.states.map((s) => [s.name, s]));

describe('seats, taxes and money data', () => {
  it('has all 28 states once, with the 524 Lok Sabha seats they hold today', () => {
    expect(data.states).toHaveLength(28);
    expect(new Set(data.states.map((s) => s.id)).size).toBe(28);
    expect(sum(data.states.map((s) => s.seatsNow))).toBe(524);
  });

  it('uses the same seat counts as the delimitation page', () => {
    const seats = Object.fromEntries(delimitation.units.map((u) => [u.id, u.now]));
    for (const s of data.states) expect(s.seatsNow).toBe(seats[s.id]);
  });

  it('keeps every seat share unchanged after the 50% rise', () => {
    for (const s of data.states) {
      expect(s.seatsAfter).toBe(s.seatsNow * 1.5);
      expect(s.seatShareAfter).toBe(s.seatShare);
    }
  });

  it('has shares that each add up to 100 within rounding', () => {
    for (const key of ['gdpShare', 'gstShare', 'moneyShare', 'seatShare', 'popShare'] as const) {
      expect(Math.abs(sum(data.states.map((s) => s[key])) - 100)).toBeLessThanOrEqual(0.06);
    }
  });

  it('matches the totals printed in the sources', () => {
    // RBI State Finances 2025-26, Statement 17: All States and UTs, 2024-25 RE, less Delhi, Puducherry and J&K
    expect(data.totals.netTransfersCrore).toBeCloseTo(2132089.5 - (-381.0) - 3594.6 - 58923.1, 0);
    // GSTN, November 2026, Table 2: Maharashtra post-settlement SGST, April-November 2026
    expect(byName.Maharashtra.gstPost).toBe(148874);
    // Maharashtra DES press note, 5 March 2026: GSDP 2024-25 at current prices
    expect(byName.Maharashtra.gsdp).toBe(4622138);
  });

  it('computes per-person transfers from net transfers and 2026 population', () => {
    for (const s of data.states) expect(s.perPerson).toBe(Math.round((s.netTransfers * 1e7) / s.pop2026));
  });

  it('puts every state in exactly one region', () => {
    const members = data.regions.flatMap((r) => r.members).sort();
    expect(members).toEqual(data.states.map((s) => s.name).sort());
  });

  it('ships a CSV with a row per state and a total row', () => {
    const csv = readFileSync(resolve(__dirname, '../../public/portfolio/seats-taxes-money/seats_taxes_money.csv'), 'utf8').trim().split('\n');
    expect(csv).toHaveLength(30);
    expect(csv[29].startsWith('All 28 states,')).toBe(true);
  });
});
