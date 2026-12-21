"""Gigantum's time digits.

The digit shapes are drawn in znamenke.svg: the ten digits and the colon side
by side, each in an element whose id names it ("zero" ... "nine", "colon").
The drawing is the size of the fenix 7's medium wide font: digits 48 x 125
pixels with vertical strokes 15 wide, so that font is the drawing itself,
pixel for pixel. Round digits fill the whole height; flat-topped and
flat-bottomed ones stop one unit short.

A font is described by the height and width of a digit and the width of its
vertical strokes, all in whole pixels. Heights are scaled; widths are fitted
piecewise, so every vertical stroke comes out exactly `stem` pixels wide
whatever the size. Not every digit is equally wide: the "1" and the "5" are
narrower and the "4" is wider than the rest.

Only what the drawing uses is read from the SVG: paths with absolute M, L, H,
V, C and Z commands, <rect> with rx, and <use> with translate() and rotate().
"""
import math
import os
import re
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageDraw

SS = 8                      # supersampling used when rasterising
MASTER_W = 48               # in the drawing: width of a regular digit,
MASTER_H = 125              # height of every digit,
MASTER_STEM = 15            # and width of a vertical stroke

IDS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
       "six": "6", "seven": "7", "eight": "8", "nine": "9", "colon": ":"}
# Digits with a single vertical stroke: where it starts, from the digit's left edge.
# "7" has none. All the others have one on each edge.
SINGLE_STEM = {"1": 15, "4": 30}
NO_STEM = "7"

_HERE = os.path.dirname(os.path.abspath(__file__))
_SVG = "{http://www.w3.org/2000/svg}"
_HREF = "{http://www.w3.org/1999/xlink}href"
_KAPPA = 0.5523             # control point distance for a quarter circle


def _path_contours(d):
    """Contours of a path: lists of ("M"|"L", x, y) and ("C", x1, y1, x2, y2, x3, y3)."""
    tokens = re.findall(r"[A-Za-z]|-?\d*\.?\d+(?:[eE][-+]?\d+)?", d)
    contours, cur, cmd, i = [], None, None, 0
    x = y = 0.0

    def take(n):
        nonlocal i
        vals = [float(t) for t in tokens[i:i + n]]
        i += n
        return vals

    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd == "Z":
                continue
        if cmd == "M":
            x, y = take(2)
            cur = [("M", x, y)]
            contours.append(cur)
            cmd = "L"
            continue
        if cmd == "L":
            x, y = take(2)
        elif cmd == "H":
            x, = take(1)
        elif cmd == "V":
            y, = take(1)
        elif cmd == "C":
            c = take(6)
            x, y = c[4], c[5]
            cur.append(("C",) + tuple(c))
            continue
        else:
            raise ValueError("znamenke.svg: path command %r is not supported "
                             "(use absolute M, L, H, V, C, Z)" % cmd)
        cur.append(("L", x, y))
    return contours


def _rect_contour(x, y, w, h, r):
    k = r * (1 - _KAPPA)
    x1, y1 = x + w, y + h
    return [("M", x + r, y), ("L", x1 - r, y), ("C", x1 - k, y, x1, y + k, x1, y + r),
            ("L", x1, y1 - r), ("C", x1, y1 - k, x1 - k, y1, x1 - r, y1),
            ("L", x + r, y1), ("C", x + k, y1, x, y1 - k, x, y1 - r),
            ("L", x, y + r), ("C", x, y + k, x + k, y, x + r, y)]


def _transform(text):
    """An SVG transform list as a function on points."""
    ops = re.findall(r"(\w+)\(([^)]*)\)", text or "")

    def apply(px, py):
        for name, args in reversed(ops):
            a = [float(v) for v in re.split(r"[\s,]+", args.strip())]
            if name == "translate":
                px, py = px + a[0], py + (a[1] if len(a) > 1 else 0)
            elif name == "rotate" and len(a) == 1:
                c, s = math.cos(math.radians(a[0])), math.sin(math.radians(a[0]))
                px, py = px * c - py * s, px * s + py * c
            else:
                raise ValueError("znamenke.svg: transform %s(%s) is not supported" % (name, args))
        return px, py
    return apply


def _map(contours, f):
    return [[(seg[0],) + tuple(v for j in range(1, len(seg), 2) for v in f(seg[j], seg[j + 1]))
             for seg in contour] for contour in contours]


def _element_contours(el, by_id):
    tag = el.tag.replace(_SVG, "")
    if tag == "path":
        out = _path_contours(el.get("d"))
    elif tag == "rect":
        out = [_rect_contour(*(float(el.get(k, 0)) for k in ("x", "y", "width", "height", "rx")))]
    elif tag == "g":
        out = [c for child in el for c in _element_contours(child, by_id)]
    elif tag == "use":
        out = _element_contours(by_id[el.get(_HREF, el.get("href"))[1:]], by_id)
    else:
        return []
    return _map(out, _transform(el.get("transform")))


