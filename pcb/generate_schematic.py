"""Generate the Pitch Detector schematic (KiCad 9).

Usage:  python3 pcb/generate_schematic.py
Writes pcb/pitch_detector.kicad_sch, plus the project's own symbols
(pcb/pitch_detector.kicad_sym, for the sockets and the switch) and pcb/sym-lib-table.

The circuit here is written out separately from pcb/generate_pcb.py, so that
KiCad can compare the two:

    kicad-cli pcb drc --schematic-parity pcb/pitch_detector.kicad_pcb

The modules are drawn as they are seen from above. Before writing, the script
traces its own wires and checks that they join exactly the pins listed in
NETS, and nothing else.

Coordinates are in mm, y down, on KiCad's 1.27 mm grid.
"""
import copy
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kicad_sch import (G, Q, dump, effects, find, key, lib_symbol, on_segment,  # noqa: E402
                       pins_of, place, stroke)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "pitch_detector.kicad_sch")
LIB_OUT = os.path.join(HERE, "pitch_detector.kicad_sym")
PROJECT = "pitch_detector"
NS = uuid.UUID("3f0a7c52-9d1b-4a86-8e27-c41d7b905e63")


def uid(*parts):
    """Stable UUIDs, so regenerating gives the same file."""
    return str(uuid.uuid5(NS, "/".join(parts)))


def symbol_uuid(ref):
    """The PCB footprint for `ref` points at this (see generate_pcb.py)."""
    return uid("symbol", ref)


ROOT_UUID = uid("root")


def row_symbol(name, pins, side, descr):
    """One socket row: pins named after the module's, on the left or right
    side, pin 1 at the top. Two of these side by side make the module."""
    n = len(pins)
    sign = -1 if side == "left" else 1
    x0, x1 = (-1.27, 10.16) if side == "left" else (-10.16, 1.27)
    body = [["rectangle", ["start", x0, 1.27], ["end", x1, -(n - 1) * G - 1.27],
             ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]]
    pin_items = [
        ["pin", "passive", "line", ["at", sign * 5.08, -i * G, 0 if side == "left" else 180],
         ["length", 3.81],
         ["name", Q(p), ["effects", ["font", ["size", 1.27, 1.27]]]],
         ["number", Q(str(i + 1)), ["effects", ["font", ["size", 1.27, 1.27]]]]]
        for i, p in enumerate(pins)]

    def prop(k, v, x, y, hide=False):
        eff = ["effects", ["font", ["size", 1.27, 1.27]],
               ["justify", "left" if side == "left" else "right"]]
        if hide:
            eff.append(["hide", "yes"])
        return ["property", Q(k), Q(v), ["at", x, y, 0], eff]

    edge = x0 if side == "left" else x1
    return ["symbol", Q(name), ["pin_names", ["offset", 1.016]],
            ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"],
            prop("Reference", "J", edge, 2.54), prop("Value", name, edge, -n * G - 0.635),
            prop("Footprint", "", 0, 0, True), prop("Datasheet", "", 0, 0, True),
            prop("Description", descr, 0, 0, True),
            ["symbol", Q(name + "_0_1")] + body,
            ["symbol", Q(name + "_1_1")] + pin_items,
            ["embedded_fonts", "no"]]


# Pin orders. Nano: Arduino's datasheet (A000005), USB end first. The other
# modules: the printing on them, top to bottom or left to right.
NANO_A = ["D13", "3V3", "REF", "A0", "A1", "A2", "A3", "A4", "A5", "A6",
          "A7", "5V", "RST", "GND", "VIN"]
NANO_D = ["D12", "D11", "D10", "D9", "D8", "D7", "D6", "D5", "D4", "D3",
          "D2", "GND", "RST", "RX0", "TX1"]
SCREEN = ["LED-", "LED+", "SD_CS", "MOSI", "MISO", "SCK", "CS", "SCL", "SDA",
          "A0", "RESET", "NC1", "NC2", "NC3", "VCC", "GND"]
# MAX98357AETE+T, 16-pin TQFN (Analog Devices datasheet, "Pin Description"); 17 is the pad underneath
AMP = ["DIN", "GAIN_SLOT", "GND", "SD_MODE", "NC", "NC", "VDD", "VDD", "OUTP", "OUTN", "GND",
       "NC", "NC", "LRCLK", "GND", "BCLK", "EP"]
MIC = ["OUT", "GND", "VCC"]
SWITCH = ["GUITAR", "COMMON", "PIANO", "4", "5", "6"]
POWER_SWITCH = ["ON", "COMMON", "OFF", "4", "5", "6"]


