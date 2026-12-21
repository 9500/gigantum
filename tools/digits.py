"""Gigantum's time digits.

The digit shapes are stored as outlines in digit_outlines.json. They were
traced from the digits of the watch face this one is modelled on: its pixel
bitmaps were recovered from published screenshots and turned into smooth
outlines, so that the same shapes can be drawn at any size. Drawn at the
original's own sizes (39 x 107 and 44 x 115 pixels on a 240 pixel screen)
the outlines give the original's bitmaps back. "3", "4", "5" and "7" appear
only in photographs (two of them taken at an angle) and are built from
measurements of those photos and from pieces of the other digits.

Outline coordinates are in "master" units: one unit is one pixel of the
39 x 107 font. Round digits fill the whole height; flat-topped and
flat-bottomed ones stop about one unit short, as in the original.

A font is described by the height and width of a digit and the width of its
vertical strokes, all in whole pixels. Widths are fitted piecewise, so every
vertical stroke comes out exactly `stem` pixels wide whatever the size.
Not every digit is equally wide: the "1" is narrower, the "5" slightly
narrower and the "4" slightly wider than the rest.
"""
import json
import os

from PIL import Image, ImageChops, ImageDraw

SS = 8                      # supersampling used when rasterising
MASTER_W = 39
MASTER_H = 107
WIDE_W = 44                 # outlines named "<digit>w" belong to the wider cut and are
WIDE_H = 115                # in pixels of its 44 x 115 font
DOT_Y = (35.5 / 107, 72.5 / 107)   # centres of the two colon dots, as fractions of the height

_HERE = os.path.dirname(os.path.abspath(__file__))


def load_outlines(path=None):
    with open(path or os.path.join(_HERE, "digit_outlines.json")) as f:
        return json.load(f)


def _piecewise(src, dst):
    def f(x):
        last = len(src) - 2
        for i in range(len(src) - 1):
            if x <= src[i + 1] or i == last:
                return dst[i] + (x - src[i]) * (dst[i + 1] - dst[i]) / (src[i + 1] - src[i])
    return f


def _flatten(contour, fx, fy, steps=10):
    """Polygon for one contour, mapped into drawing coordinates."""
    pts = []
    cur = None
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


def _fill(size, contours, fx, fy):
    """Even-odd fill of the contours (so counters stay open), as a 1-bit valued "L" image."""
    w, h = size
    acc = Image.new("1", (w * SS, h * SS), 0)
    for contour in contours:
        layer = Image.new("1", acc.size, 0)
        ImageDraw.Draw(layer).polygon(_flatten(contour, fx, fy), fill=1)
        acc = ImageChops.logical_xor(acc, layer)
    small = acc.convert("L").resize((w, h), Image.BOX)
    return small.point(lambda v: 255 if v >= 128 else 0)


class Digits:
    """Digit masks for a font `h` pixels tall with `w` pixel wide digits and `stem` pixel strokes.

    wide: the original has a narrower and a wider cut. They differ in the "1", whose flag and
    foot are longer in the wider one.
    """

    def __init__(self, h, w, stem, wide=False, outlines=None):
        self.H, self.W, self.a, self.wide = h, w, stem, wide
        self.outlines = outlines or load_outlines()

    def _outline(self, ch):
        """The outline to draw a digit from, and the digit size of the font it is given in."""
        if self.wide and ch + "w" in self.outlines:
            return self.outlines[ch + "w"], WIDE_W, WIDE_H
        return self.outlines[ch], MASTER_W, MASTER_H

    def cell_width(self, ch):
        """Width of the glyph's bitmap."""
        if ch == ":":
            return max(3, round(self.W / 3))
        g, base_w, _ = self._outline(ch)
        if g["kind"] == "one":
            side = round(self.W * (14 / 44 if self.wide else 11 / 39))
            return self.a + 2 * side
        return self.W + round((g["w"] - base_w) * self.W / base_w)

    def _xmap(self, glyph, w):
        knots, kind = glyph["knots"], glyph["kind"]
        a = self.a
        if kind == "full":            # strokes on both edges
            dst = [0, a, w - a, w]
        elif kind == "one":           # one stroke in the middle
            dst = [0, (w - a) / 2, (w + a) / 2, w]
        elif kind == "stem":          # one stroke somewhere inside
            left = round(knots[1] * (w - a) / (glyph["w"] - (knots[2] - knots[1])))
            dst = [0, left, left + a, w]
        else:                         # no vertical stroke to fit
            dst = [0, w]
        return _piecewise(knots, dst)

    def glyph(self, ch):
        if ch == ":":
            return self.colon()
        w = self.cell_width(ch)
        exact = self.outlines.get("%s@%dx%d" % (ch, w, self.H))
        if exact:                     # this very size exists in the original: use it as it is
            return _fill((w, self.H), exact["contours"], lambda x: x * SS, lambda y: y * SS)
        g, _, base_h = self._outline(ch)
        fx = self._xmap(g, w)
        ky = self.H / base_h
        return _fill((w, self.H), g["contours"], lambda x: fx(x) * SS, lambda y: y * ky * SS)

    def colon(self):
        """Two dots in their own narrow cell. The dots are slightly squarish, as in the original."""
        d = self.cell_width(":")
        dot = self.outlines[":"]
        k = d / dot["w"]
        out = Image.new("L", (d, self.H), 0)
        mask = _fill((d, d), dot["contours"], lambda x: x * k * SS, lambda y: y * k * SS)
        for fy in DOT_Y:
            out.paste(mask, (0, round(fy * self.H - d / 2)))
        return out

    def glyphs(self):
        out = {str(i): self.glyph(str(i)) for i in range(10)}
        out[":"] = self.colon()
        return out
