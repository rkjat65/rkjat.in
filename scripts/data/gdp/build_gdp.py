"""Build the data, CSV and chart partials for rkjat.in's "75 years of India's GDP" project.

Inputs (next to this script), all from the National Statistical Office (NSO, MoSPI):
  es2026_tab1_7_gdp_constant.csv   GDP at constant 2011-12 prices, 1950-51 to 2025-26. Economic Survey
                                   2025-26, Statistical Appendix Table 1.7 (NSO's linked 2011-12 series).
  es2026_tab1_1_nni_constant.csv   NNI and per capita NNI at constant 2011-12 prices, same years.
                                   Economic Survey 2025-26, Statistical Appendix Table 1.1.
  es2026_tab1_4_gva_current.csv    GVA at current prices by sector group, decade years, 2011-12 series.
                                   Economic Survey 2025-26, Statistical Appendix Table 1.4.
  nas2026_pe_base2022_23.csv       The new 2022-23 base series, 2022-23 to 2025-26: NSO Press Note on
                                   Provisional Estimates of GDP for 2025-26, 5 June 2026.

How the two series are joined:
  * 1950-51 to 2022-23 follow the 2011-12 series. NSO itself links that series back to 1950-51
    (by splicing the older bases); the yearly growth to 1998-99 is identical to the 2004-05 series.
  * 2023-24 to 2025-26 follow the new 2022-23 base, which starts in 2022-23.
  * The 2011-12 series is rescaled so that 2022-23 equals the new base's 2022-23 level, so every
    figure is in 2022-23 prices and growth rates from both series are kept as published.
  The same is done for per capita income (per capita NNI at constant prices).
  When MoSPI releases its official back series on the 2022-23 base, replace the first input and
  drop the rescaling.

Outputs:
  src/data/gdp.json                                    data for the page and its tests
  public/portfolio/india-gdp/india_gdp_1950_2026.csv   downloadable CSV
  src/components/gdp-*.hbs                             static SVG and HTML charts and the year table

Usage, from the repository root: python3 scripts/data/gdp/build_gdp.py
"""
import csv
import json
import math
from pathlib import Path

DATA = Path(__file__).resolve().parent
ROOT = DATA.parents[2]
OUT_DATA = ROOT / 'src' / 'data'
OUT_CSV = ROOT / 'public' / 'portfolio' / 'india-gdp'
OUT_PARTIALS = ROOT / 'src' / 'components'
OUT_CSV.mkdir(parents=True, exist_ok=True)


def read(name):
    with open(DATA / name, newline='') as f:
        return list(csv.DictReader(f))


def years_between(first, last):
    start, end = int(first[:4]), int(last[:4])
    return [f'{y}-{str(y + 1)[-2:]}' for y in range(start, end + 1)]


old_gdp = {r['year']: int(r['gdp_constant_2011_12_crore']) for r in read('es2026_tab1_7_gdp_constant.csv')}
old_nni = {r['year']: r for r in read('es2026_tab1_1_nni_constant.csv')}
new = {r['year']: r for r in read('nas2026_pe_base2022_23.csv')}

OLD_YEARS = years_between('1950-51', '2022-23')
NEW_YEARS = years_between('2023-24', '2025-26')
ALL_YEARS = OLD_YEARS + NEW_YEARS
assert all(y in old_gdp and y in old_nni for y in OLD_YEARS)
assert list(new) == ['2022-23'] + NEW_YEARS

# ---- Checks on the inputs ---------------------------------------------------------------------
# 2011-12 is the base year: identical current and constant values are not in these files, but the
# published growth rates are. These are NSO's headline real GDP growth figures, in per cent.
HEADLINE_OLD = {'2012-13': 5.5, '2013-14': 6.4, '2014-15': 7.4, '2015-16': 8.0, '2016-17': 8.3,
                '2017-18': 6.8, '2018-19': 6.5, '2019-20': 3.9, '2020-21': -5.8, '2021-22': 9.7,
                '2022-23': 7.6}
HEADLINE_NEW = {'2023-24': 7.2, '2024-25': 7.1, '2025-26': 7.7}  # press note, 5 June 2026
for y, g in HEADLINE_OLD.items():
    prev = ALL_YEARS[ALL_YEARS.index(y) - 1]
    assert abs((old_gdp[y] / old_gdp[prev] - 1) * 100 - g) < 0.06, y
