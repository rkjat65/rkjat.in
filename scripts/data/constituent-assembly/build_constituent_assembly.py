"""Build the data, chart partials and card for rkjat.in's Constituent Assembly Debates project page.

The Constituent Assembly Debates archive (https://github.com/rkjat65/constituent-assembly-debates) presents
the Assembly's sittings from the Parliament Digital Library record, some of them speaker by speaker. This
script summarises what the archive covers; it copies no debate text.

  python3 scripts/data/constituent-assembly/build_constituent_assembly.py --from <archive checkout>
      reads the archive's data/chronology.json and data/session-*.json and refreshes
      cad_archive_summary.json next to this script, then builds.
  python3 scripts/data/constituent-assembly/build_constituent_assembly.py
      builds from the saved cad_archive_summary.json.

Outputs:
  src/data/constituent-assembly.json                              data for the page and its tests
  public/portfolio/constituent-assembly/cad_sittings.csv          every sitting in the archive
  src/components/cad-*.hbs                                        static chart and lists
  public/images/platforms/constituent-assembly.webp (and -640)    the project card
"""
import json
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent.parent / 'cards'))
import story_charts as sc  # noqa: E402
from make_card import Card  # noqa: E402

ROOT = sc.ROOT
SUMMARY = HERE / 'cad_archive_summary.json'
ARCHIVE = 'https://rkjat65.github.io/constituent-assembly-debates/'
ROMAN = {'I': 1, 'II': 2, 'III': 3, 'IV': 4, 'V': 5, 'VI': 6, 'VII': 7, 'VIII': 8, 'IX': 9, 'X': 10, 'XI': 11, 'XII': 12}


def collective(speaker):
    text = f"{speaker.get('name', '')} {speaker.get('role', '')}".lower()
    return 'assembly voice' in text or 'unidentified' in text or 'unnamed' in text or 'expunged' in text or speaker.get('name') == 'Several Members'


