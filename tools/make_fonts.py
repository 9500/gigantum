#!/usr/bin/env python3
"""Generate Gigantum's bitmap fonts (BMFont .fnt + .png) and layout tables for Connect IQ.

Everything is specified for a 240 pixel screen, the size of the watches the
original face ran on, in the pixel values measured from it, and scaled from
there to the other screen sizes (156 to 466 pixels). For every supported screen this writes:

* time fonts - the giant digits, drawn by tools/digits.py. There are six: a
  narrower cut used with the ":" separator and a wider one used without it,
  each in three sizes. Each comes twice: 1-bit (no anti-aliasing), like the
  original's, and anti-aliased ("AA" after the name); a setting chooses.
  Glyphs carry no side bearings: the face places every digit itself.
* a text font - date, data fields and the panel value: Roboto Condensed Bold
  (the typeface of the watch's own menus) at the original's size.
* an icon font - status icons, the dot between the data fields and the right
  panel's shape and outline.
* layout.json - the positions and sizes the face draws with, in pixels of that
  screen. tools/preview.py reads the same file, so preview and watch agree.

Usage:
    make_fonts.py <project_dir>
"""
import json
import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import digits  # noqa: E402

TEXT_TTF = os.path.join(HERE, "fonts", "robotocondensed", "RobotoCondensed-VF.ttf")
TEXT_WEIGHT = 700

BASE = 240      # all measurements below are pixels on a 240 px screen

# Layout size -> resource directory. The layout is a square as wide as the shorter side
# of the screen; the face centres it on screens that are not square. The fenix 7 at 260 px
# is the default; the others are picked up through Connect IQ's resource qualifiers
# (monkey.jungle points the square 240 px Venu Sq at the round 240 px set).
SCREENS = {
    156: "resources-semioctagon-163x156",
    166: "resources-semioctagon-166x166",
    176: "resources-semioctagon-176x176",
    208: "resources-round-208x208",
    218: "resources-round-218x218",
    240: "resources-round-240x240",
    260: "resources",
    280: "resources-round-280x280",
    320: "resources-rectangle-320x360",
    360: "resources-round-360x360",
    390: "resources-round-390x390",
    416: "resources-round-416x416",
    448: "resources-rectangle-448x486",
    454: "resources-round-454x454",
    466: "resources-round-466x466",
}

# Time font id -> (digit height, digit width, stroke width, wide cut). The original has a
# narrower cut of its digits, used when the ":" separator is shown, and a wider one for when
# it is not. NM and WM are the sizes of its two medium fonts. Its small size is 0.9 of that
# (measured). Large is a guess: as big as leaves the status icons clear of the time. The
# shapes come from tools/znamenke.svg, which is WM on the 260 px screen, pixel for pixel.
TIME_FONTS = {
    "TimeNS": (96, 35, 11, False),
    "TimeNM": (107, 39, 12, False),
    "TimeNL": (116, 42, 13, False),
    "TimeWS": (104, 40, 13, True),
    "TimeWM": (115, 44, 14, True),
    "TimeWL": (122, 47, 15, True),
}

TEXT_SIZE = 22.25       # pixel size of the text font
TEXT_SQUEEZE = 0.97     # the watch's own cut of this typeface is a touch narrower
TSS = 4                 # supersampling for text
ISS = 8                 # supersampling for icons

# Layout, in pixels on a 240 px screen. LAYOUT_KEYS is the order of the numbers
# in layout.json; the watch face indexes the array with the same order.
LAYOUT_KEYS = [
    "gap",              # space between two digits of the time
    "tight",            # space before a 7 (none at all after a 1), and before a 4 in the narrow cut
    "text_base",        # rows from the top of a text line to its baseline
    "cap",              # height of the capitals and digits of the text font, rounded up
    "dot",              # width of the dot between the two data fields
    "dot_gap",          # space on each side of that dot
    "panel_h",          # right panel: height
    "panel_pad_l",      # border to content
    "panel_icon_gap",   # icon to value
    "panel_pad_r",      # value to the screen edge
    "panel_baseline",   # baseline of the value, from the top of the screen
    "icon_x",           # left status icons: left edge
    "bell_h",           # height of the do-not-disturb icon
    "bt_h",             # height of the Bluetooth icon
    "icon_space",       # space between the two when both are shown
    "field_icon_gap",   # data field icon to its value
] + ["%s_%s" % (key, fid[-2:]) for fid in TIME_FONTS for key in ("date", "status", "nudge")]

