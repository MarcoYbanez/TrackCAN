"""Builds the owner-facing PNGs from the PPMs lamp_render writes (TCAN-73).
   python3 make_sheet.py <raw dir> <out dir>      needs Pillow"""
import sys
from PIL import Image, ImageDraw, ImageFont

raw, out = sys.argv[1], sys.argv[2]
rows = [("NORMAL", "normal", "dim outline only"),
        ("NO_DATA (first 2 s)", "no_data", "dim outline only"),
        ("DEGRADED", "degraded", "amber FFB300"),
        ("FAULT", "fault", "red FF2A2A"),
        ("STALE, on half", "stale_on", "violet B266FF, blinks 512 ms on / 512 ms off"),
        ("STALE, off half", "stale_off", "same as dim")]
Z = 6
box = (0, 64, 200, 98)  # the lamp row of the 480x272 screen
font = ImageFont.load_default(size=15)
small = ImageFont.load_default(size=12)
cw, ch = (box[2] - box[0]) * Z, (box[3] - box[1]) * Z
W, H = 330 + cw + 20, 70 + len(rows) * (ch + 12)
sheet = Image.new("RGB", (W, H), (28, 28, 32))
d = ImageDraw.Draw(sheet)
d.text((10, 8), "Dash ethanol lamp, all states. Rendered by LVGL 9.5.0 (the real firmware lamp code on the real", fill=(255, 255, 255), font=font)
d.text((10, 28), "SquareLine screen, host software renderer, RGB565). NOT a mockup. Shown 6x. Lamp row: the 8th lamp, at x 169, y 74.", fill=(255, 255, 255), font=font)
d.text((10, 48), "Other lamps as a healthy car: CEL, OIL, BAT, CAN cyan (normal); TMP, TCC, GPS dim.", fill=(180, 180, 180), font=small)
y = 70
for title, name, note in rows:
    im = Image.open(f"{raw}/{name}.ppm").crop(box).resize((cw, ch), Image.NEAREST)
    d.text((10, y + 6), title, fill=(255, 255, 255), font=font)
    d.text((10, y + 28), note, fill=(180, 180, 180), font=small)
    sheet.paste(im, (330, y))
    y += ch + 12
sheet.save(f"{out}/ethanol-lamp-states.png")
Image.open(f"{raw}/fault.ppm").resize((960, 544), Image.NEAREST).save(f"{out}/ethanol-lamp-fault-fullscreen.png")
