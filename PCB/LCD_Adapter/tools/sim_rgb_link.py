"""Signal-integrity simulation of one RGB/clock line: STM32 driver -> Discovery trace -> flex -> adapter trace -> U1 input.

Lossless transmission-line segments (Bergeron / wave-scattering, dt = 10 ps), a Thevenin driver (Rs + linear ramp),
capacitive receiver (trapezoidal). Reports, at the receiver, the overshoot, undershoot, and whether a rising edge
rings back into the input's undefined zone (VIL..VIH) after first crossing VIH -- that is what double-clocks the
serializer's CLKIN or corrupts a data bit.

Assumptions (all estimates, not measured; the sweep brackets them):
  Rs      STM32H745 output impedance, very-high-speed pin: VOH/VOL spec implies <= 50 ohm; 20..50 swept [S4 DC table]
  tr      driver 10-90 % rise time 1..2 ns
  Z0 flex flat 0.25 mm conductors on 0.5 mm pitch, 25 um PI, no plane: 90..140 ohm, 5.5 ps/mm
  Discovery trace 40 mm microstrip 60 ohm (ST matches LCD nets), 6.1 ps/mm
  adapter trace   18..42 mm (audit_pcb.py), 0.2 mm over the L2 plane = about 67 ohm (design-notes 11), 6.1 ps/mm
  receiver C      U1 input 2 pF [S5 7.5] + pad/via 2 pF
Limits used: VIH = IOVCC/2 + 0.5 = 2.15 V, VIL = 1.15 V (IOVCC = 3.3 V) [S5 7.3]; abs max = IOVCC + 0.5 = 3.8 V [S5 7.1].
Run: python3 tools/sim_rgb_link.py
"""
import itertools

DT = 10e-12
VH = 3.3
VIH, VIL, ABSMAX = 2.15, 1.15, 3.8


def simulate(rs, tr, segs, cload, vdd=VH, tend=30e-9, rc=None):
    """segs = [(Z, delay_s), ...] from the driver to the receiver. Returns receiver voltage waveform (list)."""
    n = len(segs)
    steps = int(tend / DT)
    Z = [s[0] for s in segs]
    D = [max(1, round(s[1] / DT)) for s in segs]
    # delay lines: fwd[k] holds waves travelling toward the receiver in segment k; bwd[k] toward the driver
    fwd = [[0.0] * D[k] for k in range(n)]
    bwd = [[0.0] * D[k] for k in range(n)]
    g_c = 2 * cload / DT
    v_prev = i_prev = 0.0
    out = []
    # optional series-RC termination to ground at the receiver (R11/C21 on LCD_CLK): rc = (R ohm, C farad)
    gb = ib_hist = vc_prev = i2_prev = 0.0
    if rc:
        r2, c2 = rc
        g2 = 2 * c2 / DT
    for t in range(steps):
        time = t * DT
        vs = vdd * min(1.0, time / (tr / 0.8)) if time >= 1e-9 else 0.0      # 10-90 % = 0.8 of the full ramp
        if time >= 1e-9:
            vs = vdd * min(1.0, (time - 1e-9) / (tr / 0.8))
        # arrivals (oldest sample of each delay line)
        f_arr = [fwd[k][0] for k in range(n)]          # arrives at the right end of segment k
        b_arr = [bwd[k][0] for k in range(n)]          # arrives at the left end of segment k
        new_f = [0.0] * n
        new_b = [0.0] * n
        # source end
        gs = (rs - Z[0]) / (rs + Z[0])
        new_f[0] = vs * Z[0] / (rs + Z[0]) + gs * b_arr[0]
        # junctions
        for k in range(n - 1):
            z1, z2 = Z[k], Z[k + 1]
            tau12, tau21 = 2 * z2 / (z1 + z2), 2 * z1 / (z1 + z2)
            r12 = (z2 - z1) / (z1 + z2)
            new_f[k + 1] = tau12 * f_arr[k] - r12 * b_arr[k + 1]
            new_b[k] = tau21 * b_arr[k + 1] + r12 * f_arr[k]
        # load (capacitor) at the right end of the last segment
        f = f_arr[n - 1]
        zl = Z[n - 1]
        if rc:
            gb = g2 / (1 + g2 * r2)
            ib_hist = (g2 * vc_prev + i2_prev) / (1 + g2 * r2)
        v = (2 * f / zl + g_c * v_prev + i_prev + ib_hist) / (1 / zl + g_c + gb)
        i_prev = g_c * (v - v_prev) - i_prev
        v_prev = v
        if rc:
            i2 = gb * v - ib_hist
            vc_prev = v - r2 * i2
            i2_prev = i2
        new_b[n - 1] = v - f
        out.append(v)
        for k in range(n):
            fwd[k].pop(0)
            fwd[k].append(new_f[k])
            bwd[k].pop(0)
            bwd[k].append(new_b[k])
    return out


