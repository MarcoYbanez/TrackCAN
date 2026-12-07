"""Generate the custom footprints of the LCD adapter into lib/lcd_adapter.pretty.

Every dimension comes from the manufacturer drawing named next to it (see docs/design-notes.md, sources S10 and the
Sunlord SWPA catalog). Run: python3 tools/gen_footprints.py  (from PCB/LCD_Adapter).
"""
import os

OUT = os.path.join(os.path.dirname(__file__), "..", "lib", "lcd_adapter.pretty")


def pad(num, x, y, w, h, shape="roundrect", layers='"F.Cu" "F.Paste" "F.Mask"'):
    rr = " (roundrect_rratio 0.25)" if shape == "roundrect" else ""
    return f'  (pad "{num}" smd {shape} (at {x:.4f} {y:.4f}) (size {w} {h}) (layers {layers}){rr})\n'


def rect(layer, x1, y1, x2, y2, width):
    return f'  (fp_rect (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (stroke (width {width}) (type solid)) (fill no) (layer "{layer}"))\n'


def text(kind, val, x, y, layer, hide=False):
    h = " (hide yes)" if hide else ""
    return (f'  (property "{kind}" "{val}" (at {x:.3f} {y:.3f} 0) (layer "{layer}"){h}\n'
            f'    (effects (font (size 1 1) (thickness 0.15))))\n')


def afc01(n):
    """JUSHUO AFC01-S{n}FCA-00: 0.5 mm FPC, bottom contact, flip lock (customer drawing AFC01-S**F**-00 rev A).
    Signal pads 0.30 x 1.30 on 0.50 pitch; nail pads 2.00 x 1.60, outer edge 2.70 outside pad 1 centre,
    bottom edge 4.13 below the signal pad top edge. Origin = centre of the signal pad row. Cable enters from +Y."""
    name = f"JUSHUO_AFC01-S{n:02d}FCA-00_1x{n}-1MP_P0.50mm_Horizontal"
    span = (n - 1) * 0.5                      # DIM A (verified against table: 40P 19.50, 60P 29.50)
    dim_c = {40: 24.40, 60: 34.40}[n]         # body width, table DIM C
    s = f'(footprint "{name}" (version 20240108) (generator "lcd_adapter_gen") (layer "F.Cu")\n'
    s += f'  (descr "JUSHUO AFC01-S{n:02d}FCA-00, {n}P 0.5 mm FPC, bottom contact, flip lock; pattern per JUSHUO drawing AFC01-S**F**-00 rev A")\n'
    s += '  (attr smd)\n'
    s += text("Reference", "REF**", 0, -2.2, "F.SilkS")
    s += text("Value", name, 0, 7.5, "F.Fab")
    for i in range(n):
        s += pad(i + 1, -span / 2 + i * 0.5, 0, 0.30, 1.30)
    mp_x = span / 2 + 2.70 - 1.00             # nail centre: 2.70 to outer edge, minus half of the 2.00 width
    mp_y = -0.65 + 4.13 - 0.80                # pad top at -0.65; nail bottom 4.13 below it; half of 1.60 up
    for sx in (-1, 1):
        s += pad("MP", sx * mp_x, mp_y, 2.00, 1.60)
    # body (drawing dashed outline: about 1.0 to 6.3 mm below the pad top edge)
    s += rect("F.Fab", -dim_c / 2, 0.35, dim_c / 2, 5.65, 0.1)
    s += rect("F.CrtYd", -dim_c / 2 - 0.3, -0.95, dim_c / 2 + 0.3, 6.0, 0.05)
    # pin 1 marker on silk, outside the pads
    x1 = -span / 2
    s += f'  (fp_poly (pts (xy {x1:.3f} -1.0) (xy {x1-0.3:.3f} -1.5) (xy {x1+0.3:.3f} -1.5)) (stroke (width 0.1) (type solid)) (fill yes) (layer "F.SilkS"))\n'
    s += f'  (fp_line (start {-dim_c/2:.3f} 0.9) (end {-dim_c/2:.3f} 5.65) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
    s += f'  (fp_line (start {dim_c/2:.3f} 0.9) (end {dim_c/2:.3f} 5.65) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
    s += f'  (fp_text user "cable in" (at 0 5.0 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.1))))\n'
    s += ")\n"
    return name, s


def swpa6045():
    """Sunlord SWPA6045S: recommended land a = 2.8 (gap), b = 1.7 (pad width), c = 5.7 (pad length); body 6.0 x 6.0."""
    name = "L_Sunlord_SWPA6045S"
    cx = 2.8 / 2 + 1.7 / 2
    s = f'(footprint "{name}" (version 20240108) (generator "lcd_adapter_gen") (layer "F.Cu")\n'
    s += '  (descr "Sunlord SWPA6045S power inductor 6.0x6.0x4.5 mm; land per Sunlord SWPA catalog (a 2.8, b 1.7, c 5.7)")\n'
    s += '  (attr smd)\n'
    s += text("Reference", "REF**", 0, -4.2, "F.SilkS")
    s += text("Value", name, 0, 4.2, "F.Fab")
    s += pad(1, -cx, 0, 1.7, 5.7)
    s += pad(2, cx, 0, 1.7, 5.7)
    s += rect("F.Fab", -3.0, -3.0, 3.0, 3.0, 0.1)
    s += rect("F.CrtYd", -3.4, -3.25, 3.4, 3.25, 0.05)
    s += '  (fp_line (start -1.2 -3.15) (end 1.2 -3.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
    s += '  (fp_line (start -1.2 3.15) (end 1.2 3.15) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
    s += ")\n"
    return name, s


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, body in (afc01(40), afc01(60), swpa6045()):
        with open(os.path.join(OUT, name + ".kicad_mod"), "w") as f:
            f.write(body)
        print("wrote", name)
