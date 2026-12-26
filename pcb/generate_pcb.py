"""Generate the Pitch Detector PCBs (KiCad 9).

Usage:  python3 pcb/generate_pcb.py plugin      Nano, amp, mic and screen plug into sockets
        python3 pcb/generate_pcb.py soldered    everything but the screen is soldered on
Writes pcb/<version>/pitch_detector.kicad_pcb and .kicad_pro.
The matching schematic comes from pcb/generate_schematic.py; compare them with
    kicad-cli pcb drc --schematic-parity pcb/plugin/pitch_detector.kicad_pcb

Both boards have the same outline, holes, screen, knob, button, power switch and
plugs, so they share one case design. The boost converter follows TI's layout
example (TPS61023 datasheet, figure 10-1). pcb/router.py finds the other tracks.

Coordinates are in mm, origin at the board's top-left corner, y down (toward the
player).
"""
import json
import math
import os
import sys
import uuid

import pcbnew

from router import Router

VERSION = sys.argv[1] if len(sys.argv) > 1 else "plugin"
assert VERSION in ("plugin", "soldered"), __doc__
PLUGIN = VERSION == "plugin"
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), VERSION)
OUT = os.path.join(HERE, "pitch_detector.kicad_pcb")
FPLIB = "/usr/share/kicad/footprints/"

W, H = 90.0, 90.0
WIDTHS = {"+5V": 0.8, "+3V3": 0.4, "GND": 0.4, "BAT+": 1.0, "VBAT": 0.8, "MIC_VCC": 0.4,
          "SPK1": 0.6, "SPK2": 0.6}
POWER = ("GND", "+5V", "+3V3")


def symbol_path(ref):
    """Link a footprint to its symbol in pitch_detector.kicad_sch: the same
    stable UUID that pcb/generate_schematic.py gives the symbol."""
    ns = uuid.UUID("3f0a7c52-9d1b-4a86-8e27-c41d7b905e63")
    return pcbnew.KIID_PATH("/" + str(uuid.uuid5(ns, "symbol/" + ref)))


def mm(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


board = pcbnew.BOARD()
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)

nets = {}


def net(name):
    """Board net for a circuit net. Named as KiCad names them from the
    schematic: "/AUDIO" for a net label on the sheet; power symbols and
    unconnected-(...) pins as they are."""
    if name not in POWER and not name.startswith("unconnected-("):
        name = "/" + name
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]


# ---------------------------------------------------------------- parts ---
NANO_D = ["D12", "D11", "D10", "D9", "D8", "D7", "D6", "D5", "D4", "D3",
          "D2", "GND", "RST", "RX0", "TX1"]            # USB end first
NANO_A = ["D13", "3V3", "REF", "A0", "A1", "A2", "A3", "A4", "A5", "A6",
          "A7", "5V", "RST", "GND", "VIN"]
SCREEN = ["LED-", "LED+", "SD_CS", "MOSI", "MISO", "SCK", "CS", "SCL", "SDA",
          "A0", "RESET", "NC1", "NC2", "NC3", "VCC", "GND"]
AMP = ["DIN", "GAIN_SLOT", "GND", "SD_MODE", "NC", "NC", "VDD", "VDD", "OUTP", "OUTN", "GND",
       "NC", "NC", "LRCLK", "GND", "BCLK", "EP"]           # MAX98357AETE+T
MIC = ["OUT", "GND", "VCC"]
AMP_MODULE = ["LRC", "BCLK", "DIN", "GAIN", "SD", "GND", "VIN"]
# ATmega328P-AU, TQFP-32, pins 1 to 32 with Arduino's names (Microchip DS40002061)
CHIP = ["D3", "D4", "GND", "VCC", "GND", "VCC", "XTAL1", "XTAL2", "D5", "D6", "D7", "D8", "D9", "D10", "D11", "D12",
        "D13", "AVCC", "ADC6", "AREF", "GND", "ADC7", "A0", "A1", "A2", "A3", "A4", "A5", "RESET", "RX", "TX", "D2"]

# Where the modules plug in: pin 1 of each socket
NANO_XA, NANO_XD, NANO_Y = 2.7, 17.94, 5.5            # USB socket at the board's top edge
SCREEN_X, SCREEN_Y = 21.6, 12.5
MIC_X, MIC_Y = 59.46, 86.2
AMP_X, AMP_Y = 73.1, 23.0            # pins run to the right; screw terminal toward the top edge


def pinmap(ref, names, netmap):
    """Pad number -> net. Unused pins get KiCad's own name for a pin with
    nothing connected, as the schematic gives them."""
    return {str(i + 1): netmap.get(n, f"unconnected-({ref}-{n}-Pad{i + 1})")
            for i, n in enumerate(names)}


def unused(ref, pins):
    return {str(n): f"unconnected-({ref}-{name}-Pad{n})" if name != str(n) else
            f"unconnected-({ref}-Pad{n})" for n, name in pins.items()}


SOCKET = ("Connector_PinSocket_2.54mm", "PinSocket_1x%02d_P2.54mm_Vertical")
R = ("Resistor_SMD", "R_0805_2012Metric")
C = ("Capacitor_SMD", "C_0805_2012Metric")
SLIDE = ("Button_Switch_THT", "SW_CK_JS202011AQN_DPDT_Angled")


