"""Power-up / power-down timing of the panel supply against the ET088BA01-GL limits (panel datasheet p14, all values are
the "reference" values in parentheses), swept over component tolerance and the panel's UNKNOWN internal capacitance.

Circuit: U4 TPS22918 (CT sets the rise, QOD + REXT sets the fall), U1 SHTDN = LCD_VDD through R107 = 10k / C111 = 220 nF
with U1's internal 100 k pull-down (IOVCC = 3.3 V, VIH = 2.15 V, VIL = 1.15 V).
Sources: TPS22918 SLVSD76C eq. 3 (SR = 0.55 CT + 30 us/V, 10-90 %), RPD 24 ohm (25 C) / 30 ohm (105 C), QOD fall = RC;
SN65LVDS93A VIH/VIL.
Run: python3 tools/sim_power_sequence.py
"""
import itertools
import math

VOUT = 3.3
# panel limits, ms (S1 p14)
T1 = (0.5, 20.0)        # VDD rise 10-90 %
T9 = (0.5, 30.0)        # VDD fall 90-10 %
T4_MAX = 50.0           # VDD to DATA


def rise_ms(ct_pf, model_err):
    sr = 0.55 * ct_pf + 30.0                       # us per volt, 10..90 %
    return VOUT * sr * model_err / 1000.0


def fall_ms(rext, rpd, c_uf):
    return math.log(9) * (rext + rpd) * c_uf * 1e-6 * 1000.0      # 90 -> 10 % of an RC decay, ms


def shtdn_delay_ms(c_nf, r_k=10.0):
    r = r_k * 1e3 * 100e3 / (r_k * 1e3 + 100e3)    # R7 || internal pull-down seen by C11
    vfin = VOUT * 100e3 / (r_k * 1e3 + 100e3)
    return -r * c_nf * 1e-9 * math.log(1 - 2.15 / vfin) * 1000.0   # time to reach VIH (VDD assumed already up)


def main():
    print("RISE (U4 CT = 1.5 nF X7R +-25 % with temperature/bias, equation error +-20 %):")
    lo = min(rise_ms(1500 * 0.75, 0.8), rise_ms(1500 * 1.25, 0.8))
    hi = max(rise_ms(1500 * 0.75, 1.2), rise_ms(1500 * 1.25, 1.2))
    print(f"  T1 = {lo:.2f} .. {hi:.2f} ms   limit {T1[0]} .. {T1[1]} ms   {'OK' if T1[0] < lo and hi < T1[1] else 'FAIL'}")

    print("SHTDN follows VDD (R7 10k, C11 220 nF +-25 %): extra delay to LVDS start")
    d = [shtdn_delay_ms(220 * k) for k in (0.75, 1.25)]
    print(f"  +{min(d):.2f} .. {max(d):.2f} ms after VDD is up; VDD-to-DATA total <= {hi + max(d):.1f} ms vs T4 max {T4_MAX} ms   "
          f"{'OK' if hi + max(d) < T4_MAX else 'FAIL'}")

    print("FALL T9 (90-10 %) versus the panel's unknown internal capacitance (board C 14..21 uF; RPD 24..30 ohm):")
    print("  REXT   panel C window that meets 0.5..30 ms (T9)")
    for rext in (100, 47, 22):
        ok = []
        for c_panel in range(0, 401, 1):
            good = True
            for rpd, c_board in itertools.product((24, 30), (14, 21)):
                t = fall_ms(rext * 1.01, rpd, c_board + c_panel)
                if not (T9[0] < t < T9[1]):
                    good = False
            if good:
                ok.append(c_panel)
        print(f"  {rext:3d} ohm   0 .. {max(ok) if ok else '-'} uF  (min case: {fall_ms(rext * 0.99, 24, 14):.2f} ms)")
    print("  A 232 mA, 3.3 V panel typically carries 10-47 uF of input capacitance [estimate]; REXT = 47 ohm tolerates")
    print("  about twice the capacitance of 100 ohm and still stays above the 0.5 ms minimum.")

    print("POWER-DOWN ORDER (firmware: STBYB low, 40 ms, then PG2 low):")
    t_fall = fall_ms(47, 27, 17 + 47)
    t_data_off = 40.0 + 0.45 * t_fall                # SHTDN drops below VIL about when VDD is ~45 % down
    print(f"  data stops about {t_data_off:.1f} ms after STBYB low; panel wants 33..50 ms (T8)   "
          f"{'OK' if 33 < t_data_off < 50 else 'FAIL'}")


if __name__ == "__main__":
    main()
