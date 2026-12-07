"""Build the data and CSV for rkjat.in's "Seats, taxes and money" project.

For each of the 28 states it sets three shares side by side:
  what the state produces and pays  -> share of GSDP, share of GST paid by its consumers
  what it gets back from the Centre -> share of net central transfers, 16th Finance Commission share
  how many seats it holds           -> share of the 524 Lok Sabha seats of the 28 states

Inputs:
  inputs.csv (next to this script), one row per state:
    gsdp_2024_25_cr                         GSDP at current prices, 2024-25, Rs crore. MoSPI state accounts
                                            (as compiled by StatisticsTimes, 13 Oct 2026)
    gst_post_settlement_sgst_apr_nov_2026_cr  SGST after IGST settlement, Apr-Nov 2026, Rs crore. GSTN monthly
                                            GST revenue report for November 2026, Table 2
    gst_pre_settlement_sgst_apr_nov_2026_cr   SGST collected in the state before settlement, same table
    gross_transfers_2024_25_re_cr           devolution + grants + loans from the Centre, 2024-25 RE. RBI State
    net_transfers_2024_25_re_cr             Finances 2025-26, Statement 17 (net = gross minus repayment of
                                            central loans and interest on them)
    population_2026_projected_thousands     projected population on 1 March 2026. Report of the Technical
                                            Group on Population Projections 2011-36 (NCP, MoHFW)
  public/portfolio/finance-commission/fc16_state_shares.csv   16th FC shares (already on the site)
  scripts/data/delimitation/units.csv                         Lok Sabha seats today and regions (already on the site)

Outputs:
  src/data/seats-taxes-money.json                          data for the page and its tests
  public/portfolio/seats-taxes-money/seats_taxes_money.csv downloadable CSV

Usage, from the repository root: python3 scripts/data/seats-taxes-money/build_seats_taxes_money.py
"""
import csv
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent
ROOT = DATA.parents[2]
OUT_JSON = ROOT / 'src' / 'data' / 'seats-taxes-money.json'
OUT_CSV = ROOT / 'public' / 'portfolio' / 'seats-taxes-money' / 'seats_taxes_money.csv'
OUT_CSV.parent.mkdir(parents=True, exist_ok=True)

REGION_LABELS = {
    'Heartland': 'Hindi heartland', 'South': 'South', 'West': 'West',
    'East': 'East', 'North-west': 'North-west', 'North-east': 'North-east',
}

rows = list(csv.DictReader(open(DATA / 'inputs.csv')))
units = {u['id']: u for u in csv.DictReader(open(ROOT / 'scripts' / 'data' / 'delimitation' / 'units.csv'))}
fc16 = {r['State']: float(r['FC16_share_pct_2026_31'])
        for r in csv.DictReader(open(ROOT / 'public' / 'portfolio' / 'finance-commission' / 'fc16_state_shares.csv'))}

assert len(rows) == 28, len(rows)
assert {r['state'] for r in rows} == set(fc16), 'state names must match the 16th FC file'

states = []
for r in rows:
    unit = units[r['id']]
    assert unit['name'] == r['state'], (unit['name'], r['state'])
    states.append({
        'id': r['id'], 'name': r['state'], 'region': unit['region'],
        'gsdp': float(r['gsdp_2024_25_cr']),
        'gstPost': float(r['gst_post_settlement_sgst_apr_nov_2026_cr']),
        'gstPre': float(r['gst_pre_settlement_sgst_apr_nov_2026_cr']),
        'grossTransfers': float(r['gross_transfers_2024_25_re_cr']),
        'netTransfers': float(r['net_transfers_2024_25_re_cr']),
        'pop2026': int(r['population_2026_projected_thousands']) * 1000,
        'seatsNow': int(unit['seats_now']),
        'fc16': fc16[r['state']],
    })


def total(key):
    return sum(s[key] for s in states)


