"""After route.py: bring router neck-downs below 0.15 mm up to 0.15 mm (JLCPCB 2-layer minimum is 0.127 mm).
DRC afterwards proves the wider stubs still keep their clearance. Run with KiCad's python."""
import sys
import pcbnew

PCB = sys.argv[1] if len(sys.argv) > 1 else "Datalogger_RevB.kicad_pcb"
b = pcbnew.LoadBoard(PCB)
n = 0
for t in b.GetTracks():
    if t.GetClass() == "PCB_TRACK" and t.GetWidth() < pcbnew.FromMM(0.15):
        t.SetWidth(pcbnew.FromMM(0.15))
        n += 1
b.Save(PCB)
print("widened", n, "neck-down segments to 0.15 mm")
