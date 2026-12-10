"""Build the data, CSVs, chart partials and card for rkjat.in's "The rupee and the reserves" story.

Inputs (next to this script), both from the RBI's Database on Indian Economy (DBIE), as downloaded for
the India Economic Pulse project:
  rbi_reference_rates_daily.xlsx   RBI / FBIL reference rates, rupees per US dollar, pound, euro and
                                   100 yen, every working day from 25 August 1998 to 13 November 2025.
                                   FBIL has published the reference rate since 10 July 2018.
  rbi_forex_reserves_weekly.xlsx   India's foreign exchange reserves every week from 6 April 2001 to
                                   15 May 2026, in US$ million: total, foreign currency assets, gold,
                                   SDRs and the reserve position in the IMF.
It also reads src/data/india-trade.json (built by scripts/data/india-trade) for goods imports, to
work out how many months of imports the reserves would pay for.

Years are calendar years for the rupee and the reserves, and financial years (April to March) for import
cover. 2025 for the rupee ends on 13 November and 2026 for the reserves on 15 May; both are marked as
part years. To update, download the same two DBIE tables, replace the workbooks and run this script.

Outputs:
  src/data/rupee-reserves.json                                   data for the page and its tests
  public/portfolio/rupee-reserves/rupee_reserves_by_year.csv     yearly figures (the story's download)
  public/portfolio/rupee-reserves/rupee_monthly.csv              monthly average reference rates
  public/portfolio/rupee-reserves/reserves_weekly.csv            every week's reserves
  src/components/rr-*.hbs                                        static charts and the year table
  public/images/platforms/rupee-reserves.webp (and -640)         the project card

Usage, from the repository root: python3 scripts/data/rupee-reserves/build_rupee_reserves.py
"""
import json
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean

import openpyxl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent.parent / 'cards'))
import story_charts as sc  # noqa: E402
from make_card import Card  # noqa: E402

ROOT = sc.ROOT
OUT_PUBLIC = ROOT / 'public/portfolio/rupee-reserves'
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
CURRENCIES = [('usd', 'US dollar', 1), ('gbp', 'Pound sterling', 2), ('eur', 'Euro', 3), ('jpy', '100 Japanese yen', 4)]


def number(value):
    return float(value) if isinstance(value, (int, float)) else None


def day(d):
    return f'{d.day} {MONTHS[d.month - 1]} {d.year}'


def load_rates():
    sheet = openpyxl.load_workbook(HERE / 'rbi_reference_rates_daily.xlsx', read_only=True, data_only=True).worksheets[0]
    rows = []
    for row in sheet.iter_rows(values_only=True):
        if not isinstance(row[0], datetime) or number(row[1]) is None:
            continue  # header, notes, and the three holidays the table marks with '-'
        rows.append({'date': row[0].date(), **{key: number(row[col]) for key, _, col in CURRENCIES}})
    rows.sort(key=lambda r: r['date'])
    if len({r['date'] for r in rows}) != len(rows):
        raise ValueError('a date appears twice in the reference-rate table')
    return rows


def load_reserves():
    sheet = openpyxl.load_workbook(HERE / 'rbi_forex_reserves_weekly.xlsx', read_only=True, data_only=True).worksheets[0]
    rows = []
    for row in sheet.iter_rows(values_only=True):
        if not isinstance(row[0], datetime):
            continue
        rows.append({'date': row[0].date(), 'total': number(row[2]), 'fca': number(row[4]), 'gold': number(row[6]),
                     'sdr': number(row[8]) or 0.0, 'imf': number(row[10]) or 0.0})  # '-' means negligible
    rows.sort(key=lambda r: r['date'])
    for a, b in zip(rows, rows[1:]):
        if (b['date'] - a['date']).days != 7:
            raise ValueError(f"reserves are not weekly between {a['date']} and {b['date']}")
    for r in rows:
        parts = r['fca'] + r['gold'] + r['sdr'] + r['imf']
        if abs(parts - r['total']) > 25:  # US$ million; RBI's own table is off by $20 mn in the week of 27 Nov 2009
            raise ValueError(f"reserve parts do not add up on {r['date']}: {parts} vs {r['total']}")
    return rows


