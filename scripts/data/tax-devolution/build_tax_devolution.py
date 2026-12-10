"""Build the contribution-vs-devolution page partials, FY 2020-21 to 2024-25.

Reads public/portfolio/tax-devolution/fiscal_federalism_data.csv (Ministry of Finance reply to
Rajya Sabha Unstarred Question 236, 2 December 2025) and writes static HTML partials to
src/components/td-*.hbs.

Run from the repo root: python3 scripts/data/tax-devolution/build_tax_devolution.py
"""
import csv
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'public/portfolio/tax-devolution/fiscal_federalism_data.csv'
OUT_PARTIALS = ROOT / 'src/components'

with open(SOURCE, newline='') as f:
    rows = list(csv.DictReader(f))
for r in rows:
    r['tax'] = float(r['Tax_Collection_Percent'])
    r['dev'] = float(r['Devolution_Percent'])
    r['gap'] = round(r['tax'] - r['dev'], 2)
    r['ratio'] = r['dev'] / r['tax']

esc = lambda text: html.escape(str(text), quote=True)
signed = lambda v: f'+{v:.2f}' if v > 0 else f'−{abs(v):.2f}'

# Diverging chart: largest net contributor first, largest net beneficiary last.
rows.sort(key=lambda r: -r['gap'])
top = max(abs(r['gap']) for r in rows)
chart = ['<ol class="fc-diverging" aria-label="Share of tax paid minus share of devolution received, in percentage points, largest net contributor first">']
for r in rows:
    kind = 'up' if r['gap'] > 0 else 'down'
    chart.append(
        f'<li class="fc-drow {kind}"><span class="fc-dname">{esc(r["State"])}</span>'
        f'<span class="fc-dtrack"><span class="fc-dbar" style="--w:{50 * abs(r["gap"]) / top:.1f}%"></span></span>'
        f'<span class="fc-dval">{signed(r["gap"])}</span></li>'
    )
chart.append('</ol>')
(OUT_PARTIALS / 'td-gap.hbs').write_text(''.join(chart) + '\n')

table = ['<table class="fc-table"><caption class="sr-only">Each state\'s share of tax collected and of devolution received, FY 2020–21 to 2024–25</caption>'
         '<thead><tr><th scope="col">State</th><th scope="col">Tax paid (₹ lakh cr)</th><th scope="col">Share of tax (%)</th>'
         '<th scope="col">Devolution (₹ lakh cr)</th><th scope="col">Share of devolution (%)</th><th scope="col">Gap (pts)</th>'
         '<th scope="col">Received per share paid</th></tr></thead><tbody>']
for r in rows:
    kind = 'up' if r['gap'] > 0 else 'down'
    table.append(
        f'<tr><th scope="row">{esc(r["State"])}</th><td>{float(r["Tax_Collection_Lakh_Crore"]):.2f}</td><td>{r["tax"]:.2f}</td>'
        f'<td>{float(r["Devolution_Lakh_Crore"]):.2f}</td><td>{r["dev"]:.2f}</td><td class="{kind}">{signed(r["gap"])}</td>'
        f'<td>{r["ratio"]:.2f}×</td></tr>'
    )
tax_total = sum(float(r['Tax_Collection_Lakh_Crore']) for r in rows)
dev_total = sum(float(r['Devolution_Lakh_Crore']) for r in rows)
table.append(f'</tbody><tfoot><tr><th scope="row">28 states</th><td>{tax_total:.2f}</td><td>100</td><td>{dev_total:.2f}</td><td>100</td><td></td><td></td></tr></tfoot></table>')
(OUT_PARTIALS / 'td-table.hbs').write_text(''.join(table) + '\n')

contributors = sum(r['gap'] > 0 for r in rows)
print(f'{len(rows)} states, {contributors} net contributors, tax ₹{tax_total:.2f} lakh cr, devolution ₹{dev_total:.2f} lakh cr')
