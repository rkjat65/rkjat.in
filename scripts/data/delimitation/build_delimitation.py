"""Build the data, CSV and map partials for rkjat.in's delimitation project.

Inputs (next to this script):
  units.csv                 36 map units: today's seats (First Schedule, RP Act 1950) and 2011 Census population
  census_pop_thousands.csv  Census 1951-2011 population by present-day state, in thousands (ORGI, via
                            Economic Survey 2021-22 Statistical Appendix Table 8.7)
  Admin2.shp/.dbf/.shx      DataMeet India state boundaries (CC BY 4.0), github.com/datameet/maps
                            States/Admin2.*; downloaded to .temp/datameet/ on first run (17 MB, not committed)

Outputs:
  src/data/delimitation.json                         data used by the page script
  public/portfolio/delimitation/delimitation_seats.csv   downloadable CSV
  src/components/delim-*.hbs                         inline SVG maps, state table and region chart

Usage, from the repository root: python3 -m pip install pyshp shapely
                                 python3 scripts/data/delimitation/build_delimitation.py
"""
import csv
import json
import math
from pathlib import Path

import shapefile  # pyshp
from shapely.geometry import shape, MultiPolygon, Polygon

import urllib.request

DATA = Path(__file__).resolve().parent
ROOT = DATA.parents[2]
GEO = ROOT / '.temp' / 'datameet'
GEO.mkdir(parents=True, exist_ok=True)
for ext in ('shp', 'dbf', 'shx'):
    target = GEO / f'Admin2.{ext}'
    if not target.exists():
        urllib.request.urlretrieve(f'https://raw.githubusercontent.com/datameet/maps/master/States/Admin2.{ext}', target)
OUT_DATA = ROOT / 'src' / 'data'
OUT_CSV = ROOT / 'public' / 'portfolio' / 'delimitation'
OUT_PARTIALS = ROOT / 'src' / 'components'
OUT_CSV.mkdir(parents=True, exist_ok=True)

units = list(csv.DictReader(open(DATA / 'units.csv')))
for u in units:
    u['seats_now'] = int(u['seats_now'])
    u['pop2011'] = int(u['pop2011'])
census_rows = {r['state']: r for r in csv.DictReader(open(DATA / 'census_pop_thousands.csv'))}
CENSUS_YEARS = ['1951', '1961', '1971', '1981', '1991', '2001', '2011']

TOTAL_SEATS = sum(u['seats_now'] for u in units)
TOTAL_POP = sum(u['pop2011'] for u in units)
assert TOTAL_SEATS == 543 and TOTAL_POP == 1210854977

# ---- 1. Seats if they followed the 2011 population, at today's 543 (PRS method) -----------------
# As in PRS's Annexure Table 1: the 524 seats of the 28 states are shared in proportion to 2011
# population (round to nearest, at least 1); states of 60 lakh or fewer keep today's seats
# (Article 81(1)(b) proviso); Union Territories keep today's seats.
SMALL_STATE_LIMIT = 6_000_000
UT_IDS = {'AN', 'CH', 'DD', 'DL', 'JK', 'LA', 'LD', 'PY'}
STATE_SEATS = sum(u['seats_now'] for u in units if u['id'] not in UT_IDS)
STATE_POP = sum(u['pop2011'] for u in units if u['id'] not in UT_IDS)
assert STATE_SEATS == 524
for u in units:
    if u['id'] in UT_IDS:
        u['quota'] = u['seats_now']
        u['seats_by_pop'] = u['seats_now']
        continue
    quota = u['pop2011'] / STATE_POP * STATE_SEATS
    seats = max(1, math.floor(quota + 0.5))
    if u['pop2011'] <= SMALL_STATE_LIMIT:
        seats = max(seats, u['seats_now'])
    u['seats_by_pop'] = seats
    u['quota'] = quota

# Check against PRS Annexure Table 1 (AP includes Telangana, J&K includes Ladakh there).
PRS = {'UP': 89, 'BR': 46, 'RJ': 30, 'MP': 32, 'MH': 50, 'GJ': 27, 'HR': 11, 'JH': 15, 'TN': 32,
       'KL': 15, 'OD': 19, 'KA': 27, 'PB': 12, 'HP': 3, 'UK': 4, 'WB': 41, 'AS': 14, 'CT': 11, 'DL': 7}
by_id = {u['id']: u for u in units}
for k, v in PRS.items():
    assert by_id[k]['seats_by_pop'] == v, (k, by_id[k]['seats_by_pop'], v)
