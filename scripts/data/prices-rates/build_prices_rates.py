"""Build the data, CSVs, chart partials and card for rkjat.in's "Prices, factories and rates" story.

Inputs (next to this script), as downloaded for the India Economic Pulse project:
  rbi_dbie_price_indices_monthly.xlsx  RBI DBIE price indices: CPI combined (2012=100), January 2013 to April
                                       2026, and WPI (2011-12=100), April 2012 to April 2026, with WPI's
                                       primary, fuel and manufactured groups. CPI from NSO (MoSPI), WPI
                                       from the Office of the Economic Adviser (DPIIT).
  rbi_policy_rates.xlsx                RBI policy rates on each date they changed, to 5 December 2025.
  mospi_iip_monthly.xlsx               Index of Industrial Production (2011-12=100), April 2012 to September
                                       2025: the general index, manufacturing, electricity and the six
                                       use-based groups. Latest three months are provisional.

Inflation is the change in an index from the same month a year earlier. A financial year's inflation or
growth compares the year's average index with the previous year's, as the RBI and NSO report it. The repo
rate is shown from 3 May 2011, since when it has been the RBI's single policy rate.

Outputs:
  src/data/prices-rates.json                               data for the page and its tests
  public/portfolio/prices-rates/prices_rates_by_year.csv   yearly figures (the story's download)
  public/portfolio/prices-rates/prices_rates_monthly.csv   every month: indices, inflation, IIP, repo
  public/portfolio/prices-rates/repo_rate_changes.csv      every repo change since May 2011
  src/components/pfr-*.hbs                                 static charts and tables
  public/images/platforms/prices-rates.webp (and -640)     the project card

Usage, from the repository root: python3 scripts/data/prices-rates/build_prices_rates.py
"""
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path
from statistics import mean

import openpyxl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent.parent / 'cards'))
import story_charts as sc  # noqa: E402
from make_card import Card  # noqa: E402

ROOT = sc.ROOT
OUT_PUBLIC = ROOT / 'public/portfolio/prices-rates'
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
SINGLE_POLICY_RATE = date(2011, 5, 3)
RATES_AS_OF = date(2026, 5, 23)  # when the policy-rate table was saved; no change after 5 Dec 2025 to that date
USE_GROUPS = ['Primary Goods', 'Capital Goods', 'Intermediate Goods', 'Infrastructure/ Construction Goods',
              'Consumer Durables', 'Consumer Non-Durables']


def as_date(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, str):
        try:
            return datetime.fromisoformat(v.strip()).date()
        except ValueError:
            return None
    return None


def number(v):
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str) and re.fullmatch(r'\s*-?\d+(\.\d+)?\s*', v):
        return float(v)
    return None  # '-' means no change or no data


def month_end(y, m):
    return date.fromordinal(date(y + (m == 12), m % 12 + 1, 1).toordinal() - 1)


def fy_of(year, month):
    return f'{year}-{str(year + 1)[2:]}' if month >= 4 else f'{year - 1}-{str(year)[2:]}'


def load_prices():
    rows = list(openpyxl.load_workbook(HERE / 'rbi_dbie_price_indices_monthly.xlsx', read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True))
    head = [str(c or '') for c in rows[0]]
    col = lambda text: next(i for i, h in enumerate(head) if text in h)
    cols = {'cpi': col('Consumer Price Index  (2012=100)'), 'cpi_rural': col('1.1 Rural'), 'cpi_urban': col('1.2 Urban'),
            'wpi': col('3 Wholesale Price Index'), 'wpi_primary': col('3.1 Primary'), 'wpi_fuel': col('3.2 Fuel'),
            'wpi_manufactured': col('3.3 Manufactured')}
    out = {}
    for r in rows[1:]:
        d = as_date(r[0])
        if d:
            out[(d.year, d.month)] = {k: number(r[i]) for k, i in cols.items()}
    return out


