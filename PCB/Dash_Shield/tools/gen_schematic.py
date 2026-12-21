"""Build the KiCad schematic (root + 4 sheets) and the project symbol library from tools/design.py.

Connections are made with net labels placed on pin ends (global labels for nets that cross sheets), so the netlist is
exactly design.py. UUIDs are derived from names, so regenerating gives stable files.
Run from PCB/Dash_Shield:  python3 tools/gen_schematic.py
"""
import copy
import os
import uuid

import design
from sexpr import Q, dump, find, first, parse

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ_DIR = os.path.join(HERE, "..")
KLIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"
PROJECT = "Dash_Shield"
NS = uuid.UUID("8b3e4c74-55cc-4e30-9f77-2e2ffee2f2c3")
G = 2.54


def uid(*key):
    return Q(str(uuid.uuid5(NS, "/".join(map(str, key)))))


def font(size=1.27):
    return ["effects", ["font", ["size", size, size]]]


def prop(name, value, x, y, hide=False, angle=0, justify=None):
    eff = font()
    if justify:
        eff.append(["justify", justify])
    p = ["property", Q(name), Q(value), ["at", r(x), r(y), angle]]
    if hide:
        p.append(["hide", "yes"])
    p.append(eff)
    return p


def r(v):
    v = round(v, 4)
    return int(v) if v == int(v) else v


# ------------------------------------------------------------------ custom symbols (pins checked vs datasheets)
# (number, name, electrical type)
CUSTOM = {
    "PESD1CAN": dict(
        ref="D", desc="Nexperia/NXP PESD1CAN CAN bus ESD protection, SOT23: 1 and 2 = lines, 3 = common (datasheet Rev. 04)",
        ds="https://www.nexperia.com/product/PESD1CAN",
        left=[("1", "LINE1", "passive"), ("2", "LINE2", "passive")], right=[("3", "COMMON", "passive")], half_w=5.08),
    "LTV844": dict(
        ref="U", desc="Lite-On LTV-844 AC-input quad optocoupler, DIP-16 (pin map as KiCad Isolator:LTV-844: LED pairs 1/2..7/8, C/E 16/15..10/9)",
        ds="https://optoelectronics.liteon.com/upload/download/DS-70-96-0013/S_110_LTV-814%20824%20844%20(M,%20S,%20S-TA,%20S-TA1,%20S-TP)%20Series.pdf",
        left=[("1", "A1", "passive"), ("2", "K1", "passive"), ("3", "A2", "passive"), ("4", "K2", "passive"),
              ("5", "A3", "passive"), ("6", "K3", "passive"), ("7", "A4", "passive"), ("8", "K4", "passive")],
        right=[("16", "C1", "passive"), ("15", "E1", "passive"), ("14", "C2", "passive"), ("13", "E2", "passive"),
               ("12", "C3", "passive"), ("11", "E3", "passive"), ("10", "C4", "passive"), ("9", "E4", "passive")], half_w=7.62),
    "LM2940T-12": dict(
        ref="U", desc="TI LM2940-N 12 V 1 A low-dropout regulator, TO-220 (NDE): 1 = IN, 2 = GND, 3 = OUT, tab = GND (SNVS769J)",
        ds="https://www.ti.com/lit/gpn/LM2940-N",
        left=[("1", "IN", "passive"), ("2", "GND", "passive")], right=[("3", "OUT", "passive")], half_w=5.08),
    "2N3904": dict(
        ref="Q", desc="onsemi 2N3904 NPN, TO-92: 1 = emitter, 2 = base, 3 = collector (2N3904/D Rev 3)",
        ds="https://www.onsemi.com/download/data-sheet/pdf/2n3904-d.pdf",
        left=[("2", "B", "passive")], right=[("3", "C", "passive"), ("1", "E", "passive")], half_w=5.08),
}