combined_ap = round((by_id['AP']['pop2011'] + by_id['TG']['pop2011']) / STATE_POP * STATE_SEATS)
assert by_id['AP']['seats_by_pop'] + by_id['TG']['seats_by_pop'] == 38
assert combined_ap == 38  # PRS: AP incl. Telangana 38

# ---- 2. After the 132nd Amendment: +50% for every State and UT ------------------------------------
# The Delimitation (Second) Bill, 2026 (s.10) adds 50% to each allocation and sets no rounding rule.
for u in units:
    u['seats_after_exact'] = u['seats_now'] * 1.5
    u['seats_after_low'] = math.floor(u['seats_after_exact'])
    u['seats_after_high'] = math.ceil(u['seats_after_exact'])

# ---- 3. Census series for each unit ---------------------------------------------------------------
def census_for(key):
    parts = key.split('+')
    out = {}
    for y in CENSUS_YEARS:
        vals = [census_rows[p][y] for p in parts]
        out[y] = None if any(v == '' for v in vals) else sum(int(v) for v in vals) * 1000
    return out

# Freeze map units: census figures before 2014 / 2019 are for undivided AP and J&K, so merge those.
MERGE = {'AP': ('APTG', 'Andhra Pradesh and Telangana', ['AP', 'TG']),
         'TG': None,
         'JK': ('JKLA', 'Jammu and Kashmir and Ladakh', ['JK', 'LA']),
         'LA': None}
freeze_units = []
for u in units:
    if u['id'] in MERGE:
        m = MERGE[u['id']]
        if m is None:
            continue
        fid, name, members = m
    else:
        fid, name, members = u['id'], u['name'], [u['id']]
    seats = sum(by_id[i]['seats_now'] for i in members)
    pop = census_for(u['census_key'])
    freeze_units.append({'id': fid, 'name': name, 'members': members, 'region': u['region'],
                         'seats': seats, 'pop': {y: pop[y] for y in ['1971', '1981', '1991', '2001', '2011']}})
all_india = {y: int(census_rows['All India'][y]) * 1000 for y in CENSUS_YEARS}
for y in ['1971', '1981', '1991', '2001', '2011']:
    s = sum(f['pop'][y] for f in freeze_units)
    assert abs(s - all_india[y]) <= 5000, (y, s, all_india[y])

# ---- 4. History: seats by region at each delimitation --------------------------------------------
# Regions use today's states; from 1957 every region maps cleanly onto the states of the time.
# 1957 (1951 Census, 1952 Commission + States Reorganisation 1956): seats allotted to states and UTs,
#   including 9 then filled by nomination (J&K 6, NEFA 1, A&N 1, Laccadives 1). Source: ECI 1957 report.
# 1967 (1961 Census): 520 elected + NEFA 1 nominated. 1977 (1971 Census): 542; 543 since 1989
#   (Daman and Diu). The 2008 delimitation (2001 Census) redrew boundaries only.
HISTORY = {
    '1957': {'Heartland': 86 + 53 + 36 + 22, 'South': 43 + 41 + 26 + 18 + 1, 'West': 66,
             'East': 36 + 20 + 1, 'North-west': 22 + 4 + 6 + 5, 'North-east': 12 + 2 + 2 + 1},
    '1967': {'Heartland': 85 + 53 + 37 + 23, 'South': 41 + 39 + 27 + 19 + 1 + 1, 'West': 24 + 45 + 2 + 1,
             'East': 40 + 20 + 1, 'North-west': 13 + 9 + 6 + 6 + 7 + 1, 'North-east': 14 + 1 + 2 + 2 + 1},
    '1977': {'Heartland': 85 + 54 + 40 + 25, 'South': 42 + 28 + 20 + 39 + 1 + 1, 'West': 48 + 26 + 2 + 1,
             'East': 42 + 21 + 1, 'North-west': 13 + 10 + 4 + 6 + 7 + 1,
             'North-east': 14 + 2 + 2 + 2 + 1 + 1 + 2 + 1},
}
assert sum(HISTORY['1957'].values()) == 503
assert sum(HISTORY['1967'].values()) == 521
assert sum(HISTORY['1977'].values()) == 542
REGIONS = ['Heartland', 'South', 'West', 'East', 'North-west', 'North-east']
now_region = {r: sum(u['seats_now'] for u in units if u['region'] == r) for r in REGIONS}
assert now_region == {**HISTORY['1977'], 'West': HISTORY['1977']['West'] + 1}, now_region
region_pop = {}
for y in CENSUS_YEARS:
    region_pop[y] = {}
    for r in REGIONS:
        keys = {u['census_key'] for u in units if u['region'] == r}
        tot = 0
        for k in keys:
            for p in k.split('+'):
                v = census_rows[p][y]
                tot += int(v) * 1000 if v else 0
        region_pop[y][r] = tot
    assert abs(sum(region_pop[y].values()) - all_india[y]) <= 5000, y

