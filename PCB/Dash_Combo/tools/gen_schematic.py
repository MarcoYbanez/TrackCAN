"""Build the KiCad schematic (root + 7 sheets) and the project symbol library from tools/design.py.

Connections are made with net labels placed on pin ends (global labels for nets that cross sheets), so the netlist is
exactly design.py. UUIDs are derived from names, so regenerating gives stable files.
Run from PCB/Dash_Combo:  python3 tools/gen_schematic.py
"""
import copy
import os
import uuid

import design
from sexpr import Q, dump, find, first, parse

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ_DIR = os.path.join(HERE, "..")
KLIB = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"
PROJECT = "Dash_Combo"
NS = uuid.UUID("86f1c2a5-86aa-4c1e-9d55-0c0ffee0d086")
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
    "SN65LVDS93A": dict(
        ref="U", desc="TI FlatLink LVDS transmitter, 28 bit, 10-135 MHz, TSSOP-56 (SLLS992B)",
        ds="https://www.ti.com/lit/ds/symlink/sn65lvds93a.pdf",
        left=[(str(n), f"D{d}", "input") for d, n in sorted(design.dpin.items())] +
             [("31", "CLKIN", "input"), ("17", "CLKSEL", "input"), ("32", "~{SHTDN}", "input")],
        right=[("1", "IOVCC", "power_in"), ("26", "IOVCC", "power_in"), ("9", "VCC", "power_in"),
               ("34", "PLLVCC", "power_in"), ("44", "LVDSVCC", "power_in"), None,
               ("47", "Y0P", "output"), ("48", "Y0M", "output"), ("45", "Y1P", "output"), ("46", "Y1M", "output"),
               ("41", "Y2P", "output"), ("42", "Y2M", "output"), ("37", "Y3P", "output"), ("38", "Y3M", "output"),
               ("39", "CLKOUTP", "output"), ("40", "CLKOUTM", "output"), None] +
              [(str(g), "GND", "power_in") for g in (5, 13, 21, 29, 33, 35, 36, 43, 49, 53)],
        half_w=7.62),
    "TPS61194": dict(
        ref="U", desc="TI 4-channel 100 mA LED driver with boost/SEPIC, HTSSOP-20 (SNVSAF5D)",
        ds="https://www.ti.com/lit/ds/symlink/tps61194.pdf",
        left=[("1", "VIN", "power_in"), ("20", "VIN", "power_in"), ("4", "VDDIO/EN", "power_in"), ("6", "SYNC", "input"),
              ("7", "PWM", "input"), ("5", "~{FAULT}", "open_collector"), None, ("3", "FSET", "passive"),
              ("10", "ISET", "passive"), ("2", "LDO", "power_out"), ("8", "NC", "no_connect"), ("19", "NC", "no_connect")],
        right=[("18", "SW", "passive"), ("16", "FB", "input"), None, ("15", "OUT1", "passive"), ("14", "OUT2", "passive"),
               ("13", "OUT3", "passive"), ("12", "OUT4", "passive"), None, ("9", "GND", "power_in"),
               ("11", "GND", "power_in"), ("17", "PGND", "power_in"), ("21", "EP", "power_in")],
        half_w=7.62),
    "LMR16006X": dict(
        ref="U", desc="TI 60 V 0.6 A buck, 0.7 MHz, TSOT-23-6 DDC (SNVSA24)",
        ds="https://www.ti.com/lit/ds/symlink/lmr16006.pdf",
        left=[("5", "VIN", "power_in"), ("4", "SHDN", "input"), ("2", "GND", "power_in")],
        right=[("1", "CB", "passive"), ("6", "SW", "output"), ("3", "FB", "input")], half_w=5.08),
    "TPS22918": dict(
        ref="U", desc="TI 5.5 V 2 A load switch, adjustable rise time and QOD, SOT-23-6 (SLVSD76C)",
        ds="https://www.ti.com/lit/ds/symlink/tps22918.pdf",
        left=[("1", "VIN", "power_in"), ("3", "ON", "input"), ("2", "GND", "power_in")],
        right=[("6", "VOUT", "power_out"), ("5", "QOD", "passive"), ("4", "CT", "passive")], half_w=5.08),
    "LMR16010": dict(
        ref="U", desc="TI 60 V 1 A buck, HSOIC-8 PowerPAD (SNVSAH7A)", ds="https://www.ti.com/lit/ds/symlink/lmr16010.pdf",
        left=[("2", "VIN", "power_in"), ("3", "EN", "input"), ("4", "RT/SYNC", "passive"), ("7", "GND", "power_in"), ("9", "EP", "power_in")],
        right=[("1", "BOOT", "passive"), ("8", "SW", "output"), ("5", "FB", "input"), ("6", "PGOOD", "open_collector")], half_w=6.35),
    "PESD1CAN": dict(
        ref="D", desc="CAN bus ESD protection, SOT-23: 1 and 2 = lines, 3 = common", ds="https://assets.nexperia.com/documents/data-sheet/PESD1CAN.pdf",
        left=[("1", "CANH", "passive"), ("2", "CANL", "passive")], right=[("3", "GND", "passive")], half_w=5.08),
    "74LVC2G34": dict(
        ref="U", desc="TI dual buffer with Ioff, SOT-23-6 DBV (SCES359K)",
        ds="https://www.ti.com/lit/ds/symlink/sn74lvc2g34.pdf",
        left=[("1", "1A", "input"), ("3", "2A", "input"), ("5", "VCC", "power_in")],
        right=[("6", "1Y", "output"), ("4", "2Y", "output"), ("2", "GND", "power_in")], half_w=5.08),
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
    if lib == "dash_combo":
        return custom_symbol(name, libid)
    if lib not in _libs:
        with open(os.path.join(KLIB, lib + ".kicad_sym")) as f:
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
            ["in_bom", "no" if (is_flag or p["dnp"] or p["sym"] in ("Connector:TestPoint", "Jumper:SolderJumper_2_Open")) else "yes"],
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
    "power": ["12 V INPUT AND DISCOVERY FEED",
              "J1 is the only 12 V and CAN entry (Deutsch pigtail). F1 1 A: Discovery and fan. F2 2 A: screen. Fans and backlight cannot pull down the Discovery branch.",
              "U1: 0.75 V x (1 + 100k/11.5k) = 7.27 V into the Discovery VIN (CN3 pin 8, 7-12 V, never above 11.5 V), jumper JP8 on E5V.",
              "D2 holds the Q1 gate within its +-20 V limit; D3 clamps to 33.2 V."],
    "io": ["DISCOVERY CABLE, CAN, RPM AND SPEED",
           "J2: one 16-way cable. CAN H/L go on to the Discovery's own transceiver (CN11). JP1 stays open unless the dash is a bus end.",
           "J10 (not fitted): spare Discovery pins A2, A3, D0, D1 plus 3.3 V and GND, 3.3 V signals only. J11 (not fitted): protected 12 V out, below 0.3 A.",
           "U2/U3: input LED on = output LOW."],
    "fan": ["EXHAUST FAN",
            "U4: 0.75 V x (1 + 150k/10k) = 12.0 V, F3 resettable fuse ahead of it. Below about 12.4 V in, the output follows the input.",
            "PWM line: Q2 pulls it low, R16/D9 hold it at about 5 V = full speed whenever the MCU does not drive, even with the Discovery off.",
            "TH1 reads the box air on the board; the screen's own NTC (ribbon pins 40/42) goes to A1."],
    "lcdpower": ["SCREEN BRANCH: 12 V, 3.3 V AND PANEL SWITCH",
              "D101 blocks reverse polarity; D102 clamps to 38.9 V (below the 41 V TPS61194 OVP and 65 V LMR16006).",
              "U103 LMR16006X: VOUT = 0.765 x (1 + 33.2k/10k) = 3.305 V.",
              "U104 TPS22918: CT 1.5 nF -> 1.7-4.2 ms rise (panel T1 0.5-20 ms); QOD via 47R (T9 0.5-30 ms).",
              "PANEL_PWR_EN = Discovery PG2 (J101 pin 38); R105 holds the panel off while the MCU is in reset."],
    "video": ["DISCOVERY INTERFACE AND LVDS SERIALIZER",
              "J101 pad n = Discovery U33 pin n (UM2488 Table 11). Pins 1/2 carry the Discovery backlight boost: NOT connected.",
              "U101 runs from the Discovery's own 3V3 through the flex (DISCO_3V3); the cable's +3V3 is kept apart on this board.",
              "D-input map: VESA, MSBs on lane 3. CLKSEL high = rising-edge sampling. SHTDN follows LCD_VDD through R107/C111.",
              "R111/C121: 100R + 22 pF AC termination of LCD_CLK. REQUIRED with the 120 mm flex (tools/sim_rgb_link.py)."],
    "panel": ["PANEL CONNECTOR AND CONTROL",
              "J102 pad n = ET088BA01-GL CN1 pin 61 - n: the ribbon comes up through the board slot and folds over.",
              "RESET = PB12, STBYB = PD7. SELB high = 8 bit. RL/TB: open = high, solder bridge = low.",
              "R115-R119 (DNP): 100R across each pair, only if the panel turns out to have no internal termination."],
    "backlight": ["BACKLIGHT DRIVER",
                  "ISET 32.4k -> 74.8 mA per string (300 mA total). FSET 24.9k -> 2.16 MHz. R120/R121 604k/130k -> 30.2 V max.",
                  "VDDIO/EN = LCD_VDD: the backlight can only run while the panel is powered.",
                  "Q101 inverts PD12: PD12 high or floating (MCU reset) = backlight off.",
                  "JP101: solder-bridge only after the logic rails are verified (staged bring-up)."],
}


