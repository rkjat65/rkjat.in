"""Build the data, CSVs, chart partials and card for rkjat.in's "The Union Budget, 2021-22 to 2026-27" story.

Inputs (next to this script), all from the Union Budget's "Budget at a Glance" at indiabudget.gov.in, as
downloaded for the ARTHA budget project (github.com/rkjat65/budget_analysis):
  budget_2023-24_bag1.xlsx, budget_2023-24_bag5.xlsx   Budget 2023-24: the summary and receipts tables,
                                                        with 2021-22 actuals, 2022-23 BE and RE, 2023-24 BE.
                                                        Converted from the published .xls with LibreOffice.
  budget_2025-26_bag1.xlsx, budget_2025-26_bag5.xlsx   Budget 2025-26: 2023-24 actuals, 2024-25 BE and RE,
                                                        2025-26 BE.
  budget_2026-27_budget_at_a_glance.xlsx               Budget 2026-27: 2024-25 actuals, 2025-26 BE and RE,
                                                        2026-27 BE, with receipts and spending by purpose.

All amounts are in rupees crore; deficits also come as a share of GDP. Where two documents give the same
year, the newer document is used. For the year-by-year view each year takes its latest figure: actuals
where published, otherwise revised estimates (RE), otherwise budget estimates (BE). 2022-23 actuals are not
in these files, so 2022-23 is shown at RE.

Outputs:
  src/data/union-budget.json                                data for the page and its tests
  public/portfolio/union-budget/union_budget_2021_2027.csv  every figure, every estimate (the download)
  src/components/bud-*.hbs                                  static charts and tables
  public/images/platforms/union-budget.webp (and -640)      the project card

Usage, from the repository root: python3 scripts/data/union-budget/build_union_budget.py
"""
import json
import re
import sys
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent.parent / 'cards'))
import story_charts as sc  # noqa: E402
from make_card import Card  # noqa: E402

ROOT = sc.ROOT
OUT_PUBLIC = ROOT / 'public/portfolio/union-budget'

# (file, sheet or None for the first, the four columns' labels)
SUMMARY_FILES = [
    ('budget_2023-24_bag1.xlsx', None, ['2021-22 A', '2022-23 BE', '2022-23 RE', '2023-24 BE']),
    ('budget_2025-26_bag1.xlsx', None, ['2023-24 A', '2024-25 BE', '2024-25 RE', '2025-26 BE']),
    ('budget_2026-27_budget_at_a_glance.xlsx', 'BAAG', ['2024-25 A', '2025-26 BE', '2025-26 RE', '2026-27 BE']),
]
RECEIPT_FILES = [
    ('budget_2023-24_bag5.xlsx', None, SUMMARY_FILES[0][2]),
    ('budget_2025-26_bag5.xlsx', None, SUMMARY_FILES[1][2]),
    ('budget_2026-27_budget_at_a_glance.xlsx', 'Receipts', SUMMARY_FILES[2][2]),
]
# English label at the start of a row -> our key.
SUMMARY_ROWS = {
    'revenue_receipts': r'1\. Revenue Receipts', 'net_tax': r'2\. Tax Revenue', 'non_tax': r'3\. Non Tax Revenue',
    'recovery_loans': r'5\. Recovery of Loans', 'other_receipts': r'6\. Other Receipts',
    'borrowings': r'7\. Borrowings', 'total_expenditure': r'9\. Total Expenditure', 'revenue_expenditure': r'10\. On Revenue',
    'interest': r'11\. Interest Payments', 'grants_capital': r'12\. Grants in Aid', 'capital_expenditure': r'13\. On Capital',
    'effective_capex': r'14\. Effective Capital', 'revenue_deficit': r'15\. Revenue Deficit',
    'fiscal_deficit': r'17\. Fiscal Deficit', 'primary_deficit': r'18\. Primary Deficit',
}
RECEIPT_ROWS = {
    'gross_tax': r'Gross Tax Revenue', 'corporation_tax': r'a\. Corporation Tax', 'income_tax': r'b\. Taxes on Income',
    'customs': r'[cd]\. Customs', 'excise': r'[de]\. Union Excise', 'gst': r'[eg]\. GST', 'states_share': r"Less - State's share",
}
DEFICITS = ('revenue_deficit', 'fiscal_deficit', 'primary_deficit')
YEARS = ['2021-22', '2022-23', '2023-24', '2024-25', '2025-26', '2026-27']
STAGE = {'A': 'Actuals', 'RE': 'Revised estimate', 'BE': 'Budget estimate'}