def boost_symbol():
    """TPS61023 (TI SLVSF14B): VIN, EN, GND on the left; SW, VOUT, FB on the right."""
    s = row_symbol("TPS61023", ["FB", "EN", "VIN", "GND", "SW", "VOUT"], "left",
                   "Boost converter, SOT-563")
    body, pins = find(s, "symbol")
    body[2] = ["rectangle", ["start", -8.89, 2.54], ["end", 8.89, -12.7],
               ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]
    where = {"VIN": (-1, 0), "EN": (-1, -5.08), "GND": (-1, -10.16),
             "SW": (1, 0), "VOUT": (1, -5.08), "FB": (1, -10.16)}
    for p in find(pins, "pin"):
        d, y = where[find(p, "name")[0][1]]
        find(p, "at")[0][1:] = [d * 12.7, y, 0 if d < 0 else 180]
    return s


def amp_symbol():
    """MAX98357A: signals and supply on the left; speaker, grounds and unused pins on the right."""
    s = row_symbol("MAX98357A", AMP, "left", "I2S amplifier, TQFN-16")
    body, pins = find(s, "symbol")
    body[2] = ["rectangle", ["start", -1.27, 1.27], ["end", 19.05, -9 * G - 1.27],
               ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]
    left, right = [14, 16, 1, 2, 4, 3, 7, 8], [9, 10, None, 11, 15, 17, 5, 6, 12, 13]
    for p in find(pins, "pin"):
        n = int(find(p, "number")[0][1])
        d, row = (0, left.index(n)) if n in left else (1, right.index(n))
        find(p, "at")[0][1:] = [22.86 if d else -5.08, -row * G, 180 if d else 0]
    return s


OWN = {
    "Nano_A_Row": row_symbol("Nano_A_Row", NANO_A, "left", "Arduino Nano, A-pin row (socket), USB end first"),
    "Nano_D_Row": row_symbol("Nano_D_Row", NANO_D, "right", "Arduino Nano, D-pin row (socket), USB end first"),
    "Screen": row_symbol("Screen", SCREEN, "left", "KMR-1.8 SPI screen, ST7735, 128x160 (socket)"),
    "MAX98357A": amp_symbol(),
    "Mic": row_symbol("Mic", MIC, "right", "MAX4466 microphone amplifier (socket)"),
    "Mode_Switch": row_symbol("Mode_Switch", SWITCH, "left", "C&K JS202011AQN slide switch, one half used"),
    "Power_Switch": row_symbol("Power_Switch", POWER_SWITCH, "right", "C&K JS202011AQN slide switch, one half used"),
    "TPS61023": boost_symbol(),
}


def get_symbol(lib_id):
    lib, name = lib_id.split(":")
    if lib == PROJECT:
        s = copy.deepcopy(OWN[name])
        s[1] = Q(lib_id)
        return s
    return lib_symbol(lib_id)


# --------------------------------------------------------------- parts ---
# ref: (lib_id, value, footprint, LCSC, (x, y), rotation, mirror,
#       {field: centre of its text relative to (x, y), or None to hide it})
# Values and footprints must match the board's for the comparison to pass.
SOCKET = "Connector_PinSocket_2.54mm:PinSocket_1x%02d_P2.54mm_Vertical"
R0805, C0805 = "Resistor_SMD:R_0805_2012Metric", "Capacitor_SMD:C_0805_2012Metric"
NANO_X, NANO_Y = 127.0, 88.9         # J2 (A row); J1 sits beside it
RIGHT_X = 243.84                     # screen and amp
SCREEN_Y, AMP_Y = 60.96, 121.92
UX, UY = 195.58, 83.82
UP = {"Reference": (3.81, -1.27), "Value": (5.08, 1.27)}
FLAT = {"Reference": (0, -2.54), "Value": (0, 2.54)}