LAYOUT = {
    "gap": 4, "tight": 2,
    "dot": 6, "dot_gap": 6,
    "panel_h": 33, "panel_pad_l": 2, "panel_icon_gap": 0, "panel_pad_r": 4,
    "panel_baseline": 128,
    "icon_x": 5, "bell_h": 20, "bt_h": 23, "icon_space": 10,
    "field_icon_gap": 3,
}
# Per time font: baseline of the date, baseline of the data fields, and a nudge added to the
# centred position of the time (the original's wider cut sits one pixel left). Measured for
# the two medium fonts; the baselines of the others follow the same trend with digit height.
for _fid, (_h, _w, _stem, _wide) in TIME_FONTS.items():
    LAYOUT["date_" + _fid[-2:]] = math.floor(52 - (_h - 107) * 3 / 8 + 0.5)
    LAYOUT["status_" + _fid[-2:]] = math.floor(204 + (_h - 107) * 2.25 / 8 + 0.5)
    LAYOUT["nudge_" + _fid[-2:]] = -1 if _wide else 0
PANEL_RADIUS = 6       # corner radius of the right panel
PANEL_GLYPH_W = 100    # width of its glyphs: more than the widest panel, the rest runs off the screen
UNSCALED = ("tight", "panel_icon_gap", "field_icon_gap") + tuple("nudge_" + f[-2:] for f in TIME_FONTS)

# Characters in the text font: ASCII, Latin-1 and Latin Extended-A, so that day
# and month names render in every language the watch offers with Latin script.
TEXT_CHARS = ([chr(c) for c in range(32, 127)] + [chr(c) for c in range(161, 256)]
              + [chr(c) for c in range(256, 384)])


def scaled(value, screen):
    """A 240 px measurement on another screen, rounded half up."""
    return math.floor(value * screen / BASE + 0.5)


# --------------------------------------------------------------------------
# Text font
# --------------------------------------------------------------------------
def render_text_font(size):
    """Return (glyphs, line_height, baseline, cap_height). glyphs: {char: (image,
    xoffset, yoffset, xadvance)}. The baseline falls on a whole pixel row."""
    font = ImageFont.truetype(TEXT_TTF, size * TSS)
    font.set_variation_by_axes([TEXT_WEIGHT])
    k = TEXT_SQUEEZE / TSS                  # horizontal scale from drawing to final pixels

    boxes = {}
    for ch in TEXT_CHARS:
        if ch == " ":
            continue
        box = font.getbbox(ch, anchor="ls")
        if box[2] > box[0] and box[3] > box[1]:
            boxes[ch] = box
    baseline = math.ceil(-min(bx[1] for bx in boxes.values()) / TSS)
    line = baseline + math.ceil(max(bx[3] for bx in boxes.values()) / TSS)
    cap = -font.getbbox("H", anchor="ls")[1] / TSS

    glyphs = {}
    for ch, (l, t, r, b) in boxes.items():
        # Draw on a canvas aligned to whole final pixels, then reduce.
        x0 = math.floor(l * k)
        y0 = math.floor(t / TSS)
        w = math.ceil(r * k) - x0
        h = math.ceil(b / TSS) - y0
        big = Image.new("L", (math.ceil(w / k), h * TSS), 0)
        ImageDraw.Draw(big).text((-x0 / k, -y0 * TSS), ch, font=font, fill=255, anchor="ls")
        im = big.resize((w, h), Image.LANCZOS)
        glyphs[ch] = (im, x0, baseline + y0, round(font.getlength(ch) * k))
    blank = Image.new("L", (1, 1), 0)
    glyphs[" "] = (blank, 0, baseline, round(font.getlength(" ") * k))
    return glyphs, line, baseline, cap


