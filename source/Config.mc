import Toybox.Application;
import Toybox.Lang;

//! User settings: one small integer per setting, cached from Application.Properties.
//! Toggles are stored as booleans in Properties and as 0/1 here.
//! Keys, order and ranges must match resources/settings/properties.xml.
module Config {

    // Setting ids (indexes into `v`)
    enum {
        SIZE,
        COLON,
        LEADING_ZERO,
        ANTIALIAS,
        BACKGROUND,
        HOURS,
        MINUTES,
        DATE,
        LEFT,
        RIGHT,
        PANEL,
        BLUETOOTH,
        DND,
        COUNT
    }

    // Data fields (LeftField / RightField)
    enum {
        F_OFF,
        F_STEPS,
        F_CALORIES,
        F_DISTANCE_MI,
        F_DISTANCE_KM,
        F_BATTERY,
        F_HEART_RATE,
        F_FLOORS,
        F_ACTIVE_DAY,
        F_ACTIVE_WEEK,
        F_BATTERY_DAYS,
        F_BODY_BATTERY,
        F_STRESS,
        F_SUN,
        F_TEMPERATURE,
        F_ALTITUDE,
        F_RECOVERY
    }

    // Right panel
    enum {
        P_OFF,
        P_HEART_RATE,
        P_NOTIFICATIONS,
        P_SECONDS,
        P_BATTERY,
        P_BODY_BATTERY
    }

    // Bluetooth icon
    enum {
        BT_OFF,
        BT_CONNECTED,
        BT_DISCONNECTED
    }

    const KEYS = [
        "TimeSize", "ShowColon", "LeadingZero", "AntiAlias", "Background", "HoursColor", "MinutesColor",
        "DateFormat", "LeftField", "RightField", "RightPanel", "BluetoothIcon", "ShowDnd"
    ] as Array<String>;

    const DEFAULTS = [1, 0, 1, 0, 0, 2, 7, 0, 1, 5, 1, 1, 1] as Array<Number>;
    const MAXIMUMS = [2, 1, 1, 1, 18, 18, 18, 5, 16, 16, 5, 2, 1] as Array<Number>;

    //! The fenix 7 screen shows 64 colors: every channel is 00, 55, AA or FF.
    const PALETTE = [
        0x000000, 0xFFFFFF, 0xAAAAAA, 0x555555, 0xFF0000, 0xAA0000,
        0xFF5500, 0xFFAA00, 0xFFFF00, 0x00FF00, 0x00AA00, 0x00AAAA,
        0x00FFFF, 0x00AAFF, 0x0055FF, 0xAA00FF, 0xFF00FF, 0xFF55AA,
        0x0000AA
    ] as Array<Number>;

    //! Current values, indexed by setting id.
    var v as Array<Number> = [1, 0, 1, 0, 0, 2, 7, 0, 1, 5, 1, 1, 1] as Array<Number>;

    function isToggle(id as Number) as Boolean {
        return id == COLON || id == LEADING_ZERO || id == ANTIALIAS || id == DND;
    }

    //! Read every setting from Properties, falling back to the default for
    //! anything missing or out of range.
    function load() as Void {
        for (var i = 0; i < COUNT; i++) {
            var n = DEFAULTS[i];
            try {
                var x = Application.Properties.getValue(KEYS[i]);
                if (x instanceof Boolean) {
                    n = x ? 1 : 0;
                } else if (x instanceof Number) {
                    n = x;
                }
            } catch (e) {
                // key not present: keep the default
            }
            if (n < 0 || n > MAXIMUMS[i]) {
                n = DEFAULTS[i];
            }
            v[i] = n;
        }
    }

    //! Store one setting.
    function set(id as Number, n as Number) as Void {
        v[id] = n;
        if (isToggle(id)) {
            Application.Properties.setValue(KEYS[id], n != 0);
        } else {
            Application.Properties.setValue(KEYS[id], n);
        }
    }

    function color(id as Number) as Number {
        return PALETTE[v[id]];
    }

