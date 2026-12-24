"""Generate the custom footprints of the Dash combo board into lib/dash_combo.pretty.

Every dimension comes from the manufacturer drawing named next to it (see docs/design-notes.md, sources S10 and the
Sunlord SWPA catalog). Run: python3 tools/gen_footprints.py  (from PCB/Dash_Combo).
"""
import os

OUT = os.path.join(os.path.dirname(__file__), "..", "lib", "dash_combo.pretty")


def pad(num, x, y, w, h, shape="roundrect", layers='"F.Cu" "F.Paste" "F.Mask"'):
    rr = " (roundrect_rratio 0.25)" if shape == "roundrect" else ""
    return f'  (pad "{num}" smd {shape} (at {x:.4f} {y:.4f}) (size {w} {h}) (layers {layers}){rr})\n'


def rect(layer, x1, y1, x2, y2, width):
    return f'  (fp_rect (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) (stroke (width {width}) (type solid)) (fill no) (layer "{layer}"))\n'


def text(kind, val, x, y, layer, hide=False):
    h = " (hide yes)" if hide else ""
    return (f'  (property "{kind}" "{val}" (at {x:.3f} {y:.3f} 0) (layer "{layer}"){h}\n'
            f'    (effects (font (size 1 1) (thickness 0.15))))\n')


def fpc05fb(n):
    """XUNPU FPC-05FB-{n}PH20 (drawing FPC-05FB-NPH20 rev A): 0.5 mm FPC, contacts on both faces, back flip lock.
    Signal pads 0.30 x 1.20; nail pads 2.00 x 1.80, centres (n-1)*0.5+3.1 apart and 3.25 from the signal row;
    body (n-1)*0.5+4.0 wide, its cable face 0.95 beyond the nail pads. Origin = signal row centre, cable from +Y."""
    name = f"XUNPU_FPC-05FB-{n}PH20_1x{n}-1MP_P0.50mm_Horizontal"
    span = (n - 1) * 0.5
    half, face = (span + 4.0) / 2, 3.25 + 0.90 + 0.95
    s = f'(footprint "{name}" (version 20240108) (generator "dash_combo_gen") (layer "F.Cu")\n'
    s += f'  (descr "XUNPU FPC-05FB-{n}PH20, {n}P 0.5 mm FPC, dual contact, back flip, H 2.0 (3.0 at the lever)")\n  (attr smd)\n'
    s += text("Reference", "REF**", 0, -2.6, "F.SilkS") + text("Value", name, 0, 7.5, "F.Fab")
    for i in range(n):
        s += pad(i + 1, -span / 2 + i * 0.5, 0, 0.30, 1.20)
    for sx in (-1, 1):
        s += pad("MP", sx * (span + 3.1) / 2, 3.25, 2.00, 1.80)
    s += rect("F.Fab", -half, 0.2, half, face, 0.1)
    s += rect("F.CrtYd", -half - 0.6, -1.2, half + 0.6, face + 0.3, 0.05)
    x1 = -span / 2
    s += f'  (fp_poly (pts (xy {x1:.3f} -1.0) (xy {x1-0.3:.3f} -1.5) (xy {x1+0.3:.3f} -1.5)) (stroke (width 0.1) (type solid)) (fill yes) (layer "F.SilkS"))\n'
    s += f'  (fp_line (start {-half:.3f} {face:.3f}) (end {half:.3f} {face:.3f}) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
    s += f'  (fp_text user "cable in" (at 0 4.0 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.1))))\n)\n'
    return name, s


def kk_ra(n):
    """Molex KK 254 right-angle header 22-05-30{n}1 (7478): the hole pattern of KiCad's vertical KK 254 (2.54 mm, 1.19 mm drill).
    Molex SDA-7478 rev AA2: holes to body 3.05, body 3.18 deep and 6.35 high, pin tips 6.71 beyond it. Note 7: circuit 1 may not line up
    with circuit 1 of the plug, so every pin is named in silkscreen: wire by the printed names. Pins and plug point to -Y."""
    name = f"Molex_KK-254_22-05-30{n}1_1x{n:02d}_P2.54mm_Horizontal"
    w = (n - 1) * 2.54
    s = f'(footprint "{name}" (version 20240108) (generator "dash_combo_gen") (layer "F.Cu")\n'
    s += f'  (descr "Molex KK 254 right angle, {n} circuits, 22-05-30{n}1; Molex SDA-7478")\n  (attr through_hole)\n'
    s += text("Reference", "REF**", w / 2, 4.4, "F.SilkS") + text("Value", name, w / 2, 6, "F.Fab")
    for i in range(n):
        shape = "roundrect" if i == 0 else "oval"
        rr = " (roundrect_rratio 0.14)" if i == 0 else ""
        s += f'  (pad "{i+1}" thru_hole {shape} (at {i*2.54:.2f} 0) (size 1.74 2.19) (drill 1.19) (layers "*.Cu" "*.Mask"){rr})\n'
        s += rect("F.Fab", i * 2.54 - 0.32, -12.94, i * 2.54 + 0.32, 0, 0.1)
    s += rect("F.Fab", -1.27, -6.23, w + 1.27, -3.05, 0.1)
    s += rect("F.CrtYd", -1.6, -13.2, w + 1.6, 3.2, 0.05)
    s += f'  (fp_line (start -1.27 -6.23) (end {w+1.27:.2f} -6.23) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))\n'
    return name, s + ")\n"


def swpa6045():
    """Sunlord SWPA6045S: recommended land a = 2.8 (gap), b = 1.7 (pad width), c = 5.7 (pad length); body 6.0 x 6.0."""
    name = "L_Sunlord_SWPA6045S"
    cx = 2.8 / 2 + 1.7 / 2
    s = f'(footprint "{name}" (version 20240108) (generator "dash_combo_gen") (layer "F.Cu")\n'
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
    for name, body in (fpc05fb(40), fpc05fb(60), swpa6045(), kk_ra(3), kk_ra(4)):
        with open(os.path.join(OUT, name + ".kicad_mod"), "w") as f:
            f.write(body)
        print("wrote", name)