def load_repo():
    rows = list(openpyxl.load_workbook(HERE / 'rbi_policy_rates.xlsx', read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True))
    head = next(i for i, r in enumerate(rows) if r[2] == 'Repo Rate')
    changes = sorted((as_date(r[0]), number(r[2])) for r in rows[head + 1:] if as_date(r[0]) and number(r[2]) is not None)
    changes = [(d, v) for d, v in changes if d >= SINGLE_POLICY_RATE]
    # Some dated rows only move other rates (17 April 2020 cut the reverse repo); keep real repo changes.
    changes = [c for i, c in enumerate(changes) if i == 0 or c[1] != changes[i - 1][1]]
    if len({d for d, _ in changes}) != len(changes):
        raise ValueError('two repo rates on one date')
    return changes


def load_iip():
    wb = openpyxl.load_workbook(HERE / 'mospi_iip_monthly.xlsx', read_only=True, data_only=True)

    def block(sheet, names):
        """The first (2011-12 base) block of a sheet: {name: {(year, month): index}}."""
        rows = list(wb[sheet].iter_rows(values_only=True))
        head = next(i for i, r in enumerate(rows) if r[0] and 'Item Description' in str(r[0]))
        months = []
        for c in rows[head][1:]:
            m = re.match(r'(\d{4}):(\d{2})', str(c or ''))
            months.append((int(m.group(1)), int(m.group(2))) if m else None)
        out = {}
        for r in rows[head + 1:]:
            if not r[0]:
                break
            name = str(r[0]).strip()
            if name in names:
                out[name] = {m: float(v) for m, v in zip(months, r[1:]) if m and isinstance(v, (int, float))}
        missing = set(names) - set(out)
        if missing:
            raise ValueError(f'{sheet}: missing {missing}')
        return out

    return block('IIP (Sector wise) ', ['General Index', 'Manufacturing', 'Electricity']), block('IIP (Use Based)', USE_GROUPS)


def yoy(series):
    return {k: round((v / series[(k[0] - 1, k[1])] - 1) * 100, 2) for k, v in series.items()
            if (k[0] - 1, k[1]) in series and series[(k[0] - 1, k[1])]}


def fy_growth(series):
    """{fy: growth of the year's average index over the previous year's}, complete years only."""
    by_fy = {}
    for (y, m), v in series.items():
        by_fy.setdefault(fy_of(y, m), []).append(v)
    full = {fy: mean(v) for fy, v in by_fy.items() if len(v) == 12}
    fys = sorted(full)
    return {b: round((full[b] / full[a] - 1) * 100, 1) for a, b in zip(fys, fys[1:]) if int(b[:4]) == int(a[:4]) + 1}, full