history = {
    'regions': REGIONS,
    'steps': [
        {'label': '1957', 'census': '1951', 'seats': HISTORY['1957']},
        {'label': '1967', 'census': '1961', 'seats': HISTORY['1967']},
        {'label': '1977', 'census': '1971', 'seats': HISTORY['1977']},
        {'label': 'Today', 'census': '2011', 'seats': now_region},
    ],
    'population': region_pop,
}

totals = [
    {'year': '1952', 'seats': 489, 'note': 'First election; 401 constituencies, 86 of them with two members'},
    {'year': '1957', 'seats': 494, 'note': '1951 Census; states reorganised in 1956'},
    {'year': '1967', 'seats': 520, 'note': '1961 Census'},
    {'year': '1977', 'seats': 542, 'note': '1971 Census; seat shares frozen by the 42nd Amendment, 1976'},
    {'year': '1989', 'seats': 543, 'note': 'Daman and Diu gets a seat'},
    {'year': '2008', 'seats': 543, 'note': '2001 Census; boundaries redrawn, seats per state unchanged'},
    {'year': 'Next', 'seats': 814.5, 'note': '132nd Amendment: 50% more seats for every State and UT'},
]

# ---- 5. Map geometry ------------------------------------------------------------------------------
NAME_TO_ID = {
    'Andhra Pradesh': 'AP', 'Telangana': 'TG', 'Arunachal Pradesh': 'AR', 'Assam': 'AS', 'Bihar': 'BR',
    'Chhattisgarh': 'CT', 'Goa': 'GA', 'Gujarat': 'GJ', 'Haryana': 'HR', 'Himachal Pradesh': 'HP',
    'Jharkhand': 'JH', 'Karnataka': 'KA', 'Kerala': 'KL', 'Madhya Pradesh': 'MP', 'Maharashtra': 'MH',
    'Manipur': 'MN', 'Meghalaya': 'ML', 'Mizoram': 'MZ', 'Nagaland': 'NL', 'Odisha': 'OD', 'Punjab': 'PB',
    'Rajasthan': 'RJ', 'Sikkim': 'SK', 'Tamil Nadu': 'TN', 'Tripura': 'TR', 'Uttar Pradesh': 'UP',
    'Uttarakhand': 'UK', 'West Bengal': 'WB', 'Andaman & Nicobar': 'AN', 'Chandigarh': 'CH',
    'Dadra and Nagar Haveli and Daman and Diu': 'DD', 'Delhi': 'DL', 'Jammu & Kashmir': 'JK', 'Ladakh': 'LA',
    'Lakshadweep': 'LD', 'Puducherry': 'PY'}

# Lambert conformal conic, standard parallels 12.472944 and 35.172806 (as in Survey of India's LCC).
P1, P2, LAT0, LON0 = map(math.radians, (12.472944, 35.172806, 24.0, 80.0))
N = math.log(math.cos(P1) / math.cos(P2)) / math.log(math.tan(math.pi / 4 + P2 / 2) / math.tan(math.pi / 4 + P1 / 2))
F = math.cos(P1) * math.tan(math.pi / 4 + P1 / 2) ** N / N
RHO0 = F / math.tan(math.pi / 4 + LAT0 / 2) ** N

def project(lon, lat):
    rho = F / math.tan(math.pi / 4 + math.radians(lat) / 2) ** N
    th = N * (math.radians(lon) - LON0)
    return rho * math.sin(th), RHO0 - rho * math.cos(th)

reader = shapefile.Reader(str(GEO / 'Admin2'))
geoms = {}
for shp, rec in zip(reader.shapes(), reader.records()):
    g = shape(shp.__geo_interface__)
    if not g.is_valid:
        g = g.buffer(0)
    geoms[NAME_TO_ID[rec['ST_NM']]] = g
assert set(geoms) == set(by_id)

def proj_geom(g):
    polys = [g] if isinstance(g, Polygon) else list(g.geoms)
    out = []
    for p in polys:
        ext = [project(x, y) for x, y in p.exterior.coords]
        holes = [[project(x, y) for x, y in r.coords] for r in p.interiors]
        out.append(Polygon(ext, holes))
    return MultiPolygon(out)

