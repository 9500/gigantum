#!/usr/bin/env python3
"""Render what the watch face draws, without the Connect IQ simulator.

This is a port of the drawing in source/GigantumView.mc that reads the same
generated bitmap fonts and layout table, so it can show any time and any
values (the simulator only shows the current time). Keep it in step with
GigantumView.mc when the drawing changes.

Usage:
    preview.py <project_dir> <out.png> [screen_px]
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from make_fonts import SCREENS, read_bmfont, read_layout  # noqa: E402

ZOOM = 2

PALETTE = [
    0x000000, 0xFFFFFF, 0xAAAAAA, 0x555555, 0xFF0000, 0xAA0000,
    0xFF5500, 0xFFAA00, 0xFFFF00, 0x00FF00, 0x00AA00, 0x00AAAA,
    0x00FFFF, 0x00AAFF, 0x0055FF, 0xAA00FF, 0xFF00FF, 0xFF55AA,
    0x0000AA,
]
BLACK, WHITE, LGRAY, DGRAY, RED, DRED, ORANGE, AMBER = range(8)
BLUE, MAGENTA, DBLUE = 14, 16, 18
TIME_FONTS = ["NS", "NM", "NL", "WS", "WM", "WL"]     # narrow cut (with ":"), wide cut (without)


def rgb(c):
    return ((c >> 16) & 255, (c >> 8) & 255, c & 255)


def is_dark(c):
    r, g, b = rgb(c)
    return r * 3 + g * 6 + b < 1280


class BitmapFont:
    def __init__(self, fonts_dir, name, antialias):
        self.chars, self.atlas, self.height = read_bmfont(os.path.join(fonts_dir, name + ".fnt"))
        self.antialias = antialias

    def width(self, text):
        return sum(self.chars[ch]["xadvance"] for ch in text)

    def draw(self, img, x, y, text, color):
        """Left-justified with the top of the line at y."""
        for ch in text:
            c = self.chars[ch]
            g = self.atlas.crop((c["x"], c["y"], c["x"] + c["width"], c["y"] + c["height"]))
            if not self.antialias:
                g = g.point(lambda v: 255 if v >= 128 else 0)
            img.paste(color, (x + c["xoffset"], y + c["yoffset"]), g)
            x += c["xadvance"]



def gap_before(layout, prev, ch, wide):
    """Space between two characters of the time. A 7 tucks in closer to the digit before it,
    and so does a 4 in the narrower cut (in the wider cut the 4 itself is wider instead)."""
    if ch == "7":
        return 0 if prev == "1" else layout["tight"]
    if ch == "4" and not wide:
        return layout["tight"]
    return layout["gap"]


def render(project, screen=260, *, size=1, colon=False, leading_zero=True, background=BLACK,
           hours=LGRAY, minutes=AMBER, hour=18, minute=10, date="MON, OCT 22",
           left=(None, "11.2Mi"), right=(None, "12Fl"), panel=("H", "80"),
           dnd=True, bluetooth=True, bt_alert=False, antialias=False, mask=True, quantise=True):
    fonts_dir = os.path.join(project, SCREENS[screen], "fonts")
    L = read_layout(project, screen)
    w = h = screen
    bg = PALETTE[background]
    dark = is_dark(bg)
    fg = rgb(0xFFFFFF if dark else 0x000000)
    grey = rgb(0xAAAAAA if dark else 0x555555)
    img = Image.new("RGB", (w, h), rgb(bg))
    d = ImageDraw.Draw(img)

    fid = TIME_FONTS[(0 if colon else 3) + size]
    time_font = BitmapFont(fonts_dir, "Time" + fid + ("AA" if antialias else ""), antialias)
    text_font = BitmapFont(fonts_dir, "Text", True)
    icon_font = BitmapFont(fonts_dir, "Icons", True)
    base = L["text_base"]

    # status icons, stacked at the left edge and centred on the screen
    icon_right = 0
    if dnd or bluetooth:
        x = L["icon_x"]
        group = (L["bell_h"] if dnd else 0) + (L["bt_h"] if bluetooth else 0) \
            + (L["icon_space"] if dnd and bluetooth else 0)
        y = (h - group) // 2
        if dnd:
            icon_font.draw(img, x, y, "D", rgb(0xFF0000))
            y += L["bell_h"] + L["icon_space"]
        if bluetooth:
            badge = 0xAAAAAA if bg == 0x555555 else 0x555555
            rune = 0x000000 if bg == 0x555555 else (0xFFFFFF if dark else bg)
            if bt_alert:
                badge, rune = 0xAA0000, 0xFFFFFF
            icon_font.draw(img, x, y, "b", rgb(badge))
            icon_font.draw(img, x, y, "B", rgb(rune))
        icon_right = x + icon_font.width("b")

    # time: every character is placed individually
    hh = ("%02d" if leading_zero else "%d") % hour + (":" if colon else "")
    text = hh + "%02d" % minute
    width = sum(time_font.width(c) for c in text) \
        + sum(gap_before(L, text[i - 1], text[i], not colon) for i in range(1, len(text)))
    x = w // 2 - width // 2 + L["nudge_" + fid]
    if x < icon_right + 1:
        x = icon_right + 1          # keep clear of the status icons
    time_y = (h - time_font.height) // 2
    for i, ch in enumerate(text):
        if i:
            x += gap_before(L, text[i - 1], ch, not colon)
        time_font.draw(img, x, time_y, ch, rgb(PALETTE[hours if i < len(hh) else minutes]))
        x += time_font.width(ch)

    # date
    text_font.draw(img, w // 2 - text_font.width(date) // 2, L["date_" + fid] - base, date, fg)

    # data fields
    def field_width(f):
        if f is None:
            return 0
        return text_font.width(f[1]) + (icon_font.width(f[0]) + L["field_icon_gap"] if f[0] else 0)

    def draw_field(f, x, y):
        if f is None:
            return
        if f[0]:
            icon_font.draw(img, x, y, f[0], fg)
            x += icon_font.width(f[0]) + L["field_icon_gap"]
        text_font.draw(img, x, y, f[1], fg)

    if left or right:
        baseline = L["status_" + fid]
        y = baseline - base
        dot = L["dot"]
        dot_w = dot + 2 * L["dot_gap"] if (left and right) else 0
        x = w // 2 - (field_width(left) + dot_w + field_width(right)) // 2
        draw_field(left, x, y)
        x += field_width(left)
        if dot_w:
            icon_font.draw(img, x + L["dot_gap"], y, "o", fg)
            x += dot_w
        draw_field(right, x, y)

    # right panel: a tab on the screen edge, drawn over the last digit
    if panel:
        icon, value = panel
        content = text_font.width(value) + (icon_font.width(icon) + L["panel_icon_gap"] if icon else 0)
        pw = 1 + L["panel_pad_l"] + content + L["panel_pad_r"]
        ph = L["panel_h"]
        px, py = w - pw, (h - ph) // 2
        icon_font.draw(img, px, py, "p", rgb(bg))        # its shape hides the digit behind it
        icon_font.draw(img, px, py, "P", grey)           # outline
        x = px + 1 + L["panel_pad_l"]
        y = L["panel_baseline"] - base
        if icon:
            icon_font.draw(img, x, y, icon, grey)
            x += icon_font.width(icon) + L["panel_icon_gap"]
        text_font.draw(img, x, y, value, fg)

    if quantise:    # the 64-color screen
        img = img.point(lambda v: min((0, 85, 170, 255), key=lambda q: abs(q - v)))
    if not mask:
        return img
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse([0, 0, w - 1, h - 1], fill=255)
    out = Image.new("RGB", (w, h), (40, 40, 44))
    out.paste(img, (0, 0), m)
    return out


VARIANTS = [
    ("Default: dark, amber, medium", dict()),
    ("Large, no leading zero, notifications",
     dict(size=2, leading_zero=False, hour=8, minute=4, date="SAT, OCT 13",
          left=(None, "18.0K"), right=(None, "89%"), panel=("M", "1"), dnd=False)),
    ("Light gray, red, medium, separator",
     dict(background=LGRAY, hours=BLACK, minutes=DRED, colon=True, hour=6, minute=29,
          date="MON, 10.22", left=(None, "19.6Km"), right=(None, "12Fl"))),
    ("Light gray, magenta, small, separator",
     dict(background=LGRAY, hours=BLACK, minutes=MAGENTA, size=0, colon=True, hour=17,
          minute=57, date="MON, 10.22.18", left=(None, "10.4Mi"), right=(None, "106min"))),
    ("White, red, large, no panel",
     dict(background=WHITE, hours=BLACK, minutes=DRED, size=2, hour=6, minute=18,
          left=(None, "11.5Mi"), right=(None, "80/m"), panel=None, dnd=False)),
    ("Fenix 7 extras: Body Battery, sunset, seconds",
     dict(hours=WHITE, minutes=BLUE, hour=23, minute=45, date="SUN, 20 DEC",
          left=("Z", "72"), right=("V", "16:12"), panel=(None, "37"), dnd=False)),
    ("Extras: stress, recovery; phone disconnected",
     dict(hours=WHITE, minutes=ORANGE, size=0, hour=12, minute=30, date="SUN, 20.12.26",
          left=("S", "25"), right=("R", "18h"), panel=("Z", "72"), dnd=False, bt_alert=True)),
    ("Large + separator, widest time",
     dict(size=2, colon=True, hour=20, minute=8, left=(None, "2150Cal"),
          right=(None, "12d"), panel=(None, "100%"))),
    ("Anti-aliased digits",
     dict(hour=23, minute=47, antialias=True)),
    ("Status bar off, one field",
     dict(hours=LGRAY, minutes=AMBER, hour=11, minute=11, left=None,
          right=(None, "4\u00b0"), panel=None, bluetooth=False)),
]


def main(project, out_path, screen=260):
    label = ImageFont.load_default(size=16)
    pad, cap = 18, 30
    cols = 3
    cw = screen * ZOOM
    rows = -(-len(VARIANTS) // cols)
    sheet = Image.new("RGB", (cols * (cw + pad) + pad, rows * (cw + cap + pad) + pad), (24, 24, 27))
    d = ImageDraw.Draw(sheet)
    for i, (title, kw) in enumerate(VARIANTS):
        x = pad + (i % cols) * (cw + pad)
        y = pad + (i // cols) * (cw + cap + pad)
        face = render(project, screen, **kw)
        sheet.paste(face.resize((cw, cw), Image.NEAREST), (x, y))
        d.text((x + 4, y + cw + 6), title, font=label, fill=(230, 230, 230))
    sheet.save(out_path)
    print(out_path, sheet.size)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 260)
