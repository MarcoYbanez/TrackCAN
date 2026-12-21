"""TCAN-45: geometry of the two plug-in modules, read from the SparkFun Eagle .brd files (kept local-only, NOT in the repo).

Module coordinates are the Eagle board coordinates: mm, origin at the lower-left corner of the module, top view, y UP.
Carrier position of a module point (mx, my) with the module origin at carrier (ox, oy_bottom_edge): X = ox + mx, Y = oy - my
(carrier y points down; the module is placed unrotated, so module-up = carrier-up).
Every number carries its source: [brd] read from the Eagle board file in this session (pads, outline, holes).
"""

# ---- SparkFun GPS-17285 (NEO-M9N, SMA): "SparkFun GPS NEO_M9N_SMA.brd" [brd]
GPS_W, GPS_H = 40.64, 36.8046                      # outline wires on layer 20
GPS_OUTLINE = [(0, 0), (0, 36.8046), (40.64, 36.8046), (40.6146, 29.1846), (33.4264, 29.1846),   # SMA edge cut-out on the right edge
               (33.4264, 22.098), (40.6146, 22.098), (40.64, 0), (0, 0)]
GPS_HOLES = [(2.54, 2.54), (38.1, 2.54), (2.54, 34.2646), (38.1, 34.2646)]                      # STAND-OFF package, drill 3.302
GPS_HOLE_DRILL = 3.302
# J1 (7 pads, y = 35.56, pin 1 at x = 19.05 rising by 2.54): net names from the Eagle board [brd]
GPS_ROW_A_Y, GPS_ROW_A_X1 = 35.56, 19.05
GPS_ROW_A = ["GND", "5V", "3.3V", "SDA/!CS", "RXI/SDI", "TXO/SDO", "SCL/SCK"]
# bottom row (y = 1.27): JP15 (pin 1 at 21.59, falling) = INT, !SAFE, !RESET, PPS and J5 (pin 1 at 24.13, rising) = GND, 3V3, SDA/!CS, SCL/SCK.
# One contiguous 1x8 row, listed here by rising x (13.97 ... 31.75) = carrier J8 pins 1-8 [brd]
GPS_ROW_B_Y, GPS_ROW_B_X1 = 1.27, 13.97
GPS_ROW_B = ["PPS", "!RESET", "!SAFE", "INT", "GND", "3.3V", "SDA/!CS", "SCL/SCK"]
PAD_DRILL, PAD_DIA = 1.016, 1.8796

# ---- SparkFun SEN-19764 (ISM330DHCX): "SparkFun_6DoF_ISM330DHCX.brd" [brd]
IMU_W = IMU_H = 25.4
IMU_HOLES = [(2.54, 2.54), (22.86, 2.54), (2.54, 22.86), (22.86, 22.86)]                         # STAND-OFF-TIGHT, drill 3.048
IMU_HOLE_DRILL = 3.048
# JP1 (6 pads, y = 1.27): pin 1 at x = 19.05, FALLING by 2.54 (copper net names; the silkscreen text of pins 1 and 2 is swapped, see notes)
IMU_ROW_A_Y, IMU_ROW_A_X1, IMU_ROW_A_DX = 1.27, 19.05, -2.54
IMU_ROW_A = ["POCI/SA0", "CS", "SCL/SCK", "SDA/PICO", "3.3V", "GND"]
# JP3 (6 pads, y = 24.13): pin 1 at x = 6.35, RISING by 2.54
IMU_ROW_B_Y, IMU_ROW_B_X1, IMU_ROW_B_DX = 24.13, 6.35, 2.54
IMU_ROW_B = ["INT2", "INT1", "OCS_AUX", "SCX", "SDX/PICO_AUX", "SDO_AUX"]

# ---- carrier placement (carrier mm, y down, AFTER the +SHIFT_Y move of the Rev B board)
SHIFT_Y = 38.0                                   # Rev B parts move down by this; the new module band is above them
GPS_OX, GPS_ROW_B_CY = 52.0, 37.49               # module left edge X; carrier Y of the 8-pad row
IMU_OX, IMU_ROW_A_CY = 10.0, 33.0                # module left edge X; carrier Y of the JP1 row (the lower row)


def gps_xy(mx, my):
    return GPS_OX + mx, GPS_ROW_B_CY + GPS_ROW_B_Y - my


def imu_xy(mx, my):
    return IMU_OX + mx, IMU_ROW_A_CY + IMU_ROW_A_Y - my


def gps_row_a_pads():
    return [gps_xy(GPS_ROW_A_X1 + 2.54 * i, GPS_ROW_A_Y) for i in range(7)]


def gps_row_b_pads():
    return [gps_xy(GPS_ROW_B_X1 + 2.54 * i, GPS_ROW_B_Y) for i in range(8)]


def imu_row_a_pads():
    return [imu_xy(IMU_ROW_A_X1 + IMU_ROW_A_DX * i, IMU_ROW_A_Y) for i in range(6)]


def imu_row_b_pads(n=6):
    return [imu_xy(IMU_ROW_B_X1 + IMU_ROW_B_DX * i, IMU_ROW_B_Y) for i in range(n)]
