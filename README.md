# Gigantum

A Garmin Connect IQ watch face for the fēnix 7 family with a giant two-color time,
written from scratch in the look of [Gigantus](https://apps.garmin.com/apps/2c961427-ca3b-4ef7-9774-44ae1c59ea20)
by Dmitry Irmetov, which was last updated in 2019 and does not support the fēnix 7.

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

fēnix 7, 7S, 7X and their Pro variants (240, 260 and 280 px screens). The face is tuned on
the regular fēnix 7 (260 px).

## Building

You need the [Connect IQ SDK](https://developer.garmin.com/connect-iq/sdk/) (built with 9.3.1),
Java, the device files for the watches above and a
[developer key](https://developer.garmin.com/connect-iq/connect-iq-basics/getting-started/).

```sh
monkeyc -f monkey.jungle -o bin/gigantum-fenix7.prg -y /path/to/developer_key.der -d fenix7 -r -w
```

Replace `fenix7` with another product id from `manifest.xml` to build for a different watch.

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
python3 tools/preview.py . preview.png 260      # draw the face without the simulator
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