def socket(ref, value, n, lcsc, x, y, rot, pins):
    return (ref, value, SOCKET[0], SOCKET[1] % n, lcsc, x, y, rot, pins)


# The converter and the amplifier chip are laid out as blocks, then moved into place.
def cv(x, y):
    return round(x - 30, 3), round(y + 19.5, 3)


def am(x, y):
    return round(164 - x, 3), round(89.5 - y, 3)


# (ref, value, lib, footprint, lcsc, x, y, rotation, {pad: net})
PARTS = [
    socket("J3", "Screen 1x16 F", 16, "C22373902", SCREEN_X, SCREEN_Y, 0, pinmap("J3", SCREEN, {
        "LED-": "GND", "LED+": "LED+", "CS": "GND", "SCL": "SCL", "SDA": "SDA", "A0": "DC",
        "RESET": "TFT_RST", "VCC": "+3V3", "GND": "GND"})),
    ("J7", "Speaker (JST PH)", "Connector_JST", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "C131337",
     *am(88.0, 5.2), 0, {"1": "SPK1", "2": "SPK2"}),
    ("J8", "Battery 3xAA 4.5V", "TerminalBlock_Phoenix",
     "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal", "C474881",
     28.0, H - 7.4, 0, {"1": "BAT+", "2": "GND"}),
    # Screen: level shifter (its B side faces the screen) and backlight resistor
    ("U1", "SN74LVC245A", "Package_SO", "TSSOP-20_4.4x6.5mm_P0.65mm", "C7848", 40.5, 35.5, 180,
     {"1": "+3V3", "2": "D13", "3": "D11", "4": "D9", "5": "D8", "6": "GND", "7": "GND", "8": "GND",
      "9": "GND", "10": "GND", "15": "TFT_RST", "16": "DC", "17": "SDA", "18": "SCL", "19": "GND",
      "20": "+3V3", **unused("U1", {11: "B8", 12: "B7", 13: "B6", 14: "B5"})}),
    ("C5", "100nF", *C, "C49678", 37.5, 41.5, 0, {"1": "+3V3", "2": "GND"}),
    # Cleans up the screen's clock where it enters U1 (C21 does the same at the amp)
    ("C22", "100pF", *C, "C1790", 47.2, 37.77, 0, {"1": "D13", "2": "GND"}),
    ("R3", "100", *R, "C17408", 26.6, 15.04, 180, {"1": "+5V", "2": "LED+"}),
    # Knob and button on the face, power switch with its lever over the top edge
    ("RV1", "10k knob", "Potentiometer_THT", "Potentiometer_Alps_RK09K_Single_Vertical", "C470294",
     15.5, 79.0, 90, {"1": "+5V", "2": "KNOB", "3": "GND", "MP": "GND"}),
    ("SW1", "Guitar/piano", "Button_Switch_SMD", "SW_SPST_PTS645", "C127509", 79.0, 66.0, 0,
     {"1": "MODE", "2": "GND"}),
    ("SW2", "JS202011AQN", *SLIDE, "C221662", 47.5, 4.8, 180,
     {"1": "VBAT", "2": "EN", "3": "GND", **unused("SW2", {4: "4", 5: "5", 6: "6"})}),
    # Battery: reverse protection, then the boost converter
    ("Q1", "AO3401A", "Package_TO_SOT_SMD", "SOT-23", "C15127", *cv(70.0, 53.0), 0,
     {"1": "GND", "2": "VBAT", "3": "BAT+"}),
    ("C7", "22uF", *C, "C45783", *cv(66.4, 44.2), 180, {"1": "VBAT", "2": "GND"}),
    ("L1", "1uH", "Inductor_SMD", "L_Sunlord_SWPA4030S", "C42193", *cv(70.0, 48.0), 0,
     {"1": "VBAT", "2": "SW"}),
    ("U2", "TPS61023", "Package_TO_SOT_SMD", "SOT-563", "C919459", *cv(70.0, 43.0), 0,
     {"1": "FB", "2": "EN", "3": "VBAT", "4": "GND", "5": "SW", "6": "+5V"}),
    ("R4", "732k", *R, "C17816", *cv(69.2, 39.9), 270, {"1": "+5V", "2": "FB"}),
    ("R5", "100k", *R, "C96346", *cv(66.7, 39.9), 90, {"1": "FB", "2": "GND"}),
    ("C8", "22uF", *C, "C45783", *cv(73.6, 43.0), 270, {"1": "+5V", "2": "GND"}),
    ("C9", "22uF", *C, "C45783", *cv(76.0, 43.0), 270, {"1": "+5V", "2": "GND"}),
]
REF_POS = {**{r: None for r in ("J1", "J2", "J3", "J4", "J5", "J6", "J7", "J8", "J9", "RV1", "SW1", "SW2", "MK1")},
           "U1": (40.5, 31.1), "C5": (37.5, 43.2), "C22": (47.2, 39.4), "R3": (26.5, 16.8), "Q1": cv(72.4, 54.6), "C7": cv(63.8, 44.2),
           "L1": cv(73.6, 48), "U2": cv(66.6, 42.2), "R4": cv(69.2, 37.5), "R5": cv(66.7, 37.5),
           "C8": cv(73.6, 45.4), "C9": cv(76.0, 45.4)}

