"""Write fab/ASSEMBLY_CHECK.md: for every IC, diode, polarised cap and connector, where pin 1 / the cathode / the plus
sits on the finished board (top view, board outline at the top-left = origin), plus the rotation that goes into the JLC CPL.

Use it in JLC's assembly preview: the preview shows a pin-1 dot / polarity mark on each part; they must match this table.
Run with KiCad's bundled Python from PCB/LCD_Adapter, after tools/fab.py:
  .../Python.framework/Versions/Current/bin/python3 tools/assembly_guide.py
"""
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
import design  # noqa: E402
import fab  # noqa: E402

T = pcbnew.ToMM
KIND = {"U": "IC: pin 1", "Q": "transistor: pin 1 (gate)", "D": "diode: CATHODE (pad 1, the bar side)",
        "C1": "electrolytic: PLUS (pad 1)", "J1": "FPC: pin 1", "J2": "FPC: pin 1"}


def direction(dx, dy, ic):
    h = "left" if dx < 0 else "right"
    v = "top" if dy < 0 else "bottom"           # +y is down on the board
    if ic:
        return f"{v}-{h} corner"
    return h if abs(dx) >= abs(dy) else v


def main():
    b = pcbnew.LoadBoard("LCD_Adapter.kicad_pcb")
    fpof = {p["ref"]: p for p in design.parts}
    lines = ["# Assembly check: compare with JLC's preview before paying", "",
             "JLC's preview draws a pin-1 dot (ICs, connectors) or a polarity mark (diodes, the electrolytic) on each part.",
             "Every row below must match it. If one is wrong, rotate that part in JLC's editor (90/180/270) until it matches.",
             "A reversed **D1** (reverse-polarity diode) or **D2** (TVS) is the costly one: check those two first.", "",
             "Position: board coordinates in mm, origin = top-left corner of the board, +x right, +y down (top view).", "",
             "| Part | Value | LCSC | Position (x, y) | KiCad rot | JLC rot (CPL) | What must match |",
             "|---|---|---|---|---|---|---|"]
    order = sorted([r for r in fpof if r[0] in "UQD" or r in ("C1", "J1", "J2")], key=fab.refkey)
    for ref in order:
        p = fpof[ref]
        f = b.FindFootprintByReference(ref)
        pads = [q for q in f.Pads() if not q.HasHole() or q.GetNumber() != "MP"]
        c = pcbnew.VECTOR2I(sum(q.GetPosition().x for q in pads) // len(pads), sum(q.GetPosition().y for q in pads) // len(pads))
        pin1 = next(q for q in f.Pads() if q.GetNumber() == "1")
        dx, dy = pin1.GetPosition().x - c.x, pin1.GetPosition().y - c.y
        ic = ref[0] == "U"
        kind = KIND.get(ref, KIND.get(ref[0]))
        if ref in ("J1", "J2"):
            where = direction(dx, dy, False)
            extra = f"{kind} at the **{where}** end of the contact row; the cable enters from the board **{'bottom' if ref == 'J1' else 'top'}** edge, contacts down"
        elif ref[0] == "D" or ref == "C1":
            extra = f"{kind} on the **{direction(dx, dy, False)}** side of the part"
        else:
            extra = f"{kind} at the **{direction(dx, dy, ic)}** of the part"
        rot = f.GetOrientationDegrees()
        lines.append(f"| {ref} | {p['value']} | {p['lcsc']} | ({T(f.GetPosition().x):.1f}, {T(f.GetPosition().y):.1f}) | "
                     f"{rot:.0f} | {fab.jlc_rotation(p['fp'], rot):.0f} | {extra} |")
    lines += ["", "Hand-soldered (not in the JLC order, see HAND_SOLDER.csv): J3 (12 V in: pin 1 = +12 V, marked on the board),",
              "JP1, JP2, JP3 (2-pin headers, no polarity).", "",
              "Non-polarised, no check needed: all resistors and ceramic capacitors, L1, L2."]
    with open(os.path.join("fab", "ASSEMBLY_CHECK.md"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