T = {k: total(k) for k in ('gsdp', 'gstPost', 'gstPre', 'grossTransfers', 'netTransfers', 'pop2026', 'seatsNow')}
assert T['seatsNow'] == 524  # Lok Sabha seats of the 28 states (543 minus 19 in Union Territories)


def pct(value, whole):
    return round(100 * value / whole, 2)


for s in states:
    s['gdpShare'] = pct(s['gsdp'], T['gsdp'])
    s['gstShare'] = pct(s['gstPost'], T['gstPost'])
    s['gstPreShare'] = pct(s['gstPre'], T['gstPre'])
    s['moneyShare'] = pct(s['netTransfers'], T['netTransfers'])
    s['seatShare'] = pct(s['seatsNow'], T['seatsNow'])
    s['popShare'] = pct(s['pop2026'], T['pop2026'])
    s['seatsAfter'] = s['seatsNow'] * 1.5  # 132nd Amendment: every state gets 50% more seats
    s['seatShareAfter'] = pct(s['seatsAfter'], T['seatsNow'] * 1.5)
    s['perPerson'] = round(s['netTransfers'] * 1e7 / s['pop2026'])  # Rs per person
    s['gapPts'] = round(s['moneyShare'] - s['gdpShare'], 2)  # + gets more than its GDP share

states.sort(key=lambda s: -s['gsdp'])

regions = []
for key, label in REGION_LABELS.items():
    members = [s for s in states if s['region'] == key]
    if not members:
        continue
    regions.append({
        'key': key, 'label': label, 'members': [s['name'] for s in members],
        **{share: round(sum(s[share] for s in members), 2)
           for share in ('gdpShare', 'gstShare', 'moneyShare', 'fc16', 'seatShare', 'popShare')},
        'perPerson': round(sum(s['netTransfers'] for s in members) * 1e7 / sum(s['pop2026'] for s in members)),
    })

data = {
    'meta': {
        'gdpYear': '2024-25', 'gstPeriod': 'April-November 2026', 'transfersYear': '2024-25 (revised estimates)',
        'populationYear': '2026 (projected)', 'seatsToday': 524, 'seatsAfter': 786,
    },
    'totals': {
        'gsdpCrore': round(T['gsdp']), 'gstPostCrore': round(T['gstPost']),
        'netTransfersCrore': round(T['netTransfers'], 1), 'grossTransfersCrore': round(T['grossTransfers'], 1),
        'population2026': T['pop2026'], 'perPerson': round(T['netTransfers'] * 1e7 / T['pop2026']),
    },
    'states': states,
    'regions': regions,
}
OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')

with open(OUT_CSV, 'w', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['state', 'region', 'gdp_share_pct_2024_25', 'gst_share_pct_apr_nov_2026', 'transfers_share_pct_2024_25_re',
                'fc16_share_pct_2026_31', 'seat_share_pct', 'population_share_pct_2026', 'lok_sabha_seats_today',
                'lok_sabha_seats_after_132nd_amendment', 'gsdp_2024_25_rs_crore', 'gst_post_settlement_sgst_apr_nov_2026_rs_crore',
                'net_transfers_2024_25_re_rs_crore', 'gross_transfers_2024_25_re_rs_crore', 'population_2026_projected',
                'net_transfers_per_person_rs'])
    for s in states:
        w.writerow([s['name'], REGION_LABELS[s['region']], f"{s['gdpShare']:.2f}", f"{s['gstShare']:.2f}", f"{s['moneyShare']:.2f}",
                    f"{s['fc16']:.2f}", f"{s['seatShare']:.2f}", f"{s['popShare']:.2f}", s['seatsNow'], f"{s['seatsAfter']:g}",
                    round(s['gsdp']), round(s['gstPost']), s['netTransfers'], s['grossTransfers'], s['pop2026'], s['perPerson']])
    w.writerow(['All 28 states', '', '100.00', '100.00', '100.00', f"{sum(s['fc16'] for s in states):.2f}", '100.00', '100.00',
                T['seatsNow'], f"{T['seatsNow'] * 1.5:g}", round(T['gsdp']), round(T['gstPost']), round(T['netTransfers'], 1),
                round(T['grossTransfers'], 1), T['pop2026'], data['totals']['perPerson']])