def sheet_file(sheet, sheet_uuid, page):
    out = ["kicad_sch", ["version", 20260306], ["generator", Q("dash_combo_gen")], ["generator_version", Q("10.0")],
           ["uuid", Q(sheet_uuid)], ["paper", Q(sheet.paper)],
           ["title_block", ["title", Q(sheet.title)], ["date", Q("2026-12-24")], ["rev", Q("A")],
            ["company", Q("TrackCAN")], ["comment", 1, Q("TCAN-86 Dash combo board")]],
           ["lib_symbols"] + list(sheet.symbols.values())]
    y = 12
    for line in NOTES[sheet.name]:
        sheet.add_text(15, y, line, 2.0 if y == 12 else 1.4)
        y += 4.5 if y == 12 else 3.2
    out += sheet.items
    out.append(["embedded_fonts", "no"])
    return out


def root_file(root_uuid, sheet_uuids, papers):
    out = ["kicad_sch", ["version", 20260306], ["generator", Q("dash_combo_gen")], ["generator_version", Q("10.0")],
           ["uuid", Q(root_uuid)], ["paper", Q("A4")],
           ["title_block", ["title", Q("TrackCAN Dash combo board (TCAN-86)")], ["date", Q("2026-12-24")], ["rev", Q("A")],
            ["company", Q("TrackCAN")], ["comment", 1, Q("LCD adapter (TCAN-33/62) and dash shield (TCAN-85) on one 96 x 88 mm board")],
            ["comment", 2, Q("Generated by tools/gen_schematic.py from tools/design.py; engineering record: docs/design-notes.md")]],
           ["lib_symbols"]]
    for i, (name, title) in enumerate(design.SHEETS):
        x, y = 20 + (i % 2) * 130, 25 + (i // 2) * 42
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
                ["exclude_from_sim", "no"], ["at", 20, 10, 0],
                ["effects", ["font", ["size", 1.5, 1.5]], ["justify", "left", "top"]], ["uuid", uid("root", "note")]])
    out.append(["sheet_instances", ["path", Q("/"), ["page", Q("1")]]])
    out.append(["embedded_fonts", "no"])
    return out


def write_project_lib():
    lib = ["kicad_symbol_lib", ["version", 20251024], ["generator", Q("dash_combo_gen")], ["generator_version", Q("10.0")]]
    for name in CUSTOM:
        lib.append(custom_symbol(name, name))
    os.makedirs(os.path.join(PRJ_DIR, "lib"), exist_ok=True)
    with open(os.path.join(PRJ_DIR, "lib", "dash_combo.kicad_sym"), "w") as f:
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
    global_nets = {n for n, s in sheets_of_net.items() if len(s) > 1} | {"GND", "DISCO_3V3", "+3V3", "+12V", "LCD_VDD", "VIN_PROT"}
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
