"""THIN Dash box: every board in ONE layer behind the screen, with the real TCAN-86 combo board. Mock-up, not for printing yet.

  python dash_thin.py dtm04-4p.step Dash_Combo.step

Dash_Combo.step: kicad-cli pcb export step --subst-models --no-dnp of PCB/Dash_Combo (branch TCAN-86-dash-combo).
Frame as dash.py: front face z=0, depth +z, x right and y up seen from the BACK. Heights marked EST are not measured.
Board to box: x = 131 + KiCad x, y = 94.05 - KiCad y.
"""
import sys
from build123d import *

W, H, WALL, FRONT, BACK = 229.9, 100.1, 2.4, 2.0, 2.0
SW, SH, ST = 228.9, 96.6, 5.7                       # screen, ET088BA01-GL section 6.1
AA_X, AA_W, AA_TOP, AA_H = 9.81, 209.28, 6.06, 78.48
SX, SY = 0.5, H - 0.3 - SH
SHEET_T = 2.0
SCREEN_Z = FRONT + SHEET_T + 0.3
TRAY_Z, TRAY_T = SCREEN_Z + ST + 3.0, 2.0           # 3 mm for the screen ribbon's own board (EST)
FLOOR = TRAY_Z + TRAY_T
DISCO_POST, RJ45 = 4.0, 13.5                        # EST: solder stubs on the screen side; the Ethernet jack is the tallest part
Z_DISCO = FLOOR + DISCO_POST
DEPTH = Z_DISCO + 1.6 + RJ45 + 0.5                  # inside face of the back
DX, DY = 1.0, (H - 88) / 2                          # Discovery 127 x 88
BX, BY, BW, BH, B_POST = 131.0, (H - 88) / 2, 96.0, 88.0, 3.0
Z_TOP = FLOOR + B_POST + 1.6                        # component side of the combined board
FX, FY, FAN_T, FAN_IN = 195.0, BY + BH - 58.0, 10.0, 1.0   # fan over the low parts, sunk 1 mm into the back plate
KX, KY = lambda x: BX + x, lambda y: BY + BH - y
P = 5.6                                             # corner posts
CORNERS = [(x, y) for x in (0.2, W - 0.2 - P) for y in (0.2, H - 0.2 - P)]
SIDE_Z = DEPTH - 4


def box(x0, x1, y0, y1, z0, z1):
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN,) * 3)


