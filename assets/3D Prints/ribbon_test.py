"""Ribbon test piece for the thin Dash (TCAN-86): does the 8.8 in screen's ribbon reach J102 on the combo board?

  python ribbon_test.py      -> Mockups/ribbon_test.3mf, .stl and .step

Hooks on the back of the bare screen, at the lower corner where the backlight cable comes out (that corner is cut away). Same frame and numbers as dash_thin.py (its header is reused).
"""
from math import isclose
exec(open("dash_thin.py").read().split("# ---- printed parts")[0])

BACKZ = SCREEN_Z + ST                                  # back face of the screen
X0, X1, LEG = 148.0, SX + SW, 189.0                    # the ribbon's own board ends at x 184.5 and needs the 3 mm gap under the piece
RIB = (KX(21.5), KX(55.0), KY(35.75), KY(31.75))       # slot in the board
CX, FACE = KX(38.25), KY(51.9)                         # J102: centre, and the face the ribbon enters

jig = box(X0, X1, 32, 99, TRAY_Z, Z_TOP) + box(LEG, X1, SY, 99, BACKZ, Z_TOP)          # tray + gap + board as one block, and its foot on the screen
jig += box(X0, LEG, 93, 99, BACKZ, TRAY_Z)                                             # second foot, above the ribbon
jig += box(LEG, X1 + 3, SY - 3, SY - 0.1, BACKZ - 4, Z_TOP) + box(X1 + 0.1, X1 + 3, SY - 3, 60, BACKZ - 4, Z_TOP)     # hooks on two edges of the screen
jig += box(LEG, X1 + 3, SY - 3, 60, BACKZ, Z_TOP)                                       # joins the hooks to the foot
jig -= box(RIB[0] - 1, RIB[1] + 1, RIB[2] - 6, RIB[3] + 6, TRAY_Z - 1, FLOOR + B_POST)  # window in the tray
jig -= box(*RIB, FLOOR, Z_TOP + 1)
jig -= box(212, X1 + 4, SY - 4, 22, BACKZ - 5, Z_TOP + 1)                               # the backlight cable leaves here, about 5 mm above the lower edge
pegs = [(CX - 12, FACE - 6.5), (CX + 12, FACE - 6.5)]
for x, y in pegs:
    jig -= cyl(x, y, Z_TOP - 3.5, Z_TOP + 1, 3.3)

con = box(CX - 16.75, CX + 16.75, FACE - 10, FACE, Z_TOP, Z_TOP + 3)                   # J102 stand-in: same width, same face, mouth 2.1 mm deep
con -= box(CX - 15.5, CX + 15.5, FACE - 2.1, FACE + 1, Z_TOP + 0.6, Z_TOP + 1.8)
for x, y in pegs:
    con += cyl(x, y, Z_TOP - 3, Z_TOP, 3.0)

assert isclose(Z_TOP - BACKZ, 9.6) and isclose(RIB[2] - FACE, 16.15)                    # screen to board face; slot to connector (KiCad 51.9 - 35.75)
assert len(jig.solids()) == 1 and len(con.solids()) == 1 and jig.is_valid and con.is_valid
assert (jig & con).volume < 1e-3 if (jig & con) else True
assert not (jig & box(SX, SX + SW, SY, SY + SH, SCREEN_Z, BACKZ)) or (jig & box(SX, SX + SW, SY, SY + SH, SCREEN_Z, BACKZ)).volume < 1e-3
assert (jig & box(79.5, 184.6, 0, 58, BACKZ, TRAY_Z)) is None or (jig & box(79.5, 184.6, 0, 58, BACKZ, TRAY_Z)).volume < 1e-3    # room for the ribbon's own board
a = Rot(180, 0, 0) * jig                                # board face on the bed, no supports
b = Rot(180, 0, 0) * con                                # pegs up; the mouth is only a 2.1 mm overhang
flat = lambda s, x, y: Pos(x - s.bounding_box().min.X, y - s.bounding_box().min.Y, -s.bounding_box().min.Z) * s
a, b = flat(a, 0, 0), flat(b, 0, 0)
b = flat(b, 0, a.bounding_box().size.Y + 5)
out = Compound([a, b])
export_step(Compound([jig, con]), "Mockups/ribbon_test.step")
export_stl(out, "Mockups/ribbon_test.stl")
m = Mesher()
m.add_shape([a, b])
m.write("Mockups/ribbon_test.3mf")
q = out.bounding_box().size
print(f"prints on {q.X:.0f} x {q.Y:.0f} mm, {q.Z:.1f} mm high, {(a.volume + b.volume) / 1000:.0f} cm3 solid")
from sys import argv
if len(argv) > 1:                                       # picture: python ribbon_test.py out.svg
    rib = box(KX(23), KX(53.5), RIB[3] - 0.7, RIB[3] - 0.4, TRAY_Z, Z_TOP + 1.5) + box(KX(23), KX(53.5), FACE - 2, RIB[3] - 0.4, Z_TOP + 1.05, Z_TOP + 1.35)
    screen = box(130, SX + SW, SY, SY + SH, SCREEN_Z, BACKZ)
    e = ExportSVG(margin=4)
    for name, shape, rgb, w in (("screen", screen, (150, 150, 160), 0.3), ("piece", Compound([jig, con]), (20, 20, 20), 0.45), ("ribbon", rib, (220, 120, 0), 0.6)):
        e.add_layer(name, line_color=Color(*[c / 255 for c in rgb]), line_weight=w)
        e.add_shape(shape.project_to_viewport((110, -230, 260), (0, 1, 0), (185, 50, 10))[0], layer=name)
    e.write(argv[1])