if PLUGIN:
    PARTS += [
        socket("J1", "Nano D-row 1x15 F", 15, "C22373901", NANO_XD, NANO_Y, 0, pinmap("J1", NANO_D, {
            "D11": "D11", "D9": "D9", "D8": "D8", "D5": "DIN", "D4": "LRC", "D3": "BCLK",
            "D2": "MODE", "GND": "GND"})),
        socket("J2", "Nano A-row 1x15 F", 15, "C22373901", NANO_XA, NANO_Y, 0, pinmap("J2", NANO_A, {
            "D13": "D13", "3V3": "+3V3", "A0": "AUDIO", "A1": "KNOB", "5V": "+5V", "GND": "GND"})),
        socket("J4", "Amp 1x7 F", 7, "C22373893", AMP_X, AMP_Y, 90, pinmap("J4", AMP_MODULE, {
            "LRC": "LRC", "BCLK": "BCLK", "DIN": "DIN", "GND": "GND", "VIN": "+5V"})),
        socket("J5", "Mic 1x3 F", 3, "C22373889", MIC_X, MIC_Y, 90, pinmap("J5", MIC, {
            "OUT": "MIC_OUT", "GND": "GND", "VCC": "MIC_VCC"})),
        # Speaker: two short wires from the amp's screw terminal to J6, the speaker's plug in J7
        socket("J6", "From amp 1x2 F", 2, "C22373888", 79.0, 2.2, 90, {"1": "SPK1", "2": "SPK2"}),
        ("C6", "22uF", *C, "C45783", 79.5, 27.0, 180, {"1": "+5V", "2": "GND"}),
        ("C21", "100pF", *C, "C1790", 75.64, 26.7, 270, {"1": "BCLK", "2": "GND"}),
        ("C3", "100nF", *C, "C49678", 7.0, 35.0, 270, {"1": "+5V", "2": "GND"}),
        # Microphone filter and its quiet supply
        ("R1", "680", *R, "C17798", 59.5, 81.7, 90, {"1": "MIC_OUT", "2": "FILT1"}),
        ("C1", "220nF", *C, "C5378", 59.5, 77.8, 90, {"1": "FILT1", "2": "GND"}),
        ("R2", "680", *R, "C17798", 56.4, 80.75, 180, {"1": "FILT1", "2": "AUDIO"}),
        ("C2", "220nF", *C, "C5378", 55.45, 77.4, 90, {"1": "AUDIO", "2": "GND"}),
        ("C4", "22uF", *C, "C45783", 64.54, 82.0, 90, {"1": "MIC_VCC", "2": "GND"}),
        ("R6", "100", *R, "C17408", 67.4, 82.0, 90, {"1": "MIC_VCC", "2": "+5V"}),
    ]
    REF_POS.update({"C6": (79.5, 28.4), "C21": (75.64, 29.2), "C3": (8.9, 35), "R1": (61.7, 81.7), "C1": (61.7, 77.8), "R2": (56.4, 82.6),
                    "C2": (53.4, 77.4), "C4": (64.5, 79.6), "R6": (67.4, 79.6)})
