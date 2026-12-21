# Gigantum

A Garmin Connect IQ watch face with a giant two-color time, written from scratch in the look of
[Gigantus](https://apps.garmin.com/apps/2c961427-ca3b-4ef7-9774-44ae1c59ea20) by Dmitry Irmetov,
which was last updated in March 2019 and does not support the watches Garmin has released since.
Gigantum is made for the fēnix 7 and also builds for the other watches that Gigantus does not cover.

![Gigantum in several configurations](mockups/02-face-preview.png)

## Features

- Hours and minutes in separate colors, in three sizes, with or without a `:` separator and leading zero,
  with crisp or anti-aliased digits
- 19 colors to choose from for the background, the hours and the minutes
- Date in six formats
- Two data fields below the time: steps, calories, distance (miles or km), battery level,
  heart rate, floors climbed, active minutes (day or week), battery days left, Body Battery,
  stress, sunrise / sunset, temperature, altitude, recovery time
- Right panel: heart rate, notifications, seconds, battery level or Body Battery
- Bluetooth icon (when connected or when disconnected) and do-not-disturb icon
- All settings can be changed on the watch itself

## Supported watches

117 watches: every Garmin watch in the Connect IQ SDK that Gigantus does not support and that
runs Connect IQ 3.0 or later. The full list, with the file to install for each, is in
[WATCHES.md](WATCHES.md).

Only the fēnix 7 has been tried on a real watch, and the face is tuned on it (260 px). All
other builds are a best effort: they all compile, and eleven of them, covering round, square,
rectangular, black and white and AMOLED screens, were run in Garmin's simulator, but none was
tried on a wrist.

What differs from the fēnix 7:

- **Other screen sizes** (156 to 466 px, round, square and rectangular) get the same layout,
  scaled, with fonts drawn for that size.
- **AMOLED screens**: in always-on mode the face shows only the time and the date on black,
  with three rows of every four left dark and the lit rows changing every minute. That keeps
  it inside Garmin's burn-in limits.
- **Instinct 2, 3 Solar, E, Crossover and Descent G1** (black and white screen with a small
  second display): hours and minutes cannot differ in color, the time sits lower to clear the
  second display, and the right panel's value is shown in that display.
- **Watches before Connect IQ 4.2** (fēnix 6, Forerunner 245/745/945, Venu, vívoactive 4, MARQ
  and others) have no complications. Body Battery, stress and recovery time are read from the
  watch's history instead, temperature and sun times from the weather the phone sends, and
  altitude from the activity data. The few watches below Connect IQ 3.3 show `--` for
  those except altitude.

## Building

You need the [Connect IQ SDK](https://developer.garmin.com/connect-iq/sdk/) (built with 9.3.1),
Java, the device files for the watches you build for and a
[developer key](https://developer.garmin.com/connect-iq/connect-iq-basics/getting-started/).

```sh
monkeyc -f monkey.jungle -o bin/gigantum-fenix7.prg -y /path/to/developer_key.der -d fenix7 -r -w
```

Replace `fenix7` with another product id from `manifest.xml` to build for a different watch,
or build all of them into `bin/release`:

```sh
tools/build_all.sh /path/to/developer_key.der
```

`monkey.jungle` lists, for each older or unusual watch, which parts of the code are left out
of its build (see the comments there). A new watch needs a line in `manifest.xml`, and a line
in `monkey.jungle` only if its API is older than 4.2 or it has a second display.

## Installing

Connect the watch over USB and copy the `.prg` file into its `GARMIN/APPS` folder, then
pick Gigantum in the watch face list.

## Fonts and layout

Everything on the face is drawn with bitmap fonts. They and the per-screen layout tables are
generated, so the files under `resources*/fonts` and `resources*/layout` should not be
edited without knowing that the generator overwrites them:

```sh
pip install pillow
python3 tools/make_fonts.py .                   # regenerate fonts and layout for all screens
python3 tools/preview.py . preview.png 260      # draw the face without the simulator (any square size)
```

- `tools/znamenke.svg` is the drawing of the time digits (at the size of the fenix 7's medium
  wide font, 48 x 125 pixels a digit). `tools/digits.py` reads it and rasterises the digits
  at any size. Edit the drawing and run `make_fonts.py` to change the digits.
- `tools/make_fonts.py` writes the time, text and icon fonts and `layout.json`.
- `tools/preview.py` is a Python port of the drawing in `source/GigantumView.mc`.

## Credits

- The design, including the shapes of the time digits, is that of Gigantus by Dmitry Irmetov.
  The digits are drawn in `tools/znamenke.svg`; no code or files from Gigantus are used. This project is not affiliated with its author or with Garmin.
- Text is set in [Roboto Condensed](https://fonts.google.com/specimen/Roboto+Condensed),
  licensed under the SIL Open Font License (`tools/fonts/robotocondensed/OFL.txt`).

## License

The code is released under the [MIT License](LICENSE).
