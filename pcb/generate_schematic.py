"""Generate the Pitch Detector schematics (KiCad 9).

Usage:  python3 pcb/generate_schematic.py plugin      Nano, amp, mic and screen plug into sockets
        python3 pcb/generate_schematic.py soldered    everything but the screen is soldered on
Writes pcb/<version>/pitch_detector.kicad_sch, plus the project's own symbols
(pitch_detector.kicad_sym) and sym-lib-table.

The circuit here is written out separately from pcb/generate_pcb.py, so that
KiCad can compare the two:

    kicad-cli pcb drc --schematic-parity pcb/plugin/pitch_detector.kicad_pcb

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

VERSION = sys.argv[1] if len(sys.argv) > 1 else "plugin"
assert VERSION in ("plugin", "soldered"), __doc__
PLUGIN = VERSION == "plugin"
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), VERSION)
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
AMP_MODULE = "LRC BCLK DIN GAIN SD GND VIN".split()
# ATmega328P-AU, 32-pin TQFP (Microchip datasheet DS40002061, "Pin Configurations"), with
# Arduino's names: row on the sheet -> (name, pin). The rows match the Nano's.
CHIP_LEFT = {0: ("D13", 17), 2: ("AREF", 20), 3: ("A0", 23), 4: ("A1", 24), 5: ("XTAL1", 7), 6: ("XTAL2", 8),
             9: ("AVCC", 18), 10: ("VCC", 4), 11: ("VCC", 6), 12: ("RESET", 29), 13: ("GND", 3), 14: ("GND", 5),
             15: ("GND", 21)}
CHIP_RIGHT = {0: ("D12", 16), 1: ("D11", 15), 2: ("D10", 14), 3: ("D9", 13), 4: ("D8", 12), 5: ("D7", 11),
              6: ("D6", 10), 7: ("D5", 9), 8: ("D4", 2), 9: ("D3", 1), 10: ("D2", 32), 11: ("TX", 31),
              12: ("RX", 30), 13: ("A2", 25), 14: ("A3", 26), 15: ("A4", 27), 16: ("A5", 28), 17: ("ADC6", 19),
              18: ("ADC7", 22)}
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


def chip_symbol():
    """The ATmega328P, its pins placed where the Nano's are."""
    names = [n for n, _ in CHIP_LEFT.values()] + [n for n, _ in CHIP_RIGHT.values()]
    s = row_symbol("ATmega328P", names, "left", "ATmega328P-AU microcontroller, TQFP-32")
    body, pins = find(s, "symbol")
    body[2] = ["rectangle", ["start", -1.27, 1.27], ["end", 21.59, -18 * G - 1.27],
               ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]
    where = [(-5.08, row, 0, n) for row, (_, n) in CHIP_LEFT.items()] + \
            [(25.4, row, 180, n) for row, (_, n) in CHIP_RIGHT.items()]
    for p, (x, row, turn, number) in zip(find(pins, "pin"), where):
        find(p, "at")[0][1:] = [x, -row * G, turn]
        find(p, "number")[0][1] = Q(str(number))
    return s


def mic_amp_symbol():
    """MAX4466: the same pins as the LMV321 that KiCad has (MAX4465-MAX4469 datasheet, page 6)."""
    s = lib_symbol("Amplifier_Operational:LMV321")
    for sub in find(s, "symbol"):
        sub[1] = Q(sub[1].replace("LMV321", "MAX4466"))
    for p in find(s, "property"):
        if p[1] in ("Value", "Datasheet", "Description"):
            p[2] = Q({"Value": "MAX4466", "Datasheet": "", "Description": "Microphone amplifier, SC-70-5"}[p[1]])
    s[1] = Q("MAX4466")
    return s


