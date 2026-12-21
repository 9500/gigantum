import Toybox.Activity;
import Toybox.ActivityMonitor;
import Toybox.Complications;
import Toybox.Graphics;
import Toybox.Lang;
import Toybox.Math;
import Toybox.SensorHistory;
import Toybox.System;
import Toybox.Time;
import Toybox.Time.Gregorian;
import Toybox.WatchUi;
import Toybox.Weather;

//! Draws the face: date on top, giant two-color time in the middle, two data
//! fields below, status icons on the left and a small tab on the right edge.
//! Sizes and positions come from a table generated per screen size together
//! with the fonts (tools/make_fonts.py), so every screen size shares this
//! code and tools/preview.py can draw exactly the same picture. The table
//! describes a square as wide as the shorter side of the screen, which is
//! centred on screens that are not square.
class GigantumView extends WatchUi.WatchFace {

    // Characters of the icon font (see ICONS in tools/make_fonts.py)
    private const ICON_BLUETOOTH = "B";
    private const ICON_BLUETOOTH_BADGE = "b";
    private const ICON_DND = "D";
    private const ICON_DOT = "o";
    private const ICON_HEART = "H";
    private const ICON_MAIL = "M";
    private const ICON_BODY_BATTERY = "Z";
    private const ICON_STRESS = "S";
    private const ICON_SUNRISE = "U";
    private const ICON_SUNSET = "V";
    private const ICON_RECOVERY = "R";
    private const ICON_PANEL = "p";             // the right panel's solid shape
    private const ICON_PANEL_OUTLINE = "P";

    //! Added to the y of everything drawn. The simulator puts custom font
    //! glyphs one pixel lower than the y it is given, and everything on this
    //! face is a glyph, so this one correction puts the whole face on the
    //! rows the layout table names.
    private const FONT_DY = -1;

    // Indices into the layout table (LAYOUT_KEYS in tools/make_fonts.py)
    private enum {
        L_GAP,              // space between two digits of the time
        L_TIGHT,            // space before a 7, and before a 4 in the narrow cut
        L_TEXT_BASE,        // rows from the top of a text line to its baseline
        L_CAP,              // height of the text font's capitals and digits
        L_DOT,              // width of the dot between the data fields
        L_DOT_GAP,          // space on each side of it
        L_PANEL_H,
        L_PANEL_PAD_L,
        L_PANEL_ICON_GAP,
        L_PANEL_PAD_R,
        L_PANEL_BASELINE,
        L_ICON_X,
        L_BELL_H,
        L_BT_H,
        L_ICON_SPACE,
        L_FIELD_ICON_GAP,
        L_FONTS             // then, per time font: date baseline, data field baseline, nudge
    }

    // The extra values. On watches with complications (API 4.2 and later)
    // they come from there; older ones fall back to other sources.
    private enum {
        K_BODY_BATTERY,
        K_STRESS,
        K_SUNRISE,          // seconds after midnight
        K_SUNSET,
        K_TEMPERATURE,      // degrees Celsius
        K_ALTITUDE,         // meters
        K_RECOVERY          // minutes
    }

    //! Values read without complications, kept for the minute they were read in.
    private var _fallbacks as Dictionary<Number, Numeric?> = {};
    private var _fallbackMinute as Number = -1;

    //! Rows the layout square is pushed down by on screens taller than wide.
    private var _oy as Number = 0;

    private var _layout as Array<Number>?;
    private var _timeFont as FontType?;
    private var _timeFontIndex as Number = -1;
    private var _textFont as FontType?;
    private var _iconFont as FontType?;

    //! Latest values of the complications in use, keyed by complication type.
    (:complications)
    private var _complications as Dictionary<Number, Complications.Value?> = {};

    private var _dateText as String = "";
    private var _dateKey as Number = -1;

    //! Where the right panel's value is: [x, y of the text line, width], for
    //! once-a-second updates.
    private var _panel as Array<Number>?;
    private var _partialUpdatesAllowed as Boolean = true;
    private var _asleep as Boolean = false;

    public function initialize() {
        WatchFace.initialize();
        Config.load();
        subscribe();
    }

    //! Re-read settings after they changed.
    public function reloadSettings() as Void {
        Config.load();
        _dateKey = -1;
        _partialUpdatesAllowed = true;
        subscribe();
    }

    public function disablePartialUpdates() as Void {
        _partialUpdatesAllowed = false;
    }

    public function onEnterSleep() as Void {
        _asleep = true;
        WatchUi.requestUpdate();
    }