else:
    PARTS += [
        ("U4", "ATmega328P-AU", "Package_QFP", "TQFP-32_7x7mm_P0.8mm", "C14877", 11.5, 27.0, 90, pinmap("U4", CHIP, {
            "D3": "BCLK", "D4": "LRC", "GND": "GND", "VCC": "+5V", "AVCC": "+5V", "XTAL1": "XTAL1", "XTAL2": "XTAL2",
            "D5": "DIN", "D8": "D8", "D9": "D9", "D11": "D11", "D12": "D12", "D13": "D13", "AREF": "AREF",
            "A0": "AUDIO", "A1": "KNOB", "RESET": "RESET", "D2": "MODE"})),
        ("Y1", "16MHz", "Crystal", "Crystal_SMD_3225-4Pin_3.2x2.5mm", "C164049", 14.0, 35.0, 0,
         {"1": "XTAL1", "2": "GND", "3": "XTAL2", "4": "GND"}),
        ("C11", "22pF", *C, "C1804", 10.0, 36.0, 180, {"1": "XTAL1", "2": "GND"}),
        ("C12", "22pF", *C, "C1804", 17.8, 34.2, 0, {"1": "XTAL2", "2": "GND"}),
        ("C3", "100nF", *C, "C49678", 8.8, 33.4, 180, {"1": "+5V", "2": "GND"}),
        ("C14", "100nF", *C, "C49678", 14.6, 19.2, 90, {"1": "+5V", "2": "GND"}),
        ("C13", "100nF", *C, "C49678", 11.4, 19.2, 90, {"1": "AREF", "2": "GND"}),
        ("R8", "10k", *R, "C17414", 3.4, 27.0, 0, {"1": "+5V", "2": "RESET"}),
        # Programming port: pins on its short side, holes toward the top edge
        ("J9", "Programming 2x3 F", "Connector_PinSocket_2.54mm", "PinSocket_2x03_P2.54mm_Horizontal", "C56182",
         13.54, 13.2, 270, {"1": "D12", "2": "+5V", "3": "D13", "4": "D11", "5": "RESET", "6": "GND"}),
        # 3.3 V for the screen and the level shifter
        ("U5", "XC6206P332MR", "Package_TO_SOT_SMD", "SOT-23", "C5446", 12.0, 41.5, 0,
         {"1": "GND", "2": "+3V3", "3": "+5V"}),
        ("C15", "1uF", *C, "C28323", 15.6, 41.5, 270, {"1": "+5V", "2": "GND"}),
        ("C19", "1uF", *C, "C28323", 8.4, 41.5, 90, {"1": "+3V3", "2": "GND"}),
        # Amplifier: outputs toward the speaker's plug, supply pins to the left. R7 makes it play
        # left + right; with GAIN_SLOT open the gain is 9 dB, as on the module.
        ("U3", "MAX98357A", "Package_DFN_QFN", "TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm", "C910544",
         *am(87.0, 12.0), 270, pinmap("U3", AMP, {
             "DIN": "DIN", "GND": "GND", "SD_MODE": "SD_MODE", "VDD": "+5V", "OUTP": "SPK1", "OUTN": "SPK2",
             "LRCLK": "LRC", "BCLK": "BCLK", "EP": "GND"})),
        ("C10", "100nF", *C, "C49678", *am(90.4, 11.6), 270, {"1": "+5V", "2": "GND"}),
        ("C6", "22uF", *C, "C45783", *am(90.4, 15.8), 90, {"1": "+5V", "2": "GND"}),
        ("C21", "100pF", *C, "C1790", 81.4, 76.75, 0, {"1": "BCLK", "2": "GND"}),
        ("R7", "1M", *R, "C17514", *am(87.0, 16.8), 0, {"1": "+5V", "2": "SD_MODE"}),
        # Microphone capsule, its bias (R9, C16, R10) and its amplifier: gain 1 + R13/R14 = 68
        ("MK1", "GMI9767P", "pitch_detector", "Mic_9.7mm", "C234014", 62.0, 74.0, 0, {"1": "GND", "2": "MIC_RAW"}),
        ("R9", "1k", *R, "C17513", 68.6, 62.0, 90, {"1": "MIC_VCC", "2": "BIAS"}),
        ("C16", "22uF", *C, "C45783", 65.8, 62.0, 270, {"1": "BIAS", "2": "GND"}),
        ("R10", "2.2k", *R, "C17520", 65.8, 66.2, 270, {"1": "BIAS", "2": "MIC_RAW"}),
        ("C17", "100nF", *C, "C49678", 61.6, 66.6, 180, {"1": "MIC_RAW", "2": "MIC_IN"}),
        ("R11", "1M", *R, "C17514", 61.6, 63.8, 180, {"1": "BIAS", "2": "MIC_IN"}),
        ("R12", "1M", *R, "C17514", 61.6, 61.2, 0, {"1": "MIC_IN", "2": "GND"}),
        ("U6", "MAX4466", "Package_TO_SOT_SMD", "SOT-353_SC-70-5", "C7456762", 57.0, 64.8, 180,
         {"1": "MIC_IN", "2": "GND", "3": "MIC_FB", "4": "MIC_OUT", "5": "MIC_VCC"}),
        ("C20", "100nF", *C, "C49678", 53.4, 66.6, 180, {"1": "MIC_VCC", "2": "GND"}),
        ("R13", "100k", *R, "C96346", 57.0, 61.2, 180, {"1": "MIC_FB", "2": "MIC_OUT"}),
        ("R14", "1.5k", *R, "C4310", 57.0, 58.6, 180, {"1": "MIC_FB", "2": "MIC_LOW"}),
        ("C18", "22uF", *C, "C45783", 52.8, 58.6, 180, {"1": "MIC_LOW", "2": "GND"}),
        ("C4", "22uF", *C, "C45783", 53.4, 69.2, 180, {"1": "MIC_VCC", "2": "GND"}),
        ("R6", "100", *R, "C17408", 53.4, 71.8, 180, {"1": "MIC_VCC", "2": "+5V"}),
        # Noise filter
        ("R1", "680", *R, "C17798", 52.4, 75.0, 0, {"1": "MIC_OUT", "2": "FILT1"}),
        ("C1", "220nF", *C, "C5378", 52.4, 77.6, 180, {"1": "FILT1", "2": "GND"}),
        ("R2", "680", *R, "C17798", 52.4, 80.2, 180, {"1": "FILT1", "2": "AUDIO"}),
        ("C2", "220nF", *C, "C5378", 52.4, 82.8, 0, {"1": "AUDIO", "2": "GND"}),
    ]
    REF_POS.update({"U4": (11.5, 27.0), "Y1": (14.0, 37.5), "C11": (10.0, 37.7), "C12": (18.0, 36.0), "C3": (5.9, 33.4),
                    "C14": (16.7, 19.2), "C13": (9.4, 19.2), "R8": (3.4, 25.2), "U5": (12.0, 39.2),
                    "C15": (15.6, 44.0), "C19": (8.4, 44.0), "U3": (80.3, 79.0), "C21": (81.4, 75.2), "C10": am(90.4, 9.2),
                    "C6": (71.7, 73.7), "R7": am(87.0, 18.5), "R9": (68.6, 59.6), "C16": (65.8, 59.6),
                    "R10": (67.8, 66.2), "C17": (61.6, 68.2), "R11": (61.6, 65.2), "R12": (61.6, 59.7),
                    "U6": (57.0, 67.0), "C20": (50.6, 66.6), "R13": (54.3, 61.2), "R14": (57.0, 57.1),
                    "C18": (52.8, 57.0), "C4": (50.6, 69.2), "R6": (50.6, 71.8), "R1": (49.6, 75.0),
                    "C1": (49.6, 77.6), "R2": (49.6, 80.2), "C2": (49.6, 82.8)})

