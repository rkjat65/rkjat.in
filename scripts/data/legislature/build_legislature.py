"""Build the Lok Sabha 2024 candidates page partials from the cleaned affidavit data.

Reads public/portfolio/indian-legislature-analysis/data/processed/lok_sabha_2024_cleaned.csv
(8,338 candidates, from MyNeta / ADR) and writes static HTML partials to src/components/leg-*.hbs
and the headline figures to src/data/legislature.json.

Run from the repo root: python3 scripts/data/legislature/build_legislature.py
"""
import csv
import html
import json
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'public/portfolio/indian-legislature-analysis/data/processed/lok_sabha_2024_cleaned.csv'
OUT_PARTIALS = ROOT / 'src/components'
OUT_DATA = ROOT / 'src/data'

with open(SOURCE, newline='') as f:
    rows = list(csv.DictReader(f))


def esc(text):
    return html.escape(str(text), quote=True)


def fmt_int(n):
    return f'{n:,}'


def lakh_crore(rupees):
    """Format rupees in the Indian way: lakh below ₹1 crore, crore above."""
    if rupees >= 1e7:
        return f'₹{rupees / 1e7:,.0f} crore'
    return f'₹{rupees / 1e5:,.1f} lakh'


def bar_list(items, label, unit=''):
    top = max(value for _, value in items)
    out = [f'<ol class="bar-list" aria-label="{esc(label)}">']
    for name, value in items:
        width = 100 * value / top
        out.append(
            f'<li><span class="bar-label">{esc(name)}</span>'
            f'<span class="bar-track"><span class="bar-fill" style="--w:{width:.1f}%"></span></span>'
            f'<span class="bar-value">{fmt_int(value)}{unit}</span></li>'
        )
    out.append('</ol>')
    return ''.join(out)


total = len(rows)
seats = len({r['Constituency'] for r in rows})
criminal = [r for r in rows if r['Has_Criminal_Cases'] == '1']
clean = [r for r in rows if r['Has_Criminal_Cases'] != '1']
assets = lambda rs: [float(r['Assets_Numeric'] or 0) for r in rs]
median_criminal = statistics.median(assets(criminal))
median_clean = statistics.median(assets(clean))
party_type = Counter(r['Party_Type'] for r in rows)
education = Counter(r['Education_Clean'] for r in rows)
graduates = education['Graduate'] + education['Post Graduate']

# Parties by number of candidates. Independents are counted apart, since they are not one party.
parties = Counter(r['Party'] for r in rows if r['Party'] != 'IND')
cutoff = parties.most_common(10)[-1][1]
top_parties = [(name, n) for name, n in parties.most_common() if n >= cutoff]

# Criminal-case share by party type.
crime_by_type = []
for kind, label in [('National', 'National parties'), ('Regional', 'Regional parties'), ('Independent', 'Independents')]:
    group = [r for r in rows if r['Party_Type'] == kind]
    share = 100 * sum(r['Has_Criminal_Cases'] == '1' for r in group) / len(group)
    crime_by_type.append((label, len(group), share))

EDUCATION_ORDER = [
    ('Post Graduate', 'Postgraduate or doctorate'), ('Graduate', 'Graduate'), ('12th Pass', '12th pass'),
    ('10th Pass', '10th pass'), ('8th Pass', '8th pass'), ('5th Pass', '5th pass'),
    ('Below 5th', 'Literate, below 5th'), ('Illiterate', 'Illiterate'), ('Other', 'Other or not given'),
]

summary = {
    'candidates': total,
    'constituencies': seats,
    'criminal': len(criminal),
    'criminal_share': round(100 * len(criminal) / total, 1),
    'independents': party_type['Independent'],
    'graduates': graduates,
    'graduate_share': round(100 * graduates / total, 1),
    'median_assets_criminal': median_criminal,
    'median_assets_clean': median_clean,
}
(OUT_DATA / 'legislature.json').write_text(json.dumps(summary, indent=1) + '\n')

(OUT_PARTIALS / 'leg-parties.hbs').write_text(
    bar_list(top_parties, 'Candidates fielded by party, largest first') + '\n')
(OUT_PARTIALS / 'leg-education.hbs').write_text(
    bar_list([(label, education[key]) for key, label in EDUCATION_ORDER], 'Candidates by declared education') + '\n')

crime = ['<ol class="bar-list bar-list-pct" aria-label="Share of candidates declaring a criminal case, by party type">']
for label, n, share in crime_by_type:
    crime.append(
        f'<li><span class="bar-label">{esc(label)} <small>{fmt_int(n)} candidates</small></span>'
        f'<span class="bar-track"><span class="bar-fill" style="--w:{share:.1f}%"></span></span>'
        f'<span class="bar-value">{share:.1f}%</span></li>'
    )
crime.append('</ol>')
(OUT_PARTIALS / 'leg-crime.hbs').write_text(''.join(crime) + '\n')

richest = sorted(rows, key=lambda r: -float(r['Assets_Numeric'] or 0))[:10]
table = ['<table class="fc-table"><caption class="sr-only">The 10 candidates who declared the highest total assets</caption>'
         '<thead><tr><th scope="col">Candidate</th><th scope="col">Constituency</th><th scope="col">Party</th>'
         '<th scope="col">Declared assets</th></tr></thead><tbody>']
for r in richest:
    table.append(
        f'<tr><th scope="row">{esc(r["Candidate"])}</th><td>{esc(r["Constituency"].title())}</td>'
        f'<td>{esc(r["Party"])}</td><td>{lakh_crore(float(r["Assets_Numeric"]))}</td></tr>'
    )
table.append('</tbody></table>')
(OUT_PARTIALS / 'leg-richest.hbs').write_text(''.join(table) + '\n')

print(json.dumps(summary, indent=1))