def custom_symbol(name, libname):
    d = CUSTOM[name]
    rows = max(len(d["left"]), len(d["right"]))
    top = G * ((rows + 1) // 2)
    w = d["half_w"]
    bottom = top - G * (rows + 1)
    body = ["symbol", Q(f"{name}_0_1"),
            ["rectangle", ["start", -w, r(top)], ["end", w, r(bottom)], ["stroke", ["width", 0.254], ["type", "default"]],
             ["fill", ["type", "background"]]]]
    pins = ["symbol", Q(f"{name}_1_1")]
    for side, x, ang in (("left", -w - G, 0), ("right", w + G, 180)):
        for i, p in enumerate(d[side]):
            if p is None:
                continue
            num, pname, etype = p
            y = top - G * (i + 1)
            pins.append(["pin", etype, "line", ["at", r(x), r(y), ang], ["length", G],
                         ["name", Q(pname), font()], ["number", Q(num), font()]])
    sym = ["symbol", Q(libname), ["pin_names", ["offset", 1.016]], ["exclude_from_sim", "no"], ["in_bom", "yes"],
           ["on_board", "yes"],
           prop("Reference", d["ref"], 0, top + 1.27), prop("Value", name, 0, bottom - 1.27),
           prop("Footprint", "", 0, 0, hide=True), prop("Datasheet", d["ds"], 0, 0, hide=True),
           prop("Description", d["desc"], 0, 0, hide=True), body, pins]
    return sym


# ------------------------------------------------------------------ KiCad library symbols (flattening "extends")
_libs = {}


def lib_symbol(libid):
    lib, name = libid.split(":")
    if lib == "trackcan":
        return custom_symbol(name, libid)
    if lib not in _libs:
        local = os.path.join(PRJ_DIR, "lib", lib + ".kicad_sym")
        with open(local if os.path.exists(local) else os.path.join(KLIB, lib + ".kicad_sym")) as f:
            _libs[lib] = {s[1]: s for s in find(parse(f.read()), "symbol")}
    syms = _libs[lib]
    s = copy.deepcopy(syms[name])
    ext = first(s, "extends")
    if ext:
        parent = copy.deepcopy(syms[ext[1]])
        child_props = {p[1]: p for p in find(s, "property")}
        out = ["symbol", Q(name)]
        for item in parent[2:]:
            if isinstance(item, list) and item[0] == "property":
                out.append(child_props.pop(item[1], item))
            elif isinstance(item, list) and item[0] == "symbol":
                item[1] = Q(item[1].replace(ext[1], name, 1))
                out.append(item)
            else:
                out.append(item)
        out.extend(child_props.values())
        s = out
    s[1] = Q(libid)
    return s


def pins_of(sym):
    """{number: (x, y, angle)} for unit 1 / common, body style 1."""
    out = {}
    for sub in find(sym, "symbol"):
        unit, style = sub[1].rsplit("_", 2)[-2:]
        if unit not in ("0", "1") or style not in ("0", "1"):
            continue
        for p in find(sub, "pin"):
            at = first(p, "at")
            out[str(first(p, "number")[1])] = (float(at[1]), float(at[2]), int(float(at[3])))
    return out


# ------------------------------------------------------------------ sheet building
def label_width(net):
    return 1.0 * len(net) + 3.0


def footprint_box(pins, nets):
    """Bounding box (x0, y0, x1, y1) in sheet orientation (y down), including the labels."""
    xs, ys = [0.0], [0.0]
    for num, (x, y, a) in pins.items():
        sy = -y
        lw = label_width(nets.get(num) or "X")
        out_dir = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[a]   # direction away from the body
        xs += [x, x + out_dir[0] * lw]
        ys += [sy, sy + out_dir[1] * lw]
    return min(xs) - 3, min(ys) - 3, max(xs) + 8, max(ys) + 3   # +8 on the right: room for the value text


def snap(v):
    return round(v / G) * G


class Sheet:
    def __init__(self, name, title, paper="A3"):
        self.name, self.title, self.paper = name, title, paper
        self.items, self.symbols = [], {}

    def add_text(self, x, y, text, size=1.5):
        self.items.append(["text", Q(text), ["exclude_from_sim", "no"], ["at", r(x), r(y), 0],
                           ["effects", ["font", ["size", size, size]], ["justify", "left", "top"]],
                           ["uuid", uid(self.name, "text", text[:40], x, y)]])


_flag_no = iter(range(1, 100))


def build_sheets(root_uuid, sheet_uuids, global_nets):
    sheets = {n: Sheet(n, t) for n, t in design.SHEETS}
    paper_w = {"A3": 420, "A2": 594}
    for sname, sheet in sheets.items():
        cursor_x, cursor_y, row_h = 15.0, 40.0, 0.0
        sheet_parts = [p for p in design.parts if p["sheet"] == sname]
        sheet_parts.sort(key=lambda p: -len(p["pins"]))                     # big parts first
        flags = [dict(ref=f"#FLG{next(_flag_no):02d}", sym="power:PWR_FLAG", value="PWR_FLAG", fp="", pins={"1": n},
                      sheet=sname, lcsc="", dnp=False, flag=True) for n in design.PWR_FLAGS.get(sname, [])]
        for p in sheet_parts + flags:
            sym = lib_symbol(p["sym"])
            sheet.symbols[p["sym"]] = sym
            pins = pins_of(sym)
            missing = set(p["pins"]) - set(pins)
            assert not missing, f'{p["ref"]}: pins {missing} not in symbol {p["sym"]}'
            unused = set(pins) - set(p["pins"])
            assert not unused, f'{p["ref"]}: symbol pins {unused} not assigned'
            x0, y0, x1, y1 = footprint_box(pins, p["pins"])
            w, h = x1 - x0, y1 - y0
            if cursor_x + w > paper_w[sheet.paper] - 15:
                cursor_x, cursor_y, row_h = 15.0, cursor_y + row_h + 4, 0.0
            X, Y = snap(cursor_x - x0), snap(cursor_y - y0)
            cursor_x += w + 4
            row_h = max(row_h, h)
            place_symbol(sheet, p, sym, pins, X, Y, root_uuid, sheet_uuids[sname], global_nets)
        if cursor_y + row_h > 280:
            sheet.paper = "A2"
    return sheets


def place_symbol(sheet, p, sym, pins, X, Y, root_uuid, sheet_uuid, global_nets):
    is_flag = p.get("flag")
    inst = ["symbol", ["lib_id", Q(p["sym"])], ["at", r(X), r(Y), 0], ["unit", 1],
            ["exclude_from_sim", "no"],
            ["in_bom", "no" if (is_flag or p["dnp"] or p["sym"] == "Connector:TestPoint") else "yes"],
            ["on_board", "no" if is_flag else "yes"], ["dnp", "yes" if p["dnp"] else "no"],
            ["uuid", uid(sheet.name, p["ref"])]]
    lp = {q[1]: first(q, "at") for q in find(sym, "property")}
    def at_of(name, dx=0, dy=0):
        a = lp.get(name, ["at", 0, 0, 0])
        return X + float(a[1]) + dx, Y - float(a[2]) + dy
    inst.append(prop("Reference", p["ref"], *at_of("Reference"), hide=is_flag))
    inst.append(prop("Value", p["value"], *at_of("Value")))
    inst.append(prop("Footprint", p["fp"], X, Y, hide=True))
    inst.append(prop("Datasheet", "", X, Y, hide=True))
    if p.get("lcsc"):
        inst.append(prop("LCSC", p["lcsc"], X, Y, hide=True))
    for num in pins:
        inst.append(["pin", Q(num), ["uuid", uid(sheet.name, p["ref"], "pin", num)]])
    inst.append(["instances", ["project", Q(PROJECT), ["path", Q(f"/{root_uuid}/{sheet_uuid}"),
                                                       ["reference", Q(p["ref"])], ["unit", 1]]]])
    sheet.items.append(inst)
    for num, (x, y, a) in pins.items():
        net = p["pins"][num]
        ax, ay = r(X + x), r(Y - y)
        if net is None:
            sheet.items.append(["no_connect", ["at", ax, ay], ["uuid", uid(sheet.name, p["ref"], "nc", num)]])
            continue
        la = (a + 180) % 360
        just = ["justify", "left" if la in (0, 90) else "right", "bottom"]
        if net in global_nets:
            sheet.items.append(["global_label", Q(net), ["shape", "passive"], ["at", ax, ay, la],
                                ["fields_autoplaced", "yes"], ["effects", ["font", ["size", 1.27, 1.27]], just],
                                ["uuid", uid(sheet.name, p["ref"], "gl", num)],
                                ["property", Q("Intersheetrefs"), Q("${INTERSHEET_REFS}"), ["at", ax, ay, 0],
                                 ["hide", "yes"], font()]])
        else:
            sheet.items.append(["label", Q(net), ["at", ax, ay, la], ["effects", ["font", ["size", 1.27, 1.27]], just],
                                ["uuid", uid(sheet.name, p["ref"], "l", num)]])


NOTES = {
    "power": ["12 V INPUT, FUSES, PROTECTION, 5 V TO THE DISCOVERY, 12 V TO THE LCD ADAPTER",
              "J1 = trunk tap (1 = 12 V, 2 = GND, 3 = CAN H, 4 = CAN L). F1 1 A -> Q1 reverse-polarity P-FET -> D3 TVS -> U1 OKI-78SR-5.",
              "5 V leaves on J4 (USB-A): USB cable into the Discovery's USB PWR connector CN15 with JP8 on USBPWR (UM2488 6.4).",
              "The Discovery's own VIN (CN3 pin 8) is NOT used: it accepts only 7-12 V and a running car is 13.8-14.5 V.",
              "F2 2 A feeds the LCD adapter (J3) straight from J1: that board has its own reverse diode and TVS."],
    "fan": ["EXHAUST FAN (TCAN-38): FUSED 12 V REGULATOR, PWM AND TACH INTERFACE, INLET AND LCD NTC INPUTS",
            "F3 0.315 A T taps +12 V after Q1 and D3 -> U4 LM2940T-12.0 (11.4-12.6 V) -> J7 (1 red +12 V, 2 black GND, 3 yellow tach, 4 blue PWM).",
            "PWM: PA6 (D3) -> R10 -> Q2 open collector, R8 pull-up to 5 V: MCU high = fan line low; high-Z in reset = line high. R9 series, TP3.",
            "Tach: R12 pull-up to 3.3 V, R13 + C10 filter, D7 5.1 V clamp -> PB4 (D10, TIM3_CH1). RPM = 30 x Hz (2 pulses per revolution).",
            "NTC: 10k pull-up to 3.3 V, 47k + 100 nF into A0 = PC0 (inlet, J8) and A1 = PF8 (LCD panel NTC, J9). TP1-TP4 = 12 V, GND, PWM, TACH."],
    "io": ["DISCOVERY ARDUINO HEADERS, CAN PASS-THROUGH, RPM AND SPEED INPUTS",
           "A1 = the Discovery's Arduino Uno V3 connectors (on its bottom side). Used: 3V3 (CN3 pin 4), GND, D5 = PA8 (TIM1_CH1), D6 = PE6 (TIM15_CH2).",
           "CAN H/L go to J5, wired to the Discovery's own CAN connector (it has its own transceivers). JP1 + R3 = optional 120 ohm terminator.",
           "RPM/SPEED: 1.82k into an H11L1 Schmitt optocoupler LED (1N5819 across it for reverse input), output pulled up to 3.3 V: LOW = input high."],
}


def sheet_file(sheet, sheet_uuid, page):
    out = ["kicad_sch", ["version", 20260306], ["generator", Q("dash_shield_gen")], ["generator_version", Q("10.0")],
           ["uuid", Q(sheet_uuid)], ["paper", Q(sheet.paper)],
           ["title_block", ["title", Q(sheet.title)], ["date", Q("2026-12-07")], ["rev", Q("A")],
            ["company", Q("TrackCAN")], ["comment", 1, Q("TCAN-35 Dash shield for the STM32H745I-DISCO")]],
           ["lib_symbols"] + list(sheet.symbols.values())]
    y = 12
    for line in NOTES[sheet.name]:
        sheet.add_text(15, y, line, 2.0 if y == 12 else 1.4)
        y += 4.5 if y == 12 else 3.2
    out += sheet.items
    out.append(["embedded_fonts", "no"])
    return out


def root_file(root_uuid, sheet_uuids, papers):
    out = ["kicad_sch", ["version", 20260306], ["generator", Q("dash_shield_gen")], ["generator_version", Q("10.0")],
           ["uuid", Q(root_uuid)], ["paper", Q("A4")],
           ["title_block", ["title", Q("TrackCAN Dash shield for STM32H745I-DISCO (TCAN-35)")], ["date", Q("2026-12-07")], ["rev", Q("A")],
            ["company", Q("TrackCAN")], ["comment", 1, Q("Arduino Uno V3 shield: 12 V trunk in, 5 V USB out to CN15, fused 12 V out to the LCD adapter, CAN pass-through, RPM/speed opto inputs")],
            ["comment", 2, Q("Generated by tools/gen_schematic.py from tools/design.py; engineering record: docs/design-notes.md")]],
           ["lib_symbols"]]
    for i, (name, title) in enumerate(design.SHEETS):
        x, y = 30 + (i % 2) * 110, 40 + (i // 2) * 60
        out.append(["sheet", ["at", x, y], ["size", 80, 30], ["exclude_from_sim", "no"], ["in_bom", "yes"],
                    ["on_board", "yes"], ["dnp", "no"], ["fields_autoplaced", "yes"],
                    ["stroke", ["width", 0.1524], ["type", "solid"]], ["fill", ["color", 0, 0, 0, 0.0]],
                    ["uuid", Q(sheet_uuids[name])],
                    ["property", Q("Sheetname"), Q(title), ["at", x, r(y - 0.7), 0],
                     ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "left", "bottom"]]],
                    ["property", Q("Sheetfile"), Q(f"{name}.kicad_sch"), ["at", x, r(y + 30.6), 0],
                     ["effects", ["font", ["size", 1.27, 1.27]], ["justify", "left", "top"]]],
                    ["instances", ["project", Q(PROJECT), ["path", Q(f"/{root_uuid}"), ["page", Q(str(i + 2))]]]]])
    out.append(["text", Q("Sheets are connected by global labels (same name = same net). "
                          "Pin maps, calculations and open items: docs/design-notes.md."),
                ["exclude_from_sim", "no"], ["at", 30, 170, 0],
                ["effects", ["font", ["size", 1.5, 1.5]], ["justify", "left", "top"]], ["uuid", uid("root", "note")]])
    out.append(["sheet_instances", ["path", Q("/"), ["page", Q("1")]]])
    out.append(["embedded_fonts", "no"])
    return out