# --------------------------------------------------------------------------
# Icons. Each is drawn in a box where the icon's own height is 1.0, at a pixel
# height chosen per icon, then centred vertically in the common line.
# --------------------------------------------------------------------------
class Canvas:
    def __init__(self, h, width_units):
        self.h = h
        self.k = h * ISS
        self.im = Image.new("L", (math.ceil(width_units * self.k), self.k), 0)
        self.d = ImageDraw.Draw(self.im)

    def p(self, pts):
        return [(x * self.k, y * self.k) for x, y in pts]

    def line(self, pts, w, fill=255, cap=True):
        self.d.line(self.p(pts), fill=fill, width=max(1, round(w * self.k)), joint="curve")
        if cap:
            r = w * self.k / 2
            for x, y in self.p(pts):                  # round caps
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    def poly(self, pts, fill=255):
        self.d.polygon(self.p(pts), fill=fill)

    def ellipse(self, x0, y0, x1, y1, fill=255):
        self.d.ellipse([x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k], fill=fill)

    def pie(self, x0, y0, x1, y1, a0, a1, fill=255):
        self.d.pieslice([x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k], a0, a1, fill=fill)

    def rect(self, x0, y0, x1, y1, fill=255):
        self.d.rectangle([x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k], fill=fill)

    def rrect(self, x0, y0, x1, y1, r, fill=255):
        self.d.rounded_rectangle([x0 * self.k, y0 * self.k, x1 * self.k, y1 * self.k],
                                 radius=r * self.k, fill=fill)

    def outline(self, stroke_px):
        """Keep only a border of the given thickness (in final pixels)."""
        n = max(1, round(stroke_px * ISS))
        # Pad first: erosion only works where there is empty space to erode from,
        # and some shapes reach the edge of the canvas.
        padded = Image.new("L", (self.im.width + 2 * n + 2, self.im.height + 2 * n + 2), 0)
        padded.paste(self.im, (n + 1, n + 1))
        inner = padded.filter(ImageFilter.MinFilter(2 * n + 1))
        inner = inner.crop((n + 1, n + 1, n + 1 + self.im.width, n + 1 + self.im.height))
        self.im = ImageChops.subtract(self.im, inner)
        self.d = ImageDraw.Draw(self.im)

    def done(self):
        w = max(1, round(self.im.width / ISS))
        return self.im.resize((w, self.h), Image.LANCZOS)


def icon_bt_badge(h):
    """The oval behind the Bluetooth rune. Coordinates are pixels of the 17 x 23 original."""
    u = 1 / 23
    c = Canvas(h, 17 * u)
    c.ellipse(0.75 * u, 0.4 * u, 16.25 * u, 22.6 * u)
    return c.done()


def icon_bt_rune(h):
    """Bluetooth rune, drawn in the same cell as the badge so the two overlay."""
    u = 1 / 23
    c = Canvas(h, 17 * u)
    x, dx = 8.5 * u, 4.3 * u
    c.line([(x - dx, 8.3 * u), (x + dx, 16.4 * u), (x, 20.5 * u), (x, 4.3 * u),
            (x + dx, 8.3 * u), (x - dx, 16.4 * u)], 1.8 * u)
    return c.done()


def icon_dnd(h):
    """Outlined bell, struck through. Coordinates are pixels of the 17 x 20 original."""
    u = 1 / 20
    c = Canvas(h, 17 * u)
    right = [(10.0, 1.8), (10.3, 3.2), (11.0, 3.6), (12.6, 4.6), (13.6, 5.6), (14.0, 8.5),
             (14.8, 12.5), (15.0, 13.6), (16.0, 13.6), (16.0, 15.45)]       # ends with the rim
    pts = [(8.5, 0.4)] + right + [(17 - x, y) for x, y in reversed(right)]
    c.poly([(x * u, y * u) for x, y in pts])
    c.outline(1.8 * h / 20)
    c.rrect(6.1 * u, 17.5 * u, 10.6 * u, 19.35 * u, 0.6 * u)       # clapper
    c.line([(1.6 * u, 19.0 * u), (15.9 * u, 1.0 * u)], 2.0 * u, cap=False)   # the stroke through it
    return c.done()


def icon_heart(h):
    """Outlined heart, a little wider than tall."""
    k = 14 / 12
    c = Canvas(h, k)
    c.ellipse(0.02 * k, 0.04, 0.54 * k, 0.60)
    c.ellipse(0.46 * k, 0.04, 0.98 * k, 0.60)
    c.poly([(0.065 * k, 0.46), (0.935 * k, 0.46), (0.50 * k, 0.98)])
    c.outline(max(1.3, h * 0.115))
    return c.done()


