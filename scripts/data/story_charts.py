"""Shared pieces for the data-story build scripts: static SVG charts, HTML bar lists and tables.

Every chart is plain markup written into a Handlebars partial at build time, styled by
src/css/story.css with the site's colour tokens, so dark mode follows and no chart needs
JavaScript, a canvas or an iframe (the site check forbids those on site pages).

Used by scripts/data/<story>/build_<story>.py. Import with:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1])); import story_charts as sc
"""
import csv
import html
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PARTIALS = ROOT / 'src/components'


def esc(text):
    return html.escape(str(text), quote=True)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if text.endswith('\n') else text + '\n')


def write_partial(name, markup):
    write(PARTIALS / f'{name}.hbs', markup)


def write_csv(path, header, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(header)
        writer.writerows(rows)


def nice_ticks(lo, hi, count=5):
    """Round tick values that cover lo..hi, always including zero when the range crosses it."""
    span = (hi - lo) or abs(hi) or 1
    raw = span / count
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    start = math.floor(lo / step) * step
    ticks, value = [], start
    while value <= hi + step * 1e-9:
        ticks.append(round(value, 10))
        value += step
    if ticks[-1] < hi:
        ticks.append(round(ticks[-1] + step, 10))
    return ticks


def _frame(width, height, left, right, top, bottom):
    return dict(x0=left, x1=width - right, y0=top, y1=height - bottom)


def _svg_open(cid, width, height, title, desc):
    return (f'<svg class="st-svg" viewBox="0 0 {width} {height}" role="img" '
            f'aria-labelledby="{cid}-t {cid}-d"><title id="{cid}-t">{esc(title)}</title>'
            f'<desc id="{cid}-d">{esc(desc)}</desc>')


def _y_axis(f, ticks, y, fmt):
    out = ['<g class="st-grid">']
    for t in ticks:
        yy = y(t)
        out.append(f'<line class="{"zero" if t == 0 else ""}" x1="{f["x0"]}" x2="{f["x1"]}" y1="{yy:.1f}" y2="{yy:.1f}"/>'
                   f'<text x="{f["x0"] - 8}" y="{yy + 4:.1f}" text-anchor="end">{esc(fmt(t))}</text>')
    out.append('</g>')
    return ''.join(out)


def columns_svg(cid, title, desc, labels, values, *, kinds=None, fmt=str, label_every=5,
                width=1000, height=360, notes=(), tick_labels=None):
    """Vertical bars, one per label. kinds gives an extra class per bar (e.g. 'neg', 'hi').
    notes: (index, text) pairs written above or below that bar. Hover text is each bar's title."""
    f = _frame(width, height, 56, 12, 20, 34)
    lo, hi = min(0, min(values)), max(0, max(values))
    ticks = nice_ticks(lo, hi)
    lo, hi = ticks[0], ticks[-1]
    y = lambda v: f['y1'] - (v - lo) / (hi - lo) * (f['y1'] - f['y0'])
    slot = (f['x1'] - f['x0']) / len(values)
    bar = max(slot * 0.72, 1.5)
    out = [_svg_open(cid, width, height, title, desc), _y_axis(f, ticks, y, fmt), '<g class="st-bars">']
    for i, (label, v) in enumerate(zip(labels, values)):
        x = f['x0'] + i * slot + (slot - bar) / 2
        top, bottom = (y(v), y(0)) if v >= 0 else (y(0), y(v))
        cls = (kinds[i] if kinds else '') or ''
        out.append(f'<rect class="{cls}" x="{x:.1f}" y="{top:.1f}" width="{bar:.1f}" height="{max(bottom - top, 0.8):.1f}">'
                   f'<title>{esc(label)}: {esc(fmt(v))}</title></rect>')
    out.append('</g><g class="st-xlabels">')
    for i, label in enumerate(labels):
        shown = tick_labels[i] if tick_labels else (label if i % label_every == 0 or i == len(labels) - 1 else '')
        if shown:
            out.append(f'<text x="{f["x0"] + (i + 0.5) * slot:.1f}" y="{height - 12}" text-anchor="middle">{esc(shown)}</text>')
    out.append('</g><g class="st-notes">')
    for i, text in notes:
        v = values[i]
        yy = y(v) - 8 if v >= 0 else y(v) + 16
        anchor = 'end' if i > len(values) * 0.8 else 'middle'
        out.append(f'<text x="{f["x0"] + (i + 0.5) * slot:.1f}" y="{yy:.1f}" text-anchor="{anchor}">{esc(text)}</text>')
    out.append('</g></svg>')
    return ''.join(out)


def lines_svg(cid, title, desc, xs, series, *, x_ticks, fmt=str, y_range=None, width=1000, height=360,
              steps=False, notes=()):
    """Line chart. xs are numbers (e.g. decimal years); series is a list of dicts with
    name, values (None for gaps) and cls. x_ticks is a list of (x, label). steps draws a step line.
    notes: (x, value, text) placed beside a point."""
    f = _frame(width, height, 56, 16, 20, 34)
    every = [v for s in series for v in s['values'] if v is not None]
    lo, hi = y_range or (min(every), max(every))
    ticks = nice_ticks(lo, hi)
    lo, hi = ticks[0], ticks[-1]
    xmin, xmax = min(xs), max(xs)
    x = lambda v: f['x0'] + (v - xmin) / ((xmax - xmin) or 1) * (f['x1'] - f['x0'])
    y = lambda v: f['y1'] - (v - lo) / (hi - lo) * (f['y1'] - f['y0'])
    out = [_svg_open(cid, width, height, title, desc), _y_axis(f, ticks, y, fmt), '<g class="st-xlabels">']
    for xv, label in x_ticks:
        out.append(f'<line class="st-xtick" x1="{x(xv):.1f}" x2="{x(xv):.1f}" y1="{f["y1"]}" y2="{f["y1"] + 5}"/>'
                   f'<text x="{x(xv):.1f}" y="{height - 12}" text-anchor="middle">{esc(label)}</text>')
    out.append('</g>')
    for s in series:
        path, pen = [], False
        prev = None
        for xv, v in zip(xs, s['values']):
            if v is None:
                pen = False
                continue
            if steps and pen and prev is not None:
                path.append(f'L{x(xv):.1f},{y(prev):.1f}')
            path.append(f'{"L" if pen else "M"}{x(xv):.1f},{y(v):.1f}')
            pen, prev = True, v
        out.append(f'<path class="st-line {s.get("cls", "")}" d="{"".join(path)}"><title>{esc(s["name"])}</title></path>')
    out.append('<g class="st-notes">')
    for xv, v, text in notes:
        anchor = 'end' if x(xv) > f['x0'] + (f['x1'] - f['x0']) * 0.75 else 'start'
        dx = -8 if anchor == 'end' else 8
        out.append(f'<circle class="st-dot" cx="{x(xv):.1f}" cy="{y(v):.1f}" r="4"/>'
                   f'<text x="{x(xv) + dx:.1f}" y="{y(v) - 8:.1f}" text-anchor="{anchor}">{esc(text)}</text>')
    out.append('</g></svg>')
    return ''.join(out)


def bar_list(label, items, *, cls=''):
    """items: (name, value, shown) with value >= 0. Uses the site's .bar-list styles."""
    top = max(v for _, v, _ in items) or 1
    out = [f'<ol class="bar-list {cls}" aria-label="{esc(label)}">']
    for name, v, shown in items:
        out.append(f'<li><span class="bar-label">{esc(name)}</span><span class="bar-track">'
                   f'<span class="bar-fill" style="--w:{100 * v / top:.1f}%"></span></span>'
                   f'<span class="bar-value">{esc(shown)}</span></li>')
    out.append('</ol>')
    return ''.join(out)


def table(caption, headers, rows, *, foot=None, cls='fc-table'):
    """rows: lists whose first cell is the row header. Cells are escaped."""
    out = [f'<table class="{cls}"><caption class="sr-only">{esc(caption)}</caption><thead><tr>']
    out += [f'<th scope="col">{esc(h)}</th>' for h in headers]
    out.append('</tr></thead><tbody>')
    for row in rows:
        out.append(f'<tr><th scope="row">{esc(row[0])}</th>' + ''.join(f'<td>{esc(c)}</td>' for c in row[1:]) + '</tr>')
    out.append('</tbody>')
    if foot:
        out.append(f'<tfoot><tr><th scope="row">{esc(foot[0])}</th>' + ''.join(f'<td>{esc(c)}</td>' for c in foot[1:]) + '</tr></tfoot>')
    out.append('</table>')
    return ''.join(out)