PARTS = {
    "J5": ("pitch_detector:Mic", "Mic 1x3 F", SOCKET % 3, "C22373889",
           (30.48, 96.52), 0, None, {"Reference": (-1.27, -2.54), "Value": None}),
    "R1": ("Device:R", "680", R0805, "C17798", (53.34, 96.52), 90, None, FLAT),
    "C1": ("Device:C", "220nF", C0805, "C5378", (66.04, 105.41), 0, None, UP),
    "R2": ("Device:R", "680", R0805, "C17798", (78.74, 96.52), 90, None, FLAT),
    "C2": ("Device:C", "220nF", C0805, "C5378", (91.44, 105.41), 0, None, UP),
    "RV1": ("Device:R_Potentiometer_MountingPin", "10k knob",
            "Potentiometer_THT:Potentiometer_Alps_RK09K_Single_Vertical", "C351173",
            (91.44, 133.35), 0, None, {"Reference": (-6.35, -3.81), "Value": (10.16, 3.81)}),
    "J2": ("pitch_detector:Nano_A_Row", "Nano A-row 1x15 F", SOCKET % 15, "C22373901",
           (NANO_X, NANO_Y), 0, None, {"Reference": (1.27, -2.54), "Value": None}),
    "J1": ("pitch_detector:Nano_D_Row", "Nano D-row 1x15 F", SOCKET % 15, "C22373901",
           (NANO_X + 20.32, NANO_Y), 0, None, {"Reference": (-1.27, -2.54), "Value": None}),
    "U1": ("Logic_LevelTranslator:SN74LVC245APW", "SN74LVC245A",
           "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", "C7848", (UX, UY), 0, None,
           {"Reference": (5.08, -15.24), "Value": (10.16, 16.51)}),
    "R3": ("Device:R", "100", R0805, "C17408", (223.52, 63.5), 90, None, FLAT),
    "J3": ("pitch_detector:Screen", "Screen 1x16 F", SOCKET % 16, "C22373902",
           (RIGHT_X, SCREEN_Y), 0, None, {"Reference": (1.27, -2.54), "Value": None}),
    "U3": ("pitch_detector:MAX98357A", "MAX98357A",
           "Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm", "C910544",
           (RIGHT_X, AMP_Y), 0, None, {"Reference": (1.27, -2.54), "Value": (8.89, 26.67)}),
    "R7": ("Device:R", "1M", R0805, "C17514", (227.33, AMP_Y + 4 * G), 90, None, FLAT),
    "SW1": ("pitch_detector:Mode_Switch", "JS202011AQN",
            "Button_Switch_THT:SW_CK_JS202011AQN_DPDT_Angled", "C221662",
            (187.96, 142.24), 0, None, {"Reference": (1.27, -2.54), "Value": (5.08, 16.51)}),
    "J7": ("Connector_Generic:Conn_01x02", "Speaker (JST PH)",
           "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "C131337",
           (276.86, AMP_Y), 0, None, {"Reference": (0, -2.54), "Value": (-2.54, 5.08)}),
    "C3": ("Device:C", "100nF", C0805, "C49678", (33.02, 163.83), 0, None, UP),
    "C6": ("Device:C", "22uF", C0805, "C45783", (53.34, 163.83), 0, None, UP),
    "C5": ("Device:C", "100nF", C0805, "C49678", (73.66, 163.83), 0, None, UP),
    "C10": ("Device:C", "100nF", C0805, "C49678", (93.98, 163.83), 0, None, UP),
    # The microphone's own quiet supply
    "R6": ("Device:R", "100", R0805, "C17408", (43.18, 105.41), 0, None,
           {"Reference": (-3.81, -1.27), "Value": (-3.81, 1.27)}),
    "C4": ("Device:C", "22uF", C0805, "C45783", (53.34, 105.41), 0, None, UP),
    # Battery: reverse protection, switch, boost to 5 V
    "J8": ("Connector:Screw_Terminal_01x02", "Battery 3xAA 4.5V",
           "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal",
           "C474881", (25.4, 38.1), 0, "y", {"Reference": (0, -3.81), "Value": (3.81, 6.35)}),
    "Q1": ("Transistor_FET:AO3401A", "AO3401A", "Package_TO_SOT_SMD:SOT-23", "C15127",
           (45.72, 40.64), 90, None, {"Reference": (-5.08, 3.81), "Value": (-6.35, 6.35)}),
    "C7": ("Device:C", "22uF", C0805, "C45783", (58.42, 41.91), 0, None, UP),
    "SW2": ("pitch_detector:Power_Switch", "JS202011AQN",
            "Button_Switch_THT:SW_CK_JS202011AQN_DPDT_Angled", "C221662",
            (73.66, 48.26), 0, None, {"Reference": (-1.27, -2.54), "Value": (-3.81, 16.51)}),
    "L1": ("Device:L", "1uH", "Inductor_SMD:L_Sunlord_SWPA4030S", "C42193",
           (101.6, 38.1), 90, None, {"Reference": (0, -2.54), "Value": (0, 1.905)}),
    "U2": ("pitch_detector:TPS61023", "TPS61023", "Package_TO_SOT_SMD:SOT-563", "C919459",
           (101.6, 45.72), 0, None, {"Reference": (-6.35, 15.24), "Value": (3.81, 15.24)}),
    "R4": ("Device:R", "732k", R0805, "C17816", (129.54, 54.61), 0, None, UP),
    "R5": ("Device:R", "100k", R0805, "C96346", (129.54, 62.23), 0, None, UP),
    "C8": ("Device:C", "22uF", C0805, "C45783", (144.78, 54.61), 0, None, UP),
    "C9": ("Device:C", "22uF", C0805, "C45783", (157.48, 54.61), 0, None, UP),
}