def write_project_lib():
    lib = ["kicad_symbol_lib", ["version", 20251024], ["generator", Q("dash_shield_gen")], ["generator_version", Q("10.0")]]
    for name in CUSTOM:
        lib.append(custom_symbol(name, name))
    os.makedirs(os.path.join(PRJ_DIR, "lib"), exist_ok=True)
    with open(os.path.join(PRJ_DIR, "lib", "trackcan.kicad_sym"), "w") as f:
        f.write(dump(lib) + "\n")


def main():
    root_uuid = str(uid("root"))
    sheet_uuids = {n: str(uid("sheet", n)) for n, _ in design.SHEETS}
    sheets_of_net = {}
    for p in design.parts:
        for net in p["pins"].values():
            if net:
                sheets_of_net.setdefault(net, set()).add(p["sheet"])
    for sname, nets in design.PWR_FLAGS.items():
        for n in nets:
            sheets_of_net.setdefault(n, set()).add(sname)
    # rails are always global so the board sees plain names (GND, DISCO_3V3, ...) whatever sheet uses them
    global_nets = {n for n, s in sheets_of_net.items() if len(s) > 1} | {"GND", "+3V3", "+5V", "+12V"}
    sheets = build_sheets(root_uuid, sheet_uuids, global_nets)
    for i, (name, _) in enumerate(design.SHEETS):
        with open(os.path.join(PRJ_DIR, f"{name}.kicad_sch"), "w") as f:
            f.write(dump(sheet_file(sheets[name], sheet_uuids[name], i + 2)) + "\n")
    with open(os.path.join(PRJ_DIR, f"{PROJECT}.kicad_sch"), "w") as f:
        f.write(dump(root_file(root_uuid, sheet_uuids, {n: s.paper for n, s in sheets.items()})) + "\n")
    write_project_lib()
    print("global nets:", len(global_nets), "| papers:", {n: s.paper for n, s in sheets.items()})


if __name__ == "__main__":
    main()