    public function onExitSleep() as Void {
        _asleep = false;
        WatchUi.requestUpdate();
    }

    // ---------------------------------------------------------------------
    // Drawing
    // ---------------------------------------------------------------------

    public function onUpdate(dc as Dc) as Void {
        var s = Config.v;
        var l = layout();
        var w = dc.getWidth();
        var h = dc.getHeight();
        var bg = Config.color(Config.BACKGROUND);
        var hoursColor = Config.color(Config.HOURS);
        var minutesColor = Config.color(Config.MINUTES);
        var device = System.getDeviceSettings();
        var clock = System.getClockTime();
        var oy = h > w ? (h - w) / 2 : 0;
        _oy = oy;

        // Always-on mode of an AMOLED screen: black background, the time and
        // the date only, and most rows left dark (see dimForAlwaysOn).
        var alwaysOn = _asleep && (device has :requiresBurnInProtection)
            && device.requiresBurnInProtection;
        if (alwaysOn) {
            bg = Graphics.COLOR_BLACK;
            if (hoursColor == Graphics.COLOR_BLACK) {
                hoursColor = 0xAAAAAA;
            }
            if (minutesColor == Graphics.COLOR_BLACK) {
                minutesColor = 0xAAAAAA;
            }
        }
        var fg = Config.isDark(bg) ? Graphics.COLOR_WHITE : Graphics.COLOR_BLACK;

        if (clock.min != _fallbackMinute) {
            _fallbackMinute = clock.min;
            _fallbacks = {};
        }

        dc.clearClip();
        dc.setColor(bg, bg);
        dc.clear();

        // The digits come in a narrower cut, used with the ":" separator, and
        // a wider one; each in three sizes.
        var colon = s[Config.COLON] == 1;
        var fontIndex = (colon ? 0 : 3) + s[Config.SIZE];
        var perFont = L_FONTS + 3 * fontIndex;
        var timeFont = loadTimeFont(fontIndex + (s[Config.ANTIALIAS] == 1 ? 6 : 0));
        var textFont = loadTextFont();
        var iconFont = loadIconFont();
        var left = Graphics.TEXT_JUSTIFY_LEFT;

        // Status icons first, at the left edge.
        var showDnd = !alwaysOn && s[Config.DND] == 1 && device.doNotDisturb;
        var bluetooth = s[Config.BLUETOOTH];
        var showBluetooth = !alwaysOn && ((bluetooth == Config.BT_CONNECTED && device.phoneConnected)
            || (bluetooth == Config.BT_DISCONNECTED && !device.phoneConnected));
        var iconRight = drawStatusIcons(dc, iconFont, l, showDnd, showBluetooth, h, bg);

        // Time. Every character is placed individually: the digits are not all
        // equally wide, and some pairs sit closer together than others.
        var hour = clock.hour;
        if (!device.is24Hour) {
            hour = hour % 12;
            if (hour == 0) {
                hour = 12;
            }
        }
        var hh = hour.format(s[Config.LEADING_ZERO] == 1 ? "%02d" : "%d");
        if (colon) {
            hh += ":";
        }
        var chars = (hh + clock.min.format("%02d")).toCharArray();
        var count = chars.size();
        var width = 0;
        for (var i = 0; i < count; i++) {
            if (i > 0) {
                width += gapBefore(l, chars[i - 1], chars[i], !colon);
            }
            width += dc.getTextWidthInPixels(chars[i].toString(), timeFont);
        }
        var x = w / 2 - width / 2 + l[perFont + 2];
        if (x < iconRight + 1) {
            x = iconRight + 1;      // keep clear of the status icons
        }
        var timeY = (h - dc.getFontHeight(timeFont)) / 2 + FONT_DY;

        // Watches with a second small display in a corner of the screen (the
        // Instinct family): the time moves down to clear it, taking the data
        // fields with it, the date is centred in the space beside it, and the
        // right panel's value is shown in that display instead of in a tab.
        var dateCentre = w / 2;
        var statusBaseline = l[perFont + 1] + oy;
        var sub = subscreen();
        if (sub != null) {
            var shift = sub[1] + sub[3] + 2 - timeY;
            if (shift > 0) {
                timeY += shift;
                statusBaseline += shift;
                if (statusBaseline > h - 4) {
                    statusBaseline = h - 4;
                }
            }
            if (sub[0] > w / 2) {
                dateCentre = sub[0] / 2 + 2;
            }
        }

        var hoursLength = hh.length();
        dc.setColor(hoursColor, Graphics.COLOR_TRANSPARENT);
        for (var i = 0; i < count; i++) {
            if (i > 0) {
                x += gapBefore(l, chars[i - 1], chars[i], !colon);
            }
            if (i == hoursLength) {
                dc.setColor(minutesColor, Graphics.COLOR_TRANSPARENT);
            }
            var digit = chars[i].toString();
            dc.drawText(x, timeY, timeFont, digit, left);
            x += dc.getTextWidthInPixels(digit, timeFont);
        }

        // Date above and data fields below, on baselines that go with the time font.
        dc.setColor(fg, Graphics.COLOR_TRANSPARENT);
        var date = dateText();
        dc.drawText(dateCentre - dc.getTextWidthInPixels(date, textFont) / 2,
            l[perFont] + oy - l[L_TEXT_BASE] + FONT_DY, textFont, date, left);

        if (alwaysOn) {
            _panel = null;
            dimForAlwaysOn(dc, w, h, clock.min);
        } else {
            drawStatusBar(dc, device, clock, textFont, iconFont, l, w, statusBaseline);
            drawPanel(dc, device, clock.sec, textFont, iconFont, l, bg, fg, sub);
        }
    }