# Pin-1-anchored parts: place so that pad "1" lands exactly on (x, y).
ANCHOR_PIN1 = {"J1", "J2", "J3", "J4", "J5", "J6", "J7", "J9", "RV1", "SW2"}


def make_capsule():
    """Footprint for the 9.7 mm microphone capsule, which KiCad doesn't have: two pins 2.54 mm
    apart (1 = the one joined to its can), drawn centred. In pcb/soldered/pitch_detector.pretty."""
    lib = os.path.join(HERE, "pitch_detector.pretty")
    os.makedirs(lib, exist_ok=True)
    pads = "".join(f'''
\t(pad "{n}" thru_hole {kind} (at {x} 0) (size 1.6 1.6) (drill 0.9) (layers "*.Cu" "*.Mask"))'''
                   for n, kind, x in ((1, "rect", -1.27), (2, "circle", 1.27)))
    rings = "".join(f'''
\t(fp_circle (center 0 0) (end {r} 0) (stroke (width {w}) (type solid)) (fill no) (layer "{layer}"))'''
                    for r, w, layer in ((4.85, .1, "F.Fab"), (5.0, .12, "F.SilkS"), (5.2, .05, "F.CrtYd")))
    with open(os.path.join(lib, "Mic_9.7mm.kicad_mod"), "w") as f:
        f.write('''(footprint "Mic_9.7mm" (version 20241229) (generator "generate_pcb.py") (layer "F.Cu")
\t(descr "Electret microphone capsule, 9.7 mm, 2 pins") (attr through_hole)
\t(property "Reference" "REF**" (at 0 -6 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
\t(property "Value" "Mic_9.7mm" (at 0 6 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))'''
                + rings + pads + "\n)\n")
    return lib


if not PLUGIN:
    CAPSULE_LIB = make_capsule()

footprints = {}
for ref, value, lib, name, lcsc, x, y, rot, padnets in PARTS:
    fp = pcbnew.FootprintLoad(CAPSULE_LIB if lib == "pitch_detector" else FPLIB + lib + ".pretty", name)
    assert fp is not None, name
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetPath(symbol_path(ref))
    fp.SetSheetname("Root")
    fp.SetSheetfile("pitch_detector.kicad_sch")
    fp.SetReference(ref)
    fp.SetValue(value)
    fp.SetOrientationDegrees(rot)
    fp.SetPosition(mm(x, y))
    if ref in ANCHOR_PIN1:
        p1 = next(p for p in fp.Pads() if p.GetNumber() == "1")
        d = p1.GetPosition() - fp.GetPosition()
        fp.SetPosition(mm(x, y) - d)
    fp.SetField("LCSC", lcsc)
    fp.GetFieldByName("LCSC").SetVisible(False)
    fp.Reference().SetTextSize(mm(0.8, 0.8))
    fp.Reference().SetTextThickness(pcbnew.FromMM(0.12))
    if ref in REF_POS:
        if REF_POS[ref] is None:
            fp.Reference().SetVisible(False)
        else:
            fp.Reference().SetPosition(mm(*REF_POS[ref]))
            fp.Reference().SetTextAngleDegrees(0)
    for p in fp.Pads():
        if p.GetNumber() in padnets:
            p.SetNet(net(padnets[p.GetNumber()]))
    if ref == "RV1":          # KiCad has no 3D model of this knob: pcb/models.py draws one
        m = pcbnew.FP_3DMODEL()
        m.m_Filename = "${KIPRJMOD}/../3d/knob.wrl"
        fp.Models().clear()
        fp.Add3DModel(m)
    if ref == "MK1":
        m = pcbnew.FP_3DMODEL()
        m.m_Filename = "${KIPRJMOD}/../3d/capsule.wrl"
        fp.Add3DModel(m)
    board.Add(fp)
    footprints[ref] = fp


def pad_xy(ref, num):
    p = next(p for p in footprints[ref].Pads() if p.GetNumber() == str(num))
    v = p.GetPosition()
    return round(pcbnew.ToMM(v.x), 2), round(pcbnew.ToMM(v.y), 2)


# Sanity-check the sockets' directions.
assert pad_xy("J3", 2) == (SCREEN_X, SCREEN_Y + 2.54), pad_xy("J3", 2)
if PLUGIN:
    assert pad_xy("J1", 2) == (NANO_XD, NANO_Y + 2.54), pad_xy("J1", 2)
    assert pad_xy("J4", 2) == (AMP_X + 2.54, AMP_Y), pad_xy("J4", 2)
    assert pad_xy("J5", 2) == (MIC_X + 2.54, MIC_Y), pad_xy("J5", 2)


# ------------------------------------------------------------- outline ---
def shape(kind, layer, width):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(kind)
    s.SetLayer(layer)
    s.SetWidth(pcbnew.FromMM(width))
    return s


def seg(x1, y1, x2, y2, layer=pcbnew.Edge_Cuts, width=0.1):
    s = shape(pcbnew.SHAPE_T_SEGMENT, layer, width)
    s.SetStart(mm(x1, y1))
    s.SetEnd(mm(x2, y2))
    board.Add(s)


RADIUS = 3.0
edge = [(RADIUS, 0), (W - RADIUS, 0)], [(W, RADIUS), (W, H - RADIUS)], \
       [(W - RADIUS, H), (RADIUS, H)], [(0, H - RADIUS), (0, RADIUS)]
