"""TCAN-45: dimensioned fit drawing (SVG) of the GNSS and IMU modules on the carrier: top view, side stack, dimensions.
Pure Python, no vendor files: all numbers come from modules.py and the DigiKey data recorded in docs/design-notes.md section 6.
Run from PCB/Datalogger_RevB:  python3 tools/fit_drawing.py     -> fab/Datalogger_RevB_gnss_imu_fit.svg
"""
import os

import modules as M

S = 7.0                                  # px per mm
W, H = 100.0, 125.0 + M.SHIFT_Y
VH = 70.0                                # drawn height: only the top of the board is shown
OX, OY = 40, 60                          # drawing margin
out = []


def px(x, y):
    return OX + x * S, OY + y * S


def line(x1, y1, x2, y2, c="#222", w=1.0, dash=None):
    a, b = px(x1, y1)
    c2, d = px(x2, y2)
    out.append(f'<line x1="{a:.1f}" y1="{b:.1f}" x2="{c2:.1f}" y2="{d:.1f}" stroke="{c}" stroke-width="{w}"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")


def poly(pts, c="#1a6", w=1.5, fill="none"):
    out.append('<polygon points="' + " ".join("%.1f,%.1f" % px(*p) for p in pts) + f'" fill="{fill}" stroke="{c}" stroke-width="{w}"/>')


def text(x, y, t, size=11, anchor="middle", c="#111", rot=0):
    a, b = px(x, y)
    out.append(f'<text x="{a:.1f}" y="{b:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{c}" font-family="sans-serif"'
               + (f' transform="rotate({rot} {a:.1f} {b:.1f})"' if rot else "") + f">{t}</text>")


def circle(x, y, r, c="#222", fill="none", w=1.0):
    a, b = px(x, y)
    out.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="{r * S:.1f}" stroke="{c}" fill="{fill}" stroke-width="{w}"/>')


def dim(x1, y1, x2, y2, label, off=3.0, horizontal=True):
    c = "#b00"
    if horizontal:
        y = y1 - off
        line(x1, y1, x1, y - 0.8, c, 0.6); line(x2, y2, x2, y - 0.8, c, 0.6); line(x1, y, x2, y, c, 0.8)
        text((x1 + x2) / 2, y - 0.6, label, 10, c=c)
    else:
        x = x1 - off
        line(x1, y1, x - 0.8, y1, c, 0.6); line(x2, y2, x - 0.8, y2, c, 0.6); line(x, y1, x, y2, c, 0.8)
        text(x - 0.6, (y1 + y2) / 2, label, 10, c=c, rot=-90)


poly([(0, 0), (W, 0), (W, VH), (0, VH)], "#333", 2)
text(W / 2, -3.0, "Datalogger Rev B + GNSS/IMU band: board 100.0 x %.1f mm (was 100.0 x 125.0), top view, mm" % H, 13)
# Rev B body (rigid move of +SHIFT_Y)
poly([(0, M.SHIFT_Y), (W, M.SHIFT_Y), (W, VH), (0, VH)], "#9ab", 1, "#eef3f7")
text(W / 2, VH - 2, "below: Rev B board unchanged, moved down %.0f mm (to y = %.0f)" % (M.SHIFT_Y, H), 10, c="#456")
# Teensy
poly([(3.6, 46.6 - 1.4), (64.8, 46.6 - 1.4), (64.8, 63.2), (3.6, 63.2)], "#789", 1, "#dde")
text(34, 56, "Teensy 4.1 (sockets)", 10, c="#456")
# GPS
poly([M.gps_xy(*p) for p in M.GPS_OUTLINE], "#1a6", 2, "#e6f6ec")
text(*M.gps_xy(20.3, 20.0), "SparkFun GPS-17285 40.64 x 36.80", 11, c="#164")
for h in M.GPS_HOLES:
    circle(*M.gps_xy(*h), 1.6, "#164", "#fff")
for (x, y) in M.gps_row_a_pads() + M.gps_row_b_pads():
    circle(x, y, 0.6, "#000", "#fc0")
text(*M.gps_xy(12.0, 36.0), "USB-C", 9, c="#164")
text(*M.gps_xy(37.5, 17.0), "SMA", 9, c="#164")
text(M.GPS_OX + 20.3, M.GPS_ROW_B_CY + 4.5, "J8 1x8 (pin 1 PPS)", 9, c="#430")
text(M.GPS_OX + 20.0, 9.5, "J7 1x7 (pin 1 GND, pins run right)", 9, c="#430")
# IMU
poly([M.imu_xy(0, 0), M.imu_xy(25.4, 0), M.imu_xy(25.4, 25.4), M.imu_xy(0, 25.4)], "#c60", 2, "#fdf0e0")
text(*M.imu_xy(12.7, 12.7), "SparkFun SEN-19764", 11, c="#840")
text(*M.imu_xy(12.7, 10.5), "25.4 x 25.4", 11, c="#840")
for h in M.IMU_HOLES:
    circle(*M.imu_xy(*h), 1.5, "#840", "#fff")
for (x, y) in M.imu_row_a_pads() + M.imu_row_b_pads(2):
    circle(x, y, 0.6, "#000", "#fc0")
text(*M.imu_xy(12.7, 3.2), "J9 1x6 (pin 1 right)", 9, c="#430")
text(*M.imu_xy(12.7, 22.0), "J10 1x2 (JP3 1-2 only)", 9, c="#430")
# IMU axes
a, b = M.imu_xy(30.0, 12.0)
line(5.0, 26.5, 1.0, 26.5, "#c00", 2); text(3.0, 25.0, "X fwd", 9, c="#c00")
line(8.0, 9.0, 8.0, 15.0, "#c00", 2); text(8.0, 17.0, "Y left", 9, c="#c00")
# dimensions
gx0, gx1 = M.GPS_OX, M.GPS_OX + 40.64
dim(gx0, 0.3, gx1, 0.3, "40.64", 1.0)
dim(M.IMU_OX, 7.8, M.IMU_OX + 25.4, 7.8, "25.40", 1.2)
dim(M.gps_row_b_pads()[0][0], M.GPS_ROW_B_CY, M.gps_row_b_pads()[-1][0], M.GPS_ROW_B_CY, "8 pads: 7 x 2.54 = 17.78", -3.0)
dim(M.gps_row_a_pads()[0][0], 3.2, M.gps_row_a_pads()[-1][0], 3.2, "7 pads: 6 x 2.54 = 15.24", -3.0)
dim(W - 5, 3.2, W - 5, M.GPS_ROW_B_CY, "34.29", 2.0, False)
dim(M.imu_row_a_pads()[-1][0] - 3, M.imu_row_b_pads(1)[0][1], M.imu_row_a_pads()[-1][0] - 3, M.IMU_ROW_A_CY, "22.86", 0.0, False)
dim(M.gps_xy(*M.GPS_HOLES[2])[0], M.gps_xy(*M.GPS_HOLES[2])[1], M.gps_xy(*M.GPS_HOLES[3])[0], M.gps_xy(*M.GPS_HOLES[3])[1], "35.56", 2.5)
dim(M.imu_xy(*M.IMU_HOLES[2])[0], M.imu_xy(*M.IMU_HOLES[2])[1], M.imu_xy(*M.IMU_HOLES[3])[0], M.imu_xy(*M.IMU_HOLES[3])[1], "20.32", 2.5)
# side stack (to the right)
sx = W + 22
def vbox(z0, z1, c, label, x=0.0, w=14.0):
    a, b = px(sx + x, 60 - z0 * 3.0)
    c2, d = px(sx + x + w, 60 - z1 * 3.0)
    out.append(f'<rect x="{a:.1f}" y="{min(b, d):.1f}" width="{abs(c2 - a):.1f}" height="{abs(d - b):.1f}" fill="{c}" stroke="#222"/>')
    text(sx + x + w / 2, 60 - (z0 + z1) / 2 * 3.0 + 0.5, label, 9)
text(sx + 10, 36, "Side stack, z above carrier top (mm)", 11)
vbox(-1.6, 0, "#b9a", "carrier 1.6", -4, 32)
vbox(0, 8.51, "#444", "female 8.51", 0, 14)
vbox(8.51, 11.01, "#668", "male 2.50", 0, 14)
vbox(11.01, 12.61, "#4a4", "module 1.6", -4, 32)
vbox(0, 11.0, "#ddd", "M3 spacer 11.0 OD 5", 18, 12)
text(sx + 10, 72, "module underside z = 8.51 + 2.50 = 11.01", 10)
text(sx + 10, 74.2, "spacer 11.0: level to within 0.01 mm nominal", 10)
text(sx + 10, 76.4, "male pin 11.39 long: 5.84 mating, 3.05 post", 10)
text(sx + 10, 78.6, "pin tip 1.45 mm above the module top", 10)
text(sx + 10, 80.8, "Teensy/ADC/connectors never under a module", 10)
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{OX + (W + 60) * S:.0f}" height="{OY + VH * S + 30:.0f}" viewBox="0 0 {OX + (W + 60) * S:.0f} {OY + VH * S + 30:.0f}">'
       '<rect width="100%" height="100%" fill="#fff"/>' + "".join(out) + "</svg>")
path = os.path.join(os.path.dirname(__file__), "..", "fab", "Datalogger_RevB_gnss_imu_fit.svg")
open(path, "w").write(svg)
print("wrote", os.path.relpath(path))