def main():
    rates, reserves = load_rates(), load_reserves()
    trade = json.loads((ROOT / 'src/data/india-trade.json').read_text())
    first_rate, last_rate = rates[0], rates[-1]
    first_res, last_res = reserves[0], reserves[-1]

    # Monthly and yearly averages of the reference rates.
    monthly = {}
    for r in rates:
        monthly.setdefault((r['date'].year, r['date'].month), []).append(r)
    months = [{'year': y, 'month': m, 'days': len(rs),
               **{key: round(mean(r[key] for r in rs if r[key] is not None), 4) if any(r[key] for r in rs) else None
                  for key, _, _ in CURRENCIES}}
              for (y, m), rs in sorted(monthly.items())]
    by_year = {}
    for r in rates:
        by_year.setdefault(r['date'].year, []).append(r)

    weakest = max(rates, key=lambda r: r['usd'])
    res_by_year = {}
    for r in reserves:
        res_by_year.setdefault(r['date'].year, []).append(r)
    peak = max(reserves, key=lambda r: r['total'])
    low_2022 = min((r for r in reserves if datetime(2021, 9, 1).date() <= r['date'] <= datetime(2023, 6, 30).date()),
                   key=lambda r: r['total'])
    high_2021 = max((r for r in reserves if r['date'].year == 2021), key=lambda r: r['total'])

    years = []
    prev_avg = None
    for year in range(first_rate['date'].year, max(last_rate['date'].year, last_res['date'].year) + 1):
        rs, ws = by_year.get(year), res_by_year.get(year)
        row = {'year': year}
        if rs:
            avg = mean(r['usd'] for r in rs)
            row.update(usd_avg=round(avg, 2), usd_low=round(min(r['usd'] for r in rs), 2), usd_high=round(max(r['usd'] for r in rs), 2),
                       usd_change_pct=None if prev_avg is None else round((avg / prev_avg - 1) * 100, 1),
                       rate_days=len(rs), rate_part_year=year in (first_rate['date'].year, last_rate['date'].year))
            prev_avg = avg
        if ws:
            end = ws[-1]
            row.update(reserves_end_bn=round(end['total'] / 1000, 1), fca_end_bn=round(end['fca'] / 1000, 1),
                       gold_end_bn=round(end['gold'] / 1000, 1), gold_share_pct=round(end['gold'] / end['total'] * 100, 1),
                       reserves_week=end['date'].isoformat(), reserves_part_year=end['date'].month < 12)
        years.append(row)

    # Import cover: reserves in the last week of March over a month of that financial year's goods imports.
    imports = {a['fy']: a['imports_bn'] for a in trade['annual']}
    cover = []
    for year in range(first_res['date'].year + 1, last_res['date'].year + 1):
        fy = f'{year - 1}-{str(year)[2:]}'
        march = [r for r in reserves if r['date'].year == year and r['date'].month == 3]
        if not march or fy not in imports:
            continue
        end = march[-1]
        cover.append({'fy': fy, 'reserves_bn': round(end['total'] / 1000, 1), 'week': end['date'].isoformat(),
                      'imports_bn': imports[fy], 'months': round(end['total'] / 1000 / (imports[fy] / 12), 1)})

    # Each currency: the first year with every currency on every day, against the latest year.
    a = next(y for y in sorted(by_year) if y > first_rate['date'].year
             and all(r[key] is not None for r in by_year[y] for key, _, _ in CURRENCIES))
    b = last_rate['date'].year
    since = []
    for key, name, _ in CURRENCIES:
        va, vb = mean(r[key] for r in by_year[a]), mean(r[key] for r in by_year[b])
        since.append({'currency': name, 'key': key, 'from_year': a, 'from': round(va, 2), 'to_year': b, 'to': round(vb, 2),
                      'rise_pct': round((vb / va - 1) * 100, 1)})

    def year_of(y):
        return next(r for r in years if r['year'] == y)

    data = {
        'source': 'RBI Database on Indian Economy: reference rates (FBIL since July 2018) and weekly foreign exchange reserves',
        'rates_first_day': first_rate['date'].isoformat(), 'rates_last_day': last_rate['date'].isoformat(),
        'reserves_first_week': first_res['date'].isoformat(), 'reserves_last_week': last_res['date'].isoformat(),
        'rate_first': first_rate['usd'], 'rate_last': last_rate['usd'],
        'weakest': {'date': weakest['date'].isoformat(), 'usd': weakest['usd']},
        'largest_day_fall': None,
        'reserves_first_bn': round(first_res['total'] / 1000, 1), 'reserves_last_bn': round(last_res['total'] / 1000, 1),
        'reserves_peak': {'date': peak['date'].isoformat(), 'bn': round(peak['total'] / 1000, 1)},
        'reserves_2021_high': {'date': high_2021['date'].isoformat(), 'bn': round(high_2021['total'] / 1000, 1)},
        'reserves_2022_low': {'date': low_2022['date'].isoformat(), 'bn': round(low_2022['total'] / 1000, 1)},
        'gold_share_last_pct': round(last_res['gold'] / last_res['total'] * 100, 1),
        'gold_last_bn': round(last_res['gold'] / 1000, 1),
        'currencies_since': since, 'years': years, 'import_cover': cover,
        'months': [{k: v for k, v in m.items()} for m in months],
    }
    biggest = max(zip(rates, rates[1:]), key=lambda p: p[1]['usd'] / p[0]['usd'])
    data['largest_day_fall'] = {'date': biggest[1]['date'].isoformat(), 'from': biggest[0]['usd'], 'to': biggest[1]['usd'],
                                'pct': round((biggest[1]['usd'] / biggest[0]['usd'] - 1) * 100, 1)}
    (ROOT / 'src/data/rupee-reserves.json').write_text(json.dumps(data, indent=1) + '\n')

    # CSVs.
    OUT_PUBLIC.mkdir(parents=True, exist_ok=True)
    sc.write_csv(OUT_PUBLIC / 'rupee_reserves_by_year.csv',
                 ['year', 'rupees_per_usd_average', 'rupees_per_usd_lowest', 'rupees_per_usd_highest', 'change_in_average_pct',
                  'trading_days', 'reserves_end_usd_bn', 'foreign_currency_assets_usd_bn', 'gold_usd_bn', 'gold_share_pct', 'reserves_week'],
                 [[r['year'], r.get('usd_avg', ''), r.get('usd_low', ''), r.get('usd_high', ''),
                   '' if r.get('usd_change_pct') is None else r['usd_change_pct'], r.get('rate_days', ''),
                   r.get('reserves_end_bn', ''), r.get('fca_end_bn', ''), r.get('gold_end_bn', ''), r.get('gold_share_pct', ''),
                   r.get('reserves_week', '')] for r in years])
    sc.write_csv(OUT_PUBLIC / 'rupee_monthly.csv',
                 ['month', 'trading_days', 'rupees_per_usd', 'rupees_per_gbp', 'rupees_per_eur', 'rupees_per_100_jpy'],
                 [[f"{m['year']}-{m['month']:02d}", m['days'], m['usd'], m['gbp'] or '', m['eur'] or '', m['jpy'] or ''] for m in months])
    sc.write_csv(OUT_PUBLIC / 'reserves_weekly.csv',
                 ['week_ended', 'total_usd_mn', 'foreign_currency_assets_usd_mn', 'gold_usd_mn', 'sdrs_usd_mn', 'imf_reserve_position_usd_mn'],
                 [[r['date'].isoformat(), round(r['total'], 2), round(r['fca'], 2), round(r['gold'], 2), round(r['sdr'], 2), round(r['imf'], 2)]
                  for r in reserves])

    rupee = lambda v: f'₹{v:,.2f}'
    usd = lambda v: f'${v:,.0f} bn'

    # The rupee, month by month.
    xs = [m['year'] + (m['month'] - 0.5) / 12 for m in months]
    weak_m = max(months, key=lambda m: m['usd'])
    sc.write_partial('rr-rupee', sc.lines_svg(
        'rr-rupee', f"Rupees per US dollar, monthly average, {MONTHS[months[0]['month'] - 1]} {months[0]['year']} to "
                    f"{MONTHS[months[-1]['month'] - 1]} {months[-1]['year']}",
        f"The rupee went from {rupee(months[0]['usd'])} to the dollar to {rupee(months[-1]['usd'])}. A higher line means a weaker rupee.",
        xs, [{'name': 'Rupees per US dollar', 'values': [m['usd'] for m in months], 'cls': 'signal'}],
        x_ticks=[(y, str(y)) for y in range(2000, last_rate['date'].year + 1, 5)], fmt=lambda v: f'₹{v:,.0f}', y_range=(30, 90),
        notes=[(2013 + 7.5 / 12, next(m['usd'] for m in months if (m['year'], m['month']) == (2013, 8)), 'Aug 2013: taper scare'),
               (xs[months.index(weak_m)], weak_m['usd'], f"{MONTHS[weak_m['month'] - 1]} {weak_m['year']}: {rupee(weak_m['usd'])}")]))

    # How much the rupee moved each year.
    changes = [r for r in years if r.get('usd_change_pct') is not None]
    sc.write_partial('rr-years', sc.columns_svg(
        'rr-years', f"Change in the rupee's yearly average against the US dollar, {changes[0]['year']} to {changes[-1]['year']}",
        'Each bar is the rise or fall in the average number of rupees per dollar from the year before. Above zero, the rupee weakened.',
        [str(r['year']) + (' (to 13 Nov)' if r.get('rate_part_year') else '') for r in changes],
        [r['usd_change_pct'] for r in changes],
        kinds=['soft' if r.get('rate_part_year') else ('neg' if r['usd_change_pct'] > 0 else 'hi') for r in changes],
        fmt=lambda v: f'{v:+.1f}%' if v else '0%', label_every=4,
        notes=[(changes.index(max(changes, key=lambda r: r['usd_change_pct'])),
                f"{max(changes, key=lambda r: r['usd_change_pct'])['year']}: +{max(r['usd_change_pct'] for r in changes):.1f}%")]))

    # Against four currencies.
    sc.write_partial('rr-since', sc.bar_list(
        f"How much more each currency cost in rupees, on average, in {b} than in {a}",
        [(s['currency'], s['rise_pct'], f"+{s['rise_pct']:.0f}%") for s in since]))

    # Reserves, one point a month (the month's last week).
    month_end = {}
    for r in reserves:
        month_end[(r['date'].year, r['date'].month)] = r
    pts = list(month_end.values())
    sc.write_partial('rr-reserves', sc.lines_svg(
        'rr-reserves', f"India's foreign exchange reserves, {day(first_res['date'])} to {day(last_res['date'])}",
        f"Reserves rose from {usd(first_res['total'] / 1000)} to a record {usd(peak['total'] / 1000)} on {day(peak['date'])}, "
        f"and were {usd(last_res['total'] / 1000)} on {day(last_res['date'])}. The lower line is gold.",
        [r['date'].year + (r['date'].timetuple().tm_yday - 0.5) / 366 for r in pts],
        [{'name': 'Total reserves', 'values': [r['total'] / 1000 for r in pts], 'cls': 'teal'},
         {'name': 'Gold', 'values': [r['gold'] / 1000 for r in pts], 'cls': 'signal'}],
        x_ticks=[(y, str(y)) for y in range(2005, last_res['date'].year + 1, 5)], fmt=lambda v: f'${v:,.0f} bn', y_range=(0, 750),
        notes=[(low_2022['date'].year + (low_2022['date'].timetuple().tm_yday - 0.5) / 366, low_2022['total'] / 1000,
                f"Oct 2022: {usd(low_2022['total'] / 1000)}"),
               (peak['date'].year + (peak['date'].timetuple().tm_yday - 0.5) / 366, peak['total'] / 1000,
                f"Record {usd(peak['total'] / 1000)}")]))

    # Gold's share of the reserves at the end of each year.
    res_years = [r for r in years if 'gold_share_pct' in r]
    sc.write_partial('rr-gold', sc.bar_list(
        "Gold as a share of India's foreign exchange reserves at the end of each year",
        [(str(r['year']) + (f" ({day(datetime.fromisoformat(r['reserves_week']))})" if r['reserves_part_year'] else ''),
          r['gold_share_pct'], f"{r['gold_share_pct']:.1f}%") for r in res_years if r['year'] % 2 == 1 or r['reserves_part_year']]))

    # Import cover.
    sc.write_partial('rr-cover', sc.columns_svg(
        'rr-cover', f"Months of goods imports India's reserves would pay for, {cover[0]['fy']} to {cover[-1]['fy']}",
        "Reserves in the last week of March divided by that financial year's average month of goods imports.",
        [c['fy'] for c in cover], [c['months'] for c in cover],
        kinds=['hi' if c['months'] >= 12 else '' for c in cover], fmt=lambda v: f'{v:g} months' if v else '0', label_every=4,
        notes=[(len(cover) - 1, f"{cover[-1]['months']:.1f} months")]))

    # Every year.
    sc.write_partial('rr-table', sc.table(
        f"The rupee and India's reserves by year, {years[0]['year']} to {years[-1]['year']}",
        ['Year', '₹ per $ (average)', 'Change', 'Reserves at year end', 'Gold share'],
        [[str(r['year']) + ('*' if r.get('rate_part_year') or r.get('reserves_part_year') else ''),
          rupee(r['usd_avg']) if 'usd_avg' in r else '',
          '' if r.get('usd_change_pct') is None else f"{r['usd_change_pct']:+.1f}%",
          usd(r['reserves_end_bn']) if 'reserves_end_bn' in r else '',
          f"{r['gold_share_pct']:.1f}%" if 'gold_share_pct' in r else ''] for r in reversed(years)]))

    # The card.
    low_gold = min(res_years, key=lambda r: r['gold_share_pct'])
    card = Card(f"The rupee and the reserves · {first_rate['date'].year} to {last_res['date'].year}", 'More reserves, a',
                'cheaper rupee', 'RBI reference rates and weekly foreign exchange reserves',
                [(rupee(last_rate['usd']), 'Rupees per dollar', f"{day(last_rate['date'])}; {rupee(first_rate['usd'])} in {first_rate['date'].year}"),
                 (usd(peak['total'] / 1000), 'Record reserves', day(peak['date'])),
                 (f"{data['gold_share_last_pct']:.1f}%", 'Gold share of reserves', f"{day(last_res['date'])}; {low_gold['gold_share_pct']:.1f}% at end-{low_gold['year']}")],
                f"Source: RBI DBIE. Rupee to {day(last_rate['date'])}; reserves to {day(last_res['date'])}")
    card.lines([([r['total'] / 1000 for r in pts], sc_teal), ([r['gold'] / 1000 for r in pts], sc_signal)],
               fmt=lambda v: f'${v:,.0f} bn' if v else '0', ticks=[0, 150, 300, 450, 600, 750],
               labels=[(0, str(pts[0]['date'].year)), (len(pts) // 2, str(pts[len(pts) // 2]['date'].year)),
                       (len(pts) - 1, str(pts[-1]['date'].year))])
    card.save('rupee-reserves')

    print(f"{len(rates)} days {first_rate['date']} to {last_rate['date']}: {rupee(first_rate['usd'])} to {rupee(last_rate['usd'])}, "
          f"weakest {rupee(weakest['usd'])} on {weakest['date']}; {len(reserves)} weeks to {last_res['date']}: "
          f"{usd(last_res['total'] / 1000)}, peak {usd(peak['total'] / 1000)} on {peak['date']}; gold {data['gold_share_last_pct']}%; "
          f"cover {cover[-1]['fy']} {cover[-1]['months']} months; since: {[(s['key'], s['rise_pct']) for s in since]}")


sc_teal, sc_signal = '#1f6f6a', '#b93d0c'

if __name__ == '__main__':
    main()