    //! AMOLED screens only allow a small part of the screen to be lit in
    //! always-on mode, and no pixel to stay lit for long. The digits alone
    //! are more than that, so three rows of every four are blacked out, and
    //! the rows that stay lit change every minute.
    private function dimForAlwaysOn(dc as Dc, w as Number, h as Number, minute as Number) as Void {
        dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_BLACK);
        for (var y = minute % 4 - 3; y < h; y += 4) {
            dc.fillRectangle(0, y, w, 3);
        }
    }

    //! Called every second in low power mode. Only the seconds in the right
    //! panel change, so only the value's own rows inside the tab are cleared
    //! and redrawn; that keeps the update cheap.
    public function onPartialUpdate(dc as Dc) as Void {
        var panel = _panel;
        if (panel == null || Config.v[Config.PANEL] != Config.P_SECONDS || !_partialUpdatesAllowed) {
            return;
        }
        var l = layout();
        var bg = Config.color(Config.BACKGROUND);
        var x = panel[0];
        var y = panel[1];
        // The digits' rows, with one to spare above and below.
        dc.setClip(x, y + l[L_TEXT_BASE] - l[L_CAP] - 1, panel[2], l[L_CAP] + 3);
        dc.setColor(bg, bg);
        dc.clear();
        dc.setColor(Config.isDark(bg) ? Graphics.COLOR_WHITE : Graphics.COLOR_BLACK, Graphics.COLOR_TRANSPARENT);
        dc.drawText(x, y, loadTextFont(), System.getClockTime().sec.format("%02d"), Graphics.TEXT_JUSTIFY_LEFT);
        dc.clearClip();
    }

    //! The small second display, on watches that have one: [x, y, width, height].
    (:subscreen)
    private function subscreen() as [Number, Number, Number, Number]? {
        var box = WatchUi.getSubscreen();
        if (box != null) {
            var x = box.x;
            var y = box.y;
            var height = box.height;
            var width = box.width;
            if (x != null && y != null && width != null && height != null) {
                return [x, y, width, height];
            }
        }
        return null;
    }

    (:nosubscreen)
    private function subscreen() as [Number, Number, Number, Number]? {
        return null;
    }

    // Watches with a second display have a screen that shows black and white only.
    (:subscreen)
    private const MONOCHROME = true;
    (:nosubscreen)
    private const MONOCHROME = false;

    private function layout() as Array<Number> {
        var table = _layout;
        if (table == null) {
            table = WatchUi.loadResource(Rez.JsonData.Layout) as Array<Number>;
            _layout = table;
        }
        return table;
    }

    //! index: 0-2 narrow cut small/medium/large, 3-5 wide cut; 6-11 the same, anti-aliased.
    private function loadTimeFont(index as Number) as FontType {
        var font = _timeFont;
        if (font == null || index != _timeFontIndex) {
            var ids = [
                Rez.Fonts.TimeNS, Rez.Fonts.TimeNM, Rez.Fonts.TimeNL,
                Rez.Fonts.TimeWS, Rez.Fonts.TimeWM, Rez.Fonts.TimeWL,
                Rez.Fonts.TimeNSAA, Rez.Fonts.TimeNMAA, Rez.Fonts.TimeNLAA,
                Rez.Fonts.TimeWSAA, Rez.Fonts.TimeWMAA, Rez.Fonts.TimeWLAA
            ] as Array<ResourceId>;
            _timeFont = null;       // let go of the old one before loading the next
            font = WatchUi.loadResource(ids[index]) as FontType;
            _timeFont = font;
            _timeFontIndex = index;
        }
        return font;
    }

    private function loadTextFont() as FontType {
        var font = _textFont;
        if (font == null) {
            font = WatchUi.loadResource(Rez.Fonts.Text) as FontType;
            _textFont = font;
        }
        return font;
    }

    private function loadIconFont() as FontType {
        var font = _iconFont;
        if (font == null) {
            font = WatchUi.loadResource(Rez.Fonts.Icons) as FontType;
            _iconFont = font;
        }
        return font;
    }

    //! Space between two characters of the time. A 7 tucks in closer to the
    //! digit before it, and so does a 4 in the narrow cut (in the wide cut
    //! the 4 itself is wider instead).
    private function gapBefore(l as Array<Number>, previous as Char, next as Char, wide as Boolean) as Number {
        if (next == '7') {
            return previous == '1' ? 0 : l[L_TIGHT];
        }
        if (next == '4' && !wide) {
            return l[L_TIGHT];
        }
        return l[L_GAP];
    }

    private function dateText() as String {
        var format = Config.v[Config.DATE];
        var now = Time.now();
        var numeric = Gregorian.info(now, Time.FORMAT_SHORT);
        var day = numeric.day;
        var month = numeric.month as Number;
        var key = (month * 100 + day) * 10 + format;
        if (key == _dateKey) {
            return _dateText;
        }
        var named = Gregorian.info(now, Time.FORMAT_MEDIUM);
        var text = (named.day_of_week as String).toUpper() + ", ";
        var monthName = (named.month as String).toUpper();
        var year = (numeric.year % 100).format("%02d");
        if (format == 0) {
            text += monthName + " " + day.toString();                             // SAT, OCT 13
        } else if (format == 1) {
            text += month.format("%02d") + "." + day.format("%02d");              // SAT, 10.13
        } else if (format == 2) {
            text += month.format("%02d") + "." + day.format("%02d") + "." + year; // SAT, 10.13.18
        } else if (format == 3) {
            text += day.toString() + " " + monthName;                             // SAT, 13 OCT
        } else if (format == 4) {
            text += day.format("%02d") + "." + month.format("%02d");              // SAT, 13.10
        } else {
            text += day.format("%02d") + "." + month.format("%02d") + "." + year; // SAT, 13.10.18
        }
        _dateText = text;
        _dateKey = key;
        return text;
    }

    //! Do-not-disturb and Bluetooth, stacked at the left edge and centred on
    //! the screen. Returns the x just past them (0 when neither is shown).
    private function drawStatusIcons(dc as Dc, iconFont as FontType, l as Array<Number>,
            showDnd as Boolean, showBluetooth as Boolean, h as Number, bg as Number) as Number {
        if (!showDnd && !showBluetooth) {
            return 0;
        }
        var x = l[L_ICON_X];
        var group = 0;
        if (showDnd) {
            group += l[L_BELL_H];
        }
        if (showBluetooth) {
            group += l[L_BT_H];
        }
        if (showDnd && showBluetooth) {
            group += l[L_ICON_SPACE];
        }
        var y = (h - group) / 2 + FONT_DY;
        var justify = Graphics.TEXT_JUSTIFY_LEFT;
        var plain = Config.isDark(bg) ? Graphics.COLOR_WHITE : Graphics.COLOR_BLACK;
        if (showDnd) {
            dc.setColor(MONOCHROME ? plain : 0xFF0000, Graphics.COLOR_TRANSPARENT);
            dc.drawText(x, y, iconFont, ICON_DND, justify);
            y += l[L_BELL_H] + l[L_ICON_SPACE];
        }
        if (showBluetooth) {
            // A rune in the background color on a dark grey oval; the oval
            // turns red when the icon is set to warn about a lost connection.
            var dark = Config.isDark(bg);
            var badge = bg == 0x555555 ? 0xAAAAAA : 0x555555;
            var rune = bg == 0x555555 ? 0x000000 : (dark ? 0xFFFFFF : bg);
            if (Config.v[Config.BLUETOOTH] == Config.BT_DISCONNECTED) {
                badge = 0xAA0000;
                rune = 0xFFFFFF;
            }
            if (MONOCHROME) {
                rune = plain;       // no badge: just the rune
            } else {
                dc.setColor(badge, Graphics.COLOR_TRANSPARENT);
                dc.drawText(x, y, iconFont, ICON_BLUETOOTH_BADGE, justify);
            }
            dc.setColor(rune, Graphics.COLOR_TRANSPARENT);
            dc.drawText(x, y, iconFont, ICON_BLUETOOTH, justify);
        }
        return x + dc.getTextWidthInPixels(ICON_BLUETOOTH_BADGE, iconFont);
    }

    //! The two data fields, separated by a dot and centered as one line.
    private function drawStatusBar(dc as Dc, device as System.DeviceSettings, clock as System.ClockTime,
            font as FontType, iconFont as FontType, l as Array<Number>, w as Number,
            baseline as Number) as Void {
        var left = fieldValue(Config.v[Config.LEFT], device, clock);
        var right = fieldValue(Config.v[Config.RIGHT], device, clock);
        if (left == null && right == null) {
            return;
        }
        var iconGap = l[L_FIELD_ICON_GAP];
        var leftWidth = fieldWidth(dc, left, iconFont, font, iconGap);
        var rightWidth = fieldWidth(dc, right, iconFont, font, iconGap);
        var dot = l[L_DOT];
        var dotWidth = (left != null && right != null) ? dot + 2 * l[L_DOT_GAP] : 0;
        var x = w / 2 - (leftWidth + dotWidth + rightWidth) / 2;
        var y = baseline - l[L_TEXT_BASE] + FONT_DY;
        drawField(dc, left, x, y, iconFont, font, iconGap);
        x += leftWidth;
        if (dotWidth > 0) {
            dc.drawText(x + l[L_DOT_GAP], y, iconFont, ICON_DOT, Graphics.TEXT_JUSTIFY_LEFT);
            x += dotWidth;
        }
        drawField(dc, right, x, y, iconFont, font, iconGap);
    }

    private function fieldWidth(dc as Dc, field as [String?, String]?, iconFont as FontType,
            font as FontType, iconGap as Number) as Number {
        if (field == null) {
            return 0;
        }
        var width = dc.getTextWidthInPixels(field[1], font);
        var icon = field[0];
        if (icon != null) {
            width += dc.getTextWidthInPixels(icon, iconFont) + iconGap;
        }
        return width;
    }

    //! x, y: left end and top of the text line. Icons share the text's baseline.
    private function drawField(dc as Dc, field as [String?, String]?, x as Number, y as Number,
            iconFont as FontType, font as FontType, iconGap as Number) as Void {
        if (field == null) {
            return;
        }
        var justify = Graphics.TEXT_JUSTIFY_LEFT;
        var icon = field[0];
        if (icon != null) {
            dc.drawText(x, y, iconFont, icon, justify);
            x += dc.getTextWidthInPixels(icon, iconFont) + iconGap;
        }
        dc.drawText(x, y, font, field[1], justify);
    }

    //! The tab on the right edge. Like the original it is anchored to the
    //! screen edge, as wide as its content needs, vertically centred, and
    //! drawn over the last digit.
    private function drawPanel(dc as Dc, device as System.DeviceSettings, seconds as Number,
            textFont as FontType, iconFont as FontType, l as Array<Number>,
            bg as Number, fg as Number, sub as [Number, Number, Number, Number]?) as Void {
        var w = dc.getWidth();
        var h = dc.getHeight();
        var mode = Config.v[Config.PANEL];
        _panel = null;
        if (mode == Config.P_OFF) {
            return;
        }
        var icon = null;
        var text = "--";
        if (mode == Config.P_HEART_RATE) {
            icon = ICON_HEART;
            var hr = heartRate();
            if (hr != null) {
                text = hr.toString();
            }
        } else if (mode == Config.P_NOTIFICATIONS) {
            icon = ICON_MAIL;
            text = device.notificationCount.toString();
        } else if (mode == Config.P_SECONDS) {
            if (_asleep && !_partialUpdatesAllowed) {
                return;     // seconds would be stale: show no panel while asleep
            }
            text = seconds.format("%02d");
        } else if (mode == Config.P_BATTERY) {
            text = batteryPercent().toString() + "%";
        } else {
            icon = ICON_BODY_BATTERY;
            var bb = extra(K_BODY_BATTERY);
            if (bb != null) {
                text = bb.toNumber().toString();
            }
        }

        var content = dc.getTextWidthInPixels(text, textFont);
        if (icon != null) {
            content += dc.getTextWidthInPixels(icon, iconFont) + l[L_PANEL_ICON_GAP];
        }
        var justify = Graphics.TEXT_JUSTIFY_LEFT;
        var x;
        var y;
        if (sub != null) {
            // Centred in the second display.
            x = sub[0] + (sub[2] - content) / 2;
            y = sub[1] + (sub[3] + l[L_CAP]) / 2 - l[L_TEXT_BASE] + FONT_DY;
            dc.setColor(fg, Graphics.COLOR_TRANSPARENT);
        } else {
            // The tab is two glyphs: its solid shape in the background color,
            // which hides the digit behind it, and its one pixel outline. Both
            // run off the right edge of the screen.
            var width = 1 + l[L_PANEL_PAD_L] + content + l[L_PANEL_PAD_R];
            x = w - width;
            y = (h - l[L_PANEL_H]) / 2 + FONT_DY;
            dc.setColor(bg, Graphics.COLOR_TRANSPARENT);
            dc.drawText(x, y, iconFont, ICON_PANEL, justify);
            dc.setColor(Config.isDark(bg) ? 0xAAAAAA : 0x555555, Graphics.COLOR_TRANSPARENT);
            dc.drawText(x, y, iconFont, ICON_PANEL_OUTLINE, justify);
            x += 1 + l[L_PANEL_PAD_L];
            y = l[L_PANEL_BASELINE] + _oy - l[L_TEXT_BASE] + FONT_DY;
        }
        if (icon != null) {
            dc.drawText(x, y, iconFont, icon, justify);
            x += dc.getTextWidthInPixels(icon, iconFont) + l[L_PANEL_ICON_GAP];
        }
        dc.setColor(fg, Graphics.COLOR_TRANSPARENT);
        dc.drawText(x, y, textFont, text, justify);
        _panel = [x, y, dc.getTextWidthInPixels(text, textFont)] as Array<Number>;
    }

    // ---------------------------------------------------------------------
    // Data
    // ---------------------------------------------------------------------

    //! Value of a data field as [icon or null, text]; null when the field is off.
    private function fieldValue(id as Number, device as System.DeviceSettings,
            clock as System.ClockTime) as [String?, String]? {
        if (id == Config.F_OFF) {
            return null;
        }
        var icon = null;
        var text = "--";
        var info = ActivityMonitor.getInfo();

        if (id == Config.F_STEPS) {
            var steps = info.steps;
            if (steps != null) {
                text = steps >= 1000 ? (steps / 1000.0).format("%.1f") + "K" : steps.toString();
            }
        } else if (id == Config.F_CALORIES) {
            var calories = info.calories;
            if (calories != null) {
                text = calories.toString() + "Cal";
            }
        } else if (id == Config.F_DISTANCE_MI || id == Config.F_DISTANCE_KM) {
            var cm = info.distance;
            if (cm != null) {
                text = id == Config.F_DISTANCE_MI
                    ? (cm / 160934.4).format("%.1f") + "Mi"
                    : (cm / 100000.0).format("%.1f") + "Km";
            }
        } else if (id == Config.F_BATTERY) {
            text = batteryPercent().toString() + "%";
        } else if (id == Config.F_HEART_RATE) {
            var hr = heartRate();
            if (hr != null) {
                text = hr.toString() + "/m";
            }
        } else if (id == Config.F_FLOORS) {
            var floors = info.floorsClimbed;
            if (floors != null) {
                text = floors.toString() + "Fl";
            }
        } else if (id == Config.F_ACTIVE_DAY) {
            var activeDay = info.activeMinutesDay;
            if (activeDay != null) {
                text = activeDay.total.toString() + "min";
            }
        } else if (id == Config.F_ACTIVE_WEEK) {
            var activeWeek = info.activeMinutesWeek;
            if (activeWeek != null) {
                text = activeWeek.total.toString() + "min";
            }
        } else if (id == Config.F_BATTERY_DAYS) {
            var stats = System.getSystemStats();
            if (stats has :batteryInDays) {
                text = Math.round(stats.batteryInDays).toNumber().toString() + "d";
            }
        } else if (id == Config.F_BODY_BATTERY) {
            icon = ICON_BODY_BATTERY;
            var bodyBattery = extra(K_BODY_BATTERY);
            if (bodyBattery != null) {
                text = bodyBattery.toNumber().toString();
            }
        } else if (id == Config.F_STRESS) {
            icon = ICON_STRESS;
            var stress = extra(K_STRESS);
            if (stress != null) {
                text = stress.toNumber().toString();
            }
        } else if (id == Config.F_SUN) {
            // Whichever comes next: sunset during the day, sunrise otherwise.
            icon = ICON_SUNRISE;
            var sunrise = extra(K_SUNRISE);
            var sunset = extra(K_SUNSET);
            if (sunrise != null && sunset != null) {
                var now = clock.hour * 3600 + clock.min * 60;
                var next = sunrise.toNumber();
                if (now >= next && now < sunset.toNumber()) {
                    next = sunset.toNumber();
                    icon = ICON_SUNSET;
                }
                var hour = next / 3600;
                if (!device.is24Hour) {
                    hour = hour % 12;
                    if (hour == 0) {
                        hour = 12;
                    }
                }
                text = hour.toString() + ":" + ((next % 3600) / 60).format("%02d");
            }
        } else if (id == Config.F_TEMPERATURE) {
            var celsius = extra(K_TEMPERATURE);
            if (celsius != null) {
                var degrees = celsius.toFloat();
                if (device.temperatureUnits == System.UNIT_STATUTE) {
                    degrees = degrees * 9 / 5 + 32;
                }
                text = Math.round(degrees).toNumber().toString() + "°";
            }
        } else if (id == Config.F_ALTITUDE) {
            var meters = extra(K_ALTITUDE);
            if (meters != null) {
                text = device.elevationUnits == System.UNIT_STATUTE
                    ? Math.round(meters.toFloat() * 3.28084).toNumber().toString() + "ft"
                    : Math.round(meters.toFloat()).toNumber().toString() + "m";
            }
        } else if (id == Config.F_RECOVERY) {
            icon = ICON_RECOVERY;
            var minutes = extra(K_RECOVERY);
            if (minutes != null) {
                text = ((minutes.toNumber() + 59) / 60).toString() + "h";
            }
        }
        return [icon, text];
    }

    private function batteryPercent() as Number {
        return Math.round(System.getSystemStats().battery).toNumber();
    }

    private function heartRate() as Number? {
        var info = Activity.getActivityInfo();
        var hr = info != null ? info.currentHeartRate : null;
        if (hr == null) {
            var sample = ActivityMonitor.getHeartRateHistory(1, true).next();
            if (sample != null && sample.heartRate != ActivityMonitor.INVALID_HR_SAMPLE) {
                hr = sample.heartRate;
            }
        }
        return hr;
    }

    // ---------------------------------------------------------------------
    // The extras (Body Battery, stress, sun times, temperature, altitude,
    // recovery). Watches with API 4.2 or later deliver them as complications;
    // on older ones, and when a complication has no value, they are read
    // from the sensor history, the weather and the activity data instead.
    // ---------------------------------------------------------------------

    private function extra(kind as Number) as Numeric? {
        var value = complicationValue(kind);
        if (value != null) {
            return value;
        }
        if (!_fallbacks.hasKey(kind)) {
            try {
                value = fallback(kind);
            } catch (e) {
                // not available on this watch: the field shows "--"
            }
            _fallbacks[kind] = value;
        }
        return _fallbacks[kind];
    }

    (:complications)
    private function complicationValue(kind as Number) as Numeric? {
        var value = _complications.get(complicationType(kind) as Number);
        if (value instanceof Number || value instanceof Float
                || value instanceof Long || value instanceof Double) {
            return value;
        }
        return null;
    }

    (:nocomplications)
    private function complicationValue(kind as Number) as Numeric? {
        return null;
    }

    (:complications)
    private function complicationType(kind as Number) as Complications.Type {
        if (kind == K_BODY_BATTERY) {
            return Complications.COMPLICATION_TYPE_BODY_BATTERY;
        } else if (kind == K_STRESS) {
            return Complications.COMPLICATION_TYPE_STRESS;
        } else if (kind == K_SUNRISE) {
            return Complications.COMPLICATION_TYPE_SUNRISE;
        } else if (kind == K_SUNSET) {
            return Complications.COMPLICATION_TYPE_SUNSET;
        } else if (kind == K_TEMPERATURE) {
            return Complications.COMPLICATION_TYPE_CURRENT_TEMPERATURE;
        } else if (kind == K_ALTITUDE) {
            return Complications.COMPLICATION_TYPE_ALTITUDE;
        }
        return Complications.COMPLICATION_TYPE_RECOVERY_TIME;
    }

    private function fallback(kind as Number) as Numeric? {
        if (kind == K_BODY_BATTERY || kind == K_STRESS) {
            return historyValue(kind);
        } else if (kind == K_SUNRISE || kind == K_SUNSET || kind == K_TEMPERATURE) {
            return weatherValue(kind);
        } else if (kind == K_ALTITUDE) {
            var activity = Activity.getActivityInfo();
            return activity != null ? activity.altitude : null;
        }
        return recoveryMinutes();
    }

    //! Body Battery or stress: the most recent sample of the sensor history.
    (:history)
    private function historyValue(kind as Number) as Numeric? {
        var history = kind == K_BODY_BATTERY
            ? SensorHistory.getBodyBatteryHistory({:period => 1})
            : SensorHistory.getStressHistory({:period => 1});
        var sample = history.next();
        return sample != null ? sample.data : null;
    }

    (:nohistory)
    private function historyValue(kind as Number) as Numeric? {
        return null;
    }

    //! Temperature and sun times from the weather the phone last sent.
    (:weather)
    private function weatherValue(kind as Number) as Numeric? {
        var conditions = Weather.getCurrentConditions();
        if (conditions == null) {
            return null;
        }
        if (kind == K_TEMPERATURE) {
            return conditions.temperature;
        }
        var position = conditions.observationLocationPosition;
        if (position == null) {
            return null;
        }
        var now = Time.now();
        var moment = kind == K_SUNRISE
            ? Weather.getSunrise(position, now) : Weather.getSunset(position, now);
        if (moment == null) {
            return null;
        }
        var at = Gregorian.info(moment, Time.FORMAT_SHORT);
        return at.hour * 3600 + at.min * 60;
    }

    (:noweather)
    private function weatherValue(kind as Number) as Numeric? {
        return null;
    }

    (:history)
    private function recoveryMinutes() as Numeric? {
        var hours = ActivityMonitor.getInfo().timeToRecovery;
        return hours != null ? hours * 60 : null;
    }

    (:nohistory)
    private function recoveryMinutes() as Numeric? {
        return null;
    }

    (:nocomplications)
    private function subscribe() as Void {
        _fallbacks = {};
    }

    //! Subscribe to the complications the current settings need.
    (:complications)
    private function subscribe() as Void {
        _fallbacks = {};
        var kinds = [] as Array<Number>;
        addKinds(kinds, Config.v[Config.LEFT]);
        addKinds(kinds, Config.v[Config.RIGHT]);
        if (Config.v[Config.PANEL] == Config.P_BODY_BATTERY) {
            kinds.add(K_BODY_BATTERY);
        }

        _complications = {};
        Complications.unsubscribeFromAllUpdates();
        if (kinds.size() == 0) {
            return;
        }
        Complications.registerComplicationChangeCallback(method(:onComplicationChanged));
        for (var i = 0; i < kinds.size(); i++) {
            var type = complicationType(kinds[i]);
            var id = new Complications.Id(type);
            try {
                _complications[type as Number] = Complications.getComplication(id).value;
                Complications.subscribeToUpdates(id);
            } catch (e) {
                // not available on this watch: the fallback is used
            }
        }
    }

    (:complications)
    private function addKinds(kinds as Array<Number>, field as Number) as Void {
        if (field == Config.F_BODY_BATTERY) {
            kinds.add(K_BODY_BATTERY);
        } else if (field == Config.F_STRESS) {
            kinds.add(K_STRESS);
        } else if (field == Config.F_SUN) {
            kinds.add(K_SUNRISE);
            kinds.add(K_SUNSET);
        } else if (field == Config.F_TEMPERATURE) {
            kinds.add(K_TEMPERATURE);
        } else if (field == Config.F_ALTITUDE) {
            kinds.add(K_ALTITUDE);
        } else if (field == Config.F_RECOVERY) {
            kinds.add(K_RECOVERY);
        }
    }

    (:complications)
    public function onComplicationChanged(id as Complications.Id) as Void {
        try {
            _complications[id.getType() as Number] = Complications.getComplication(id).value;
        } catch (e) {
            // complication went away: keep the last value
        }
    }
}

//! Receives the power-budget warning for once-a-second updates.
class GigantumDelegate extends WatchUi.WatchFaceDelegate {

    private var _view as GigantumView;

    public function initialize(view as GigantumView) {
        WatchFaceDelegate.initialize();
        _view = view;
    }

    public function onPowerBudgetExceeded(powerInfo as WatchUi.WatchFacePowerInfo) as Void {
        _view.disablePartialUpdates();
    }
}