def icon_mail(h):
    c = Canvas(h, 1.40)
    c.rrect(0.0, 0.0, 1.40, 1.0, 0.10)
    c.outline(max(1.5, h * 0.13))
    c.line([(0.10, 0.12), (0.70, 0.58), (1.30, 0.12)], max(1.3, h * 0.11) / h)
    return c.done()


def icon_dot(h):
    """The dot between the two data fields; 5.8 pixels across where its cell is 6."""
    c = Canvas(h, 1.0)
    r = 5.8 / 6 / 2
    c.ellipse(0.5 - r, 0.5 - r, 0.5 + r, 0.5 + r)
    return c.done()


def icon_bolt(h):
    """Body Battery."""
    c = Canvas(h, 0.60)
    c.poly([(0.40, 0.0), (0.02, 0.56), (0.26, 0.56), (0.16, 1.0),
            (0.58, 0.40), (0.33, 0.40), (0.50, 0.0)])
    return c.done()


def icon_stress(h):
    """Three wavy lines."""
    c = Canvas(h, 1.10)
    for y0 in (0.16, 0.50, 0.84):
        pts = [(0.07 + 0.96 * i / 24, y0 + 0.09 * math.sin(2 * math.pi * i / 12))
               for i in range(25)]
        c.line(pts, 0.125)
    return c.done()


def _sun(c, up):
    c.pie(0.20, 0.50, 0.90, 1.20, 180, 360)            # half disc
    c.rect(0.0, 0.84, 1.10, 1.30, fill=0)
    c.rrect(0.0, 0.88, 1.10, 1.0, 0.05)                # horizon
    x = 0.55
    w = 0.11
    if up:
        c.line([(x, 0.36), (x, 0.07)], w)
        c.line([(x - 0.16, 0.21), (x, 0.06), (x + 0.16, 0.21)], w)
    else:
        c.line([(x, 0.06), (x, 0.35)], w)
        c.line([(x - 0.16, 0.21), (x, 0.36), (x + 0.16, 0.21)], w)


def icon_sunrise(h):
    c = Canvas(h, 1.10)
    _sun(c, True)
    return c.done()


def icon_sunset(h):
    c = Canvas(h, 1.10)
    _sun(c, False)
    return c.done()


def icon_recovery(h):
    """Hourglass."""
    c = Canvas(h, 0.72)
    c.rrect(0.0, 0.0, 0.72, 0.12, 0.04)
    c.rrect(0.0, 0.88, 0.72, 1.0, 0.04)
    c.poly([(0.07, 0.12), (0.65, 0.12), (0.36, 0.55)])
    c.poly([(0.07, 0.88), (0.65, 0.88), (0.36, 0.45)])
    return c.done()


def panel_glyphs(width, height, radius):
    """The right panel as two glyphs: its solid shape, and its one pixel outline. The left
    corners are quarter circles; the right side is open because it runs off the screen. The
    panel is drawn with glyphs, like everything else on the face, so that it keeps its place
    among the texts whatever a device's font renderer does with vertical offsets."""
    fill = Image.new("L", (width, height), 0)
    line = Image.new("L", (width, height), 0)
    fd, ld = ImageDraw.Draw(fill), ImageDraw.Draw(line)
    bottom = height - 1
    fd.rectangle([0, radius, width - 1, bottom - radius], fill=255)
    ld.rectangle([0, radius, 0, bottom - radius], fill=255)
    previous = width
    for j in range(radius):
        # leftmost pixel of this row whose centre is inside the corner circle
        dy = radius - j - 0.5
        inset = max(0, math.ceil(radius - 0.5 - math.sqrt(radius * radius - dy * dy)))
        run = max(1, previous - inset)
        for row in (j, bottom - j):
            fd.rectangle([inset, row, width - 1, row], fill=255)
            ld.rectangle([inset, row, inset + run - 1, row], fill=255)
        previous = inset
    return fill, line


# char -> (drawing function, height in pixels on a 240 px screen, vertical placement).
# "top": at the top of the line (the face positions these itself); "base": just above
# the text baseline; "caps": centred on the capitals. The watch face refers to these characters,
# and to "p" and "P", the right panel's shape and outline (see panel_glyphs).
ICONS = {
    "b": (icon_bt_badge, 23, "top"),
    "B": (icon_bt_rune, 23, "top"),
    "D": (icon_dnd, 20, "top"),
    "o": (icon_dot, 6, "caps"),
    "H": (icon_heart, 12, "base"),
    "M": (icon_mail, 11, "caps"),
    "Z": (icon_bolt, 16, "caps"),
    "S": (icon_stress, 13, "caps"),
    "U": (icon_sunrise, 13, "caps"),
    "V": (icon_sunset, 13, "caps"),
    "R": (icon_recovery, 14, "caps"),
}