print(f"Wrote {OUT_JSON.relative_to(ROOT)} and {OUT_CSV.relative_to(ROOT)} for {len(states)} states.")
for reg in regions:
    print(f"  {reg['label']:16} GDP {reg['gdpShare']:6.2f}  GST {reg['gstShare']:6.2f}  money {reg['moneyShare']:6.2f}  "
          f"seats {reg['seatShare']:6.2f}  pop {reg['popShare']:6.2f}  Rs {reg['perPerson']:,}/person")

# ---- Page partials: static HTML and SVG charts, no JavaScript needed -------------------------------
OUT_PARTIALS = ROOT / 'src' / 'components'
from html import escape

LARGE = [s for s in states if s['seatsNow'] >= 10]  # 18 states with 10 or more seats
SMALL = [s for s in states if s['seatsNow'] < 10]


def fmt_rs(n):
    """Indian digit grouping: 1,97,812."""
    s = str(int(round(n)))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ','.join(parts) + ',' + tail


def write_partial(name, html):
    (OUT_PARTIALS / f'{name}.hbs').write_text(html + '\n')


# 1. Three shares per large state, sorted by money minus GDP.
AXIS_MAX = 20
rows_html = []
for s in sorted(LARGE, key=lambda s: s['gapPts']):
    lo, hi = sorted((s['gdpShare'], s['moneyShare']))
    cls = 'gets' if s['gapPts'] > 0 else 'gives'
    label = (f"{s['name']}: {s['gdpShare']:.1f}% of GDP, {s['moneyShare']:.1f}% of central money, "
             f"{s['seatShare']:.1f}% of seats")
    rows_html.append(
        f'<li class="stm-row {cls}" aria-label="{escape(label)}"><span class="stm-name">{escape(s["name"])}</span>'
        f'<span class="stm-track" aria-hidden="true"><span class="stm-span" style="--a:{100 * lo / AXIS_MAX:.1f}%;--b:{100 * hi / AXIS_MAX:.1f}%"></span>'
        f'<span class="stm-dot seats" style="--x:{100 * s["seatShare"] / AXIS_MAX:.1f}%"></span>'
        f'<span class="stm-dot gdp" style="--x:{100 * s["gdpShare"] / AXIS_MAX:.1f}%"></span>'
        f'<span class="stm-dot money" style="--x:{100 * s["moneyShare"] / AXIS_MAX:.1f}%"></span></span>'
        f'<span class="stm-vals" aria-hidden="true"><b class="gdp">{s["gdpShare"]:.1f}</b><b class="money">{s["moneyShare"]:.1f}</b><b class="seats">{s["seatShare"]:.1f}</b></span></li>')
ticks = ''.join(f'<span style="--x:{100 * t / AXIS_MAX:.0f}%">{t}%</span>' for t in range(0, AXIS_MAX + 1, 5))
write_partial('stm-shares', '<div class="stm-shares"><div class="stm-axis" aria-hidden="true"><span class="stm-name"></span>'
              f'<span class="stm-ticks">{ticks}</span><span class="stm-vals"><b class="gdp">GDP</b><b class="money">Money</b><b class="seats">Seats</b></span></div>'
              f'<ol class="stm-list">{"".join(rows_html)}</ol></div>')

