# Fonts for the 1280x480 layouts

Converted with lv_font_conv 1.5.3 (4 bpp, uncompressed). Each `f_*.c` records its size and
glyph ranges in its `Opts:` line.

| Files | Source font | Licence |
|---|---|---|
| `f_cou*` | Cousine Bold (`UI/DigitalDash/assets/Cousine-Bold.ttf`) | Apache 2.0, per the font's name table |
| `f_bar*`, `f_bari*`, `f_num*` | [Barlow Condensed](https://github.com/jpt/barlow) SemiBold and Bold Italic | SIL OFL 1.1, `OFL-Barlow.txt` |
| `f_seg*` | [DSEG](https://github.com/keshikan/DSEG) 0.46, DSEG7 Classic Bold Italic | SIL OFL 1.1, `OFL-DSEG.txt` |

"DSEG" is a reserved font name, so the converted files do not use it.

`f_num*` were then run through `tabular.py` so every digit has the same width.