def render_icons(screen, line, baseline, cap):
    """The icon font shares the text font's baseline, so that an icon and a value drawn at the
    same y line up."""
    glyphs = {}
    for ch, (fn, px, place) in ICONS.items():
        h = scaled(px, screen)
        im = fn(h)
        if place == "top":
            y = 0
        elif place == "base":
            y = baseline - h - scaled(1, screen)
        else:
            y = round(baseline - cap / 2 - h / 2)
        glyphs[ch] = (im, 0, y, im.width)
    fill, outline = panel_glyphs(scaled(PANEL_GLYPH_W, screen), scaled(LAYOUT["panel_h"], screen),
                                 scaled(PANEL_RADIUS, screen))
    glyphs["p"] = (fill, 0, 0, fill.width)
    glyphs["P"] = (outline, 0, 0, outline.width)
    return glyphs, max([line] + [g[2] + g[0].height for g in glyphs.values()])


# --------------------------------------------------------------------------
# BMFont output
# --------------------------------------------------------------------------
def write_bmfont(out_dir, name, face, glyphs, line_height):
    """glyphs: {char: (image, xoffset, yoffset, xadvance)}."""
    max_w = 512
    x = y = row_h = 0
    places = {}
    for ch, (im, _, _, _) in glyphs.items():
        if x + im.width > max_w:
            x, y, row_h = 0, y + row_h + 1, 0
        places[ch] = (x, y)
        x += im.width + 1
        row_h = max(row_h, im.height)
    atlas_w = max(px + glyphs[c][0].width for c, (px, _) in places.items())
    atlas = Image.new("L", (atlas_w, y + row_h), 0)
    for ch, (px, py) in places.items():
        atlas.paste(glyphs[ch][0], (px, py))
    png = name + ".png"
    atlas.save(os.path.join(out_dir, png), optimize=True)

    lines = [
        f'info face="{face}" size={line_height} bold=0 italic=0 charset="" unicode=1 '
        f'stretchH=100 smooth=0 aa=1 padding=0,0,0,0 spacing=1,1 outline=0',
        f'common lineHeight={line_height} base={line_height} scaleW={atlas.width} '
        f'scaleH={atlas.height} pages=1 packed=0 alphaChnl=0 redChnl=0 greenChnl=0 blueChnl=0',
        f'page id=0 file="{png}"',
        f'chars count={len(glyphs)}',
    ]
    for ch in sorted(glyphs, key=ord):
        im, xo, yo, adv = glyphs[ch]
        px, py = places[ch]
        lines.append(
            f'char id={ord(ch):<5} x={px:<5} y={py:<5} width={im.width:<5} '
            f'height={im.height:<5} xoffset={xo:<5} yoffset={yo:<5} '
            f'xadvance={adv:<5} page=0  chnl=15')
    with open(os.path.join(out_dir, name + ".fnt"), "w") as f:
        f.write("\n".join(lines) + "\n")


def fonts_xml(out_dir):
    rows = [f'        <font id="{fid}" filename="{fid}.fnt" filter="0123456789:" />'
            for fid in TIME_FONTS]
    rows += [f'        <font id="{fid}AA" filename="{fid}AA.fnt" antialias="true" '
             f'filter="0123456789:" />' for fid in TIME_FONTS]
    rows.append('        <font id="Text" filename="Text.fnt" antialias="true" />')
    rows.append('        <font id="Icons" filename="Icons.fnt" antialias="true" />')
    xml = ('<!-- Generated by tools/make_fonts.py. Do not edit by hand. -->\n'
           '<resources>\n    <fonts>\n' + "\n".join(rows) + '\n    </fonts>\n</resources>\n')
    with open(os.path.join(out_dir, "fonts.xml"), "w") as f:
        f.write(xml)


def time_font(fid, screen, antialias=False):
    """The Digits object for a time font on a given screen."""
    h, w, stem, wide = TIME_FONTS[fid]
    return digits.Digits(scaled(h, screen), scaled(w, screen), scaled(stem, screen), antialias)