# Which pins share a net (the circuit). Pins by symbol pin name or number.
NETS = {
    "MIC_OUT": [("J5", "OUT"), ("R1", "1")],
    "FILT1": [("R1", "2"), ("C1", "1"), ("R2", "1")],
    "AUDIO": [("R2", "2"), ("C2", "1"), ("J2", "A0")],
    "KNOB": [("RV1", "2"), ("J2", "A1")],
    "MODE": [("J1", "D2"), ("SW1", "COMMON")],
    "D13": [("J2", "D13"), ("U1", "A1")],
    "D11": [("J1", "D11"), ("U1", "A2")],
    "D9": [("J1", "D9"), ("U1", "A3")],
    "D8": [("J1", "D8"), ("U1", "A4")],
    "SCL": [("U1", "B1"), ("J3", "SCL")],
    "SDA": [("U1", "B2"), ("J3", "SDA")],
    "DC": [("U1", "B3"), ("J3", "A0")],
    "TFT_RST": [("U1", "B4"), ("J3", "RESET")],
    "LED+": [("R3", "2"), ("J3", "LED+")],
    "BCLK": [("J1", "D3"), ("U3", "BCLK")],
    "LRC": [("J1", "D4"), ("U3", "LRCLK")],
    "DIN": [("J1", "D5"), ("U3", "DIN")],
    "SPK1": [("U3", "OUTP"), ("J7", "1")],
    "SPK2": [("U3", "OUTN"), ("J7", "2")],
    "SD_MODE": [("U3", "SD_MODE"), ("R7", "2")],
    "MIC_VCC": [("J5", "VCC"), ("R6", "1"), ("C4", "1")],
    "BAT+": [("J8", "1"), ("Q1", "D")],
    "VBAT": [("Q1", "S"), ("C7", "1"), ("SW2", "ON"), ("L1", "1"), ("U2", "VIN")],
    "EN": [("SW2", "COMMON"), ("U2", "EN")],
    "SW": [("L1", "2"), ("U2", "SW")],
    "FB": [("U2", "FB"), ("R4", "2"), ("R5", "1")],
    "+5V": [("U2", "VOUT"), ("R4", "1"), ("C8", "1"), ("C9", "1"), ("J2", "5V"), ("R6", "2"), ("RV1", "1"), ("R3", "1"), ("U3", "7"), ("U3", "8"),
            ("R7", "1"), ("C3", "1"), ("C6", "1"), ("C10", "1")],
    "+3V3": [("J2", "3V3"), ("U1", "VCC"), ("U1", "DIR"), ("J3", "VCC"), ("C5", "1")],
    "GND": [("J5", "GND"), ("C1", "2"), ("C2", "2"), ("RV1", "3"), ("RV1", "MP"),
            ("J1", "GND"), ("J2", "GND"), ("U1", "GND"), ("U1", "~{OE}"),
            ("U1", "A5"), ("U1", "A6"), ("U1", "A7"), ("U1", "A8"),
            ("J3", "LED-"), ("J3", "CS"), ("J3", "GND"), ("SW1", "GUITAR"),
            ("U3", "3"), ("U3", "11"), ("U3", "15"), ("U3", "EP"), ("C10", "2"), ("C3", "2"), ("C4", "2"), ("C5", "2"), ("C6", "2"),
            ("J8", "2"), ("Q1", "G"), ("C7", "2"), ("SW2", "OFF"), ("U2", "GND"),
            ("R5", "2"), ("C8", "2"), ("C9", "2")],
}
POWER = ("GND", "+5V", "+3V3")

# ------------------------------------------------- pin positions on the sheet
syms = {ref: get_symbol(p[0]) for ref, p in PARTS.items()}
pinpos = {}        # (ref, number) -> (x, y)
pin_number = {}    # ref -> {name or number -> number}
for ref, (lib_id, _v, _f, _l, (x, y), rot, mir, _fl) in PARTS.items():
    pins = pins_of(syms[ref])
    names = [p["name"] for p in pins]
    pin_number[ref] = {p["number"]: p["number"] for p in pins}
    pin_number[ref].update({p["name"]: p["number"] for p in pins if names.count(p["name"]) == 1})
    for p in pins:
        dx, dy = place(p["x"], p["y"], rot, mir)
        pinpos[(ref, p["number"])] = (round(x + dx, 3), round(y + dy, 3))


def P(ref, pin):
    return pinpos[(ref, pin_number[ref][pin])]


# ------------------------------------------------------------- wiring ---
# Each net: polylines through pin positions and corner points. Where a
# line ends on another line of the same net, the script adds the junction.
def elbow(a, x, b):
    """From a across to x, up or down, then across to b."""
    return [a, (x, a[1]), (x, b[1]), b]