for line in edge:
    for p, q in zip(line, line[1:]):
        seg(*p, *q)
for cx, cy, a in [(RADIUS, RADIUS, 180), (W - RADIUS, RADIUS, 270),
                  (W - RADIUS, H - RADIUS, 0), (RADIUS, H - RADIUS, 90)]:
    s = shape(pcbnew.SHAPE_T_ARC, pcbnew.Edge_Cuts, 0.1)
    s.SetCenter(mm(cx, cy))
    s.SetStart(mm(cx + RADIUS * math.cos(math.radians(a)), cy + RADIUS * math.sin(math.radians(a))))
    s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T))
    board.Add(s)

HOLES = [(25.0, 4.0), (86.5, 29.0), (3.5, 50.0), (3.5, H - 3.5), (W - 3.5, H - 3.5)]
for i, (x, y) in enumerate(HOLES):
    fp = pcbnew.FootprintLoad(FPLIB + "MountingHole.pretty", "MountingHole_3.2mm_M3")
    fp.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_3.2mm_M3"))
    fp.SetBoardOnly(True)       # not in the schematic
    fp.SetReference(f"H{i + 1}")
    fp.SetPosition(mm(x, y))
    fp.Reference().SetVisible(False)
    board.Add(fp)

# -------------------------------------------------------------- tracks ---
F, B = pcbnew.F_Cu, pcbnew.B_Cu
router = Router(W, H)
for x, y in HOLES:
    router.keepout.append((x - 1.6, y - 1.6, x + 1.6, y + 1.6, 1.6))   # leave room for a screw head

pad_index = {}                  # (ref, pad) -> its place in the router's list for the net
nc = 0
for ref, fp in footprints.items():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        box = tuple(pcbnew.ToMM(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
        layer = 0 if p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD else None
        name = p.GetNetname()
        if not name:
            nc += 1
            name = f"none{nc}"
        pad_index.setdefault((ref, p.GetNumber()), len(router.pads.get(name, [])))
        router.add_pad(name, layer, box)


def board_net(name):
    return name if name in POWER else "/" + name


def track(points, name, width, layer=F):
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(mm(x1, y1))
        t.SetEnd(mm(x2, y2))
        t.SetWidth(pcbnew.FromMM(width))
        t.SetLayer(layer)
        t.SetNet(net(name))
        board.Add(t)


def via(x, y, name, size=0.8, drill=0.4):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(mm(x, y))
    v.SetDrill(pcbnew.FromMM(drill))
    v.SetWidth(F, pcbnew.FromMM(size))
    v.SetNet(net(name))
    board.Add(v)


def fixed(points, name, width):
    """A hand-placed track, which the router then works around."""
    track(points, name, width)
    for p, q in zip(points, points[1:]):
        router.add_line(board_net(name), 0, *p, *q, width)


def zone(points, name, layer, clearance, priority=0, solid=False):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net(name))
    z.SetLocalClearance(pcbnew.FromMM(clearance))
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetAssignedPriority(priority)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid else pcbnew.ZONE_CONNECTION_THERMAL)
    o = z.Outline()
    o.NewOutline()
    for x, y in points:
        o.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    board.Add(z)


# The converter's fast, high-current paths, kept short and wide.
P = pad_xy
fixed([P("U2", 5), cv(70.0, 43.0), cv(70.0, 44.5), cv(71.5, 46.0), P("L1", 2)], "SW", 0.3)
fixed([P("U2", 3), cv(68.5, 43.5), cv(68.5, 48.0)], "VBAT", 0.35)
fixed([P("U2", 2), cv(67.8, 43.0)], "EN", 0.25)
fixed([P("U2", 1), cv(69.2, 42.4), P("R4", 2)], "FB", 0.25)
fixed([P("U2", 4), cv(72.6, 43.5), P("C8", 2), P("C9", 2)], "GND", 0.35)
fixed([P("Q1", 2), (cv(67.4, 0)[0], P("Q1", 2)[1]), cv(67.4, 49.0), P("L1", 1)], "VBAT", 0.8)
fixed([P("Q1", 3), cv(73.0, 53.0)], "BAT+", 0.8)
if not PLUGIN:
    fixed([P("U3", 9), am(87.75, 9.6), am(88.0, 9.35), P("J7", 1)], "SPK1", 0.3)
    fixed([P("U3", 10), am(87.25, 9.3), am(86.0, 8.05), P("J7", 2)], "SPK2", 0.3)
    fixed([P("U3", 7), am(89.0, 11.75), am(89.8, 12.55), P("C10", 1)], "+5V", 0.25)
    fixed([P("U3", 8), am(89.0, 11.25), am(89.0, 11.75)], "+5V", 0.25)
    for pin in (3, 11, 15):         # ground pins, by way of the pad underneath
        fixed([am(87.0, 12.0), P("U3", pin)], "GND", 0.25)
    via(*am(87.0, 12.0), "GND", 0.5, 0.3)       # grounds and cools the chip through its middle pad
    router.copper.append(("GND", None, *am(87.0, 12.0), *am(87.0, 12.0), 0.25))
for x1, y1, x2, y2, name in [(70.4, 38.2, 77.2, 42.62, "+5V"), (68.3, 38.2, 71.0, 39.6, "+5V"),
                             (66.8, 43.9, 69.0, 49.8, "VBAT")]:
    (x1, y1), (x2, y2) = cv(x1, y1), cv(x2, y2)
    zone([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], name, F, 0.2, priority=2, solid=True)
    router.copper.append((board_net(name), 0, x1, y1, x2, y2, 0.0))
