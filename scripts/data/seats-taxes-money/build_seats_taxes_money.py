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