def _points(contour, fx, fy, steps=24):
    """Polygon for one contour, mapped through fx and fy."""
    pts, cur = [], None
    for seg in contour:
        if seg[0] in ("M", "L"):
            cur = (seg[1], seg[2])
            pts.append((fx(cur[0]), fy(cur[1])))
        else:
            x0, y0 = cur
            x1, y1, x2, y2, x3, y3 = seg[1:]
            for i in range(1, steps + 1):
                t = i / steps
                u = 1 - t
                x = u ** 3 * x0 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3 * x3
                y = u ** 3 * y0 + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t ** 3 * y3
                pts.append((fx(x), fy(y)))
            cur = (x3, y3)
    return pts


def _bbox(contours):
    pts = [p for c in contours for p in _points(c, float, float)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def load_outlines(path=None):
    """{char: {"w": width, "contours": [...]}} with x measured from the glyph's left edge."""
    root = ET.parse(path or os.path.join(_HERE, "znamenke.svg")).getroot()
    by_id = {el.get("id"): el for el in root.iter() if el.get("id")}
    out = {}
    for name, ch in IDS.items():
        contours = _element_contours(by_id[name], by_id)
        left, _, right, _ = _bbox(contours)
        out[ch] = {"w": right - left,
                   "contours": _map(contours, lambda x, y, left=left: (x - left, y))}
    return out


def _piecewise(src, dst):
    def f(x):
        last = len(src) - 2
        for i in range(len(src) - 1):
            if x <= src[i + 1] or i == last:
                return dst[i] + (x - src[i]) * (dst[i + 1] - dst[i]) / (src[i + 1] - src[i])
    return f


def _fill(size, contours, fx, fy, antialias=False):
    """Even-odd fill of the contours (so counters stay open), as an "L" image: black and white
    only, or with grey edge pixels when anti-aliased."""
    w, h = size
    acc = Image.new("1", (w * SS, h * SS), 0)
    for contour in contours:
        layer = Image.new("1", acc.size, 0)
        ImageDraw.Draw(layer).polygon(_points(contour, lambda x: fx(x) * SS, lambda y: fy(y) * SS),
                                      fill=1)
        acc = ImageChops.logical_xor(acc, layer)
    small = acc.convert("L").resize((w, h), Image.BOX)
    return small if antialias else small.point(lambda v: 255 if v >= 128 else 0)


class Digits:
    """Digit masks for a font `h` pixels tall with `w` pixel wide digits and `stem` pixel strokes.

    antialias: edge pixels get the share of them that the shape covers, instead of being
    switched on from half coverage up. Thresholding the anti-aliased glyphs at 128 gives the
    plain ones back.
    """

    def __init__(self, h, w, stem, antialias=False, outlines=None):
        self.H, self.W, self.a, self.antialias = h, w, stem, antialias
        self.outlines = outlines or load_outlines()

    def _knots(self, ch):
        """Where the glyph's vertical strokes begin and end: in the drawing, and in this font."""
        gw = self.outlines[ch]["w"]
        k = self.W / MASTER_W
        if ch == NO_STEM:
            return [0, gw], [0, round(gw * k)]
        if ch in SINGLE_STEM:
            s = SINGLE_STEM[ch]
            left, right = round(s * k), round((gw - s - MASTER_STEM) * k)
            return [0, s, s + MASTER_STEM, gw], [0, left, left + self.a, left + self.a + right]
        w = self.W + round((gw - MASTER_W) * k)
        return [0, MASTER_STEM, gw - MASTER_STEM, gw], [0, self.a, w - self.a, w]

    def cell_width(self, ch):
        """Width of the glyph's bitmap."""
        if ch == ":":
            return max(3, round(self.W / 3))
        return self._knots(ch)[1][-1]

    def glyph(self, ch):
        if ch == ":":
            return self.colon()
        src, dst = self._knots(ch)
        ky = self.H / MASTER_H
        return _fill((dst[-1], self.H), self.outlines[ch]["contours"],
                     _piecewise(src, dst), lambda y: y * ky, self.antialias)

    def colon(self):
        """The dots in their own narrow cell. Each keeps its shape: it is scaled by the cell's
        width in both directions and centred where the drawing has it."""
        d = self.cell_width(":")
        g = self.outlines[":"]
        k = d / g["w"]
        out = Image.new("L", (d, self.H), 0)
        for contour in g["contours"]:
            _, top, _, bottom = _bbox([contour])
            dh = max(1, round((bottom - top) * k))
            mask = _fill((d, dh), [contour], lambda x: x * k, lambda y: (y - top) * k,
                         self.antialias)
            out.paste(mask, (0, round((top + bottom) / 2 * self.H / MASTER_H - dh / 2)))
        return out

    def glyphs(self):
        return {ch: self.glyph(ch) for ch in "0123456789:"}