projected = {k: proj_geom(v) for k, v in geoms.items()}
minx = min(g.bounds[0] for g in projected.values()); maxx = max(g.bounds[2] for g in projected.values())
miny = min(g.bounds[1] for g in projected.values()); maxy = max(g.bounds[3] for g in projected.values())
W = 600
scale = W / (maxx - minx)
H = math.ceil((maxy - miny) * scale)
TOL = 0.0009  # in projected units; ~0.5 px at this scale
ISLANDS = {'AN', 'LD'}

def svg_path(g, uid):
    g = g.simplify(TOL, preserve_topology=True)
    polys = [g] if isinstance(g, Polygon) else list(g.geoms)
    biggest = max(p.area for p in polys)
    parts = []
    for p in polys:
        # keep every island for the island UTs; elsewhere drop slivers under ~1 px area
        if uid not in ISLANDS and p.area < biggest * 0.002 and p.area * scale * scale < 1.5:
            continue
        for ring in [p.exterior]:  # holes dropped; smaller units are drawn on top
            pts = [((x - minx) * scale, (maxy - y) * scale) for x, y in ring.coords]
            d = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts[:-1]) + 'Z'
            parts.append(d)
    return ''.join(parts)

paths = {k: svg_path(v, k) for k, v in projected.items()}
centroids = {}
for k, g in projected.items():
    c = g.representative_point() if k not in ISLANDS else g.convex_hull.centroid
    centroids[k] = (round((c.x - minx) * scale, 1), round((maxy - c.y) * scale, 1))

def map_partial(kind, label):
    els = []
    for u in sorted(units, key=lambda u: -projected[u['id']].area):
        els.append(f'<path data-st="{u["id"]}" d="{paths[u["id"]]}"><title>{u["name"]}</title></path>')
    # small units get a dot so they can be found and tapped
    dots = [f'<circle data-st="{k}" class="dm-dot" cx="{centroids[k][0]}" cy="{centroids[k][1]}" r="5"><title>{by_id[k]["name"]}</title></circle>'
            for k in ['CH', 'DL', 'PY', 'DD', 'LD', 'GA', 'SK']]
    return (f'<svg class="dm-svg" viewBox="0 0 {W} {H}" role="img" aria-label="{label}" data-map="{kind}" '
            f'xmlns="http://www.w3.org/2000/svg"><g class="dm-states">{"".join(els)}</g>'
            f'<g class="dm-dots">{"".join(dots)}</g></svg>')

(OUT_PARTIALS / 'delim-map-freeze.hbs').write_text(map_partial('freeze', 'Map of India: people per Lok Sabha seat in each state, compared with the national average') + '\n')
(OUT_PARTIALS / 'delim-map-seats.hbs').write_text(map_partial('seats', 'Map of India: Lok Sabha seats by state, today, after the 50% rise, and if seats followed the 2011 population') + '\n')

# ---- 6. JSON + CSV ------------------------------------------------------------------------------
data = {
    'units': [{'id': u['id'], 'name': u['name'], 'region': u['region'], 'now': u['seats_now'],
               'after': u['seats_after_exact'], 'byPop': u['seats_by_pop'], 'pop2011': u['pop2011']}
              for u in sorted(units, key=lambda u: u['name'])],
    'freeze': {'years': ['1971', '1981', '1991', '2001', '2011'],
               'total': {y: all_india[y] for y in ['1971', '1981', '1991', '2001', '2011']},
               'units': freeze_units},
    'history': history,
    'totals': totals,
}
(OUT_DATA / 'delimitation.json').write_text(json.dumps(data, separators=(',', ':'), ensure_ascii=False) + '\n')

with open(OUT_CSV / 'delimitation_seats.csv', 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['state_or_ut', 'type', 'region', 'seats_today', 'share_today_pct', 'seats_after_50pct_rise',
                'seats_if_by_2011_population_at_543', 'population_2011', 'people_per_seat_2011',
                'census_unit_1971', 'population_1971', 'people_per_seat_1971'])
    fz = {m: f for f in freeze_units for m in f['members']}
    for u in sorted(units, key=lambda u: -u['seats_now']):
        f = fz[u['id']]
        w.writerow([u['name'], 'UT' if u['id'] in UT_IDS else 'State', u['region'], u['seats_now'],
                    f"{u['seats_now'] / 543 * 100:.2f}", f"{u['seats_after_exact']:g}", u['seats_by_pop'],
                    u['pop2011'], round(u['pop2011'] / u['seats_now']),
                    f['name'], f['pop']['1971'], round(f['pop']['1971'] / f['seats'])])
    w.writerow(['All India', '', '', 543, '100.00', 814.5, sum(u['seats_by_pop'] for u in units), TOTAL_POP,
                round(TOTAL_POP / 543), 'India', all_india['1971'], round(all_india['1971'] / 543)])