# 2. Scatter: share of GDP (x) against share of central money (y), dot area by seats.
W, H, PAD_L, PAD_B, PAD_T, PAD_R = 640, 480, 56, 48, 16, 20
X_MAX, Y_MAX = 16, 18
px = lambda v: PAD_L + (W - PAD_L - PAD_R) * v / X_MAX
py = lambda v: H - PAD_B - (H - PAD_B - PAD_T) * v / Y_MAX
svg = [f'<svg class="stm-scatter" viewBox="0 0 {W} {H}" role="img" aria-labelledby="stm-scatter-t stm-scatter-d">'
       '<title id="stm-scatter-t">Share of GDP against share of central money, by state</title>'
       '<desc id="stm-scatter-d">Each circle is a state, sized by its Lok Sabha seats. States above the diagonal get a larger share of '
       'central transfers than their share of GDP; states below it get less. The table further down gives every figure.</desc>']
for v in range(0, X_MAX + 1, 4):
    svg.append(f'<line class="grid" x1="{px(v):.1f}" x2="{px(v):.1f}" y1="{PAD_T}" y2="{H - PAD_B}"/><text class="tick" x="{px(v):.1f}" y="{H - PAD_B + 20}" text-anchor="middle">{v}%</text>')
for v in range(0, Y_MAX + 1, 3):
    svg.append(f'<line class="grid" x1="{PAD_L}" x2="{W - PAD_R}" y1="{py(v):.1f}" y2="{py(v):.1f}"/><text class="tick" x="{PAD_L - 10}" y="{py(v) + 4:.1f}" text-anchor="end">{v}%</text>')
svg.append(f'<line class="diag" x1="{px(0):.1f}" y1="{py(0):.1f}" x2="{px(X_MAX):.1f}" y2="{py(X_MAX):.1f}"/>')
svg.append(f'<text class="diag-label" x="{px(13.2):.1f}" y="{py(13.2) - 10:.1f}" text-anchor="end">Money in line with GDP</text>')
svg.append(f'<text class="axis" x="{(PAD_L + W - PAD_R) / 2:.0f}" y="{H - 6}" text-anchor="middle">Share of GDP, 2024–25</text>')
svg.append(f'<text class="axis" transform="translate(14 {(PAD_T + H - PAD_B) / 2:.0f}) rotate(-90)" text-anchor="middle">Share of central money, 2024–25</text>')
# Label placement for the larger states: side of the circle and text anchor, set by hand to avoid overlaps.
LABELS = {'UP': 'right', 'MH': 'left', 'BR': 'right', 'TN': 'right', 'KA': 'below', 'GJ': 'left', 'MP': 'left',
          'WB': 'right', 'RJ': 'below', 'KL': 'above', 'TG': 'right', 'HR': 'below', 'OD': 'left', 'AP': 'right'}
for s in sorted(states, key=lambda s: -s['seatsNow']):
    r = 2.2 * s['seatsNow'] ** 0.5
    cls = 'gets' if s['gapPts'] > 0 else 'gives'
    svg.append(f'<circle class="{cls}" cx="{px(s["gdpShare"]):.1f}" cy="{py(s["moneyShare"]):.1f}" r="{r:.1f}"><title>{escape(s["name"])}: '
               f'{s["gdpShare"]:.1f}% of GDP, {s["moneyShare"]:.1f}% of central money, {s["seatsNow"]} seats</title></circle>')
for s in states:
    side = LABELS.get(s['id'])
    if not side:
        continue
    r = 2.2 * s['seatsNow'] ** 0.5
    cx, cy = px(s['gdpShare']), py(s['moneyShare'])
    x, y, anchor = {'right': (cx + r + 4, cy + 4, 'start'), 'left': (cx - r - 4, cy + 4, 'end'),
                    'below': (cx, cy + r + 13, 'middle'), 'above': (cx, cy - r - 5, 'middle')}[side]
    svg.append(f'<text class="lbl" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{escape(s["name"])}</text>')
svg.append('</svg>')
write_partial('stm-scatter', ''.join(svg))


