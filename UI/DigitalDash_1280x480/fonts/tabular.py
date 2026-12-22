"""Give every digit (and E) in a converted LVGL font the same width, so values do not shift sideways.
Usage: tabular.py f_num60.c ...   Run once on fresh lv_font_conv output (Barlow has no fixed-width digits)."""
import re, sys

FIXED = "0123456789E"
for path in sys.argv[1:]:
    s = open(path).read()
    ids = " -.0123456789E"  # the ranges the f_num fonts are converted with, in code order
    g = re.compile(r"\.adv_w = (\d+), \.box_w = (\d+), \.box_h = (\d+), \.ofs_x = (-?\d+)")
    glyphs = list(g.finditer(s))[1:]
    assert len(glyphs) == len(ids), path
    width = max(int(m[1]) for m, c in zip(glyphs, ids) if c in FIXED)
    width = (width + 15) // 16 * 16
    for m, c in reversed(list(zip(glyphs, ids))):
        if c in FIXED:
            x = round((width / 16 - int(m[2])) / 2)
            s = s[:m.start()] + f".adv_w = {width}, .box_w = {m[2]}, .box_h = {m[3]}, .ofs_x = {x}" + s[m.end():]
    open(path, "w").write(s)