def refresh(archive):
    archive = Path(archive)
    chron = json.loads((archive / 'data/chronology.json').read_text())
    commit = subprocess.run(['git', '-C', str(archive), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    sittings = []
    for r in chron['records']:
        row = {'date': r['date'], 'volume': r['volume'], 'title': r['title'], 'kind': r['kind'], 'route': r['route'],
               'source_url': r['sourceUrl']}
        path = archive / f"data/session-{r['date']}.json"
        if path.exists():
            s = json.loads(path.read_text())
            if s.get('interventions'):
                speakers = {x['id']: x for x in s['speakers']}
                row['interventions'] = len(s['interventions'])
                row['speakers'] = [{'name': speakers[i['speakerId']]['name'],
                                    'presiding': i['speakerId'] == 'chair',
                                    'collective': collective(speakers[i['speakerId']])} for i in s['interventions']]
        sittings.append(row)
    profiles = sorted(p.stem for p in (archive / 'speakers').glob('*.html'))
    SUMMARY.write_text(json.dumps({'source': 'https://github.com/rkjat65/constituent-assembly-debates', 'commit': commit,
                                   'record': chron['source'], 'profiles': profiles, 'sittings': sittings}, indent=1, ensure_ascii=False) + '\n')


def long_date(iso):
    d = date.fromisoformat(iso)
    return f'{d.day} {d:%B %Y}'


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--from':
        refresh(sys.argv[2])
    src = json.loads(SUMMARY.read_text())
    sittings = sorted(src['sittings'], key=lambda s: s['date'])
    if len({s['date'] for s in sittings}) != len(sittings):
        raise ValueError('a sitting appears twice')
    granular = [s for s in sittings if s.get('interventions')]
    for s in granular:
        if len(s['speakers']) != s['interventions']:
            raise ValueError(f"{s['date']}: speaker list does not match interventions")
    voices = Counter()
    days = Counter()
    for s in granular:
        named = [x['name'] for x in s['speakers'] if not x['presiding'] and not x['collective']]
        voices.update(named)
        days.update(set(named))
        s['voices'] = len({x['name'] for x in s['speakers'] if not x['collective']})
    volumes = Counter(s['volume'] for s in sittings)
    record_count = src['record']['englishRecordCount']
    data = {
        'source': src['source'], 'commit': src['commit'], 'record_publisher': src['record']['publisher'],
        'record_collection': src['record']['collectionUrl'], 'english_records': record_count,
        'sittings': len(sittings), 'first_sitting': sittings[0]['date'], 'last_sitting': sittings[-1]['date'],
        'granular_sittings': len(granular), 'granular_first': granular[0]['date'], 'granular_last': granular[-1]['date'],
        'interventions': sum(s['interventions'] for s in granular), 'members_heard': len(voices), 'profiles': len(src['profiles']),
        'volumes': dict(sorted(volumes.items(), key=lambda kv: ROMAN[kv[0].split()[-1]])),
        'most_heard': [{'name': n, 'interventions': v, 'sittings': days[n]} for n, v in voices.most_common(10)],
        'sitting_list': [{k: s.get(k) for k in ('date', 'volume', 'title', 'kind', 'route', 'source_url', 'interventions', 'voices')}
                         for s in sittings],
    }
    (ROOT / 'src/data/constituent-assembly.json').write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n')

    out = ROOT / 'public/portfolio/constituent-assembly'
    out.mkdir(parents=True, exist_ok=True)
    sc.write_csv(out / 'cad_sittings.csv', ['date', 'volume', 'title', 'reading', 'interventions_mapped', 'voices', 'archive_page', 'official_record'],
                 [[s['date'], s['volume'], s['title'], 'speaker by speaker' if s.get('interventions') else 'prepared reading',
                   s.get('interventions') or '', s.get('voices') or '', ARCHIVE + s['route'], s['source_url']] for s in sittings])

    short = lambda iso: f"{date.fromisoformat(iso).day} {date.fromisoformat(iso):%b}"
    sc.write_partial('cad-sittings', sc.columns_svg(
        'cad-sittings', f"Interventions mapped in each sitting, {long_date(granular[0]['date'])} to {long_date(granular[-1]['date'])}",
        f"The archive maps {data['interventions']} interventions across {len(granular)} sittings, from {min(s['interventions'] for s in granular)} "
        f"to {max(s['interventions'] for s in granular)} a sitting.",
        [short(s['date']) for s in granular], [s['interventions'] for s in granular], kinds=['hi'] * len(granular),
        fmt=lambda v: f'{v:g}', label_every=1))

    sc.write_partial('cad-voices', sc.bar_list(
        'Members heard most often in the mapped sittings',
        [(v['name'], v['interventions'], f"{v['interventions']} in {v['sittings']} sittings") for v in data['most_heard']]))

    rows = ''.join(
        f'<li><a href="{sc.esc(ARCHIVE + s["route"])}" target="_blank" rel="noopener noreferrer"><span class="cad-date">{sc.esc(long_date(s["date"]))}</span> '
        f'<span class="cad-title">{sc.esc(s["title"])}</span></a><span class="cad-meta">{sc.esc(s["volume"])}'
        f'{" · " + str(s["interventions"]) + " interventions" if s.get("interventions") else ""}</span></li>' for s in sittings)
    sc.write_partial('cad-list', f'<ol class="cad-list" aria-label="Sittings in the archive">{rows}</ol>')

    card = Card('Constituent Assembly Debates · 1946 to 1950', 'The Assembly, sitting by', 'sitting',
                'Interventions mapped speaker by speaker in each sitting',
                [(f"{len(sittings)}", 'Sittings to read', f"{long_date(sittings[0]['date'])} to {long_date(sittings[-1]['date'])}"),
                 (f"{data['interventions']}", 'Interventions mapped', f"In {len(granular)} sittings, speaker by speaker"),
                 (f"{data['profiles']}", 'Member profiles', 'Members with a page of their own')],
                'Source: Parliament Digital Library, Lok Sabha Secretariat; Constituent Assembly Debates archive')
    card.columns([s['interventions'] for s in granular], kinds=['hi'] * len(granular), fmt=lambda v: f'{v:g}', ticks=[0, 10, 20, 30, 40, 50],
                 labels=[(0, f"{date.fromisoformat(granular[0]['date']):%b %Y}"), (len(granular) - 1, f"{date.fromisoformat(granular[-1]['date']):%b %Y}")])
    card.save('constituent-assembly')
    print({k: v for k, v in data.items() if k not in ('sitting_list',)})


if __name__ == '__main__':
    main()
