"""Draw a project card image (1200x675 and 640 wide WebP) in the style of the site's other cards.

Used by the data-story build scripts:
    from make_card import Card
    card = Card(eyebrow, headline, accent, subtitle, stats, source)
    card.columns(values, kinds) or card.lines(series) or card.bars(items)
    card.save('india-trade')   # writes public/images/platforms/india-trade.webp and -640.webp

Needs Pillow. Fonts: Inter for text and a bold serif for the headline. The site's own Fraunces font
ships only as WOFF2, which Pillow cannot read, so the script looks for Fraunces as a TTF or OTF first
(put one in scripts/cards/fonts/ to use it) and otherwise falls back to a system serif.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'public/images/platforms'
W, H = 1200, 675
PAPER, INK, MUTED, FAINT, LINE = '#f6f3ec', '#141a23', '#555d6b', '#7d838d', '#ddd5c6'
SIGNAL, TEAL, GREY = '#b93d0c', '#1f6f6a', '#9a9da3'

LOCAL = Path(__file__).resolve().parent / 'fonts'
CANDIDATES = {
    'serif': [LOCAL / 'Fraunces-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'],
    'serif-italic': [LOCAL / 'Fraunces-BoldItalic.ttf', '/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf',
                     '/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf'],
    'sans': [LOCAL / 'Inter-Regular.ttf', '/usr/share/fonts/opentype/inter/Inter-Regular.otf',
             '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'],
    'sans-bold': [LOCAL / 'Inter-SemiBold.ttf', '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf',
                  '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'],
}


FALLBACK = {'serif': '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf',
            'serif-italic': '/usr/share/fonts/truetype/dejavu/DejaVuSerif-BoldItalic.ttf'}


def font(kind, size):
    for path in CANDIDATES[kind]:
        if Path(path).exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default(size)


def draw_text(d, xy, text, kind, size, fill):
    """Draw text, using a fallback font for the rupee sign, which Liberation Serif lacks. Returns the width."""
    x, y = xy
    main = font(kind, size)
    for i, part in enumerate(text.split('₹')):
        if i:
            f = ImageFont.truetype(FALLBACK[kind], int(size * 0.9)) if kind in FALLBACK and Path(FALLBACK[kind]).exists() else main
            d.text((x, y + size * 0.08), '₹', font=f, fill=fill)
            x += d.textlength('₹', font=f)
        d.text((x, y), part, font=main, fill=fill)
        x += d.textlength(part, font=main)
    return x - xy[0]


class Card:
    def __init__(self, eyebrow, headline, accent, subtitle, stats, source):
        """headline is drawn in ink, then accent in italic signal orange, then a full stop.
        stats: up to three (big figure, label, small note)."""
        self.img = Image.new('RGB', (W, H), PAPER)
        self.d = ImageDraw.Draw(self.img)
        d = self.d
        d.rectangle((0, 0, W, 8), fill=SIGNAL)
        d.text((44, 38), eyebrow.upper(), font=font('sans-bold', 17), fill=SIGNAL)
        x = 44
        for text, kind, colour in ((headline + ' ', 'serif', INK), (accent, 'serif-italic', SIGNAL), ('.', 'serif', INK)):
            x += draw_text(d, (x, 66), text, kind, 50, colour)
        d.text((44, 134), subtitle, font=font('sans', 21), fill=MUTED)
        y = 196
        for big, label, note in stats[:3]:
            draw_text(d, (44, y), big, 'serif', 44, SIGNAL)
            d.text((44, y + 54), label, font=font('sans-bold', 19), fill=INK)
            d.text((44, y + 80), note, font=font('sans', 16), fill=MUTED)
            y += 128
            if y < 560:
                d.line((44, y - 18, 430, y - 18), fill=LINE, width=1)
        d.line((44, 620, W - 44, 620), fill=LINE, width=1)
        d.text((44, 634), source, font=font('sans', 15), fill=FAINT)
        tag = 'rkjat.in · @rkjat65'
        d.text((W - 44 - d.textlength(tag, font=font('sans-bold', 16)), 633), tag, font=font('sans-bold', 16), fill=INK)
        self.box = (500, 200, W - 50, 580)

    def _axis(self, lo, hi, fmt, ticks):
        x0, y0, x1, y1 = self.box
        y = lambda v: y1 - (v - lo) / (hi - lo) * (y1 - y0)
        for t in ticks:
            self.d.line((x0 + 44, y(t), x1, y(t)), fill=INK if t == 0 else LINE, width=2 if t == 0 else 1)
            label = fmt(t)
            self.d.text((x0 + 36 - self.d.textlength(label, font=font('sans', 14)), y(t) - 9), label, font=font('sans', 14), fill=FAINT)
        return y, x0 + 50, x1

    def columns(self, values, kinds, *, fmt, ticks, labels=(), callout=None):
        """kinds: per bar 'neg', 'hi', 'soft' or ''. labels: (index, text) shown under the axis."""
        lo, hi = ticks[0], ticks[-1]
        y, left, right = self._axis(lo, hi, fmt, ticks)
        slot = (right - left) / len(values)
        colours = {'neg': SIGNAL, 'hi': TEAL, 'soft': '#cfcac0', '': GREY}
        for i, v in enumerate(values):
            x = left + i * slot + slot * 0.14
            top, bottom = sorted((y(v), y(0)))
            self.d.rectangle((x, top, x + slot * 0.72, max(bottom, top + 1)), fill=colours[kinds[i]])
        for i, text in labels:
            tx = left + (i + 0.5) * slot
            self.d.text((tx - self.d.textlength(text, font=font('sans', 14)) / 2, self.box[3] + 8), text, font=font('sans', 14), fill=FAINT)
        if callout:
            i, text = callout
            tx = left + (i + 0.5) * slot
            ty = y(values[i]) + (8 if values[i] < 0 else -26)
            w = self.d.textlength(text, font=font('sans-bold', 15))
            self.d.text((min(tx - w / 2, self.box[2] - w), ty), text, font=font('sans-bold', 15), fill=SIGNAL)

    def lines(self, series, *, fmt, ticks, labels=()):
        """series: (values, colour) with values evenly spaced. labels: (index, text) under the axis."""
        lo, hi = ticks[0], ticks[-1]
        y, left, right = self._axis(lo, hi, fmt, ticks)
        n = max(len(values) for values, _ in series)
        x = lambda i: left + i / (n - 1) * (right - left)
        for values, colour in series:
            points = [(x(i), y(v)) for i, v in enumerate(values) if v is not None]
            self.d.line(points, fill=colour, width=4, joint='curve')
        for i, text in labels:
            self.d.text((x(i) - self.d.textlength(text, font=font('sans', 14)) / 2, self.box[3] + 8), text, font=font('sans', 14), fill=FAINT)

    def bars(self, items, *, colour=SIGNAL):
        """Horizontal bars: (label, value, shown)."""
        x0, y0, x1, y1 = self.box
        top = max(v for _, v, _ in items)
        row = (y1 - y0) / len(items)
        for i, (label, v, shown) in enumerate(items):
            yy = y0 + i * row
            self.d.text((x0, yy + row / 2 - 10), label, font=font('sans', 16), fill=INK)
            bx = x0 + 230
            width = (x1 - bx - 80) * v / top
            self.d.rectangle((bx, yy + row * 0.2, bx + max(width, 2), yy + row * 0.8), fill=colour)
            self.d.text((bx + width + 10, yy + row / 2 - 10), shown, font=font('sans-bold', 16), fill=INK)

    def save(self, name):
        OUT.mkdir(parents=True, exist_ok=True)
        self.img.save(OUT / f'{name}.webp', 'WEBP', quality=86, method=6)
        small = self.img.resize((640, 360), Image.LANCZOS)
        small.save(OUT / f'{name}-640.webp', 'WEBP', quality=84, method=6)