for y, g in HEADLINE_NEW.items():
    prev = ALL_YEARS[ALL_YEARS.index(y) - 1]
    got = (int(new[y]['gdp_constant_crore']) / int(new[prev]['gdp_constant_crore']) - 1) * 100
    assert abs(got - g) < 0.06, (y, got)
assert new['2022-23']['gdp_constant_crore'] == new['2022-23']['gdp_current_crore']  # base year

# Population implied by NNI / per capita NNI must rise every year (catches a mistyped row).
pop = {}
for y in OLD_YEARS:
    pop[y] = int(old_nni[y]['nni_constant_2011_12_crore']) * 1e7 / int(old_nni[y]['per_capita_nni_constant_2011_12_rupees']) / 1e6
for y in NEW_YEARS:
    pop[y] = float(new[y]['population_million'])
for a, b in zip(ALL_YEARS, ALL_YEARS[1:]):
    assert 0 < pop[b] / pop[a] - 1 < 0.03, (b, pop[a], pop[b])
assert abs(pop['2022-23'] - float(new['2022-23']['population_million'])) < 1

# ---- 1. One series in 2022-23 prices ------------------------------------------------------------
GDP_SCALE = int(new['2022-23']['gdp_constant_crore']) / old_gdp['2022-23']
PCI_SCALE = int(new['2022-23']['per_capita_nni_constant']) / int(old_nni['2022-23']['per_capita_nni_constant_2011_12_rupees'])

rows = []
for y in ALL_YEARS:
    if y in NEW_YEARS:
        gdp = int(new[y]['gdp_constant_crore'])
        pci = int(new[y]['per_capita_nni_constant'])
        series, status = '2022-23 base', {'2023-24': 'Revised', '2024-25': 'First revised', '2025-26': 'Provisional'}[y]
    else:
        gdp = old_gdp[y] * GDP_SCALE
        pci = int(old_nni[y]['per_capita_nni_constant_2011_12_rupees']) * PCI_SCALE
        series, status = '2011-12 base', 'Final'
    rows.append({'year': y, 'gdp': gdp, 'pci': pci, 'pop': pop[y], 'series': series, 'status': status})

for prev, row in zip(rows, rows[1:]):
    row['growth'] = round((row['gdp'] / prev['gdp'] - 1) * 100, 2)
rows[0]['growth'] = None


def cagr(first, last, key='gdp'):
    a = next(r for r in rows if r['year'] == first)
    b = next(r for r in rows if r['year'] == last)
    n = ALL_YEARS.index(last) - ALL_YEARS.index(first)
    return round(((b[key] / a[key]) ** (1 / n) - 1) * 100, 2)


def prev_year(y):
    return ALL_YEARS[ALL_YEARS.index(y) - 1]


# ---- 2. Eras and decades ----------------------------------------------------------------------
# Each average is compound annual growth over the years listed (first to last growth year).
ERAS = [
    ('slow', 'The slow decades', '1951-52', '1979-80', 'Planned industry, frequent droughts and the 1965 and 1979 shocks. Economist Raj Krishna called it the "Hindu rate of growth".'),
    ('eighties', 'The eighties pick-up', '1980-81', '1990-91', 'Some early easing of controls and more public spending lifted growth, but borrowing ran up to the 1991 crisis.'),
    ('reform', 'After 1991', '1991-92', '2002-03', 'The balance-of-payments crisis brought the rupee devaluation, delicensing and trade opening.'),
    ('boom', 'The boom', '2003-04', '2007-08', 'Five straight years of close to 8% growth, carried by investment, credit and exports.'),
    ('crisis', 'Crisis to slowdown', '2008-09', '2019-20', 'The global financial crisis cut growth to 3.1% in 2008-09. A long run near 7% followed, slowing to 3.9% by 2019-20.'),
    ('covid', 'COVID-19', '2020-21', '2020-21', 'The only contraction since 1979-80, and the deepest since Independence.'),
    ('recovery', 'After COVID', '2021-22', '2025-26', 'A 9.7% rebound in 2021-22, then growth of 7% to 8% a year, on the new 2022-23 base from 2023-24.'),
]
eras = []
for key, name, first, last, text in ERAS:
    eras.append({'id': key, 'name': name, 'first': first, 'last': last, 'years': ALL_YEARS.index(last) - ALL_YEARS.index(first) + 1,
                 'avg': cagr(prev_year(first), last), 'text': text})