def cyl(x, y, z0, z1, d):
    return Pos(x, y, z0) * Cylinder(d / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def xcyl(x0, x1, y, z, d):
    return Pos(x0, y, z) * Cylinder(d / 2, x1 - x0, rotation=(0, 90, 0), align=(Align.CENTER, Align.CENTER, Align.MIN))


def shell(z0, z1):
    return fillet(box(-WALL, W + WALL, -WALL, H + WALL, z0, z1).edges().filter_by(Axis.Z), 3.0)


# ---- printed parts
body = shell(0, DEPTH) - box(0, W, 0, H, FRONT, DEPTH)
body -= box(SX + AA_X - 0.25, SX + AA_X + AA_W + 0.25, SY + SH - AA_TOP - AA_H - 0.25, SY + SH - AA_TOP + 0.25, -1, FRONT)
for x0, x1 in ((0, 20), (W - 20, W)):
    body += box(x0, x1, 0, SY - 0.2, FRONT, TRAY_Z - 0.5)
SLOTS = [("end", 11.5 + 7 * i) for i in range(11)] + [(e, 12 + 7 * i) for e in ("top", "bottom") for i in range(4)]   # air in at the end far from the fan
for e, a in SLOTS:
    if e == "end":
        body -= box(-WALL - 1, 1, a, a + 4, FLOOR + 1, DEPTH - 6)
    else:
        body -= box(a, a + 4, *((H - 1, H + WALL + 1) if e == "top" else (-WALL - 1, 1)), FLOOR + 1, DEPTH - 6)
for x in (DX + 68, DX + 99):                        # service openings: CN13 and CN14 (x scaled from UM2488 figure 6)
    body -= box(x - 6.5, x + 6.5, -WALL - 1, 1, Z_DISCO - 1.5, Z_DISCO + 7.5)
for x, y in CORNERS:
    body -= xcyl(-WALL - 1 if x < W / 2 else W - 1, 1 if x < W / 2 else W + WALL + 1, y + P / 2, SIDE_Z, 2.8)

tray = box(0.25, W - 0.25, 0.25, H - 0.25, TRAY_Z, FLOOR) - box(79, 186, -1, 5.5, TRAY_Z, FLOOR)
posts = [(DX + a, DY + b, DISCO_POST) for a in (5.08, 121.92) for b in (5.03, 82.97)]
posts += [(KX(a), KY(b), B_POST) for a, b in ((3.5, 3.5), (92.5, 32.5), (3.5, 84.5), (92.5, 84.5))]
for x, y, h in posts:
    tray += cyl(x, y, FLOOR, FLOOR + h, 6.0)
    tray -= cyl(x, y, FLOOR - 1, FLOOR + h, 2.5)
RIB = (KX(21.5), KX(55.0), KY(35.75), KY(31.75))     # slot in the board for the screen's ribbon (tail 30.5 wide, 32.1 at its ears)
tray -= box(RIB[0] - 1, RIB[1] + 1, RIB[2] - 6, RIB[3] + 6, TRAY_Z, FLOOR)
TRAY_IN, TRAY_OUT = (0.25, 5.0, 16, 84), (126.5, 132.5, 12, 54)       # second air path: behind the screen, up between the two boards
for x0, x1, y0, y1 in (TRAY_IN, TRAY_OUT):
    tray -= box(x0 - 1 if x0 < 1 else x0, x1, y0, y1, TRAY_Z, FLOOR)
for x, y in CORNERS:
    tray -= cyl(x + P / 2, y + P / 2, TRAY_Z, FLOOR, 2.8)

back = shell(DEPTH, DEPTH + BACK)
for x, y in CORNERS:
    back += box(x, x + P, y, y + P, FLOOR, DEPTH)
    back -= cyl(x + P / 2, y + P / 2, FLOOR, FLOOR + 10, 2.1)
    back -= xcyl(x if x < W / 2 else x + 1.2, x + P - 1.2 if x < W / 2 else x + P, y + P / 2, SIDE_Z, 2.1)
back -= box(FX - 30.3, FX + 30.3, FY - 30.3, FY + 30.3, DEPTH, DEPTH + FAN_IN)
air = cyl(FX, FY, DEPTH, DEPTH + BACK, 56) - cyl(FX, FY, DEPTH, DEPTH + BACK, 20)
air -= box(FX - 1, FX + 1, FY - 30, FY + 30, DEPTH, DEPTH + BACK) + box(FX - 30, FX + 30, FY - 1, FY + 1, DEPTH, DEPTH + BACK)
back -= air
for x in (FX - 25, FX + 25):
    for y in (FY - 25, FY + 25):
        back -= cyl(x, y, DEPTH, DEPTH + BACK, 4.5)

SEAT = -4.5


def cradle(half, length):                           # grips the narrow wire end of a DTM04, as in dash.py; the slot is for a zip tie
    c = box(-2, length, SEAT, 0, -half - 2.5, half + 2.5)
    for z0, z1 in ((-half - 2.5, -half), (half, half + 2.5)):
        c += box(-2, length, SEAT - 8, SEAT, z0, z1)
    c += box(-2, -0.2, SEAT - 2.6, SEAT, -half, half)
    return c - box(length / 2 - 2.75, length / 2 + 2.75, -2.0, 0, -20, 20)


# 4-pin (12 V, CAN) on the RIGHT end next to the combined board
ZC = DEPTH / 2 + 2
lay = lambda s: Pos(W + WALL, 80, ZC) * Rot(0, 0, -90) * Rot(180, 0, 0) * s
body += lay(cradle(7.87, 21.16))
body -= box(W - 1, W + WALL + 1, 82, 91, FLOOR + 1, DEPTH - 7)          # cable window: close it with a grommet or foam, it is next to the fan
plane = Plane(origin=(40.26, SEAT - 9.12, 0), x_dir=(0, 0, 1), z_dir=(1, 0, 0))
plug = lay(import_step(sys.argv[1]).moved(plane.location))

# 3-pin (RPM, speed, ground) on the TOP wall beside J6, mouth to the left. No CAD model: stand-in from TE drawing DTM04-3P rev A
# (41.15 long, 20.73 wide, 16.21 tall, all +-0.64). The narrow end has no printed size: 16.4 x 18.9 is SCALED from the drawing (EST).
lay3 = lambda s: Pos(170, H + WALL, ZC) * Rot(0, 0, 180) * s
body += lay3(cradle(8.5, 18.6))
body -= box(173, 183, H - 1, H + WALL + 1, FLOOR + 1, DEPTH - 7)         # cable window above J6: close it with a grommet or foam too
B3 = SEAT - 0.65                                    # a rib under the plug keeps its flat side 0.65 off the seat
plug3 = box(0, 18.9, B3 - 10.9, B3, -8.2, 8.2) + box(18.9, 39.0, B3 - 13.35, B3, -10.37, 10.37) + box(26.6, 41.15, B3 - 16.21, B3 - 13.35, -6.35, 6.35)
plug3 = lay3(plug3)

# ---- real board, and stand-ins for everything without a CAD model
pcb = Pos(BX, BY + BH, FLOOR + B_POST) * import_step(sys.argv[2])
bb = pcb.bounding_box()
assert abs(bb.min.X - BX) < 1.6 and abs(bb.max.X - BX - BW) < 1.6 and FLOOR + 0.4 < bb.min.Z < Z_TOP and bb.max.Z < DEPTH - 0.5, bb   # origin = board corner, pin ends clear the tray
Z_FLEX = Z_DISCO - 0.7                              # flex on the U33 pads, on the screen side of the Discovery
U33, YF = (66.0, 50.15), KY(27.05)                  # as PCB/Dash_Combo/tools/gen_flex.py
flex = box(U33[0] - 17, U33[0] + 17, U33[1] - 1.7, YF + 10.25, Z_FLEX - 0.3, Z_FLEX)
flex += box(U33[0] - 17, BX - 2.8, YF - 10.25, YF + 10.25, Z_FLEX - 0.3, Z_FLEX)
Z_J = Z_TOP + 1.2                                   # contact height of the ribbon connectors (EST)
ramp = [(BX - 2.8, Z_FLEX - 0.3), (BX - 0.4, Z_TOP + 0.1), (KX(4.4), Z_J), (KX(4.4), Z_J + 0.3), (BX - 0.4, Z_TOP + 0.45), (BX - 2.8, Z_FLEX)]   # climbs in the gap between the boards
flex += Solid.extrude(Face(Wire.make_polygon([Vector(x, YF - 10.25, z) for x, z in ramp])), Vector(0, 20.5, 0))
kk = lambda x0, x1: box(KX(x0), KX(x1), KY(23.0), KY(9.3), Z_TOP, Z_TOP + 7.5) + box(KX(x0), KX(x1), KY(9.3), KY(-2.0), Z_TOP + 0.2, Z_TOP + 7.3)
FAN_Z = DEPTH + FAN_IN - FAN_T
rx0, rx1 = RIB[0] + 1.5, RIB[1] - 1.5
ribbon = box(rx0, rx1, 20, RIB[3] - 0.4, TRAY_Z - 1.5, TRAY_Z - 1.2)                      # folded back behind the screen
ribbon += box(rx0, rx1, RIB[3] - 0.7, RIB[3] - 0.4, TRAY_Z - 1.5, Z_TOP + 1.6)            # up through the tray and the board
ribbon += box(rx0, rx1, KY(51.5), RIB[3] - 0.4, Z_TOP + 1.3, Z_TOP + 1.6)                 # and down the board into J102
blocks = {
    "anti-glare sheet": (box(SX, SX + SW, SY, SY + SH, FRONT, FRONT + SHEET_T), (0.5, 0.7, 0.8)),
    "8.8in screen": (box(SX, SX + SW, SY, SY + SH, SCREEN_Z, SCREEN_Z + ST), (0.03, 0.03, 0.06)),
    "STM32 Discovery": (box(DX, DX + 127, DY, DY + 88, Z_DISCO, Z_DISCO + 1.6), (0.1, 0.2, 0.55)),
    "Arduino sockets + wire pins (EST)": (box(DX + 36, DX + 111, DY + 11, DY + 16, Z_DISCO + 1.6, Z_DISCO + 13.6), (0.1, 0.1, 0.1)),
    "Ethernet jack (EST)": (box(DX + 93, DX + 110, DY + 71, DY + 92.3, Z_DISCO + 1.6, Z_DISCO + 1.6 + RJ45), (0.7, 0.7, 0.72)),
    "J2 Micro-Fit + plug (EST)": (box(KX(13.9), KX(42.3), KY(26.0), KY(12.8), Z_TOP, Z_TOP + 9.6) + box(KX(15.5), KX(40.7), KY(12.8), KY(-1.0), Z_TOP + 0.4, Z_TOP + 9.4), (0.12, 0.12, 0.12)),
    "J6 RPM/speed KK + plug (EST)": (kk(43.4, 51.0), (0.9, 0.9, 0.85)),
    "J7 fan KK + plug (EST)": (kk(51.9, 62.0), (0.9, 0.9, 0.85)),
    "J1 12V/CAN KK + plug (EST)": (kk(63.0, 73.1), (0.95, 0.75, 0.4)),
    "J101 flex connector (EST)": (box(KX(4.5), KX(10.4), KY(38.9), KY(15.2), Z_TOP, Z_TOP + 2.0), (0.85, 0.8, 0.65)),
    "J102 screen connector (EST)": (box(KX(21.4), KX(55.1), KY(57.8), KY(52.0), Z_TOP, Z_TOP + 2.0), (0.85, 0.8, 0.65)),
    "coils (EST)": (Compound([box(KX(x - 3), KX(x + 3), KY(y + 3), KY(y - 3), Z_TOP, Z_TOP + 4.5) for x, y in ((70.05, 43.1), (88.35, 66.0), (81.0, 42.4), (52.4, 79.0))]), (0.2, 0.2, 0.22)),
    "fan 60x60x10": (box(FX - 30, FX + 30, FY - 30, FY + 30, FAN_Z, FAN_Z + FAN_T) - cyl(FX, FY, FAN_Z, FAN_Z + FAN_T, 56)
                     + cyl(FX, FY, FAN_Z, FAN_Z + FAN_T, 32), (0.1, 0.1, 0.1)),
    "L-shaped screen flex": (flex, (0.85, 0.6, 0.1)),
    "screen ribbon": (ribbon, (0.8, 0.5, 0.15)),
}


def overlap(a, b):
    common = a & b
    return 0.0 if common is None else sum(s.volume for s in common.solids())


everything = {"body": body, "tray": tray, "back": back, "Deutsch": plug, "3-pin Deutsch (EST)": plug3, "combo board": pcb, **{k: v[0] for k, v in blocks.items()}}
for n in ("body", "tray", "back"):
    assert everything[n].is_valid and len(everything[n].solids()) == 1, f"{n} is not one valid solid"
names = list(everything)
hits = [(a, b, round(v, 1)) for i, a in enumerate(names) for b in names[i + 1:] if (v := overlap(everything[a], everything[b])) > 0.5]
assert not hits, hits

# ---- airflow ESTIMATE (areas from this model; fan curve and loss factors are typical values, not a datasheet or a simulation)
AIR, G = 1.10, 1008.0                               # kg/m3 near 50 C, J/kgK
gap = FAN_Z - Z_TOP                                 # board to fan; the tallest part under it leaves gap - 4.6
face = 3.1416 / 4 * (56 ** 2 - 32 ** 2)
area = {"left slots": len(SLOTS) * 4 * (DEPTH - 6 - FLOOR - 1), "over the Discovery": 60 * (DEPTH - Z_DISCO - 1.6) * 0.75, "ring under the fan": 3.1416 * 56 * gap * 0.75,
        "fan face": face, "back grille": sum(f.area for f in (air & box(0, W, 0, H, DEPTH + FAN_IN, DEPTH + BACK)).faces().filter_by(Axis.Z)) / 2}
behind = 1 / sum(1 / a ** 2 for a in ((TRAY_IN[1] - 0.25) * (TRAY_IN[3] - TRAY_IN[2]), 3.0 * 88 * 0.7, (131 - 128) * (TRAY_OUT[3] - TRAY_OUT[2]))) ** 0.5
loss = 1.5 * sum(1 / (a * 1e-6) ** 2 for a in area.values())        # each opening costs 1.5 velocity heads
q = lambda pmax, qmax: next(x / 1e6 for x in range(1, 100000) if pmax * (1 - x / 1e6 / qmax) <= AIR / 2 * loss * (x / 1e6) ** 2)
HEAT = 13.0                                         # W, upper EST: Discovery 3.6 with its supply, screen and backlight 8.3, fan 1.1
flow = q(20.0, 15 / 2118.9)                         # weak 60x10 fan: 20 Pa shut off, 15 CFM free air
print("open areas mm2:", {k: round(v) for k, v in area.items()}, f"| second path behind the screen {behind:.0f}")
print(f"airflow ESTIMATE {flow * 2118.9:.1f} CFM -> air leaves {HEAT / (AIR * flow * G):.0f} C warmer than it came in ({HEAT:.0f} W); gap under the fan {gap:.1f} mm")
assert area["left slots"] > 0.9 * area["ring under the fan"], "the intake must not be the bottleneck"
assert HEAT / (AIR * flow * G) < 10, "more than 10 C air rise"
print(f"fit check OK. box {W + 2 * WALL:.1f} x {H + 2 * WALL:.1f} x {DEPTH + BACK:.1f} mm")


def tag(shape, label, rgb):
    s = Compound(shape.solids())
    s.label, s.color = label, Color(*rgb)
    return s


pcb.label = "TCAN-86 combo board"
kids = [tag(body, "body", (0.2, 0.2, 0.22)), tag(tray, "tray", (0.35, 0.35, 0.4)), tag(back, "back", (0.28, 0.28, 0.32)),
        tag(plug, "DTM04-4P", (0.6, 0.6, 0.62)),
        tag(plug3, "DTM04-3P RPM/speed (EST)", (0.6, 0.6, 0.62)), pcb] + [tag(s, n, rgb) for n, (s, rgb) in blocks.items()]
asm = Compound(label="dash THIN", children=kids)
b = asm.bounding_box().size
print(f"with both Deutsch plugs: {b.X:.1f} x {b.Y:.1f} x {b.Z:.1f} mm")
export_step(asm, "Mockups/dash_thin.step")