# ---- 7. Static HTML partials: state table and region chart ---------------------------------------
def lakh(n):
    return f"{n / 1e5:.1f}"

def fmt_after(x):
    return f"{x:g}" if x == int(x) else f"{math.floor(x)}–{math.ceil(x)}"

fz = {m: f for f in freeze_units for m in f['members']}
rows = []
for u in sorted(units, key=lambda u: (-u['seats_now'], u['name'])):
    f = fz[u['id']]
    d = u['seats_by_pop'] - u['seats_now']
    cls = 'up' if d > 0 else 'down' if d < 0 else ''
    sign = f"+{d}" if d > 0 else (f"−{-d}" if d < 0 else '0')
    p71 = lakh(f['pop']['1971'] / f['seats'])
    star = '*' if len(f['members']) > 1 else ''
    rows.append(f'<tr><th scope="row">{u["name"]}</th><td>{u["seats_now"]}</td><td>{fmt_after(u["seats_after_exact"])}</td>'
                f'<td>{u["seats_by_pop"]}</td><td class="{cls}">{sign}</td><td>{p71}{star}</td><td>{lakh(u["pop2011"] / u["seats_now"])}</td></tr>')
table = ('<table class="fc-table dl-table"><caption class="sr-only">Lok Sabha seats by State and Union Territory: today, '
         'after the 50% rise, and if seats followed the 2011 population; people per seat in 1971 and 2011</caption>'
         '<thead><tr><th scope="col">State or UT</th><th scope="col">Seats today</th><th scope="col">After +50%</th>'
         '<th scope="col">By 2011 population</th><th scope="col">Change</th><th scope="col">People per seat, 1971 (lakh)</th>'
         '<th scope="col">People per seat, 2011 (lakh)</th></tr></thead><tbody>' + ''.join(rows) + '</tbody>'
         f'<tfoot><tr><th scope="row">India</th><td>543</td><td>814.5</td><td>{sum(u["seats_by_pop"] for u in units)}</td><td></td>'
         f'<td>{lakh(all_india["1971"] / 543)}</td><td>{lakh(TOTAL_POP / 543)}</td></tr></tfoot></table>')
(OUT_PARTIALS / 'delim-table.hbs').write_text(table + '\n')

# Region chart: seat share vs population share at each step
REGION_LABEL = {'Heartland': 'Hindi heartland', 'South': 'South', 'West': 'West', 'East': 'East',
                'North-west': 'North-west', 'North-east': 'North-east'}
REGION_NOTE = {'Heartland': 'UP, Bihar, MP, Rajasthan, Uttarakhand, Jharkhand, Chhattisgarh',
               'South': 'Andhra Pradesh, Telangana, Karnataka, Kerala, Tamil Nadu, Puducherry, Lakshadweep',
               'West': 'Maharashtra, Gujarat, Goa, Dadra and Nagar Haveli and Daman and Diu',
               'East': 'West Bengal, Odisha, Andaman and Nicobar',
               'North-west': 'Punjab, Haryana, Himachal, Delhi, Chandigarh, J&amp;K, Ladakh',
               'North-east': 'The eight north-eastern states, including Sikkim'}
blocks = []
for r in REGIONS:
    cells = []
    for st in history['steps']:
        tot = sum(st['seats'].values())
        P = region_pop[st['census']]
        tp = sum(P.values())
        s, p = st['seats'][r] / tot * 100, P[r] / tp * 100
        gap = s - p
        cls = 'over' if gap > 0.5 else 'under' if gap < -0.5 else 'even'
        cells.append(f'<li class="dl-rstep {cls}"><span class="dl-ryear">{st["label"]}<small>{st["census"]} Census</small></span>'
                     f'<span class="dl-rbars"><span class="dl-rbar seat" style="--w:{s / 45 * 100:.1f}%"><b>{s:.1f}%</b></span>'
                     f'<span class="dl-rbar pop" style="--w:{p / 45 * 100:.1f}%"><b>{p:.1f}%</b></span></span></li>')
    blocks.append(f'<div class="dl-region"><h3>{REGION_LABEL[r]}</h3><p>{REGION_NOTE[r]}</p><ol>{"".join(cells)}</ol></div>')
(OUT_PARTIALS / 'delim-regions.hbs').write_text('<div class="dl-regions">' + ''.join(blocks) + '</div>\n')

print(f'Map {W}x{H}, {sum(len(p) for p in paths.values())} bytes of paths; '
      f'{sum(u["seats_by_pop"] for u in units)} seats by 2011 population (PRS method); outputs written.')