GND_VIAS = [(72.4, 45.0), (73.6, 46.0), (75.2, 46.0), (64.4, 45.6), (64.4, 43.0)]
for x, y in (cv(*v) for v in GND_VIAS):
    via(x, y, "GND")
    router.copper.append(("GND", None, x, y, x, y, 0.4))

router.add_pad("/EN", 0, (*cv(67.7, 42.9), *cv(67.9, 43.1)))        # carry on from the end of that track
router.add_pad("/BAT+", 0, (*cv(72.9, 52.9), *cv(73.1, 53.1)))
joined = {"/BAT+": [[pad_index["Q1", "3"], len(router.pads["/BAT+"]) - 1]],
          "/EN": [[pad_index["U2", "2"], len(router.pads["/EN"]) - 1]],
          "/FB": [[pad_index["U2", "1"], pad_index["R4", "2"]]],
          "/SW": [[pad_index["U2", "5"], pad_index["L1", "2"]]],
          "/VBAT": [[pad_index[p] for p in (("U2", "3"), ("L1", "1"), ("C7", "1"), ("Q1", "2"))]],
          "+5V": [[pad_index[p] for p in (("U2", "6"), ("R4", "1"), ("C8", "1"), ("C9", "1"))]],
          "GND": [[pad_index[p] for p in (("U2", "4"), ("C8", "2"), ("C9", "2"))]]}
if not PLUGIN:
    joined["/SPK1"] = [[pad_index["U3", "9"], pad_index["J7", "1"]]]
    joined["/SPK2"] = [[pad_index["U3", "10"], pad_index["J7", "2"]]]
    joined["+5V"].append([pad_index[p] for p in (("U3", "7"), ("U3", "8"), ("C10", "1"))])
    joined["GND"].append([pad_index["U3", p] for p in ("3", "11", "15", "17")])
ORDER = ["XTAL1", "XTAL2", "MIC_IN", "MIC_FB", "MIC_RAW", "MIC_LOW", "BIAS", "FB", "EN", "MIC_OUT", "FILT1", "AUDIO", "MIC_VCC", "SPK1", "SPK2", "SD_MODE", "BAT+", "VBAT", "LED+",
         "SCL", "SDA", "DC", "TFT_RST", "D8", "D9", "D11", "D13", "LRC", "BCLK", "DIN", "MODE",
         "KNOB", "AREF", "D12", "RESET", "+3V3", "+5V", "GND"]
ORDER = [n for n in ORDER if board_net(n) in router.pads]
stubs = [], []
if not PLUGIN:              # crowded: ground pads go straight down to the ground pour
    stubs = router.drop("GND", skip={i for g in joined["GND"] for i in g})
    ORDER.remove("GND")
tracks, vias = router.route([board_net(n) for n in ORDER],
                            lambda n: WIDTHS.get(n.lstrip("/"), 0.25), joined,
                            avoid={(board_net(n), pad_index["U2", p]) for n, p in
                                   (("FB", "1"), ("EN", "2"), ("VBAT", "3"), ("GND", "4"), ("SW", "5"), ("+5V", "6"))} |
                                  {("/BAT+", pad_index["Q1", "3"])} |
                                  (set() if PLUGIN else {("+5V", pad_index["U3", "7"]), ("+5V", pad_index["U3", "8"])}))
tracks, vias = stubs[0] + tracks, stubs[1] + vias
for name, layer, x1, y1, x2, y2, w in tracks:
    track([(x1, y1), (x2, y2)], name.lstrip("/"), w, (F, B)[layer])
for name, x, y in vias:
    via(x, y, name.lstrip("/"))
print(f"routed {len(ORDER)} nets: {len(tracks)} tracks, {len(vias)} vias")

# ------------------------------------------------------- ground pours ---
for layer in (F, B):
    zone([(0, 0), (W, 0), (W, H), (0, H)], "GND", layer, 0.25)
# Vias that tie the two pours together, wherever there is room
_m, room = router.blocked("GND", 0.4)
n = 0
for i in range(4, int(W), 9):
    for j in range(4, int(H), 9):
        a, b = round(i / 0.2), round(j / 0.2)
        if not room[a, b]:
            via(i, j, "GND")
            n += 1
print(f"{n} ground vias")


