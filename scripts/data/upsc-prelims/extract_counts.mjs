// Extract the question tags (no question text) from the UPSC Prelims PYQ dashboard's data.js.
// Usage: node scripts/data/upsc-prelims/extract_counts.mjs <path to upsc_prelims/data.js> <commit>
// The dashboard (https://github.com/rkjat65/upsc_prelims) tags every GS Paper I question from 2011 to 2026
// with a subject, unit and topic from GyanGram's syllabus. This keeps only those tags, so the story's
// build script needs neither the 3 MB file nor the questions themselves.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const [source, commit] = process.argv.slice(2);
if (!source || !commit) throw new Error('usage: extract_counts.mjs <data.js> <commit>');
const text = readFileSync(source, 'utf8').trim();
const prefix = 'window.DASHBOARD_DATA = ';
if (!text.startsWith(prefix)) throw new Error('unexpected data.js format');
const d = JSON.parse(text.slice(prefix.length).replace(/;\s*$/, ''));

const out = {
  source: 'https://github.com/rkjat65/upsc_prelims',
  commit,
  generated_from: d.meta.generatedFrom,
  answer_key: {
    source: d.answerKey.source,
    status_counts: d.answerKey.statusCounts,
    dropped_questions: d.answerKey.droppedQuestions,
  },
  questions: d.pyqTraceRows.map((r) => ({
    year: r.Year,
    number: r['Q#'],
    subject: r.Subject,
    unit: r.Unit,
    topic: r.Topic,
    topic_id: r['Topic ID'],
  })),
  signals_2026: d.syllabusMap.map((r) => ({
    number: r.No,
    subject: r.Subject,
    topic_id: r['Topic ID'],
    signal: r['Topic Signal'],
    historical_count: r['Historical Topic Count'],
    mapping_confidence: r['Mapping Confidence'],
  })),
};
const here = dirname(fileURLToPath(import.meta.url));
writeFileSync(resolve(here, 'upsc_prelims_tags.json'), JSON.stringify(out, null, 1) + '\n');
console.log(`${out.questions.length} questions, ${out.signals_2026.length} 2026 signals`);