assert sum(e['years'] for e in eras) == len(ALL_YEARS) - 1

DECADES = [('1950s', '1951-52', '1959-60'), ('1960s', '1960-61', '1969-70'), ('1970s', '1970-71', '1979-80'),
           ('1980s', '1980-81', '1989-90'), ('1990s', '1990-91', '1999-00'), ('2000s', '2000-01', '2009-10'),
           ('2010s', '2010-11', '2019-20'), ('2020s', '2020-21', '2025-26')]
decades = [{'name': n, 'first': a, 'last': b, 'avg': cagr(prev_year(a), b)} for n, a, b in DECADES]

# ---- 3. From farm to services: shares of GVA at current prices --------------------------------
sectors = []
for r in read('es2026_tab1_4_gva_current.csv'):
    if r['year'] not in ('1950-51', '1960-61', '1970-71', '1980-81', '1990-91', '2000-01', '2010-11'):
        continue
    agri = int(r['agri_forestry_fishing_mining'])
    ind = int(r['manufacturing_construction_utilities'])
    serv = int(r['trade_hotels_transport_communication']) + int(r['finance_real_estate_professional']) + int(r['public_admin_defence_other'])
    sectors.append((r['year'], agri, ind, serv, '2011-12 base'))
n = new['2025-26']
sectors.append(('2025-26', int(n['gva_cur_agri']) + int(n['gva_cur_mining']),
                int(n['gva_cur_manufacturing']) + int(n['gva_cur_utilities']) + int(n['gva_cur_construction']),
                int(n['gva_cur_trade_transport']) + int(n['gva_cur_finance_realestate']) + int(n['gva_cur_public_admin_other']),
                '2022-23 base'))
sector_rows = []
for y, a, i, s, base in sectors:
    t = a + i + s  # before 2004-05 the spliced parts do not add to the published total, so use their sum
    shares = [round(a / t * 100, 1), round(i / t * 100, 1), round(s / t * 100, 1)]
    shares[2] = round(100 - shares[0] - shares[1], 1)
    sector_rows.append({'year': y, 'agri': shares[0], 'industry': shares[1], 'services': shares[2], 'series': base})

# ---- 4. Headline numbers -------------------------------------------------------------------------
first, last = rows[0], rows[-1]
by_year = {r['year']: r for r in rows}
headline = {
    'gdpFirst': round(first['gdp'] / 1e5, 2), 'gdpLast': round(last['gdp'] / 1e5, 2),
    'gdpMultiple': round(last['gdp'] / first['gdp'], 1),
    'avgGrowth': cagr('1950-51', '2025-26'),
    'pciFirst': round(first['pci']), 'pciLast': round(last['pci']), 'pciMultiple': round(last['pci'] / first['pci'], 1),
    'popFirst': round(first['pop']), 'popLast': round(last['pop']),
    'agriFirst': sector_rows[0]['agri'], 'agriLast': sector_rows[-1]['agri'],
    'servicesFirst': sector_rows[0]['services'], 'servicesLast': sector_rows[-1]['services'],
    'contractions': [r['year'] for r in rows[1:] if r['growth'] < 0],
    'best': max(rows[1:], key=lambda r: r['growth'])['year'], 'worst': min(rows[1:], key=lambda r: r['growth'])['year'],
    'oldGrowth2023_24': round((old_gdp['2023-24'] / old_gdp['2022-23'] - 1) * 100, 1),
}

data = {
    'meta': {'prices': '2022-23', 'unit': 'GDP in ₹ lakh crore at 2022-23 prices; per capita income in ₹ at 2022-23 prices',
             'join': '2022-23', 'updated': '7 December 2026',
             'backSeries': 'MoSPI expects to release the 2022-23 base back series to 1950-51 by December 2026.'},
    'headline': headline,
    'years': [{'year': r['year'], 'gdp': round(r['gdp'] / 1e5, 3), 'growth': r['growth'], 'pci': round(r['pci']),
               'pop': round(r['pop'], 1), 'series': r['series'], 'status': r['status']} for r in rows],
    'eras': eras, 'decades': decades, 'sectors': sector_rows,
}
(OUT_DATA / 'gdp.json').write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n')

