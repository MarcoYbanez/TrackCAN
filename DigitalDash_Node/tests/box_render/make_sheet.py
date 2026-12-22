"""Builds the owner-facing PNGs from the PPMs box_render writes (TCAN-73).
   python3 make_sheet.py <raw dir> <out dir>      needs Pillow"""
import sys
from PIL import Image, ImageDraw, ImageFont

raw, out = sys.argv[1], sys.argv[2]
cells = [("NORMAL", "normal", "E85, as it always looked"),
         ("NO_DATA (first 2 s)", "no_data", "-- , no change"),
         ("DEGRADED", "degraded", "steady amber bar FFB300"),
         ("FAULT, on half", "fault", "flashing red bar FF2A2A"),
         ("FAULT, off half", "fault_off", "512 ms on, 512 ms off"),
         ("STALE, on half", "stale_on", "flashing violet bar B266FF, text --"),
         ("STALE, off half", "stale_off", "512 ms on, 512 ms off")]
Z = 4
box = (200, 200, 420, 272)  # the ethanol box and its neighbours, bottom of the 480x272 screen
font = ImageFont.load_default(size=15)
small = ImageFont.load_default(size=12)
cw, ch = (box[2] - box[0]) * Z, (box[3] - box[1]) * Z
cols = 2
rows = (len(cells) + cols - 1) // cols
W, H = cols * (cw + 20) + 20, 80 + rows * (ch + 56)
sheet = Image.new("RGB", (W, H), (28, 28, 32))
d = ImageDraw.Draw(sheet)
d.text((10, 8), "Dash ethanol box, all states. Rendered by LVGL 9.5.0 (the real firmware code on the real SquareLine", fill=(255, 255, 255), font=font)
d.text((10, 28), "screen, host software renderer, RGB565). NOT a mockup. Shown 4x. Crop: x 200-420, y 200-272.", fill=(255, 255, 255), font=font)
d.text((10, 48), "The ETHANOL tile in the middle; no icon, no extra text. Text is E85 or -- as live.", fill=(180, 180, 180), font=small)
for i, (title, name, note) in enumerate(cells):
    x = 20 + (i % cols) * (cw + 20)
    y = 80 + (i // cols) * (ch + 56)
    d.text((x, y), title + "  -  " + note, fill=(255, 255, 255), font=font)
    sheet.paste(Image.open(f"{raw}/{name}.ppm").crop(box).resize((cw, ch), Image.NEAREST), (x, y + 24))
sheet.save(f"{out}/ethanol-box-states.png")
Image.open(f"{raw}/fault.ppm").resize((960, 544), Image.NEAREST).save(f"{out}/ethanol-box-fault-fullscreen.png")
