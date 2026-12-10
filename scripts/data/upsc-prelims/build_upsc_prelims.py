"""Build the data, CSVs, chart partials and card for rkjat.in's "What UPSC Prelims asks" story.

Input, next to this script:
  upsc_prelims_tags.json   the subject, unit and topic of each of the 1,600 GS Paper I questions from 2011 to
                           2026, as tagged in the UPSC Prelims PYQ dashboard against GyanGram's syllabus, with
                           the 2026 topic signals and the UPSC provisional answer key's status counts. Made by
                           extract_counts.mjs from the dashboard's data.js; it holds no question text.

Subjects are as the dashboard tags them. The story also groups its 18 subjects into seven areas.

Outputs:
  src/data/upsc-prelims.json                                    data for the page and its tests
  public/portfolio/upsc-prelims/upsc_prelims_subjects_by_year.csv  questions by subject, every year
  public/portfolio/upsc-prelims/upsc_prelims_topics.csv         every topic asked, with the years asked
  src/components/ups-*.hbs                                      static charts and tables
  public/images/platforms/upsc-prelims.webp (and -640)          the project card

Usage, from the repository root: python3 scripts/data/upsc-prelims/build_upsc_prelims.py
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent.parent / 'cards'))
import story_charts as sc  # noqa: E402
from make_card import Card  # noqa: E402

ROOT = sc.ROOT
OUT_PUBLIC = ROOT / 'public/portfolio/upsc-prelims'
FIRST, LAST = 2011, 2026
GROUPS = {
    'Environment': ['Environment & Ecology'],
    'Economy': ['Indian Economy'],
    'Polity and governance': ['Indian Polity & Constitution', 'Governance', 'Social Justice & Welfare', 'Indian Society'],
    'History and culture': ['Ancient History', 'Medieval History', 'Modern History', 'World History', 'Art & Culture'],
    'Geography': ['Indian Geography', 'Physical Geography', 'World Geography', 'Human & Economic Geography'],
    'Science and technology': ['Science & Technology', 'General Science'],
    'International relations': ['International Relations'],
}
GROUP_OF = {s: g for g, subjects in GROUPS.items() for s in subjects}
NAMES = {'Indian Polity & Constitution': 'Polity and Constitution', 'Environment & Ecology': 'Environment and ecology',
         'Science & Technology': 'Science and technology', 'Art & Culture': 'Art and culture',
         'Social Justice & Welfare': 'Social justice and welfare', 'Human & Economic Geography': 'Human and economic geography'}
topic_name = lambda t: t.replace('Env Bodies', 'Environmental bodies').replace(' & ', ' and ')
name = lambda s: NAMES.get(s, s[0] + s[1:].lower())


def main():
    src = json.loads((HERE / 'upsc_prelims_tags.json').read_text())
    qs = src['questions']
    # For 2026 the dashboard's own subject charts follow its syllabus map, which puts one question (51, tagged
    # Governance in the question list) under Polity. Follow the charts, so the counts match the live dashboard.
    by_number = {s['number']: s for s in src['signals_2026']}
    subject_fixes = []
    for i, q in enumerate(sorted((q for q in qs if q['year'] == LAST), key=lambda q: q['number']), start=1):
        mapped = by_number[i]['subject']
        if q['subject'] != mapped:
            subject_fixes.append({'question': i, 'question_list': q['subject'], 'syllabus_map': mapped})
            q['subject'] = mapped
    if len(subject_fixes) > 2:
        raise ValueError(f'too many 2026 subject differences: {subject_fixes}')
    years = list(range(FIRST, LAST + 1))
    per_year = Counter(q['year'] for q in qs)
    if [per_year[y] for y in years] != [100] * len(years) or len(qs) != 100 * len(years):
        raise ValueError(f'expected 100 questions a year: {per_year}')
    unknown = {q['subject'] for q in qs} - set(GROUP_OF)
    if unknown:
        raise ValueError(f'subjects with no group: {unknown}')
    if any(not q['topic_id'] for q in qs):
        raise ValueError('a question has no topic')

    by_subject = defaultdict(Counter)
    for q in qs:
        by_subject[q['subject']][q['year']] += 1
    subjects = sorted(by_subject, key=lambda s: (-sum(by_subject[s].values()), s))
    by_group = {g: {y: sum(by_subject[s][y] for s in ss) for y in years} for g, ss in GROUPS.items()}
    hist = [y for y in years if y < LAST]
    avg = lambda counts, ys: round(sum(counts[y] for y in ys) / len(ys), 1)
    early, late = years[:5], years[-5:]

    subject_rows = [{'subject': s, 'name': name(s), 'group': GROUP_OF[s], 'total': sum(by_subject[s].values()),
                     'avg_2011_2025': avg(by_subject[s], hist), 'count_2026': by_subject[s][LAST],
                     'by_year': {str(y): by_subject[s][y] for y in years}} for s in subjects]
    group_rows = [{'group': g, 'total': sum(c.values()), 'avg_first_five': avg(c, early), 'avg_last_five': avg(c, late),
                   'by_year': {str(y): c[y] for y in years}} for g, c in sorted(by_group.items(), key=lambda kv: -sum(kv[1].values()))]

    topics = {}
    for q in qs:
        t = topics.setdefault(q['topic_id'], {'topic_id': q['topic_id'], 'subject': q['subject'], 'unit': q['unit'],
                                               'topic': q['topic'], 'total': 0, 'years': set()})
        t['total'] += 1
        t['years'].add(q['year'])
    topic_rows = sorted(({**t, 'years': sorted(t['years'])} for t in topics.values()), key=lambda t: (-t['total'], t['topic_id']))

    signals = Counter(s['signal'] for s in src['signals_2026'])
    asked_before = {q['topic_id'] for q in qs if q['year'] < LAST}
    new_2026 = [q for q in qs if q['year'] == LAST and q['topic_id'] not in asked_before]
    # The dashboard's own signal counts one fewer: its syllabus map leaves one of these questions unmapped.
    if abs(len(new_2026) - signals.get('☆ Not yet asked', 0)) > 1:
        raise ValueError('new-topic count is far from the dashboard signal')
    confidence = Counter(s['mapping_confidence'] for s in src['signals_2026'])
    sub_2026 = Counter(q['subject'] for q in qs if q['year'] == LAST)
    if sub_2026 != Counter(s['subject'] for s in src['signals_2026']):
        raise ValueError('2026 subject tags differ between the two tables')

    zero_2026 = [s['subject'] for s in subject_rows if s['count_2026'] == 0 and s['avg_2011_2025'] >= 1.5]
    data = {
        'source': src['source'], 'commit': src['commit'], 'answer_key': src['answer_key'],
        'first_year': FIRST, 'last_year': LAST, 'questions': len(qs), 'subjects': subject_rows, 'groups': group_rows,
        'topics_asked': len(topic_rows), 'top_topics': topic_rows[:15],
        'topics_every_year_from_2011': [t['topic'] for t in topic_rows if len(t['years']) >= 15],
        'new_topics_2026': len(new_2026), 'new_topics_2026_dashboard': signals.get('☆ Not yet asked', 0), 'mapping_confidence_2026': dict(confidence),
        'subjects_missing_2026': zero_2026, 'subject_fixes_2026': subject_fixes,
    }
    (ROOT / 'src/data/upsc-prelims.json').write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n')

    OUT_PUBLIC.mkdir(parents=True, exist_ok=True)
    sc.write_csv(OUT_PUBLIC / 'upsc_prelims_subjects_by_year.csv', ['subject', 'area', *map(str, years), 'total'],
                 [[s['subject'], s['group'], *[by_subject[s['subject']][y] for y in years], s['total']] for s in subject_rows])
    sc.write_csv(OUT_PUBLIC / 'upsc_prelims_topics.csv', ['topic_id', 'subject', 'unit', 'topic', 'questions_2011_2026', 'years_asked'],
                 [[t['topic_id'], t['subject'], t['unit'], t['topic'], t['total'], ' '.join(map(str, t['years']))] for t in topic_rows])

    env, ir = by_group['Environment'], by_group['International relations']
    scitech = by_subject['Science & Technology']
    xs = years
    sc.write_partial('ups-shift', sc.lines_svg(
        'ups-shift', f'Questions a year on the environment, international relations and science and technology, {FIRST} to {LAST}',
        f'Environment questions fell from {env[FIRST]} in {FIRST} to {env[LAST]} in {LAST}. International relations rose from none in '
        f'2012 and 2013 to {ir[LAST]} in {LAST}. Science and technology reached {scitech[LAST]} in {LAST}.',
        xs, [{'name': 'Environment', 'values': [env[y] for y in years], 'cls': 'soft'},
             {'name': 'International relations', 'values': [ir[y] for y in years], 'cls': 'teal'},
             {'name': 'Science and technology', 'values': [scitech[y] for y in years], 'cls': 'signal'}],
        x_ticks=[(y, str(y)) for y in years if y % 3 == 2 or y == LAST], fmt=lambda v: f'{v:g}', y_range=(0, 25),
        notes=[(LAST, env[LAST], f'{env[LAST]}'), (LAST, scitech[LAST], f'{scitech[LAST]}'), (LAST, ir[LAST], f'{ir[LAST]}')]))

    sc.write_partial('ups-subjects', sc.bar_list(
        f'Questions by subject, {FIRST} to {LAST}', [(s['name'], s['total'], f"{s['total']:,}") for s in subject_rows]))

    sc.write_partial('ups-2026', sc.table(
        f'Questions by subject in {LAST} against the {FIRST} to {LAST - 1} average',
        ['Subject', f'{FIRST}-{str(LAST - 1)[2:]} average', str(LAST), 'Difference'],
        [[s['name'], f"{s['avg_2011_2025']:g}", s['count_2026'], f"{s['count_2026'] - s['avg_2011_2025']:+.1f}"]
         for s in sorted(subject_rows, key=lambda s: -(s['count_2026'] - s['avg_2011_2025']))]))

    sc.write_partial('ups-topics', sc.bar_list(
        f'The most asked topics, {FIRST} to {LAST}',
        [(f"{topic_name(t['topic'])} ({name(t['subject'])})", t['total'], f"{t['total']} in {len(t['years'])} years") for t in topic_rows[:12]]))

    sc.write_partial('ups-table', sc.table(
        f'Questions by area each year, {FIRST} to {LAST}', ['Year', *GROUPS],
        [[y, *[by_group[g][y] for g in GROUPS]] for y in reversed(years)],
        foot=['Total', *[sum(by_group[g].values()) for g in GROUPS]]))

    card = Card(f'What UPSC Prelims asks · {FIRST} to {LAST}', 'Less environment, more', 'world',
                'Questions a year on the environment (grey) and international relations (green)',
                [(f"{sum(env.values())}", f'Environment questions, {FIRST} to {LAST}', 'The most asked area'),
                 (f"{ir[LAST]}", f'International relations, {LAST}', 'None in 2012 or 2013'),
                 (f"{scitech[LAST]}", f'Science and technology, {LAST}', f"{avg(scitech, hist):g} a year in {FIRST} to {LAST - 1}")],
                f'Source: UPSC Prelims GS Paper I, {FIRST} to {LAST}, tagged in the UPSC Prelims PYQ dashboard')
    card.lines([([env[y] for y in years], '#9a948a'), ([ir[y] for y in years], '#1f6f6a')], fmt=lambda v: f'{v:g}',
               ticks=[0, 5, 10, 15, 20, 25], labels=[(0, str(FIRST)), (len(years) // 2, str(years[len(years) // 2])), (len(years) - 1, str(LAST))])
    card.save('upsc-prelims')

    for g in group_rows:
        print(g['group'], g['total'], g['avg_first_five'], g['avg_last_five'])
    print('topics', len(topic_rows), 'every year:', data['topics_every_year_from_2011'], 'new 2026', len(new_2026), dict(confidence))
    print('missing 2026', zero_2026)
    for t in topic_rows[:5]:
        print(t['total'], t['topic'], len(t['years']))


if __name__ == '__main__':
    main()