    //! True when white text reads better than black on this color.
    function isDark(c as Number) as Boolean {
        var r = (c >> 16) & 0xFF;
        var g = (c >> 8) & 0xFF;
        var b = c & 0xFF;
        return (r * 3 + g * 6 + b) < 1280;
    }

    //! Title of a setting.
    function title(id as Number) as ResourceId {
        var titles = [
            Rez.Strings.TimeSizeTitle, Rez.Strings.ShowColonTitle, Rez.Strings.LeadingZeroTitle,
            Rez.Strings.AntiAliasTitle, Rez.Strings.BackgroundTitle, Rez.Strings.HoursColorTitle, Rez.Strings.MinutesColorTitle,
            Rez.Strings.DateFormatTitle, Rez.Strings.LeftFieldTitle, Rez.Strings.RightFieldTitle,
            Rez.Strings.RightPanelTitle, Rez.Strings.BluetoothIconTitle, Rez.Strings.ShowDndTitle
        ] as Array<ResourceId>;
        return titles[id];
    }

    //! Option labels of a list setting, indexed by value.
    function labels(id as Number) as Array<ResourceId> {
        if (id == SIZE) {
            return [Rez.Strings.SizeSmall, Rez.Strings.SizeMedium, Rez.Strings.SizeLarge] as Array<ResourceId>;
        }
        if (id == BACKGROUND || id == HOURS || id == MINUTES) {
            return [
                Rez.Strings.ColorBlack, Rez.Strings.ColorWhite, Rez.Strings.ColorLightGray,
                Rez.Strings.ColorDarkGray, Rez.Strings.ColorRed, Rez.Strings.ColorDarkRed,
                Rez.Strings.ColorOrange, Rez.Strings.ColorAmber, Rez.Strings.ColorYellow,
                Rez.Strings.ColorGreen, Rez.Strings.ColorDarkGreen, Rez.Strings.ColorTeal,
                Rez.Strings.ColorCyan, Rez.Strings.ColorSkyBlue, Rez.Strings.ColorBlue,
                Rez.Strings.ColorPurple, Rez.Strings.ColorMagenta, Rez.Strings.ColorPink,
                Rez.Strings.ColorDarkBlue
            ] as Array<ResourceId>;
        }
        if (id == DATE) {
            return [
                Rez.Strings.DateDowMonDay, Rez.Strings.DateDowMD, Rez.Strings.DateDowMDY,
                Rez.Strings.DateDowDayMon, Rez.Strings.DateDowDM, Rez.Strings.DateDowDMY
            ] as Array<ResourceId>;
        }
        if (id == LEFT || id == RIGHT) {
            return [
                Rez.Strings.FieldOff, Rez.Strings.FieldSteps, Rez.Strings.FieldCalories,
                Rez.Strings.FieldDistanceMi, Rez.Strings.FieldDistanceKm, Rez.Strings.FieldBattery,
                Rez.Strings.FieldHeartRate, Rez.Strings.FieldFloors, Rez.Strings.FieldActiveDay,
                Rez.Strings.FieldActiveWeek, Rez.Strings.FieldBatteryDays, Rez.Strings.FieldBodyBattery,
                Rez.Strings.FieldStress, Rez.Strings.FieldSun, Rez.Strings.FieldTemperature,
                Rez.Strings.FieldAltitude, Rez.Strings.FieldRecovery
            ] as Array<ResourceId>;
        }
        if (id == PANEL) {
            return [
                Rez.Strings.PanelOff, Rez.Strings.PanelHeartRate, Rez.Strings.PanelNotifications,
                Rez.Strings.PanelSeconds, Rez.Strings.PanelBattery, Rez.Strings.PanelBodyBattery
            ] as Array<ResourceId>;
        }
        return [
            Rez.Strings.BluetoothOff, Rez.Strings.BluetoothConnected, Rez.Strings.BluetoothDisconnected
        ] as Array<ResourceId>;
    }
}