WIRES = {
    "MIC_OUT": [[P("J5", "OUT"), P("R1", "1")]],
    "FILT1": [[P("R1", "2"), P("R2", "1")], [(66.04, 96.52), P("C1", "1")]],
    "AUDIO": [[P("R2", "2"), P("J2", "A0")], [(91.44, 96.52), P("C2", "1")]],
    "KNOB": [elbow(P("RV1", "2"), 109.22, P("J2", "A1"))],
    "D13": [[P("J2", "D13"), (119.38, 88.9), (119.38, 74.93), (172.72, 74.93),
             (172.72, 78.74), P("U1", "A1")]],
    "D11": [elbow(P("J1", "D11"), 160.02, P("U1", "A2"))],
    "D9": [elbow(P("J1", "D9"), 165.1, P("U1", "A3"))],
    "D8": [elbow(P("J1", "D8"), 170.18, P("U1", "A4"))],
    "SCL": [[P("U1", "B1"), P("J3", "SCL")]],
    "SDA": [[P("U1", "B2"), P("J3", "SDA")]],
    "DC": [[P("U1", "B3"), P("J3", "A0")]],
    "TFT_RST": [[P("U1", "B4"), P("J3", "RESET")]],
    "LED+": [[P("R3", "2"), P("J3", "LED+")]],
    "MODE": [elbow(P("J1", "D2"), 160.02, P("SW1", "COMMON"))],
    "DIN": [elbow(P("J1", "D5"), 165.1, P("U3", "DIN"))],
    "BCLK": [elbow(P("J1", "D3"), 170.18, P("U3", "BCLK"))],
    "LRC": [elbow(P("J1", "D4"), 175.26, P("U3", "LRCLK"))],
    "SPK1": [[P("U3", "OUTP"), P("J7", "1")]],
    "SPK2": [[P("U3", "OUTN"), P("J7", "2")]],
    "SD_MODE": [[P("U3", "SD_MODE"), P("R7", "2")]],
    "MIC_VCC": [[P("J5", "VCC"), P("C4", "1")], [(43.18, 101.6), P("R6", "1")]],
    "BAT+": [[P("J8", "1"), P("Q1", "D")]],
    "VBAT": [[P("Q1", "S"), P("L1", "1")], [(58.42, 38.1), P("C7", "1")],
             [P("SW2", "ON"), (81.28, 48.26), (81.28, 38.1)],
             [(86.36, 38.1), (86.36, 45.72), P("U2", "VIN")]],
    "EN": [[P("SW2", "COMMON"), P("U2", "EN")]],
    "SW": [[P("L1", "2"), (119.38, 38.1), (119.38, 45.72), P("U2", "SW")]],
    "FB": [[P("U2", "FB"), (121.92, 55.88), (121.92, 58.42), P("R4", "2")]],
    "+5V": [[(129.54, 50.8), P("R4", "1")], [(144.78, 50.8), P("C8", "1")], [(157.48, 50.8), P("C9", "1")]],
    "+3V3": [], "GND": [],
}

# Power symbols: (net, point, rotation), joined to the pin by the wire.
SYMBOLS = []


def power(net, pin_xy, *path, rot=0):
    """Wire a pin to a power symbol at the last point of path."""
    WIRES[net].append([pin_xy, *path])
    SYMBOLS.append((net, path[-1], rot))


def side(ref, pin, dx):
    """Ground symbol lying sideways beside a pin."""
    x, y = P(ref, pin)
    power("GND", (x, y), (x + dx, y), rot=90 if dx > 0 else 270)


def down(ref, pin):
    x, y = P(ref, pin)
    power("GND", (x, y), (x, y + G))


for ref in ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10", "R5"):
    down(ref, "2")
down("RV1", "3")
down("U1", "GND")
down("Q1", "G")
side("SW2", "OFF", G)
x, y = P("J8", "2")
power("GND", (x, y), (x + G, y), (x + G, y + 5.08))
x, y = P("U2", "GND")
power("GND", (x, y), (x - G, y), (x - G, y + G))
power("+5V", P("U2", "VOUT"), (167.64, 50.8), (167.64, 48.26))
side("RV1", "MP", -G)
side("J1", "GND", G)
side("U1", "~{OE}", G)
for ref, pin in (("J3", "LED-"), ("J3", "CS"), ("J3", "GND"), ("U3", "3"), ("SW1", "GUITAR")):
    side(ref, pin, -G)
for pin in ("11", "15", "EP"):
    side("U3", pin, G)