def english(cells):
    """The row's English label: the first text cell with Latin letters and no Devanagari."""
    for c in cells:
        if isinstance(c, str) and re.search(r'[A-Za-z]', c) and not re.search(r'[ऀ-ॿ]', c):
            return c.strip()
    return ''


def parse_value(cell):
    """A number, or a '1584521\\n(6.7)' deficit cell. Returns (value, share of GDP or None)."""
    if isinstance(cell, (int, float)):
        return float(cell), None
    if isinstance(cell, str):
        m = re.fullmatch(r'\s*(-?[\d.]+)\s*(?:\(([\d.]+)\))?\s*', cell.replace('\n', ' '))
        if m:
            return float(m.group(1)), float(m.group(2)) if m.group(2) else None
    return None, None


def read_table(name, sheet, labels, wanted):
    wb = openpyxl.load_workbook(HERE / name, data_only=True)
    ws = wb[sheet] if sheet else wb.worksheets[0]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    out = {label: {} for label in labels}
    for i, row in enumerate(rows):
        text = english(row)
        for key, pattern in wanted.items():
            if not re.match(r'\s*' + pattern, text) or key in out[labels[0]]:
                continue
            values = [parse_value(c) for c in row if parse_value(c)[0] is not None]
            if len(values) != 4:
                raise ValueError(f'{name}: expected four figures for {key!r}, found {len(values)}')
            shares = [s for _, s in values]
            if key in DEFICITS and shares[0] is None:  # 2026-27 puts the GDP shares on the next row
                shares = [float(re.sub(r'[()]', '', c)) for c in rows[i + 1] if isinstance(c, str) and re.fullmatch(r'\([\d.]+\)', c.strip())]
            for label, (value, _), share in zip(labels, values, shares if key in DEFICITS else [None] * 4):
                out[label][key] = value
                if key in DEFICITS:
                    if share is None:
                        raise ValueError(f'{name}: no GDP share for {key} in {label}')
                    out[label][key + '_gdp_pct'] = share
    for label in labels:
        missing = set(wanted) - set(out[label])
        if missing:
            raise ValueError(f'{name}: {label} is missing {sorted(missing)}')
    return out


def purposes(name):
    """Spending by purpose (the second table on the 'Expenditure of GOI' sheet) for the four columns."""
    ws = openpyxl.load_workbook(HERE / name, data_only=True)['Expenditure of GOI']
    started, out = False, []
    for row in ws.iter_rows(values_only=True):
        text = english(row)
        nums = [c for c in row if isinstance(c, (int, float))]
        if text.startswith('Pension'):
            started = True
        if started and text.startswith('Grand Total'):
            break
        if started and len(nums) == 4 and text and not text.startswith('Subsidy'):
            out.append({'purpose': text.strip(), 'values': nums})
    return out