# ------------------------------------------------------------- silkscreen ---
def text(s, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(mm(x, y))
    t.SetLayer(layer)
    t.SetTextSize(mm(size, size))
    t.SetTextThickness(pcbnew.FromMM(size * 0.15))
    t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    board.Add(t)


def box(x1, y1, x2, y2):
    for p, q in [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]:
        seg(*p, *q, layer=pcbnew.F_SilkS, width=0.15)


# Module outlines, so it's obvious which way each one plugs in
box(SCREEN_X - 1.6, SCREEN_Y - 4.0, SCREEN_X + 48.4, SCREEN_Y + 42.0)
text("SCREEN", 47, 20.5, 2.0)
text("KMR-1.8 SPI, plugs in here, picture facing up", 47, 24, 1.0)
text("LED-", 25.2, 11.4, 0.8)
text("GND", 24.3, SCREEN_Y + 15 * 2.54, 0.8)
text("TUNER / SPEED", 18, 86.0, 1.0)
text("left: tuner", 18, 87.8, 0.8)
text("+", P("J8", 1)[0], 76.0, 1.5)
text("-", P("J8", 2)[0], 76.0, 1.5)
text("3 x AA", 30.5, 74.0, 0.9)
text("GUITAR / PIANO", 79, 61.6, 0.9)
text("ON", 50.6, 4.6, 0.9)
text("OFF", 38.8, 4.6, 0.9)
text("SPEAKER", 77.0, 88.7, 0.9)
if PLUGIN:
    text("ARDUINO NANO", 10.3, 20, 1.0)
    text("USB at this edge", 10.6, 22.5, 0.9)
    text("D13", 5.7, NANO_Y, 0.8)
    text("D12", 15.5, NANO_Y, 0.8)
    text("VIN", 5.6, NANO_Y + 35.56, 0.8)
    text("TX1", 15.5, NANO_Y + 35.56, 0.8)
    text("AMP", 80.7, 13.0, 1.8)
    text("parts facing up", 80.7, 16.0, 0.8)
    text("LRC", AMP_X, 20.7, 0.8)
    text("VIN", AMP_X + 6 * 2.54, 20.7, 0.8)
    text("FROM AMP", 80.3, 4.6, 0.8)
    box(54.4, 66.8, 69.6, 87.8)
    text("MICROPHONE", 62, 68.4, 1.0)
    text("faces up", 62, 70.2, 0.9)
    for i, name in enumerate(MIC):
        text(name, MIC_X + i * 2.54, 89.0, 0.8)
else:
    text("PROGRAM", 6.0, 16.6, 0.8)
    for n, name in ((1, "MISO"), (3, "SCK"), (5, "RST")):      # upper holes
        text(name, P("J9", n)[0], 15.4, 0.8)
text("Pitch detector", 80.5 if not PLUGIN else 80, 45 if PLUGIN else 20, 1.1)
text(VERSION, 80.5 if not PLUGIN else 80, 47 if PLUGIN else 22, 0.9)
B_SILK = pcbnew.B_SilkS
text("Pitch detector", 47, 46, 3.0, B_SILK)
text("guitar and piano tuner, metronome", 47, 51, 1.5, B_SILK)
text("3 x AA (4.5 V) or USB" if PLUGIN else "3 x AA (4.5 V)", 47, 54.5, 1.5, B_SILK)

# Save, then reload to fill the ground pours (filling a board built in
# memory crashes pcbnew).
pcbnew.SaveBoard(OUT, board)
filled = pcbnew.LoadBoard(OUT)
pcbnew.ZONE_FILLER(filled).Fill(filled.Zones())


def join_patches(b):
    """Tracks can cut the ground pour into patches. Find patches that are not joined to the
    rest, and put a via where one lies over (or under) another. Returns how many it added."""
    patches = []
    for z in b.Zones():
        if z.GetNetname() == "GND":
            layer = z.GetLayer()
            poly = z.GetFilledPolysList(layer)
            for i in range(poly.OutlineCount()):
                one = pcbnew.SHAPE_POLY_SET(poly.Outline(i))
                for k in range(poly.HoleCount(i)):
                    one.AddHole(poly.Hole(i, k), 0)
                patches.append((layer, one))
    parent = list(range(len(patches)))

    def top(i):
        while parent[i] != i:
            i = parent[i]
        return i

    def touching(point, reach):
        return [i for i, (_layer, poly) in enumerate(patches)
                if poly.Collide(point, pcbnew.FromMM(reach))]

    ground = [(t.GetPosition(), 0.42) for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]
    ground += [(q.GetPosition(), 0.87) for q in b.GetPads()
               if q.GetNetname() == "GND" and q.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    for point, reach in ground:
        on = touching(point, reach)
        for i in on[1:]:
            parent[top(i)] = top(on[0])
    added = 0
    for a, c in zip(*(~room).nonzero()):
        point = mm(float(a) * 0.2, float(c) * 0.2)
        on = [i for i, (_layer, poly) in enumerate(patches) if poly.Contains(point)]
        if len(on) == 2 and top(on[0]) != top(on[1]):
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(point)
            v.SetDrill(pcbnew.FromMM(0.4))
            v.SetWidth(F, pcbnew.FromMM(0.8))
            v.SetNet(b.FindNet("GND"))
            b.Add(v)
            parent[top(on[0])] = top(on[1])
            added += 1
    return added


n = join_patches(filled)
if n:
    pcbnew.ZONE_FILLER(filled).Fill(filled.Zones())
print(f"{n} more vias to join patches of ground")
pcbnew.SaveBoard(OUT, filled)

# Board rules for KiCad's checks: what JLCPCB can make, with some margin.
pro = OUT.replace(".kicad_pcb", ".kicad_pro")
with open(pro) as fh:
    p = json.load(fh)
p["board"]["design_settings"]["rules"].update(
    min_clearance=0.13, min_track_width=0.2, min_through_hole_diameter=0.3,
    min_via_diameter=0.5, min_copper_edge_clearance=0.3, min_hole_to_hole=0.25,
    min_resolved_spokes=1)
p["net_settings"]["classes"][0].update(clearance=0.15, track_width=0.25, via_diameter=0.8, via_drill=0.4)
with open(pro, "w") as fh:
    json.dump(p, fh, indent=2)
    fh.write("\n")
print("wrote", OUT)