# 3. Net transfers per person, large and small states on their own scales.
def per_person_list(group, label):
    top = max(s['perPerson'] for s in group)
    scale = top * 1.05
    avg = data['totals']['perPerson']
    items = ''.join(
        f'<li class="fc-drow {"up" if s["perPerson"] > avg else "down"}"><span class="fc-dname">{escape(s["name"])}</span>'
        f'<span class="stm-ptrack"><span class="stm-pbar" style="--w:{100 * s["perPerson"] / scale:.1f}%"></span></span>'
        f'<span class="fc-dval">₹{fmt_rs(s["perPerson"])}</span></li>'
        for s in sorted(group, key=lambda s: -s['perPerson']))
    return (f'<div class="stm-pgroup"><h3>{label}</h3><ol class="stm-plist" style="--avg:{100 * avg / scale:.1f}%" '
            f'aria-label="Net central transfers per person, {label}">{items}</ol></div>')


write_partial('stm-perperson', '<div class="stm-pgroups">' + per_person_list(LARGE, '18 large states') +
              per_person_list(SMALL, '10 smaller states') + '</div>')

# 4. Regions table.
reg_rows = ''.join(
    f'<tr><th scope="row">{escape(r["label"])}<small>{escape(", ".join(r["members"]))}</small></th>'
    f'<td>{r["gdpShare"]:.1f}%</td><td>{r["gstShare"]:.1f}%</td><td class="{"up" if r["moneyShare"] > r["gdpShare"] else "down"}">{r["moneyShare"]:.1f}%</td>'
    f'<td>{r["seatShare"]:.1f}%</td><td>{r["popShare"]:.1f}%</td><td>₹{fmt_rs(r["perPerson"])}</td></tr>'
    for r in regions)
write_partial('stm-regions', '<div class="fc-scroll"><table class="fc-table stm-rtable"><caption class="sr-only">Shares of GDP, GST, central money, '
              'Lok Sabha seats and population by region, and net central transfers per person</caption><thead><tr><th scope="col">Region</th>'
              '<th scope="col">GDP</th><th scope="col">GST paid</th><th scope="col">Central money</th><th scope="col">Seats</th>'
              f'<th scope="col">People</th><th scope="col">Money per person</th></tr></thead><tbody>{reg_rows}</tbody></table></div>')

# 5. Full table.
tab_rows = ''.join(
    f'<tr><th scope="row">{escape(s["name"])}</th><td>{s["gdpShare"]:.2f}</td><td>{s["gstShare"]:.2f}</td>'
    f'<td class="{"up" if s["gapPts"] > 0 else "down"}">{s["moneyShare"]:.2f}</td><td>{s["fc16"]:.2f}</td><td>{s["seatShare"]:.2f}</td>'
    f'<td>{s["popShare"]:.2f}</td><td>{s["seatsNow"]} → {s["seatsAfter"]:g}</td><td>{fmt_rs(s["perPerson"])}</td></tr>'
    for s in states)
write_partial('stm-table', '<div class="fc-scroll"><table class="fc-table stm-ttable"><caption class="sr-only">Every state: shares of GDP, GST, central money, '
              'the 16th Finance Commission pool, Lok Sabha seats and population, seats before and after the 50% rise, and net central '
              'transfers per person</caption><thead><tr><th scope="col">State</th><th scope="col">GDP (%)</th><th scope="col">GST paid (%)</th>'
              '<th scope="col">Central money (%)</th><th scope="col">16th FC (%)</th><th scope="col">Seats (%)</th><th scope="col">People (%)</th>'
              '<th scope="col">Seats, today → after</th><th scope="col">Money per person (₹)</th></tr></thead>'
              f'<tbody>{tab_rows}</tbody><tfoot><tr><th scope="row">All 28 states</th><td>100</td><td>100</td><td>100</td><td>100</td><td>100</td><td>100</td>'
              f'<td>524 → 786</td><td>{fmt_rs(data["totals"]["perPerson"])}</td></tr></tfoot></table></div>')
print('Wrote src/components/stm-*.hbs')
