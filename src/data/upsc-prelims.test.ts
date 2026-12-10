import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import data from './upsc-prelims.json';

const subject = Object.fromEntries(data.subjects.map((s) => [s.subject, s]));
const group = Object.fromEntries(data.groups.map((g) => [g.group, g]));
const years = Array.from({ length: 16 }, (_, i) => String(2011 + i));

describe('What UPSC Prelims asks data', () => {
  it('has 100 questions in every year from 2011 to 2026', () => {
    expect(data.questions).toBe(1600);
    for (const y of years) {
      expect(data.subjects.reduce((sum, s) => sum + s.by_year[y as keyof typeof s.by_year], 0)).toBe(100);
      expect(data.groups.reduce((sum, g) => sum + g.by_year[y as keyof typeof g.by_year], 0)).toBe(100);
    }
  });

  it('puts every subject in one of seven areas', () => {
    expect(data.subjects).toHaveLength(18);
    expect(data.groups).toHaveLength(7);
    expect(data.groups.reduce((sum, g) => sum + g.total, 0)).toBe(1600);
  });

  it('matches the dashboard subject counts, including 2026', () => {
    expect(subject['Environment & Ecology'].total).toBe(283);
    expect(subject['Science & Technology']).toMatchObject({ avg_2011_2025: 8.3, count_2026: 19 });
    expect(subject['Indian Polity & Constitution'].count_2026).toBe(9);
    expect(subject['Governance'].count_2026).toBe(0);
    expect(data.subject_fixes_2026).toEqual([
      { question: 51, question_list: 'Governance', syllabus_map: 'Indian Polity & Constitution' },
    ]);
  });

  it('shows the environment falling and international relations rising', () => {
    expect(group['Environment'].avg_first_five).toBe(21);
    expect(group['Environment'].avg_last_five).toBe(14.8);
    expect(group['International relations'].avg_first_five).toBe(3.4);
    expect(group['International relations'].avg_last_five).toBe(9.2);
  });

  it('lists the most asked topics in order', () => {
    expect(data.top_topics[0]).toMatchObject({ topic: 'Ecosystem', total: 63 });
    for (let i = 1; i < data.top_topics.length; i++) {
      expect(data.top_topics[i].total).toBeLessThanOrEqual(data.top_topics[i - 1].total);
    }
  });

  it('keeps the provisional key status and no question text', () => {
    expect(data.answer_key.dropped_questions).toEqual([64]);
    const tags = readFileSync(resolve(__dirname, '../../scripts/data/upsc-prelims/upsc_prelims_tags.json'), 'utf8');
    expect(tags).not.toContain('"Question"');
    expect(tags).not.toContain('Option A');
  });

  it('ships every subject and topic in the CSVs', () => {
    const read = (name: string) =>
      readFileSync(resolve(__dirname, `../../public/portfolio/upsc-prelims/${name}`), 'utf8').trim().split('\n');
    expect(read('upsc_prelims_subjects_by_year.csv')).toHaveLength(19);
    expect(read('upsc_prelims_topics.csv')).toHaveLength(data.topics_asked + 1);
  });
});