# ---- 5. CSV --------------------------------------------------------------------------------------
with open(OUT_CSV / 'india_gdp_1950_2026.csv', 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['year', 'real_gdp_lakh_crore_2022_23_prices', 'real_gdp_growth_pct', 'per_capita_income_rupees_2022_23_prices',
                'population_million', 'series', 'estimate'])
    for r in data['years']:
        w.writerow([r['year'], f"{r['gdp']:.3f}", '' if r['growth'] is None else f"{r['growth']:.2f}", r['pci'], f"{r['pop']:.1f}", r['series'], r['status']])

# ---- 6. Partials ---------------------------------------------------------------------------------
def esc(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def pct(v, digits=1):
    s = f'{abs(v):.{digits}f}%'
    return ('−' if v < 0 else '') + s


# 6a. Growth chart: one bar per year, eras shaded behind.
W, H = 1000, 380
L, R, T, B = 44, 10, 46, 34
YMAX, YMIN = 12, -8
grow = rows[1:]
step = (W - L - R) / len(grow)
bw = step * 0.72


def ypos(v):
    return T + (YMAX - v) / (YMAX - YMIN) * (H - T - B)


svg = [f'<svg class="gdp-svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="gdp-growth-title gdp-growth-desc">',
       '<title id="gdp-growth-title">India\'s real GDP growth, every year from 1951-52 to 2025-26</title>',
       f'<desc id="gdp-growth-desc">Bars show yearly growth in per cent. Growth averaged {pct(eras[0]["avg"])} a year until 1979-80 and about {pct(eras[-1]["avg"])} after COVID. '
       f'Output fell in {", ".join(headline["contractions"])}. The table below gives every year.</desc>']
svg.append('<g class="gdp-eras">')
for i, e in enumerate(eras):
    a = ALL_YEARS.index(e['first']) - 1
    b = ALL_YEARS.index(e['last'])
    x0, x1 = L + a * step, L + b * step
    svg.append(f'<rect class="gdp-era{" alt" if i % 2 else ""}" x="{x0:.1f}" y="{T - 30}" width="{x1 - x0:.1f}" height="{H - B - T + 30}"/>')
    if e['years'] >= 4:
        svg.append(f'<text class="gdp-era-label" x="{x0 + 6:.1f}" y="{T - 16}">{esc(e["name"])}</text>')
        svg.append(f'<text class="gdp-era-avg" x="{x0 + 6:.1f}" y="{T - 2}">{pct(e["avg"])} a year</text>')
svg.append('</g><g class="gdp-grid">')
for v in range(YMIN, YMAX + 1, 4):
    svg.append(f'<line x1="{L}" x2="{W - R}" y1="{ypos(v):.1f}" y2="{ypos(v):.1f}"{" class=\"zero\"" if v == 0 else ""}/>')
    svg.append(f'<text x="{L - 8}" y="{ypos(v) + 4:.1f}" text-anchor="end">{v}%</text>')
svg.append('</g><g class="gdp-bars">')
for i, r in enumerate(grow):
    x = L + i * step + (step - bw) / 2
    y0, y1 = ypos(max(r['growth'], 0)), ypos(min(r['growth'], 0))
    cls = 'neg' if r['growth'] < 0 else ('new' if r['series'] == '2022-23 base' else 'pos')
    svg.append(f'<rect class="{cls}" x="{x:.1f}" y="{y0:.1f}" width="{bw:.1f}" height="{max(y1 - y0, 1):.1f}" data-year="{r["year"]}"><title>{r["year"]}: {pct(r["growth"])}</title></rect>')
svg.append('</g><g class="gdp-axis">')
for i, r in enumerate(grow):
    if r['year'][2:4] in ('51', '61', '71', '81', '91', '01', '11', '21'):
        x = L + i * step + step / 2
        svg.append(f'<text x="{x:.1f}" y="{H - B + 18}" text-anchor="middle">{r["year"]}</text>')
svg.append('</g><g class="gdp-notes">')
for y, label, dy in (('1979-80', '−5.2% drought and oil shock', 16), ('2020-21', '−5.8% COVID-19', 16), ('1991-92', '1991 crisis', 16)):
    i = ALL_YEARS.index(y) - 1
    x = L + i * step + step / 2
    r = by_year[y]
    yy = ypos(min(r['growth'], 0)) + dy
    anchor = 'end' if y == '2020-21' else 'middle'
    if y == '1991-92':
        yy = ypos(r['growth']) - 8
    svg.append(f'<text x="{x:.1f}" y="{yy:.1f}" text-anchor="{anchor}">{label}</text>')
svg.append('</g></svg>')
(OUT_PARTIALS / 'gdp-growth-chart.hbs').write_text(''.join(svg) + '\n')

# 6b. Era cards.
cards = ['<ol class="gdp-eras-list">']
for e in eras:
    span = e['first'] if e['first'] == e['last'] else f'{e["first"]} to {e["last"]}'
    avg = pct(e['avg']) if e['years'] == 1 else f'{pct(e["avg"])} a year'
    cards.append(f'<li class="gdp-era-card" data-era="{e["id"]}"><p class="gdp-era-span">{span}</p><h3>{esc(e["name"])}</h3>'
                 f'<p class="gdp-era-rate{" down" if e["avg"] < 0 else ""}">{avg}</p><p>{esc(e["text"])}</p></li>')
cards.append('</ol>')
(OUT_PARTIALS / 'gdp-eras.hbs').write_text(''.join(cards) + '\n')

# 6c. Decade averages and sector shares, as HTML bars.
top = max(d['avg'] for d in decades)
dec = ['<ol class="gdp-decades" aria-label="Average real GDP growth by decade">']
for d in decades:
    dec.append(f'<li><span class="gdp-dname">{d["name"]}</span><span class="gdp-dtrack"><span class="gdp-dbar" style="--w:{d["avg"] / top * 100:.1f}%"></span></span>'
               f'<span class="gdp-dval">{pct(d["avg"])}</span></li>')
dec.append('</ol>')
(OUT_PARTIALS / 'gdp-decades.hbs').write_text(''.join(dec) + '\n')

sec = ['<ol class="gdp-sectors" aria-label="Share of output by sector, at current prices">']
for s in sector_rows:
    label = s['year'] + ('<small>new base</small>' if s['series'] == '2022-23 base' else '')
    sec.append(f'<li><span class="gdp-syear">{label}</span><span class="gdp-sbar">'
               f'<span class="agri" style="--w:{s["agri"]}%"><b>{s["agri"]:.0f}%</b></span>'
               f'<span class="industry" style="--w:{s["industry"]}%"><b>{s["industry"]:.0f}%</b></span>'
               f'<span class="services" style="--w:{s["services"]}%"><b>{s["services"]:.0f}%</b></span></span>'
               f'<span class="sr-only">Agriculture and mining {s["agri"]}%, industry {s["industry"]}%, services {s["services"]}%</span></li>')
sec.append('</ol>')
(OUT_PARTIALS / 'gdp-sectors.hbs').write_text(''.join(sec) + '\n')

# 6d. Year table.
tbl = ['<table class="fc-table gdp-table"><caption class="sr-only">Real GDP, growth and per capita income, 1950-51 to 2025-26, at 2022-23 prices</caption>'
       '<thead><tr><th scope="col">Year</th><th scope="col">Real GDP (₹ lakh cr)</th><th scope="col">Growth</th><th scope="col">Per capita income (₹)</th><th scope="col">Population (mn)</th><th scope="col">Series</th></tr></thead><tbody>']
for r in reversed(data['years']):
    g = '' if r['growth'] is None else pct(r['growth'])
    cls = ' class="down"' if r['growth'] is not None and r['growth'] < 0 else ''
    note = r['series'] + ('' if r['status'] == 'Final' else f', {r["status"].lower()}')
    tbl.append(f'<tr><th scope="row">{r["year"]}</th><td>{r["gdp"]:,.1f}</td><td{cls}>{g}</td><td>{r["pci"]:,}</td><td>{r["pop"]:,.0f}</td><td>{note}</td></tr>')
tbl.append('</tbody></table>')
(OUT_PARTIALS / 'gdp-table.hbs').write_text(''.join(tbl) + '\n')

print(json.dumps(headline, ensure_ascii=False))
for e in eras:
    print(e['name'], e['first'], e['last'], e['avg'])
for d in decades:
    print(d['name'], d['avg'])
for s in sector_rows:
    print(s)