OWN = {
    "Nano_A_Row": row_symbol("Nano_A_Row", NANO_A, "left", "Arduino Nano, A-pin row (socket), USB end first"),
    "Nano_D_Row": row_symbol("Nano_D_Row", NANO_D, "right", "Arduino Nano, D-pin row (socket), USB end first"),
    "Screen": row_symbol("Screen", SCREEN, "left", "KMR-1.8 SPI screen, ST7735, 128x160 (socket)"),
    "MAX98357A": amp_symbol(),
    "Amp": row_symbol("Amp", AMP_MODULE, "left", "MAX98357A I2S amplifier module (socket)"),
    "ATmega328P": chip_symbol(),
    "MAX4466": mic_amp_symbol(),
    "Mic": row_symbol("Mic", MIC, "right", "MAX4466 microphone amplifier (socket)"),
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
            "Potentiometer_THT:Potentiometer_Alps_RK09K_Single_Vertical", "C470294",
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
    "SW1": ("Switch:SW_Push", "Guitar/piano", "Button_Switch_SMD:SW_SPST_PTS645", "C127509",
            (187.96, 142.24), 0, None, {"Reference": (0, -3.81), "Value": (0, 2.54)}),
    "J7": ("Connector_Generic:Conn_01x02", "Speaker (JST PH)",
           "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "C131337",
           (276.86, AMP_Y), 0, None, {"Reference": (0, -2.54), "Value": (-2.54, 5.08)}),
    "C3": ("Device:C", "100nF", C0805, "C49678", (33.02, 163.83), 0, None, UP),
    "C6": ("Device:C", "22uF", C0805, "C45783", (53.34, 163.83), 0, None, UP),
    "C5": ("Device:C", "100nF", C0805, "C49678", (73.66, 163.83), 0, None, UP),
    "C10": ("Device:C", "100nF", C0805, "C49678", (93.98, 163.83), 0, None, UP),
    # Clean up the two clocks, at the amp and at U1
    "C21": ("Device:C", "100pF", C0805, "C1790", (210.82, 133.35), 0, None, UP),
    "C22": ("Device:C", "100pF", C0805, "C1790", (165.1, 69.85), 180, None, UP),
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


def drop(*refs):
    for ref in refs:
        del PARTS[ref]


SMALL = {"Reference": (3.81, -1.27), "Value": (3.81, 1.27)}
if PLUGIN:
    drop("U3", "R7", "C10")
    PARTS.update({
        "J4": ("pitch_detector:Amp", "Amp 1x7 F", SOCKET % 7, "C22373893",
               (RIGHT_X, AMP_Y), 0, None, {"Reference": (1.27, -2.54), "Value": None}),
        "J6": ("Connector_Generic:Conn_01x02", "From amp 1x2 F", SOCKET % 2, "C22373888",
               (246.38, 149.86), 0, "y", {"Reference": (0, -2.54), "Value": (0, 5.08)}),
    })
    PARTS["J7"] = PARTS["J7"][:4] + ((269.24, 149.86),) + PARTS["J7"][5:]
else:
    drop("J1", "J2", "J5")
    # Below the main circuit: microphone amplifier, clock, programming port, 3.3 V
    MX, MY = 101.6, 213.36                 # U6
    PARTS.update({
        "U4": ("pitch_detector:ATmega328P", "ATmega328P-AU", "Package_QFP:TQFP-32_7x7mm_P0.8mm", "C14877",
               (NANO_X, NANO_Y), 0, None, {"Reference": (1.27, -2.54), "Value": (10.16, 49.53)}),
        "R9": ("Device:R", "1k", R0805, "C17513", (40.64, 198.12), 90, None, {"Reference": (0, 2.54), "Value": (0, 5.08)}),
        "C16": ("Device:C", "22uF", C0805, "C45783", (50.8, 201.93), 0, None, UP),
        "R10": ("Device:R", "2.2k", R0805, "C17520", (60.96, 201.93), 0, None, SMALL),
        "MK1": ("Device:Microphone", "GMI9767P", "pitch_detector:Mic_9.7mm", "C234014",
                (60.96, 218.44), 0, None, {"Reference": (-6.35, -1.27), "Value": (-8.89, 1.27)}),
        "C17": ("Device:C", "100nF", C0805, "C49678", (71.12, 210.82), 90, None, {"Reference": (0, -5.08), "Value": (0, 3.175)}),
        "R11": ("Device:R", "1M", R0805, "C17514", (81.28, 201.93), 0, None, SMALL),
        "R12": ("Device:R", "1M", R0805, "C17514", (81.28, 217.17), 0, None, SMALL),
        "U6": ("pitch_detector:MAX4466", "MAX4466", "Package_TO_SOT_SMD:SOT-353_SC-70-5", "C7456762",
               (MX, MY), 0, None, {"Reference": (3.81, -5.08), "Value": (6.35, 5.08)}),
        "R13": ("Device:R", "100k", R0805, "C96346", (101.6, 228.6), 90, None, {"Reference": (0, 2.54), "Value": (0, 5.08)}),
        "R14": ("Device:R", "1.5k", R0805, "C4310", (88.9, 234.95), 0, None, SMALL),
        "C18": ("Device:C", "22uF", C0805, "C45783", (88.9, 245.11), 0, None, UP),
        "C20": ("Device:C", "100nF", C0805, "C49678", (137.16, 201.93), 0, None, UP),
        "Y1": ("Device:Crystal_GND24", "16MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "C164049",
               (170.18, 210.82), 0, None, {"Reference": (-5.08, -6.35), "Value": (7.62, -6.35)}),
        "C11": ("Device:C", "22pF", C0805, "C1804", (157.48, 217.17), 0, None, UP),
        "C12": ("Device:C", "22pF", C0805, "C1804", (182.88, 217.17), 0, None, UP),
        "J9": ("Connector_Generic:Conn_02x03_Odd_Even", "Programming 2x3 F",
               "Connector_PinSocket_2.54mm:PinSocket_2x03_P2.54mm_Horizontal", "C56182",
               (218.44, 210.82), 0, None, {"Reference": (1.27, -5.08), "Value": (1.27, 7.62)}),
        "R8": ("Device:R", "10k", R0805, "C17414", (248.92, 205.74), 0, None, SMALL),
        "C13": ("Device:C", "100nF", C0805, "C49678", (264.16, 210.82), 0, None, UP),
        "C14": ("Device:C", "100nF", C0805, "C49678", (114.3, 163.83), 0, None, UP),
        "U5": ("Regulator_Linear:XC6206PxxxMR", "XC6206P332MR", "Package_TO_SOT_SMD:SOT-23", "C5446",
               (317.5, 208.28), 0, None, {"Reference": (-5.08, -3.81), "Value": (5.08, -3.81)}),
        "C15": ("Device:C", "1uF", C0805, "C28323", (299.72, 212.09), 0, None, UP),
        "C19": ("Device:C", "1uF", C0805, "C28323", (335.28, 212.09), 0, None, UP),
    })
# The Nano's two socket rows, or the chip that replaces it
ROW_A, ROW_D = ("J2", "J1") if PLUGIN else ("U4", "U4")
AMP_REF = "J4" if PLUGIN else "U3"

# Which pins share a net (the circuit). Pins by symbol pin name or number.
NETS = {
    "MIC_OUT": [("R1", "1")],
    "FILT1": [("R1", "2"), ("C1", "1"), ("R2", "1")],
    "AUDIO": [("R2", "2"), ("C2", "1"), (ROW_A, "A0")],
    "KNOB": [("RV1", "2"), (ROW_A, "A1")],
    "MODE": [(ROW_D, "D2"), ("SW1", "1")],
    "D13": [(ROW_A, "D13"), ("U1", "A1"), ("C22", "1")],
    "D11": [(ROW_D, "D11"), ("U1", "A2")],
    "D9": [(ROW_D, "D9"), ("U1", "A3")],
    "D8": [(ROW_D, "D8"), ("U1", "A4")],
    "SCL": [("U1", "B1"), ("J3", "SCL")],
    "SDA": [("U1", "B2"), ("J3", "SDA")],
    "DC": [("U1", "B3"), ("J3", "A0")],
    "TFT_RST": [("U1", "B4"), ("J3", "RESET")],
    "LED+": [("R3", "2"), ("J3", "LED+")],
    "BCLK": [(ROW_D, "D3"), (AMP_REF, "BCLK"), ("C21", "1")],
    "LRC": [(ROW_D, "D4"), (AMP_REF, "LRC" if PLUGIN else "LRCLK")],
    "DIN": [(ROW_D, "D5"), (AMP_REF, "DIN")],
    "SPK1": [("J7", "1")],
    "SPK2": [("J7", "2")],
    "MIC_VCC": [("R6", "1"), ("C4", "1")],
    "BAT+": [("J8", "1"), ("Q1", "D")],
    "VBAT": [("Q1", "S"), ("C7", "1"), ("SW2", "ON"), ("L1", "1"), ("U2", "VIN")],
    "EN": [("SW2", "COMMON"), ("U2", "EN")],
    "SW": [("L1", "2"), ("U2", "SW")],
    "FB": [("U2", "FB"), ("R4", "2"), ("R5", "1")],
    "+5V": [("U2", "VOUT"), ("R4", "1"), ("C8", "1"), ("C9", "1"), ("R6", "2"), ("RV1", "1"), ("R3", "1"), ("C3", "1"), ("C6", "1")],
    "+3V3": [("U1", "VCC"), ("U1", "DIR"), ("J3", "VCC"), ("C5", "1")],
    "GND": [("C1", "2"), ("C2", "2"), ("RV1", "3"), ("RV1", "MP"),
            ("U1", "GND"), ("U1", "~{OE}"),
            ("U1", "A5"), ("U1", "A6"), ("U1", "A7"), ("U1", "A8"),
            ("J3", "LED-"), ("J3", "CS"), ("J3", "GND"), ("SW1", "2"),
            ("C3", "2"), ("C4", "2"), ("C5", "2"), ("C6", "2"), ("C21", "2"), ("C22", "2"),
            ("J8", "2"), ("Q1", "G"), ("C7", "2"), ("SW2", "OFF"), ("U2", "GND"),
            ("R5", "2"), ("C8", "2"), ("C9", "2")],
}
if PLUGIN:
    EXTRA = {"MIC_OUT": [("J5", "OUT")], "MIC_VCC": [("J5", "VCC")], "SPK1": [("J6", "1")], "SPK2": [("J6", "2")],
             "+5V": [("J2", "5V"), ("J4", "VIN")], "+3V3": [("J2", "3V3")],
             "GND": [("J1", "GND"), ("J2", "GND"), ("J4", "GND"), ("J5", "GND")]}
else:
    EXTRA = {"SPK1": [("U3", "OUTP")], "SPK2": [("U3", "OUTN")], "SD_MODE": [("U3", "SD_MODE"), ("R7", "2")],
             "MIC_VCC": [("R9", "1"), ("U6", "5"), ("C20", "1")], "BIAS": [("R9", "2"), ("C16", "1"), ("R10", "1"), ("R11", "1")],
             "MIC_RAW": [("R10", "2"), ("MK1", "2"), ("C17", "1")],
             "MIC_IN": [("C17", "2"), ("R11", "2"), ("R12", "1"), ("U6", "1")],
             "MIC_FB": [("U6", "3"), ("R13", "1"), ("R14", "1")], "MIC_LOW": [("R14", "2"), ("C18", "1")],
             "MIC_OUT": [("U6", "4"), ("R13", "2")],
             "XTAL1": [("U4", "XTAL1"), ("Y1", "1"), ("C11", "1")], "XTAL2": [("U4", "XTAL2"), ("Y1", "3"), ("C12", "1")],
             "RESET": [("U4", "RESET"), ("R8", "2"), ("J9", "5")], "AREF": [("U4", "AREF"), ("C13", "1")],
             "D12": [("U4", "D12"), ("J9", "1")], "D13": [("J9", "3")], "D11": [("J9", "4")],
             "+5V": [("U4", "AVCC"), ("U4", "4"), ("U4", "6"), ("J9", "2"), ("R8", "1"), ("C14", "1"), ("U5", "3"),
                     ("C15", "1"), ("U3", "7"), ("U3", "8"), ("R7", "1"), ("C10", "1")],
             "+3V3": [("U5", "2"), ("C19", "1")],
             "GND": [("U4", "3"), ("U4", "5"), ("U4", "21"), ("J9", "6"), ("C14", "2"), ("U5", "1"), ("C15", "2"),
                     ("C19", "2"), ("C13", "2"), ("C11", "2"), ("C12", "2"), ("Y1", "2"), ("Y1", "4"), ("MK1", "1"),
                     ("C16", "2"), ("R12", "2"), ("U6", "2"), ("C18", "2"), ("C20", "2"),
                     ("U3", "3"), ("U3", "11"), ("U3", "15"), ("U3", "EP"), ("C10", "2")]}
for name, members in EXTRA.items():
    NETS.setdefault(name, []).extend(members)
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
    "MIC_OUT": [[(35.56, 96.52), P("R1", "1")]],
    "FILT1": [[P("R1", "2"), P("R2", "1")], [(66.04, 96.52), P("C1", "1")]],
    "AUDIO": [[P("R2", "2"), P(ROW_A, "A0")], [(91.44, 96.52), P("C2", "1")]],
    "KNOB": [elbow(P("RV1", "2"), 109.22, P(ROW_A, "A1"))],
    "D13": [[P(ROW_A, "D13"), (119.38, 88.9), (119.38, 74.93), (172.72, 74.93),
             (172.72, 78.74), P("U1", "A1")], [(165.1, 74.93), P("C22", "1")]],
    "D11": [elbow(P(ROW_D, "D11"), 160.02, P("U1", "A2"))],
    "D9": [elbow(P(ROW_D, "D9"), 165.1, P("U1", "A3"))],
    "D8": [elbow(P(ROW_D, "D8"), 170.18, P("U1", "A4"))],
    "SCL": [[P("U1", "B1"), P("J3", "SCL")]],
    "SDA": [[P("U1", "B2"), P("J3", "SDA")]],
    "DC": [[P("U1", "B3"), P("J3", "A0")]],
    "TFT_RST": [[P("U1", "B4"), P("J3", "RESET")]],
    "LED+": [[P("R3", "2"), P("J3", "LED+")]],
    "MODE": [elbow(P(ROW_D, "D2"), 160.02, P("SW1", "1"))],
    "DIN": [elbow(P(ROW_D, "D5"), 165.1, P(AMP_REF, "DIN"))],
    "BCLK": [elbow(P(ROW_D, "D3"), 170.18, P(AMP_REF, "BCLK")), [(210.82, P(AMP_REF, "BCLK")[1]), P("C21", "1")]],
    "LRC": [elbow(P(ROW_D, "D4"), 175.26, P(AMP_REF, "LRC" if PLUGIN else "LRCLK"))],
    "SPK1": [[P(*(("J6", "1") if PLUGIN else ("U3", "OUTP"))), P("J7", "1")]],
    "SPK2": [[P(*(("J6", "2") if PLUGIN else ("U3", "OUTN"))), P("J7", "2")]],
    "MIC_VCC": [[(35.56, 101.6), P("C4", "1")], [(43.18, 101.6), P("R6", "1")]],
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
if not PLUGIN:
    WIRES.update({
        "SD_MODE": [[P("U3", "SD_MODE"), P("R7", "2")]],
        "BIAS": [[P("R9", "2"), P("R11", "1")]],
        "MIC_RAW": [[P("R10", "2"), P("MK1", "2")], [(60.96, 210.82), P("C17", "1")]],
        "MIC_IN": [[P("C17", "2"), P("U6", "1")], [P("R11", "2"), (81.28, 210.82)], [(81.28, 210.82), P("R12", "1")]],
        "MIC_FB": [[P("U6", "3"), (88.9, 215.9), P("R14", "1")], [(88.9, 228.6), P("R13", "1")]],
        "MIC_LOW": [[P("R14", "2"), P("C18", "1")]],
        "XTAL1": [[P("U4", "XTAL1"), (111.76, P("U4", "XTAL1")[1])], [(152.4, 210.82), P("Y1", "1")],
                  [(157.48, 210.82), P("C11", "1")]],
        "XTAL2": [[P("U4", "XTAL2"), (111.76, P("U4", "XTAL2")[1])], [P("Y1", "3"), (190.5, 210.82)],
                  [(182.88, 210.82), P("C12", "1")]],
        "RESET": [[P("U4", "RESET"), (111.76, P("U4", "RESET")[1])], [P("J9", "5"), (205.74, P("J9", "5")[1])],
                  [P("R8", "2"), (248.92, 213.36), (241.3, 213.36)]],
        "AREF": [[P("U4", "AREF"), (111.76, P("U4", "AREF")[1])], [P("C13", "1"), (264.16, 203.2), (269.24, 203.2)]],
        "D12": [[P("U4", "D12"), (157.48, P("U4", "D12")[1])], [P("J9", "1"), (205.74, P("J9", "1")[1])]],
    })
    WIRES["MIC_VCC"] += [[P("R9", "1"), (30.48, 198.12)], [P("U6", "5"), (99.06, 198.12), P("C20", "1")]]
    WIRES["MIC_OUT"] += [[P("U6", "4"), (124.46, MY)], [P("R13", "2"), (114.3, 228.6), (114.3, MY)]]
    WIRES["D13"].append([P("J9", "3"), (205.74, P("J9", "3")[1])])
    WIRES["D11"].append([P("J9", "4"), (233.68, P("J9", "4")[1])])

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


for ref in ["C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C21", "R5"] + (
        [] if PLUGIN else ["C10", "C11", "C12", "C13", "C14", "C15", "C16", "C18", "C19", "C20", "R12"]):
    down(ref, "2")
down("RV1", "3")
x, y = P("C22", "2")
power("GND", (x, y), (x, y - G), rot=180)
down("U1", "GND")
down("Q1", "G")
side("SW2", "OFF", G)
x, y = P("J8", "2")
power("GND", (x, y), (x + G, y), (x + G, y + 5.08))
x, y = P("U2", "GND")
power("GND", (x, y), (x - G, y), (x - G, y + G))
power("+5V", P("U2", "VOUT"), (167.64, 50.8), (167.64, 48.26))
side("RV1", "MP", -G)
side("U1", "~{OE}", G)
for ref, pin in (("J3", "LED-"), ("J3", "CS"), ("J3", "GND"), (AMP_REF, "GND" if PLUGIN else "3")):
    side(ref, pin, -G)
side("SW1", "2", G)
if PLUGIN:
    side("J1", "GND", G)
    side("J5", "GND", G)
    WIRES["MIC_OUT"].append([P("J5", "OUT"), (35.56, 96.52)])
    WIRES["MIC_VCC"].append([P("J5", "VCC"), (35.56, 101.6)])
else:
    for pin in ("11", "15", "EP"):
        side("U3", pin, G)
    for ref, pin in (("MK1", "1"), ("U6", "2"), ("U5", "1"), ("Y1", "4")):
        down(ref, pin)
    x, y = P("Y1", "2")
    power("GND", (x, y), (x, y - G), rot=180)
    side("J9", "6", 5.08)
x, y = P(ROW_A, "GND" if PLUGIN else "3")
power("GND", (x, y), (x - G, y), (x - G, y + 3 * G))
if not PLUGIN:
    WIRES["GND"] += [[P("U4", "5"), (x - G, y + G)], [P("U4", "21"), (x - G, y + 2 * G)]]
# The chip's four unused inputs, tied together to ground
ax, ay = P("U1", "A5")
power("GND", (ax, ay), (ax - G, ay), (ax - G, ay + 12.7))
for a in ("A6", "A7", "A8"):
    WIRES["GND"].append([P("U1", a), (ax - G, P("U1", a)[1])])

for ref in ("C3", "C6") if PLUGIN else ("C3", "C6", "C10", "C14"):
    x, y = P(ref, "1")
    power("+5V", (x, y), (x, y - G))
x, y = P("C5", "1")
power("+3V3", (x, y), (x, y - G))
if PLUGIN:
    x, y = P("J2", "5V")
    power("+5V", (x, y), (x - 5.08, y), (x - 5.08, y - G))
    x, y = P("J2", "3V3")
    power("+3V3", (x, y), (x - 10.16, y), (x - 10.16, y - G))
    x, y = P("J4", "VIN")
    power("+5V", (x, y), (x - 5.08, y), (x - 5.08, y + G), rot=180)
else:
    x, y = P("U4", "AVCC")
    power("+5V", (x, y), (x - 5.08, y), (x - 5.08, y - G))
    WIRES["+5V"] += [[P("U4", "6"), (x - 5.08, y + 2 * G), (x - 5.08, y)], [P("U4", "4"), (x - 5.08, y + G)]]
    x, y = P("U3", "7")
    power("+5V", (x, y), (x - 5.08, y), (x - 5.08, y + 2 * G), rot=180)
    WIRES["+5V"].append([P("U3", "8"), (x - 5.08, y + G)])
    x, y = P("R7", "1")
    power("+5V", (x, y), (x, y + G), rot=180)
    x, y = P("R8", "1")
    power("+5V", (x, y), (x, y - G))
    x, y = P("J9", "2")
    power("+5V", (x, y), (x + 5.08, y), (x + 5.08, y - G))
    x, y = P("U5", "3")
    power("+5V", (x, y), (299.72, y), (299.72, y - G))
    x, y = P("U5", "2")
    power("+3V3", (x, y), (335.28, y), (335.28, y - G))
x, y = P("R6", "2")
power("+5V", (x, y), (x, y + G), rot=180)
x, y = P("RV1", "1")
power("+5V", (x, y), (x, y - G))
x, y = P("R3", "1")
power("+5V", (x, y), (x - 3.81, y), (x - 3.81, y - G))
x, y = P("U1", "VCC")
power("+3V3", (x, y), (x, y - G))
x, y = P("U1", "DIR")
power("+3V3", (x, y), (x - 5.08, y), (x - 5.08, y - G))
x, y = P("J3", "VCC")
power("+3V3", (x, y), (x - 7.62, y), (x - 7.62, y - G))

# Flags that tell the rules check these nets are powered
if PLUGIN:
    FLAGS = [("+5V", (P("J2", "5V")[0] - 5.08, P("J2", "5V")[1]), 90),
             ("+3V3", (P("J2", "3V3")[0] - 10.16, P("J2", "3V3")[1]), 90),
             ("GND", (P("J2", "GND")[0] - G, P("J2", "GND")[1]), 90)]
else:
    FLAGS = [("+5V", (P("U4", "AVCC")[0] - 5.08, P("U4", "AVCC")[1]), 90),
             ("MIC_VCC", (30.48, 198.12), 90),
             ("GND", (P("U4", "3")[0] - G, P("U4", "3")[1]), 90)]

# Net names, on the wires. KiCad calls these nets "/AUDIO" and so on, as the
# board does (pcb/generate_pcb.py).
NX1 = P(ROW_D, "D2")[0] + 1.27
LABELS = [("MIC_OUT", (38.1, 96.52)), ("FILT1", (67.31, 96.52)), ("AUDIO", (99.06, 96.52)),
          ("KNOB", (97.79, 133.35)), ("D13", (127.0, 74.93)), ("D11", (NX1, 91.44)),
          ("D9", (NX1, 96.52)), ("D8", (NX1, 99.06)), ("DIN", (NX1, 106.68)),
          ("LRC", (NX1, 109.22)), ("BCLK", (NX1, 111.76)), ("MODE", (NX1, 114.3)),
          ("SCL", (215.9, 78.74)), ("SDA", (215.9, 81.28)), ("DC", (215.9, 83.82)),
          ("TFT_RST", (215.9, 86.36)), ("LED+", (229.87, 63.5)), ("MIC_VCC", (36.83, 101.6)),
          ("BAT+", (33.02, 38.1)), ("VBAT", (63.5, 38.1)), ("EN", (82.55, 50.8)),
          ("SW", (111.76, 38.1)), ("FB", (116.84, 55.88)),
          ("SPK1", (P("J7", "1")[0] - 5.08, P("J7", "1")[1])), ("SPK2", (P("J7", "2")[0] - 5.08, P("J7", "2")[1]))]
if not PLUGIN:
    LABELS += [("SD_MODE", (231.14, AMP_Y + 4 * G)), ("MIC_VCC", (31.75, 198.12)), ("MIC_VCC", (102.87, 198.12)),
               ("BIAS", (66.04, 198.12)), ("MIC_RAW", (62.23, 210.82)), ("MIC_IN", (83.82, 210.82)),
               ("MIC_FB", (90.17, 228.6)), ("MIC_LOW", (88.9, 240.03)), ("MIC_OUT", (115.57, MY)),
               ("XTAL1", (152.4, 210.82)), ("XTAL2", (184.15, 210.82)), ("RESET", (241.3, 213.36)),
               ("AREF", (264.16, 203.2)), ("D11", (228.6, P("J9", "4")[1]))]
    LABELS += [(n, (111.76, P("U4", n)[1])) for n in ("XTAL1", "XTAL2", "RESET", "AREF")]
    LABELS += [(n, (205.74, P("J9", p)[1])) for n, p in (("D12", "1"), ("D13", "3"), ("RESET", "5"))]
    LABELS.append(("D12", (NX1, P("U4", "D12")[1])))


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
for net, a, b in segments:              # an end that touches another net's wire joins it in KiCad
    for p, nets_here in ends.items():
        if on_segment(p, a, b) and set(nets_here) != {net}:
            errors.append(f"a {nets_here[0]} wire ends on a {net} wire at {p}")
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
    ("The Nano, amplifier, microphone and screen plug into sockets. JLCPCB solders the rest." if PLUGIN else
     "JLCPCB solders everything. Only the screen plugs in. Programmed through J9, with an Arduino Uno.", 20.32, 27.94, 1.5),
    ("Battery power: Q1 blocks a reversed battery, U2 makes a steady 5 V from 4.5 V down to about 2.5 V.\nOff, it disconnects the battery. Switch it off while " + ("USB is plugged in." if PLUGIN else "the Uno is connected."), 175.26, 33.02, 1.27),
    ("Noise filter: two stages, about 1 kHz each", 50.8, 88.9, 1.5),
    ("Arduino Nano" if PLUGIN else "ATmega328P", NANO_X + 2.54, NANO_Y - 8.89, 2.0),
    ("Level shifter, 5 V to 3.3 V", 180.34, 55.88, 1.5),
    ("Screen\nKMR-1.8 SPI, ST7735", RIGHT_X, SCREEN_Y - 5.08, 1.8),
    ("Amp MAX98357A", RIGHT_X, AMP_Y - 5.08, 1.8),
    ("Tuner / metronome speed knob", 71.12, 119.38, 1.5),
    ("Guitar / piano button", 180.34, 137.16, 1.5),
    ("C3 at the Nano, C6 at the amp, C5 at U1. C21 and C22 keep the clocks clean" if PLUGIN else
     "C3 and C14 at U4, C6 and C10 at the amp, C5 at U1. C21 and C22 keep the clocks clean", 27.94, 180.34, 1.27),
    ("Generated by pcb/generate_schematic.py", 20.32, 193.04 if PLUGIN else 274.32, 1.27),
]
if PLUGIN:
    NOTES += [("USB", NANO_X + 8.89, NANO_Y - 3.175, 1.27), ("Microphone\nMAX4466", 20.32, 88.9, 1.8),
              ("Two short wires from the amp's screw terminal to J6", 213.36, 162.56, 1.27)]
