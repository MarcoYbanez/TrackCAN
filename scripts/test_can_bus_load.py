#!/usr/bin/env python3
"""Tests for can_bus_load.py (TCAN-50): the frame-length model against hand-computed lengths, the DBC reader, and the budgets.

    python3 -I scripts/test_can_bus_load.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import can_bus_load as b  # noqa: E402

results = []


def check(name, cond):
    results.append(cond)
    print(("ok    " if cond else "FAIL  ") + name)


# Hand-computed: 47 + 8n + floor((34 + 8n - 1) / 4)
check("frame bits n=0 is 55", b.frame_bits(0) == 47 + 0 + 8)  # 33 // 4 = 8
check("frame bits n=1 is 65", b.frame_bits(1) == 47 + 8 + 10)  # 41 // 4 = 10
check("frame bits n=2 is 75", b.frame_bits(2) == 47 + 16 + 12)  # 49 // 4 = 12
check("frame bits n=6 is 115", b.frame_bits(6) == 47 + 48 + 20)  # 81 // 4 = 20
check("frame bits n=8 is 135 (TCAN-32 figure, 270 us)", b.frame_bits(8) == 135 and b.frame_bits(8) * 2 == 270)

# One 8-byte frame at 100 Hz is 13500 bit/s = 2.7 % of 500 kbit/s
fps, bps, frac = b.load([(100, 8)])
check("load of 100 Hz x 8 bytes is 13500 bit/s = 2.7 %", fps == 100 and bps == 13500 and abs(frac - 0.027) < 1e-9)

msgs = b.read_dbc()
check("DBC reader finds the existing 0x100 Dash_Engine, 4 bytes, 20 ms", msgs[0x100] == ("Dash_Engine", 4, 20))
check("DBC reader finds the new 0x520 ImuAccel, 8 bytes, 10 ms", msgs[0x520] == ("DataLogger_ImuAccel", 8, 10))
check("every GPS/IMU message is 8 bytes (classic CAN limit)", all(msgs[i][1] == 8 for i in msgs if i in b.GPSIMU_IDS))
check("every GPS/IMU ID is inside 0x500-0x5FF and none is 0x7F0 or 0x7FF", all(0x500 <= i <= 0x5FF for i in msgs if i in b.GPSIMU_IDS) and 0x7F0 not in msgs and 0x7FF not in msgs)

s = b.scenario(msgs)
# New maximum, by hand: GNSS 5 frames x 20 Hz = 100, IMU 2 x 200 = 400, attitude 20, anchor 20, sync 2, status 2 = 544 frames/s x 135 bits
check("new maximum is 544 frames/s", round(s["new_max"][0]) == 544)
check("new maximum is 73440 bit/s = 14.688 %", round(s["new_max"][1]) == 73440 and abs(s["new_max"][2] - 0.14688) < 1e-6)
# Nominal: GNSS 5 x 10 = 50, IMU 2 x 100 = 200, attitude 20 (50 ms), anchor 10, sync 2, status 2 = 284
check("new nominal is 284 frames/s", round(s["new_nominal"][0]) == 284)
check("planned other traffic is 675 frames/s x 135 bits = 18.225 %", round(s["planned_other"][0]) == 675 and abs(s["planned_other"][2] - 0.18225) < 1e-9)
check("total stays inside both budgets", s["total"][2] <= b.BUDGET_TOTAL and s["new_max"][2] <= b.BUDGET_GPSIMU)

# The budget check must be able to fail: a schema at 10x the IMU rate must trip it
b.MAX_HZ[0x520] = b.MAX_HZ[0x521] = 2000
s2 = b.scenario(msgs)
check("a 10x IMU rate breaks the GPS/IMU budget", s2["new_max"][2] > b.BUDGET_GPSIMU)

print(f"{sum(results)}/{len(results)} as expected")
sys.exit(0 if all(results) else 1)