def layout_for(screen, text_base, cap):
    """The layout numbers for a screen, in LAYOUT_KEYS order."""
    values = dict(LAYOUT)
    out = {}
    for key in LAYOUT_KEYS:
        if key == "text_base":
            out[key] = text_base
        elif key == "cap":
            out[key] = math.ceil(cap)
        elif key in UNSCALED:
            out[key] = values[key]
        else:
            out[key] = scaled(values[key], screen)
    return out


def write_layout(project, res_dir, layout):
    out = os.path.join(project, res_dir, "layout")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "layout.json"), "w") as f:
        json.dump([layout[k] for k in LAYOUT_KEYS], f)
        f.write("\n")
    with open(os.path.join(out, "layout.xml"), "w") as f:
        f.write('<!-- Generated by tools/make_fonts.py. Do not edit by hand. -->\n'
                '<resources>\n    <jsonData id="Layout" filename="layout.json" />\n</resources>\n')


def read_layout(project, screen):
    """Layout of a generated screen as a dict (used by tools/preview.py)."""
    with open(os.path.join(project, SCREENS[screen], "layout", "layout.json")) as f:
        return dict(zip(LAYOUT_KEYS, json.load(f)))


def generate(project):
    report = []
    for screen, res_dir in SCREENS.items():
        out = os.path.join(project, res_dir, "fonts")
        os.makedirs(out, exist_ok=True)
        for old in os.listdir(out):
            os.remove(os.path.join(out, old))
        for fid in TIME_FONTS:
            for name, aa in ((fid, False), (fid + "AA", True)):
                d = time_font(fid, screen, aa)
                glyphs = {ch: (im, 0, 0, im.width) for ch, im in d.glyphs().items()}
                write_bmfont(out, name, "Gigantum " + name, glyphs, d.H)
            report.append(f"{screen}px {fid}: digits {d.W}x{d.H}, stroke {d.a}, "
                          f"1 is {d.cell_width('1')} wide, colon {d.cell_width(':')}")
        glyphs, line, base, cap = render_text_font(TEXT_SIZE * screen / BASE)
        write_bmfont(out, "Text", "Gigantum Text", glyphs, line)
        report.append(f"{screen}px Text: cap height {cap:.1f}, line {line}, baseline {base}, "
                      f"{len(glyphs)} glyphs")
        icons, icon_line = render_icons(screen, line, base, cap)
        write_bmfont(out, "Icons", "Gigantum Icons", icons, icon_line)
        fonts_xml(out)
        layout = layout_for(screen, base, cap)
        write_layout(project, res_dir, layout)
        report.append(f"{screen}px layout: " + ", ".join(f"{k} {v}" for k, v in layout.items()))
    launcher_icon(project)
    return report


def launcher_icon(project, size=40):
    """Two digits in the face's default colors on a black disc."""
    k = 4                                   # draw large, then scale down smoothly
    big = size * k
    h = round(big * 0.60)
    d = digits.Digits(h, round(h * 48 / 125), round(h * 15 / 125), True)
    gap = round(h * 4 / 115)
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([0, 0, big - 1, big - 1], fill=(0, 0, 0, 255))
    one, zero = d.glyph("1"), d.glyph("0")
    x = (big - one.width - gap - zero.width) // 2
    y = (big - d.H) // 2
    im.paste((170, 170, 170, 255), (x, y), one)
    im.paste((255, 170, 0, 255), (x + one.width + gap, y), zero)
    out = os.path.join(project, "resources", "drawables")
    os.makedirs(out, exist_ok=True)
    im.resize((size, size), Image.LANCZOS).save(os.path.join(out, "launcher_icon.png"))


# --------------------------------------------------------------------------
# Reading the fonts back (used by tools/preview.py)
# --------------------------------------------------------------------------
def read_bmfont(path):
    chars, page, line = {}, None, 0
    for row in open(path):
        kv = dict(t.split("=", 1) for t in row.split()[1:] if "=" in t)
        if row.startswith("common"):
            line = int(kv["lineHeight"])
        elif row.startswith("page"):
            page = kv["file"].strip('"')
        elif row.startswith("char "):
            chars[chr(int(kv["id"]))] = {k: int(v) for k, v in kv.items()}
    atlas = Image.open(os.path.join(os.path.dirname(path), page)).convert("L")
    return chars, atlas, line


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for row in generate(sys.argv[1]):
        print(row)