else:
    NOTES += [("Microphone amplifier, gain 68", 27.94, 190.5, 1.8), ("16 MHz clock", 152.4, 198.12, 1.8),
              ("Programming port", 200.66, 198.12, 1.8), ("3.3 V for the screen", 297.18, 198.12, 1.8)]
for i, (s, x, y, size) in enumerate(NOTES):
    items.append(["text", Q(s), ["exclude_from_sim", "no"], ["at", x, y, 0],
                  effects(size, "left bottom"), ["uuid", Q(uid("text", str(i)))]])
if PLUGIN:
    items.append(["rectangle", ["start", NANO_X + 6.35, NANO_Y - 6.35], ["end", NANO_X + 13.97, NANO_Y - 1.27],
                  stroke("dash"), ["fill", ["type", "none"]], ["uuid", Q(uid("outline", "usb"))]])

sch = ["kicad_sch", ["version", "20250114"], ["generator", Q("generate_schematic.py")],
       ["generator_version", Q("9.0")], ["uuid", Q(ROOT_UUID)], ["paper", Q("A4" if PLUGIN else "A3")],
       ["title_block", ["title", Q("Pitch detector: tuner and metronome")],
        ["comment", 1, Q("Plug-in version: Nano, screen, microphone and amplifier modules" if PLUGIN else
                        "Soldered version: ATmega328P, MAX4466 and MAX98357A chips; the screen plugs in")]],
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

if not PLUGIN:                      # the microphone capsule's own footprint: see pcb/generate_pcb.py
    with open(os.path.join(HERE, "fp-lib-table"), "w") as f:
        f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "pitch_detector")(type "KiCad")'
                '(uri "${KIPRJMOD}/pitch_detector.pretty")(options "")(descr "Microphone capsule"))\n)\n')