def main():
    prices, repo, (sectors, uses) = load_prices(), load_repo(), load_iip()
    cpi = {k: v['cpi'] for k, v in prices.items() if v['cpi'] is not None}
    wpi = {k: v['wpi'] for k, v in prices.items() if v['wpi'] is not None}
    iip = sectors['General Index']
    for name, s in (('CPI', cpi), ('WPI', wpi), ('IIP', iip)):
        ks = sorted(s)
        expect = (ks[-1][0] - ks[0][0]) * 12 + ks[-1][1] - ks[0][1] + 1
        if len(ks) != expect:
            raise ValueError(f'{name} has gaps: {len(ks)} months, expected {expect}')
    cpi_inf, wpi_inf, iip_g = yoy(cpi), yoy(wpi), yoy(iip)

    def repo_on(d):
        rate = None
        for when, v in repo:
            if when <= d:
                rate = v
        return rate

    # Months from the first CPI inflation figure.
    keys = sorted(k for k in cpi_inf)
    months = []
    for y, m in keys:
        months.append({'month': f'{y}-{m:02d}', 'cpi': cpi[(y, m)], 'cpi_inflation': cpi_inf[(y, m)],
                       'wpi': wpi.get((y, m)), 'wpi_inflation': wpi_inf.get((y, m)),
                       'iip': iip.get((y, m)), 'iip_growth': iip_g.get((y, m)),
                       'repo': repo_on(month_end(y, m))})
    last = months[-1]
    fuel = {k: v['wpi_fuel'] for k, v in prices.items() if v['wpi_fuel'] is not None}
    fuel_inf = yoy(fuel)
    last_key = (int(last['month'][:4]), int(last['month'][5:]))
    last['wpi_fuel_inflation'] = fuel_inf.get(last_key)
    cpi_fy, _ = fy_growth(cpi)
    wpi_fy, _ = fy_growth(wpi)
    iip_fy, iip_avg = fy_growth(iip)
    use_avg = {g: fy_growth(s)[1] for g, s in uses.items()}
    years = []
    for fy in sorted(set(cpi_fy) | set(wpi_fy) | set(iip_fy)):
        end = date(int(fy[:4]) + 1, 3, 31)
        years.append({'fy': fy, 'cpi_inflation': cpi_fy.get(fy), 'wpi_inflation': wpi_fy.get(fy), 'iip_growth': iip_fy.get(fy),
                      'repo_at_year_end': repo_on(end) if end <= RATES_AS_OF else None})

    # Repo changes since 2011, with the move each time.
    moves = [{'date': d.isoformat(), 'repo': v, 'change_bps': None if i == 0 else round((v - repo[i - 1][1]) * 100)}
             for i, (d, v) in enumerate(repo)]
    hikes = [m for m in moves if (m['change_bps'] or 0) > 0]
    cuts = [m for m in moves if (m['change_bps'] or 0) < 0]
    peak_cpi = max(months, key=lambda m: m['cpi_inflation'])
    low_cpi = min(months, key=lambda m: m['cpi_inflation'])
    peak_wpi = max((m for m in months if m['wpi_inflation'] is not None), key=lambda m: m['wpi_inflation'])
    above_6 = sum(m['cpi_inflation'] > 6 for m in months if m['month'] >= '2016-10')
    below_2 = sum(m['cpi_inflation'] < 2 for m in months if m['month'] >= '2016-10')
    target_months = [m for m in months if m['month'] >= '2016-10']  # the 4% target since October 2016
    last_fy = [y for y in years if y['iip_growth'] is not None][-1]
    first_use_fy = '2012-13'
    use_growth = sorted(({'group': (lambda t: t[0] + t[1:].lower())(g.replace('/ ', ' and ')),
                          'index_2012_13': round(use_avg[g][first_use_fy], 1), 'index_latest': round(use_avg[g][last_fy['fy']], 1),
                          'rise_pct': round((use_avg[g][last_fy['fy']] / use_avg[g][first_use_fy] - 1) * 100, 1)} for g in USE_GROUPS),
                        key=lambda u: -u['rise_pct'])

    data = {
        'source': 'RBI Database on Indian Economy (CPI from NSO, WPI from DPIIT, policy rates) and MoSPI\'s Index of Industrial Production',
        'cpi_first_month': f'{min(cpi)[0]}-{min(cpi)[1]:02d}', 'cpi_last_month': f'{max(cpi)[0]}-{max(cpi)[1]:02d}',
        'wpi_last_month': f'{max(wpi)[0]}-{max(wpi)[1]:02d}', 'iip_first_month': f'{min(iip)[0]}-{min(iip)[1]:02d}',
        'iip_last_month': f'{max(iip)[0]}-{max(iip)[1]:02d}', 'repo_last_change': repo[-1][0].isoformat(), 'rates_as_of': RATES_AS_OF.isoformat(), 'repo_now': repo[-1][1],
        'latest': last, 'peak_cpi': peak_cpi, 'low_cpi': low_cpi, 'peak_wpi': peak_wpi,
        'target_months': len(target_months), 'months_above_6': above_6, 'months_below_2': below_2,
        'hikes': len(hikes), 'cuts': len(cuts), 'repo_moves': moves, 'years': years, 'use_based': use_growth,
        'use_based_years': [first_use_fy, last_fy['fy']], 'months': months,
    }
    (ROOT / 'src/data/prices-rates.json').write_text(json.dumps(data, indent=1) + '\n')

    OUT_PUBLIC.mkdir(parents=True, exist_ok=True)
    blank = lambda v: '' if v is None else v
    sc.write_csv(OUT_PUBLIC / 'prices_rates_by_year.csv',
                 ['financial_year', 'cpi_inflation_pct', 'wpi_inflation_pct', 'iip_growth_pct', 'repo_rate_at_year_end_pct'],
                 [[y['fy'], blank(y['cpi_inflation']), blank(y['wpi_inflation']), blank(y['iip_growth']), blank(y['repo_at_year_end'])] for y in years])
    all_months = sorted(set(prices) | set(iip))
    sc.write_csv(OUT_PUBLIC / 'prices_rates_monthly.csv',
                 ['month', 'cpi_2012_100', 'cpi_rural', 'cpi_urban', 'cpi_inflation_pct', 'wpi_2011_12_100', 'wpi_primary', 'wpi_fuel_power',
                  'wpi_manufactured', 'wpi_inflation_pct', 'iip_general_2011_12_100', 'iip_manufacturing', 'iip_electricity', 'iip_growth_pct',
                  'repo_rate_end_of_month_pct'],
                 [[f'{y}-{m:02d}', blank(prices.get((y, m), {}).get('cpi')), blank(prices.get((y, m), {}).get('cpi_rural')),
                   blank(prices.get((y, m), {}).get('cpi_urban')), blank(cpi_inf.get((y, m))), blank(prices.get((y, m), {}).get('wpi')),
                   blank(prices.get((y, m), {}).get('wpi_primary')), blank(prices.get((y, m), {}).get('wpi_fuel')),
                   blank(prices.get((y, m), {}).get('wpi_manufactured')), blank(wpi_inf.get((y, m))), blank(iip.get((y, m))),
                   blank(sectors['Manufacturing'].get((y, m))), blank(sectors['Electricity'].get((y, m))), blank(iip_g.get((y, m))),
                   blank(repo_on(month_end(y, m)) if month_end(y, m) <= RATES_AS_OF else None)]
                  for y, m in all_months if (y, m) >= (2012, 4)])
    sc.write_csv(OUT_PUBLIC / 'repo_rate_changes.csv', ['date', 'repo_rate_pct', 'change_basis_points'],
                 [[m['date'], m['repo'], blank(m['change_bps'])] for m in moves])

    label = lambda key: f"{MONTHS[int(key[5:]) - 1]} {key[:4]}"
    xs = [int(m['month'][:4]) + (int(m['month'][5:]) - 0.5) / 12 for m in months]
    ticks = [(y, str(y)) for y in range(2014, int(last['month'][:4]) + 1, 2)]

    # CPI inflation and the repo rate.
    sc.write_partial('pfr-cpi', sc.lines_svg(
        'pfr-cpi', f"CPI inflation and the RBI repo rate, {label(months[0]['month'])} to {label(last['month'])}",
        f"Retail inflation peaked at {peak_cpi['cpi_inflation']}% in {label(peak_cpi['month'])} and fell to {low_cpi['cpi_inflation']}% in "
        f"{label(low_cpi['month'])}. The repo rate, a step line, was {repo[-1][1]}% after {repo[-1][0]:%-d %B %Y}.",
        xs, [{'name': 'CPI inflation', 'values': [m['cpi_inflation'] for m in months], 'cls': 'signal'},
             {'name': 'Repo rate', 'values': [m['repo'] for m in months], 'cls': 'teal'}],
        x_ticks=ticks, fmt=lambda v: f'{v:g}%', y_range=(0, 10), steps=True,
        notes=[(xs[months.index(peak_cpi)], peak_cpi['cpi_inflation'], f"{label(peak_cpi['month'])}: {peak_cpi['cpi_inflation']}%"),
               (xs[months.index(low_cpi)], low_cpi['cpi_inflation'], f"{label(low_cpi['month'])}: {low_cpi['cpi_inflation']}%")]))

    # CPI against WPI.
    both = [m for m in months if m['wpi_inflation'] is not None]
    sc.write_partial('pfr-wpi', sc.lines_svg(
        'pfr-wpi', f"Retail (CPI) and wholesale (WPI) inflation, {label(both[0]['month'])} to {label(both[-1]['month'])}",
        f"Wholesale inflation swings far more than retail: from {min(m['wpi_inflation'] for m in both)}% to {peak_wpi['wpi_inflation']}%.",
        [xs[months.index(m)] for m in both],
        [{'name': 'WPI inflation', 'values': [m['wpi_inflation'] for m in both], 'cls': 'soft'},
         {'name': 'CPI inflation', 'values': [m['cpi_inflation'] for m in both], 'cls': 'signal'}],
        x_ticks=ticks, fmt=lambda v: f'{v:g}%', y_range=(-8, 18),
        notes=[(xs[months.index(peak_wpi)], peak_wpi['wpi_inflation'], f"{label(peak_wpi['month'])}: {peak_wpi['wpi_inflation']}%"),
               (xs[-1], last['wpi_inflation'], f"{label(last['month'])}: {last['wpi_inflation']}%")]))

    # IIP growth by year.
    iy = [y for y in years if y['iip_growth'] is not None]
    sc.write_partial('pfr-iip', sc.columns_svg(
        'pfr-iip', f"Growth in industrial production (IIP), {iy[0]['fy']} to {iy[-1]['fy']}",
        'Each bar is the change in the year\'s average Index of Industrial Production from the year before.',
        [y['fy'] for y in iy], [y['iip_growth'] for y in iy], kinds=['neg' if y['iip_growth'] < 0 else 'hi' for y in iy],
        fmt=lambda v: f'{v:g}%', label_every=2,
        notes=[(i, f"{y['iip_growth']:+.1f}%") for i, y in enumerate(iy) if y['fy'] in ('2020-21', '2021-22')]))

    # Use-based groups.
    sc.write_partial('pfr-use', sc.bar_list(
        f"Growth in industrial output by use, {first_use_fy} to {last_fy['fy']}",
        [(u['group'], u['rise_pct'], f"+{u['rise_pct']:.0f}%") for u in use_growth]))

    # Repo moves.
    sc.write_partial('pfr-repo', sc.table(
        'Every change in the RBI repo rate since May 2011', ['Date', 'Repo rate', 'Change'],
        [[datetime.fromisoformat(m['date']).strftime('%-d %b %Y'), f"{m['repo']:g}%",
          '' if m['change_bps'] is None else f"{m['change_bps']:+d} bp"] for m in reversed(moves)]))

    # Year table.
    pct = lambda v: '' if v is None else f'{v:g}%'
    sc.write_partial('pfr-table', sc.table(
        'Inflation, industrial growth and the repo rate by financial year',
        ['Year', 'CPI inflation', 'WPI inflation', 'IIP growth', 'Repo at year end'],
        [[y['fy'], pct(y['cpi_inflation']), pct(y['wpi_inflation']), pct(y['iip_growth']),
          pct(y['repo_at_year_end'])] for y in reversed(years)]))

    # Card.
    card = Card(f"Prices, factories and rates · {months[0]['month'][:4]} to {last['month'][:4]}", 'Inflation fell, and so did',
                'rates', 'CPI inflation (orange) and the RBI repo rate (green), month by month',
                [(f"{last['cpi_inflation']}%", f"CPI inflation, {label(last['month'])}", f"{peak_cpi['cpi_inflation']}% in {label(peak_cpi['month'])}"),
                 (f"{repo[-1][1]:g}%", 'Repo rate', f"Since {repo[-1][0]:%-d %b %Y}"),
                 (f"{last_fy['iip_growth']}%", f"Factory output growth, {last_fy['fy']}", 'Index of Industrial Production')],
                f"Source: RBI DBIE, NSO, DPIIT, MoSPI. CPI to {label(last['month'])}; repo last changed {repo[-1][0]:%-d %b %Y}")
    card.lines([([m['cpi_inflation'] for m in months], '#b93d0c'), ([m['repo'] for m in months], '#1f6f6a')],
               fmt=lambda v: f'{v:g}%', ticks=[0, 2, 4, 6, 8, 10],
               labels=[(0, months[0]['month'][:4]), (len(months) // 2, months[len(months) // 2]['month'][:4]), (len(months) - 1, last['month'][:4])])
    card.save('prices-rates')

    print(f"CPI {data['cpi_first_month']}..{data['cpi_last_month']}, latest {last['cpi_inflation']}%, peak {peak_cpi['month']} {peak_cpi['cpi_inflation']}, "
          f"low {low_cpi['month']} {low_cpi['cpi_inflation']}; WPI peak {peak_wpi['month']} {peak_wpi['wpi_inflation']}, latest {last['wpi_inflation']}; "
          f"repo {repo[-1]}, {len(hikes)} hikes {len(cuts)} cuts; above6 {above_6}/{len(target_months)} below2 {below_2}")
    for y in years:
        print(y)
    print(use_growth)


if __name__ == '__main__':
    main()