side("J5", "GND", G)
x, y = P("J2", "GND")
power("GND", (x, y), (x - G, y), (x - G, y + 5.08))
# The chip's four unused inputs, tied together to ground
ax, ay = P("U1", "A5")
power("GND", (ax, ay), (ax - G, ay), (ax - G, ay + 12.7))
for a in ("A6", "A7", "A8"):
    WIRES["GND"].append([P("U1", a), (ax - G, P("U1", a)[1])])

for ref in ("C3", "C6", "C10"):
    x, y = P(ref, "1")
    power("+5V", (x, y), (x, y - G))
x, y = P("C5", "1")
power("+3V3", (x, y), (x, y - G))
x, y = P("J2", "5V")
power("+5V", (x, y), (x - 5.08, y), (x - 5.08, y - G))
x, y = P("R6", "2")
power("+5V", (x, y), (x, y + G), rot=180)
x, y = P("RV1", "1")
power("+5V", (x, y), (x, y - G))
x, y = P("R3", "1")
power("+5V", (x, y), (x - 3.81, y), (x - 3.81, y - G))
x, y = P("U3", "7")
power("+5V", (x, y), (x - 5.08, y), (x - 5.08, y + 2 * G), rot=180)
WIRES["+5V"].append([P("U3", "8"), (x - 5.08, y + G)])
x, y = P("R7", "1")
power("+5V", (x, y), (x, y + G), rot=180)
x, y = P("J2", "3V3")
power("+3V3", (x, y), (x - 10.16, y), (x - 10.16, y - G))
x, y = P("U1", "VCC")
power("+3V3", (x, y), (x, y - G))
x, y = P("U1", "DIR")
power("+3V3", (x, y), (x - 5.08, y), (x - 5.08, y - G))
x, y = P("J3", "VCC")
power("+3V3", (x, y), (x - 7.62, y), (x - 7.62, y - G))

# Flags that tell the rules check these nets are powered (by the Nano)
FLAGS = [("+5V", (P("J2", "5V")[0] - 5.08, P("J2", "5V")[1]), 90),
         ("+3V3", (P("J2", "3V3")[0] - 10.16, P("J2", "3V3")[1]), 90),
         ("GND", (P("J2", "GND")[0] - G, P("J2", "GND")[1]), 90)]

# Net names, on the wires. KiCad calls these nets "/AUDIO" and so on, as the
# board does (pcb/generate_pcb.py).
NX1 = P("J1", "D2")[0] + 1.27
LABELS = [("MIC_OUT", (38.1, 96.52)), ("FILT1", (67.31, 96.52)), ("AUDIO", (99.06, 96.52)),
          ("KNOB", (97.79, 133.35)), ("D13", (127.0, 74.93)), ("D11", (NX1, 91.44)),
          ("D9", (NX1, 96.52)), ("D8", (NX1, 99.06)), ("DIN", (NX1, 106.68)),
          ("LRC", (NX1, 109.22)), ("BCLK", (NX1, 111.76)), ("MODE", (NX1, 114.3)),
          ("SCL", (215.9, 78.74)), ("SDA", (215.9, 81.28)), ("DC", (215.9, 83.82)),
          ("TFT_RST", (215.9, 86.36)), ("LED+", (229.87, 63.5)), ("MIC_VCC", (36.83, 101.6)),
          ("BAT+", (33.02, 38.1)), ("VBAT", (63.5, 38.1)), ("EN", (82.55, 50.8)),
          ("SW", (111.76, 38.1)), ("FB", (116.84, 55.88)),
          ("SD_MODE", (231.14, AMP_Y + 4 * G)), ("SPK1", (267.97, AMP_Y)), ("SPK2", (267.97, AMP_Y + G))]


# --------------------------------------------------------- check wiring ---
segments = []                       # (net, a, b)
for net, lines in WIRES.items():
    for line in lines:
        segments += [(net, a, b) for a, b in zip(line, line[1:]) if key(a) != key(b)]

# Split every segment where another segment of the same net ends on it, or a
# ground or label sits on it.
stops = {}
for net, a, b in segments:
    stops.setdefault(net, set()).update({key(a), key(b)})
for net, p, _r in SYMBOLS + FLAGS:
    stops[net].add(key(p))
for net, p in LABELS:
    stops[net].add(key(p))
for net, members in NETS.items():      # pins that sit along a wire
    stops[net].update(key(P(ref, pin)) for ref, pin in members)
split = []
for net, a, b in segments:
    pts = sorted([key(a), key(b)] + [s for s in stops[net] if on_segment(s, a, b)])
    split += [(net, p, q) for p, q in zip(pts, pts[1:])]
segments = split

# Union the wiring; every pin must land on its own net and no other.
parent = {}


def root(k):
    while parent.setdefault(k, k) != k:
        k = parent[k]
    return k


