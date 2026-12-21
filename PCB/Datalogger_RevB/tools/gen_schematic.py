"""Build the KiCad schematic (root + 4 sheets) and the project symbol library from tools/design.py.

Connections are made with net labels placed on pin ends (global labels for nets that cross sheets), so the netlist is
exactly design.py. UUIDs are derived from names, so regenerating gives stable files.
Run from PCB/Datalogger_RevB:  python3 tools/gen_schematic.py
"""
import copy
import os
import uuid

import design
from sexpr import Q, dump, find, first, parse

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ_DIR = os.path.join(HERE, "..")
KLIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"
PROJECT = "Datalogger_RevB"
NS = uuid.UUID("7a2d3b63-44bb-4d2f-8e66-1d1ffee1e1b2")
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
    "power": ["12 V INPUT, FUSE, PROTECTION AND 5 V (Rev B)",
              "J1 pin order as v1 and the Ethanol carrier: 1 = 12 V, 2 = GND, 3 = CAN H, 4 = CAN L.",
              "NEW: F1 1 A slow-blow 5x20 right at J1, then Q1 reverse-polarity P-FET (drain in, source out), D2 15 V gate clamp,",
              "D3 1.5KE24A TVS after the FET. U4 OKI-78SR-5 -> D1 -> Teensy VIN (as v1)."],
    "mcu": ["TEENSY 4.1, MCP3208 ADC, CAN TRANSCEIVER, CONSOLE",
            "As v1: SPI1 pins 26/27/38/39 to the MCP3208 on 3.3 V, FlexCAN3 pins 30/31 to the MCP2562FD, console on pins 0/1.",
            "Rev B: MCP3208 CH4-CH7 now used (AIN5-AIN8), lamp inputs OPT1-OPT11 on Teensy pins 2-12 and OPT12 on pin 24,",
            "D8 PESD1CAN on CAN H/L. JP1: fit only if this node is at a physical end of the CAN bus."],
    "analog": ["SENSOR INPUTS 1-8",
               "Every channel as v1: 2.2k + 470 in series, 4.7k to ground (5 V in -> 3.19 V), 100 nF, 1N5819 clamp to 3.3 V.",
               "J2 = channels 1-4 (as v1), J4 = channels 5-8 (NEW), same pin order: S, S, S, S, GND, GND."],
    "lamps": ["DASH-LAMP INPUTS 1-12 (twelve LTV-814 / EL814 AC-input optocouplers, one per lamp)",
              "Tap the wire between the dash bulb and whatever switches it. 3.3k limits the LED current (2.4-4 mA over 9-14.5 V).",
              "Jumper per channel: 1-2 = lamp wire goes to +12 V when ON (high-side, e.g. turn signals, high beam);",
              "2-3 = lamp wire is pulled to ground when ON (low-side, e.g. check engine, oil, charge, brake).",
              "Output: phototransistor to ground with a 10k pull-up (RN1/RN2), so the Teensy pin reads LOW when the lamp is ON."],
    "modules": ["GNSS AND IMU MODULE HEADERS (TCAN-45)",
                "SparkFun GPS-17285 (NEO-M9N) plugs into J7 (1x7) and J8 (1x8); SparkFun SEN-19764 (ISM330DHCX) plugs into J9 (1x6) and J10 (1x2). Female headers on the carrier, male strips on the modules.",
                "GNSS: 5V pin from +5V (module LDO). Its 3V3 pin stays OPEN. UART: Teensy pin 21 (RX) <- module TXO, pin 20 (TX) -> 1k -> module RXI. PPS to pin 40, !RESET to pin 22.",
                "IMU: 3.3 V ONLY (no regulator on the module, absolute maximum 4.8 V): Teensy 3V3 through 22 ohm + 10 uF. Shared SPI (26/27/39) through 120 ohm; CS pin 37, INT1 pin 15.",
                "Keying (rotated plug-in must meet only unconnected sockets): fit male pins only as listed in docs/design-notes.md section 6. Module pin 1 = copper order; check JP1 pins 1/2 against the silkscreen with a meter first."],
}


def sheet_file(sheet, sheet_uuid, page):
    out = ["kicad_sch", ["version", 20260306], ["generator", Q("datalogger_revb_gen")], ["generator_version", Q("10.0")],
           ["uuid", Q(sheet_uuid)], ["paper", Q(sheet.paper)],
           ["title_block", ["title", Q(sheet.title)], ["date", Q("2026-12-07")], ["rev", Q("B")],
            ["company", Q("TrackCAN")], ["comment", 1, Q("TCAN-36 Datalogger carrier Rev B: Teensy 4.1, MCP3208, MCP2562FD, 12 opto lamp inputs")]],
           ["lib_symbols"] + list(sheet.symbols.values())]
    y = 12
    for line in NOTES[sheet.name]:
        sheet.add_text(15, y, line, 2.0 if y == 12 else 1.4)
        y += 4.5 if y == 12 else 3.2
    out += sheet.items
    out.append(["embedded_fonts", "no"])
    return out


def root_file(root_uuid, sheet_uuids, papers):
    out = ["kicad_sch", ["version", 20260306], ["generator", Q("datalogger_revb_gen")], ["generator_version", Q("10.0")],
           ["uuid", Q(root_uuid)], ["paper", Q("A4")],
           ["title_block", ["title", Q("TrackCAN Datalogger carrier Rev B (TCAN-36)")], ["date", Q("2026-12-07")], ["rev", Q("B")],
            ["company", Q("TrackCAN")], ["comment", 1, Q("Rev A (v1) = TCAN-26/27. Rev B adds the input fuse, 12 dash-lamp opto inputs, ADC channels 5-8 and a CAN ESD clamp")],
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
    lib = ["kicad_symbol_lib", ["version", 20251024], ["generator", Q("datalogger_revb_gen")], ["generator_version", Q("10.0")]]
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
