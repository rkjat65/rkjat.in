import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import data from './constituent-assembly.json';

describe('Constituent Assembly Debates data', () => {
  it('lists 32 sittings in date order, from the first sitting to the signing', () => {
    const dates = data.sitting_list.map((s) => s.date);
    expect(dates).toHaveLength(32);
    expect([...dates].sort()).toEqual(dates);
    expect(new Set(dates).size).toBe(dates.length);
    expect(data.first_sitting).toBe('1946-12-09');
    expect(data.last_sitting).toBe('1950-01-24');
  });

  it('adds the mapped interventions up to the total', () => {
    const mapped = data.sitting_list.filter((s) => s.interventions);
    expect(mapped).toHaveLength(data.granular_sittings);
    expect(mapped.reduce((sum, s) => sum + (s.interventions ?? 0), 0)).toBe(data.interventions);
    expect(data.interventions).toBe(350);
  });

  it('leaves the President and unnamed voices out of the most heard members', () => {
    const names = data.most_heard.map((m) => m.name);
    expect(names).not.toContain('Dr. Rajendra Prasad');
    for (const n of names) expect(n).not.toMatch(/unnamed|unidentified|several members|expunged/i);
    expect(data.most_heard[0]).toMatchObject({ name: 'Jawaharlal Nehru', interventions: 19 });
  });

  it('links every sitting to the official record', () => {
    for (const s of data.sitting_list) expect(s.source_url).toMatch(/^https:\/\/eparlib\.sansad\.in\//);
  });

  it('ships every sitting in the CSV and copies no debate text', () => {
    const csv = readFileSync(resolve(__dirname, '../../public/portfolio/constituent-assembly/cad_sittings.csv'), 'utf8');
    expect(csv.trim().split('\n')).toHaveLength(33);
    const summary = readFileSync(resolve(__dirname, '../../scripts/data/constituent-assembly/cad_archive_summary.json'), 'utf8');
    expect(summary).not.toContain('"summary"');
    expect(summary).not.toContain('"excerpt"');
  });
});