for net, a, b in segments:
    parent[root(a)] = root(b)
for net, p, _r in SYMBOLS:            # power symbols with the same name join
    parent[root(key(p))] = root(key(next(q for n, q, _s in SYMBOLS if n == net)))
for net, p in LABELS:                 # labels with the same name join too
    first = next(q for n, q in LABELS if n == net)
    parent[root(key(p))] = root(key(first))
ends = {}
for net, a, b in segments:
    for p in (a, b):
        ends.setdefault(p, []).append(net)
errors = []
for p, nets_here in ends.items():
    if len(set(nets_here)) > 1:
        errors.append(f"nets {set(nets_here)} meet at {p}")
for net, a, b in segments:
    for (ref, num), pp in pinpos.items():
        if on_segment(pp, a, b):
            errors.append(f"{ref} pin {num} sits on a {net} wire")
seen = {}
for net, members in NETS.items():
    groups = set()
    for ref, pin in members:
        k = key(P(ref, pin))
        if k not in ends:
            errors.append(f"{net}: {ref}.{pin} has no wire at {k}")
            continue
        groups.add(root(k))
    if len(groups) > 1:
        errors.append(f"{net}: wiring is in {len(groups)} separate pieces")
for (ref, num), pp in pinpos.items():
    k = key(pp)
    wanted = [n for n, ms in NETS.items() if (ref, num) in
              [(r, pin_number[r][p]) for r, p in ms]]
    got = set(ends.get(k, []))
    if got and got != set(wanted):
        errors.append(f"{ref} pin {num} is wired to {got}, should be {wanted}")
for net, p in LABELS:
    if key(p) not in ends or net not in ends[key(p)]:
        errors.append(f"label {net} at {p} is not on a {net} wire")
assert not errors, "\n".join(errors)


# ------------------------------------------------------------- build ---
items = []
lib_syms = {}


def instance(ref, lib_id, sym, value, x, y, rot, mir, fields, extra_props=()):
    lib_syms[lib_id] = sym
    inst = ["symbol", ["lib_id", Q(lib_id)], ["at", x, y, rot]]
    if mir:
        inst.append(["mirror", mir])
    is_power = ref.startswith("#")
    inst += [["unit", 1], ["exclude_from_sim", "no"],
             ["in_bom", "no" if is_power else "yes"], ["on_board", "no" if is_power else "yes"],
             ["dnp", "no"], ["uuid", Q(symbol_uuid(ref) if not is_power else uid("power", ref))]]
    props = {p[1]: p for p in find(sym, "property")}
    shown = {"Reference": not is_power, "Value": True}
    # Field text turns with the symbol: give turned symbols' fields 90 degrees
    # so they read horizontally. Centred text stays put when mirrored.
    ang = 90 if rot in (90, 270) else 0
    for k, v in [("Reference", ref), ("Value", value)] + list(extra_props):
        if fields.get(k) is not None:
            dx, dy = fields[k]
            eff = effects(hide=not shown.get(k, False))
            inst.append(["property", Q(k), Q(v), ["at", x + dx, y + dy, ang], eff])
        else:
            inst.append(["property", Q(k), Q(v), ["at", x, y, 0], effects(hide=True)])
    for p in pins_of(sym):
        inst.append(["pin", Q(p["number"]), ["uuid", Q(uid("pin", ref, p["number"]))]])
    inst.append(["instances", ["project", Q(PROJECT),
                 ["path", Q("/" + ROOT_UUID), ["reference", Q(ref)], ["unit", 1]]]])
    items.append(inst)


for ref, (lib_id, value, fpname, lcsc, (x, y), rot, mir, fields) in PARTS.items():
    sym = syms[ref]
    props = {p[1]: p[2] for p in find(sym, "property")}
    instance(ref, lib_id, sym, value, x, y, rot, mir, fields,
             [("Footprint", fpname), ("Datasheet", props.get("Datasheet", "")),
              ("Description", props.get("Description", "")), ("LCSC", lcsc)])

for i, (net, (x, y), rot) in enumerate(SYMBOLS):
    # Sideways grounds (between socket pins) go without their GND text.
    dy = 3.81 if net == "GND" or rot == 180 else -3.556
    instance(f"#PWR{i + 1:02d}", "power:" + net, lib_symbol("power:" + net), net, x, y, rot, None,
             {"Value": (0, dy) if rot in (0, 180) else None})
for i, (net, (x, y), rot) in enumerate(FLAGS):
    instance(f"#FLG{i + 1:02d}", "power:PWR_FLAG", lib_symbol("power:PWR_FLAG"), "PWR_FLAG",
             x, y, rot, None, {"Value": None})