VTH = 1.65            # nominal threshold IOVCC/2; the guaranteed window is +-0.5 V around it [S5 7.3]
LAUNCH = 1e-9         # the simulated edge starts at 1 ns


def metrics(w, vdd=VH):
    """overshoot above VDD; number of crossings of VTH+-0.1 V after the first rise (clock: must be 0 extra);
    time from launch until the waveform is last below VIH and stays above it (data: must be << 12 ns)."""
    over = max(0.0, max(w) - vdd)
    hi, lo = VTH + 0.1, VTH - 0.1
    state, cross = None, 0
    for x in w:
        if x > hi and state != "hi":
            cross += 1 if state is not None else 0
            state = "hi"
        elif x < lo and state != "lo":
            cross += 1 if state is not None else 0
            state = "lo"
    extra = max(0, cross - 1)                       # transitions beyond the single intended rising edge
    last_below = max((i for i, x in enumerate(w) if x < VIH), default=0)
    settle = max(0.0, last_below * DT - LAUNCH)
    return over, extra, settle


def main():
    rows = []
    for L_flex, rs, tr, zf, lb in itertools.product((50, 80, 83, 100, 150), (20, 35, 50), (1e-9, 2e-9), (90, 140), (18, 42)):
        segs = [(60, 40 * 6.1e-12), (zf, L_flex * 5.5e-12), (67, lb * 6.1e-12)]
        w = simulate(rs, tr, segs, 4e-12)
        over, extra, settle = metrics(w)
        rows.append((L_flex, rs, tr * 1e9, zf, lb, over, extra, settle))
    print("Worst case per flex length over: Rs 20-50 ohm, tr 1-2 ns, flex Z0 90-140 ohm, adapter trace 18-42 mm")
    print("  flex   overshoot   false clock edges   data settle time   (budget: 0 false edges; settle + 2 ns setup < 12.3 ns)")
    for L in (50, 80, 83, 100, 150):
        sub = [r for r in rows if r[0] == L]
        o, e, st = max(r[5] for r in sub), max(r[6] for r in sub), max(r[7] for r in sub)
        ok = e == 0 and st * 1e9 + 2.0 < 12.3
        print(f"  {L:3d} mm   {o:4.2f} V        {e}                 {st * 1e9:5.2f} ns          {'OK' if ok else 'FAIL'}")
    # does populating R11/C21 (100 ohm + 22 pF to GND at U1's CLKIN) rescue the 150 mm case?
    print("LCD_CLK with R11/C21 populated (100 ohm + 22 pF):")
    for L in (100, 150):
        worst_e = worst_s = 0
        for rs, tr, zf, lb in itertools.product((20, 35, 50), (1e-9, 2e-9), (90, 140), (18, 42)):
            segs = [(60, 40 * 6.1e-12), (zf, L * 5.5e-12), (67, lb * 6.1e-12)]
            o, e, st = metrics(simulate(rs, tr, segs, 4e-12, rc=(100, 22e-12)))
            worst_e, worst_s = max(worst_e, e), max(worst_s, st)
        print(f"  {L:3d} mm: false edges {worst_e}, settle {worst_s * 1e9:.2f} ns")
    return rows


if __name__ == "__main__":
    main()