def main():
    estimates = {}
    for name, sheet, labels in SUMMARY_FILES:  # older documents first, so newer ones overwrite
        for label, values in read_table(name, sheet, labels, SUMMARY_ROWS).items():
            estimates.setdefault(label, {}).update(values)
    for name, sheet, labels in RECEIPT_FILES:
        for label, values in read_table(name, sheet, labels, RECEIPT_ROWS).items():
            estimates[label].update(values)

    # Checks that hold in every Budget at a Glance. The documents themselves are off by small amounts in a
    # few places (2022-23 RE's primary deficit is ₹4,000 crore off fiscal deficit minus interest), so a gap
    # under 0.5% is recorded, not fatal.
    discrepancies = []

    def check(label, what, printed, worked_out):
        gap = printed - worked_out
        if abs(gap) > 5:
            if abs(gap) > abs(printed) * 0.005:
                raise ValueError(f'{label}: {what} is {printed}, but works out to {worked_out}')
            discrepancies.append({'estimate': label, 'item': what, 'printed': printed, 'worked_out': round(worked_out, 2)})

    for label, e in estimates.items():
        check(label, 'total expenditure', e['total_expenditure'], e['revenue_expenditure'] + e['capital_expenditure'])
        check(label, 'fiscal deficit', e['fiscal_deficit'],
              e['total_expenditure'] - e['revenue_receipts'] - e['recovery_loans'] - e['other_receipts'])
        check(label, 'primary deficit', e['primary_deficit'], e['fiscal_deficit'] - e['interest'])
        # The 2023-24 document prints 2021-22 non-tax revenue as 3651132 for 365113; take it from the totals.
        e['non_tax'] = e['revenue_receipts'] - e['net_tax']

    # The year-by-year view: each year at its latest stage.
    series = []
    for year in YEARS:
        stage = next(s for s in ('A', 'RE', 'BE') if f'{year} {s}' in estimates)
        e = estimates[f'{year} {stage}']
        series.append({'fy': year, 'stage': stage, **{k: round(v, 2) for k, v in e.items()},
                       'interest_share_of_revenue_pct': round(e['interest'] / e['revenue_receipts'] * 100, 1),
                       'interest_share_of_spending_pct': round(e['interest'] / e['total_expenditure'] * 100, 1)})
    latest, first = series[-1], series[0]

    # Promised and spent: capital expenditure at each stage.
    capex = [{'fy': y, **{s: estimates[f'{y} {s}']['capital_expenditure'] for s in ('BE', 'RE', 'A') if f'{y} {s}' in estimates}}
             for y in YEARS]

    # 2026-27 by purpose.
    by_purpose = purposes('budget_2026-27_budget_at_a_glance.xlsx')
    labels27 = SUMMARY_FILES[2][2]
    names = {'Fertiliser': 'Fertiliser subsidy', 'Food': 'Food subsidy', 'Petroleum': 'Petroleum subsidy',
             'Home Affairs ( including Union Territories)': 'Home Affairs (with Union Territories)',
             'Others': 'Everything else', 'Interest': 'Interest on debt'}
    spend27 = sorted(({'purpose': names.get(re.sub(r'\s+', ' ', p['purpose']).strip(), re.sub(r'\s+', ' ', p['purpose']).strip()),
                       'actual_2024_25': p['values'][0],
                       'be_2026_27': p['values'][3]} for p in by_purpose), key=lambda p: -p['be_2026_27'])
    total27 = estimates['2026-27 BE']['total_expenditure']
    if abs(sum(p['be_2026_27'] for p in spend27) - total27) > 20:
        raise ValueError('spending by purpose does not add up to the 2026-27 total')

    e27 = estimates['2026-27 BE']
    sources27 = [('Taxes (the Centre\'s share)', e27['net_tax']), ('Borrowing', e27['fiscal_deficit']),
                 ('Non-tax revenue', e27['non_tax']), ('Loan recoveries and asset sales', e27['recovery_loans'] + e27['other_receipts'])]

    data = {
        'source': 'Union Budget, Budget at a Glance 2023-24, 2025-26 and 2026-27 (indiabudget.gov.in)',
        'unit': 'rupees crore', 'years': series, 'document_discrepancies': discrepancies, 'capex_stages': capex,
        'estimates': {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in estimates.items()},
        'spending_by_purpose_2026_27': spend27,
        'sources_2026_27': [{'source': s, 'crore': round(v, 2), 'per_100': round(v / total27 * 100, 1)} for s, v in sources27],
    }
    (ROOT / 'src/data/union-budget.json').write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n')

    # CSV: every estimate.
    OUT_PUBLIC.mkdir(parents=True, exist_ok=True)
    keys = list(SUMMARY_ROWS) + [k + '_gdp_pct' for k in DEFICITS] + list(RECEIPT_ROWS)
    order = sorted(estimates, key=lambda l: (l.split()[0], ['BE', 'RE', 'A'].index(l.split()[1])))
    sc.write_csv(OUT_PUBLIC / 'union_budget_2021_2027.csv', ['financial_year', 'stage'] + keys,
                 [[l.split()[0], STAGE[l.split()[1]]] + [round(estimates[l][k], 2) for k in keys] for l in order])

    lakh = lambda v: f'₹{v / 100000:,.2f} lakh cr'
    years_lbl = [f"{s['fy']} {s['stage']}" for s in series]

    # Fiscal deficit as a share of GDP.
    sc.write_partial('bud-deficit', sc.columns_svg(
        'bud-deficit', f"The Centre's fiscal deficit as a share of GDP, {first['fy']} to {latest['fy']}",
        f"From {first['fiscal_deficit_gdp_pct']}% of GDP in {first['fy']} to {latest['fiscal_deficit_gdp_pct']}% budgeted for {latest['fy']}.",
        years_lbl, [s['fiscal_deficit_gdp_pct'] for s in series], kinds=['hi' if s['stage'] == 'A' else 'soft' for s in series],
        fmt=lambda v: f'{v:g}%', label_every=1, height=320,
        tick_labels=[f"{s['fy']} ({s['stage']})" for s in series],
        notes=[(i, f"{s['fiscal_deficit_gdp_pct']}%") for i, s in enumerate(series)]))

    # Where ₹100 of 2026-27 spending comes from.
    sc.write_partial('bud-from', sc.bar_list(
        'Where each ₹100 the Centre plans to spend in 2026-27 comes from',
        [(s['source'], s['per_100'], f"₹{s['per_100']:.1f}") for s in data['sources_2026_27']]))

    # Where it goes: the largest purposes.
    top = [p for p in spend27 if p['purpose'] != 'Everything else'][:12]
    sc.write_partial('bud-goes', sc.bar_list(
        'The largest areas of Union spending in 2026-27, budget estimate, rupees lakh crore',
        [(p['purpose'], p['be_2026_27'], f"₹{p['be_2026_27'] / 100000:.2f} lakh cr") for p in top]))

    # Taxes: income tax overtook corporation tax.
    xs = list(range(len(series)))
    sc.write_partial('bud-taxes', sc.lines_svg(
        'bud-taxes', f"Union tax collections by tax, {first['fy']} to {latest['fy']}, rupees lakh crore",
        f"Income tax rose from {lakh(first['income_tax'])} to {lakh(latest['income_tax'])}, past corporation tax "
        f"({lakh(latest['corporation_tax'])}) and GST ({lakh(latest['gst'])}).",
        xs, [{'name': 'Income tax', 'values': [s['income_tax'] / 100000 for s in series], 'cls': 'signal'},
             {'name': 'Corporation tax', 'values': [s['corporation_tax'] / 100000 for s in series], 'cls': 'teal'},
             {'name': 'GST (Centre)', 'values': [s['gst'] / 100000 for s in series], 'cls': 'soft'}],
        x_ticks=[(i, f"{s['fy']} {s['stage']}") for i, s in enumerate(series)], fmt=lambda v: f'₹{v:g}L cr', y_range=(0, 16),
        notes=[(len(series) - 1, latest['income_tax'] / 100000, f"Income tax {lakh(latest['income_tax'])}")]))

    # Capex: promised and spent.
    money = lambda v: '' if v is None else lakh(v)
    sc.write_partial('bud-capex', sc.table(
        'Capital expenditure at each stage of the budget, rupees lakh crore',
        ['Year', 'Budgeted (BE)', 'Revised (RE)', 'Spent (actuals)'],
        [[c['fy'], money(c.get('BE')), money(c.get('RE')), money(c.get('A'))] for c in capex]))

    # The year table.
    sc.write_partial('bud-table', sc.table(
        f"The Union Budget in summary, {first['fy']} to {latest['fy']}, rupees lakh crore",
        ['Year', 'Stage', 'Spending', 'Revenue receipts', 'Interest', 'Capital spending', 'Fiscal deficit', 'Deficit, % of GDP'],
        [[s['fy'], STAGE[s['stage']], lakh(s['total_expenditure']), lakh(s['revenue_receipts']), lakh(s['interest']),
          lakh(s['capital_expenditure']), lakh(s['fiscal_deficit']), f"{s['fiscal_deficit_gdp_pct']}%"] for s in reversed(series)]))

    # The card.
    card = Card(f"The Union Budget · {first['fy']} to {latest['fy']}", 'A quarter goes on', 'interest',
                f"Where the Centre's ₹{latest['total_expenditure'] / 100000:.1f} lakh crore goes in {latest['fy']}",
                [(f"₹{latest['total_expenditure'] / 100000:.1f}L cr", f"Spending, {latest['fy']} BE", f"₹{first['total_expenditure'] / 100000:.1f}L cr in {first['fy']}"),
                 (f"{latest['interest_share_of_spending_pct']:.0f}%", 'Goes on interest', f"{latest['interest_share_of_revenue_pct']:.0f}% of revenue receipts"),
                 (f"{latest['fiscal_deficit_gdp_pct']}%", 'Fiscal deficit, % of GDP', f"{first['fiscal_deficit_gdp_pct']}% in {first['fy']}")],
                'Source: Union Budget, Budget at a Glance 2023-24, 2025-26 and 2026-27')
    card.bars([(p['purpose'].replace(' (with Union Territories)', ''), p['be_2026_27'], f"₹{p['be_2026_27'] / 100000:.1f}L cr")
               for p in spend27 if p['purpose'] != 'Everything else'][:7])
    card.save('union-budget')

    print(' | '.join(f"{s['fy']} {s['stage']}: spend {s['total_expenditure']:.0f}, FD {s['fiscal_deficit_gdp_pct']}%, "
                     f"interest {s['interest_share_of_spending_pct']}% of spend" for s in series))
    print('discrepancies', discrepancies)
    print('sources', data['sources_2026_27'])
    print('top', [(p['purpose'], p['be_2026_27']) for p in spend27[:8]])


if __name__ == '__main__':
    main()