for i, (net, a, b) in enumerate(segments):
    items.append(["wire", ["pts", ["xy", a[0], a[1]], ["xy", b[0], b[1]]], stroke(),
                  ["uuid", Q(uid("wire", net, str(a), str(b)))]])

# Junction dots where three or more things meet.
degree = {}
for net, a, b in segments:
    for p in (a, b):
        degree[p] = degree.get(p, 0) + 1
for k in [key(v) for v in pinpos.values()] + [key(p) for _n, p, _r in SYMBOLS + FLAGS]:
    if k in degree:
        degree[k] += 1
for p, d in sorted(degree.items()):
    if d >= 3:
        items.append(["junction", ["at", p[0], p[1]], ["diameter", 0], ["color", 0, 0, 0, 0],
                      ["uuid", Q(uid("junction", str(p)))]])

for net, (x, y) in LABELS:
    items.append(["label", Q(net), ["at", x, y, 0], ["fields_autoplaced", "yes"],
                  effects(justify="left bottom"), ["uuid", Q(uid("label", net, str(x), str(y)))]])

# Unused socket pins get no-connect flags.
wired = {key(p) for p in ends}
for (ref, num), pp in sorted(pinpos.items()):
    if key(pp) not in wired:
        items.append(["no_connect", ["at", pp[0], pp[1]], ["uuid", Q(uid("nc", ref, num))]])

# Notes and module outlines
NOTES = [
    ("Pitch detector: guitar and piano tuner with metronome", 20.32, 22.86, 3.0),
    ("The Nano, screen and microphone plug into sockets. JLCPCB solders the rest.", 20.32, 27.94, 1.5),
    ("Battery power: Q1 blocks a reversed battery, U2 makes a steady 5 V from 4.5 V down to about 2.5 V.\nOff, it disconnects the battery, so USB can stay plugged in.", 175.26, 33.02, 1.27),
    ("Microphone\nMAX4466", 20.32, 88.9, 1.8),
    ("Noise filter: two stages, about 1 kHz each", 50.8, 88.9, 1.5),
    ("Arduino Nano", NANO_X + 2.54, NANO_Y - 8.89, 2.0),
    ("USB", NANO_X + 8.89, NANO_Y - 3.175, 1.27),
    ("Level shifter, 5 V to 3.3 V", 180.34, 55.88, 1.5),
    ("Screen\nKMR-1.8 SPI, ST7735", RIGHT_X, SCREEN_Y - 5.08, 1.8),
    ("Amp MAX98357A", RIGHT_X, AMP_Y - 5.08, 1.8),
    ("Tuner / metronome speed knob", 71.12, 119.38, 1.5),
    ("Guitar / piano switch", 180.34, 137.16, 1.5),
    ("C3 at the Nano, C6 and C10 at the amp, C5 at U1", 27.94, 180.34, 1.27),
    ("Generated by pcb/generate_schematic.py", 20.32, 193.04, 1.27),
]
for i, (s, x, y, size) in enumerate(NOTES):
    items.append(["text", Q(s), ["exclude_from_sim", "no"], ["at", x, y, 0],
                  effects(size, "left bottom"), ["uuid", Q(uid("text", str(i)))]])
items.append(["rectangle", ["start", NANO_X + 6.35, NANO_Y - 6.35], ["end", NANO_X + 13.97, NANO_Y - 1.27],
              stroke("dash"), ["fill", ["type", "none"]], ["uuid", Q(uid("outline", "usb"))]])

sch = ["kicad_sch", ["version", "20250114"], ["generator", Q("generate_schematic.py")],
       ["generator_version", Q("9.0")], ["uuid", Q(ROOT_UUID)], ["paper", Q("A4")],
       ["title_block", ["title", Q("Pitch detector: tuner and metronome")],
        ["comment", 1, Q("Arduino Nano, ST7735 screen, MAX4466 microphone, MAX98357A amplifier")]],
       ["lib_symbols"] + list(lib_syms.values())]
sch += items
sch += [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]

with open(OUT, "w") as f:
    f.write(dump(sch) + "\n")

lib = ["kicad_symbol_lib", ["version", "20241209"], ["generator", Q("generate_schematic.py")],
       ["generator_version", Q("9.0")]] + list(OWN.values())
with open(LIB_OUT, "w") as f:
    f.write(dump(lib) + "\n")
with open(os.path.join(HERE, "sym-lib-table"), "w") as f:
    f.write('(sym_lib_table\n\t(version 7)\n\t(lib (name "pitch_detector")(type "KiCad")'
            '(uri "${KIPRJMOD}/pitch_detector.kicad_sym")(options "")'
            '(descr "Module sockets and mode switch"))\n)\n')
print("wrote", OUT, f"({len(segments)} wires)")
