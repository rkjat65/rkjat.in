"""Build the data, CSVs and chart partials for rkjat.in's "India's trade and the oil bill" story.

Input (next to this script):
  rbi_dbie_foreign_trade_monthly.xlsx  Monthly merchandise exports, imports and trade balance, April 1990
                                       to April 2026, in Rs crore and US$ million, with oil and non-oil
                                       splits from April 2011 to August 2025. RBI Database on Indian
                                       Economy (DBIE), "Foreign Trade" monthly table, as downloaded for
                                       the India Economic Pulse project. Source of the figures: DGCI&S,
                                       Ministry of Commerce and Industry.

Financial years run April to March. Annual totals are sums of the 12 months in US dollars. The latest
months are quick estimates that the ministry revises, and the oil split is not yet published for them.
To update, download the same table from DBIE, replace the workbook and run this script.

Outputs:
  src/data/india-trade.json                         data for the page and its tests
  public/portfolio/india-trade/india_trade_1990_2026.csv     yearly figures (the story's download)
  public/portfolio/india-trade/india_trade_monthly.csv       every month
  src/components/trd-*.hbs                          static charts and the year table

Usage, from the repository root: python3 scripts/data/india-trade/build_india_trade.py
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import story_charts as sc  # noqa: E402

ROOT = sc.ROOT
OUT_PUBLIC = ROOT / 'public/portfolio/india-trade'
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

# Columns of the DBIE table (US$ million).
EXP, EXP_OIL, IMP, IMP_OIL = 3, 5, 9, 11


def number(value):
    return float(value) if isinstance(value, (int, float)) else None


def fy_label(end_year):
    return f'{end_year - 1}-{str(end_year)[2:]}'


def load_months():
    sheet = openpyxl.load_workbook(HERE / 'rbi_dbie_foreign_trade_monthly.xlsx', read_only=True, data_only=True).worksheets[0]
    months = []
    for row in list(sheet.iter_rows(values_only=True))[2:]:
        when = row[1]
        if not hasattr(when, 'year'):
            continue
        exports, imports = number(row[EXP]), number(row[IMP])
        if exports is None or imports is None:
            raise ValueError(f'missing exports or imports for {when:%Y-%m}')
        months.append({
            'year': when.year, 'month': when.month,
            'exports': exports, 'imports': imports,
            'oil_exports': number(row[EXP_OIL]), 'oil_imports': number(row[IMP_OIL]),
        })
    months.sort(key=lambda m: (m['year'], m['month']))
    return months


def build():
    months = load_months()
    years = defaultdict(list)
    for m in months:
        years[m['year'] + 1 if m['month'] >= 4 else m['year']].append(m)
    annual = []
    for end, rows in sorted(years.items()):
        if len(rows) != 12:
            continue  # only complete financial years
        oil = all(r['oil_imports'] is not None for r in rows)
        exports = sum(r['exports'] for r in rows) / 1000
        imports = sum(r['imports'] for r in rows) / 1000
        entry = {'fy': fy_label(end), 'exports_bn': round(exports, 2), 'imports_bn': round(imports, 2),
                 'balance_bn': round(exports - imports, 2), 'oil_imports_bn': None, 'oil_exports_bn': None,
                 'oil_share_of_imports_pct': None, 'oil_balance_bn': None, 'non_oil_balance_bn': None}
        if oil:
            oil_imp = sum(r['oil_imports'] for r in rows) / 1000
            oil_exp = sum(r['oil_exports'] for r in rows) / 1000
            entry.update(oil_imports_bn=round(oil_imp, 2), oil_exports_bn=round(oil_exp, 2),
                         oil_share_of_imports_pct=round(100 * oil_imp / imports, 1),
                         oil_balance_bn=round(oil_exp - oil_imp, 2),
                         non_oil_balance_bn=round((exports - oil_exp) - (imports - oil_imp), 2))
        annual.append(entry)
    return months, annual


def main():
    months, annual = build()
    latest, first = annual[-1], annual[0]
    oil_years = [a for a in annual if a['oil_share_of_imports_pct'] is not None]
    last_oil = oil_years[-1]
    worst = min(annual, key=lambda a: a['balance_bn'])
    last_month = months[-1]
    recent = months[-24:]

    data = {
        'source': 'RBI DBIE, Foreign Trade (monthly), from DGCI&S',
        'first_month': f"{first['fy'][:4]}-04", 'last_month': f"{last_month['year']}-{last_month['month']:02d}",
        'latest_year': latest, 'first_year': first, 'last_oil_year': last_oil, 'largest_deficit_year': worst['fy'],
        'growth_exports_times': round(latest['exports_bn'] / first['exports_bn'], 1),
        'growth_imports_times': round(latest['imports_bn'] / first['imports_bn'], 1),
        'annual': annual,
    }
    sc.write(ROOT / 'src/data/india-trade.json', json.dumps(data, indent=1))

    # CSVs.
    cols = ['fy', 'exports_bn', 'imports_bn', 'balance_bn', 'oil_imports_bn', 'oil_exports_bn',
            'oil_share_of_imports_pct', 'oil_balance_bn', 'non_oil_balance_bn']
    sc.write_csv(OUT_PUBLIC / 'india_trade_1990_2026.csv',
                 ['financial_year', 'exports_usd_bn', 'imports_usd_bn', 'trade_balance_usd_bn', 'oil_imports_usd_bn',
                  'oil_exports_usd_bn', 'oil_share_of_imports_pct', 'oil_balance_usd_bn', 'non_oil_balance_usd_bn'],
                 [['' if a[c] is None else a[c] for c in cols] for a in annual])
    sc.write_csv(OUT_PUBLIC / 'india_trade_monthly.csv',
                 ['month', 'exports_usd_mn', 'imports_usd_mn', 'trade_balance_usd_mn', 'oil_exports_usd_mn', 'oil_imports_usd_mn'],
                 [[f"{m['year']}-{m['month']:02d}", round(m['exports'], 1), round(m['imports'], 1),
                   round(m['exports'] - m['imports'], 1),
                   '' if m['oil_exports'] is None else round(m['oil_exports'], 1),
                   '' if m['oil_imports'] is None else round(m['oil_imports'], 1)] for m in months])

    usd = lambda v: f'${v:,.0f} bn' if abs(v) >= 10 else f'${v:,.1f} bn'
    signed = lambda v: f'−{usd(abs(v))}' if v < 0 else f'+{usd(v)}'

    # Trade balance every year.
    labels = [a['fy'] for a in annual]
    balances = [a['balance_bn'] for a in annual]
    sc.write_partial('trd-balance', sc.columns_svg(
        'trd-balance', f"India's merchandise trade balance, {first['fy']} to {latest['fy']}",
        f"One bar per financial year, in US dollars. The goods deficit was {usd(abs(first['balance_bn']))} in {first['fy']} "
        f"and {usd(abs(latest['balance_bn']))} in {latest['fy']}, the largest in the series. The table below gives every year.",
        labels, balances, kinds=['neg' if v < 0 else 'hi' for v in balances],
        fmt=lambda v: f'${v:,.0f} bn', label_every=5,
        notes=[(len(annual) - 1, f"{latest['fy']}: {signed(latest['balance_bn'])}"),
               (labels.index('2008-09'), '2008-09: global crisis'),
               (labels.index('2020-21'), '2020-21: COVID')]))

    # Exports and imports.
    xs = list(range(len(annual)))
    sc.write_partial('trd-flows', sc.lines_svg(
        'trd-flows', f"India's merchandise exports and imports, {first['fy']} to {latest['fy']}",
        f"Imports rose from {usd(first['imports_bn'])} to {usd(latest['imports_bn'])} a year, and exports from "
        f"{usd(first['exports_bn'])} to {usd(latest['exports_bn'])}. The gap between the lines is the trade deficit.",
        xs, [{'name': 'Imports', 'values': [a['imports_bn'] for a in annual], 'cls': 'signal'},
             {'name': 'Exports', 'values': [a['exports_bn'] for a in annual], 'cls': 'teal'}],
        x_ticks=[(i, labels[i]) for i in range(0, len(annual), 5)] + [(len(annual) - 1, labels[-1])],
        fmt=lambda v: f'${v:,.0f} bn', y_range=(0, max(a['imports_bn'] for a in annual)),
        notes=[(len(annual) - 1, latest['imports_bn'], f"Imports {usd(latest['imports_bn'])}"),
               (len(annual) - 1, latest['exports_bn'], f"Exports {usd(latest['exports_bn'])}")]))

    # Oil's share of the import bill, and the deficit split into oil and the rest.
    sc.write_partial('trd-oil', sc.bar_list(
        "Crude oil and products as a share of India's merchandise imports, by financial year",
        [(a['fy'], a['oil_share_of_imports_pct'], f"{a['oil_share_of_imports_pct']:.1f}%") for a in oil_years]))
    sc.write_partial('trd-split', sc.table(
        "India's trade balance split into oil and everything else, by financial year, US$ billion",
        ['Year', 'Oil imports', 'Oil balance', 'Non-oil balance', 'Total balance'],
        [[a['fy'], usd(a['oil_imports_bn']), signed(a['oil_balance_bn']), signed(a['non_oil_balance_bn']),
          signed(a['balance_bn'])] for a in oil_years]))

    # The last 24 months.
    month_label = lambda m: f"{MONTHS[m['month'] - 1]} {m['year']}"
    month_bal = [(m['exports'] - m['imports']) / 1000 for m in recent]
    sc.write_partial('trd-months', sc.columns_svg(
        'trd-months', f"India's monthly merchandise trade balance, {month_label(recent[0])} to {month_label(recent[-1])}",
        f"One bar per month, in US dollars. The deficit ranged from {usd(abs(max(month_bal)))} to {usd(abs(min(month_bal)))} a month.",
        [month_label(m) for m in recent], [round(v, 2) for v in month_bal],
        kinds=['neg' if v < 0 else 'hi' for v in month_bal], fmt=lambda v: f'${v:,.0f} bn',
        tick_labels=[f"{MONTHS[m['month'] - 1]} {str(m['year'])[2:]}" if m['month'] in (1, 4, 7, 10) else '' for m in recent],
        notes=[(month_bal.index(min(month_bal)), f"{month_label(recent[month_bal.index(min(month_bal))])}: {signed(min(month_bal))}")]))

    # Every year.
    sc.write_partial('trd-table', sc.table(
        f"India's merchandise exports, imports and trade balance, {first['fy']} to {latest['fy']}, US$ billion",
        ['Year', 'Exports', 'Imports', 'Balance', 'Oil share of imports'],
        [[a['fy'], usd(a['exports_bn']), usd(a['imports_bn']), signed(a['balance_bn']),
          '' if a['oil_share_of_imports_pct'] is None else f"{a['oil_share_of_imports_pct']:.1f}%"] for a in reversed(annual)]))

    # The card image for the project lists.
    sys.path.insert(0, str(sc.ROOT / 'scripts/cards'))
    from make_card import Card
    card = Card(f"India's goods trade · {first['fy']} to {latest['fy']}", 'India buys more than it', 'sells',
                'Exports, imports and the oil bill, from RBI monthly trade data',
                [(usd(latest['exports_bn']), f"Exports in {latest['fy']}", 'Goods sold abroad'),
                 (usd(latest['imports_bn']), f"Imports in {latest['fy']}", 'Goods bought from abroad'),
                 (f"{last_oil['oil_share_of_imports_pct']:.1f}%", f"Oil's share of imports, {last_oil['fy']}", 'Crude and petroleum products')],
                f"Source: RBI DBIE, monthly foreign trade, {month_label(months[0])} to {month_label(months[-1])}")
    bal = [a['balance_bn'] for a in annual]
    card.columns(bal, ['neg' if v < 0 else 'hi' for v in bal], fmt=lambda v: f'−${abs(v):,.0f} bn' if v else '0',
                 ticks=[-350, -280, -210, -140, -70, 0],
                 labels=[(0, first['fy'][:4]), (len(bal) // 2, annual[len(bal) // 2]['fy'][:4]), (len(bal) - 1, latest['fy'][:4])],
                 callout=(len(bal) - 1, f"{signed(latest['balance_bn'])}"))
    card.save('india-trade')

    print(f"{len(months)} months, {len(annual)} full years {first['fy']} to {latest['fy']}; "
          f"{latest['fy']}: exports {latest['exports_bn']:.1f}, imports {latest['imports_bn']:.1f}, balance {latest['balance_bn']:.1f}; "
          f"oil share {last_oil['fy']} {last_oil['oil_share_of_imports_pct']}%; largest deficit {worst['fy']}")


if __name__ == '__main__':
    main()
