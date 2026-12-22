"""Generate the Pitch Detector PCB (KiCad 9).

Usage:  python3 pcb/generate_pcb.py
Writes pcb/pitch_detector.kicad_pcb and pcb/pitch_detector.kicad_pro.
The matching schematic comes from pcb/generate_schematic.py; compare them with
    kicad-cli pcb drc --schematic-parity pcb/pitch_detector.kicad_pcb

The Nano, screen and microphone plug into sockets. The boost
converter follows TI's layout example (TPS61023 datasheet, figure 10-1).
pcb/router.py finds the other tracks.

Coordinates are in mm, origin at the board's top-left corner, y down.
"""
import json
import math
import os
import uuid

import pcbnew

from router import Router

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "pitch_detector.kicad_pcb")
FPLIB = "/usr/share/kicad/footprints/"

W, H = 100.0, 80.0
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

# Where the modules plug in: pin 1 of each socket
NANO_X, NANO_YD, NANO_YA = 5.5, 55.8, 55.8 + 15.24     # USB socket at the board's edge
SCREEN_X, SCREEN_Y = 11.0, 7.0
MIC_X, MIC_Y = 55.5, 75.0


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


# (ref, value, lib, footprint, lcsc, x, y, rotation, {pad: net})
PARTS = [
    socket("J1", "Nano D-row 1x15 F", 15, "C22373901", NANO_X, NANO_YD, 90, pinmap("J1", NANO_D, {
        "D13": "D13", "D11": "D11", "D9": "D9", "D8": "D8", "D5": "DIN", "D4": "LRC", "D3": "BCLK",
        "D2": "MODE", "GND": "GND"})),
    socket("J2", "Nano A-row 1x15 F", 15, "C22373901", NANO_X, NANO_YA, 90, pinmap("J2", NANO_A, {
        "D13": "D13", "3V3": "+3V3", "A0": "AUDIO", "A1": "KNOB", "5V": "+5V", "GND": "GND"})),
    socket("J3", "Screen 1x16 F", 16, "C22373902", SCREEN_X, SCREEN_Y, 0, pinmap("J3", SCREEN, {
        "LED-": "GND", "LED+": "LED+", "CS": "GND", "SCL": "SCL", "SDA": "SDA", "A0": "DC",
        "RESET": "TFT_RST", "VCC": "+3V3", "GND": "GND"})),
    socket("J5", "Mic 1x3 F", 3, "C22373889", MIC_X, MIC_Y, 90, pinmap("J5", MIC, {
        "OUT": "MIC_OUT", "GND": "GND", "VCC": "MIC_VCC"})),
    # Amplifier: outputs toward the speaker's plug, supply pins to the right. R7 makes it play
    # left + right; with GAIN_SLOT open the gain is 9 dB, as on the breadboard's module.
    ("U3", "MAX98357A", "Package_DFN_QFN", "TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm", "C910544",
     87.0, 12.0, 90, pinmap("U3", AMP, {"DIN": "DIN", "GND": "GND", "SD_MODE": "SD_MODE", "VDD": "+5V",
                                        "OUTP": "SPK1", "OUTN": "SPK2", "LRCLK": "LRC", "BCLK": "BCLK", "EP": "GND"})),
    ("C10", "100nF", *C, "C49678", 90.4, 11.6, 90, {"1": "+5V", "2": "GND"}),
    ("C6", "22uF", *C, "C45783", 90.4, 15.8, 270, {"1": "+5V", "2": "GND"}),
    ("R7", "1M", *R, "C17514", 87.0, 16.8, 180, {"1": "+5V", "2": "SD_MODE"}),
    ("J7", "Speaker (JST PH)", "Connector_JST", "JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", "C131337",
     88.0, 5.2, 180, {"1": "SPK1", "2": "SPK2"}),
    ("J8", "Battery 3xAA 4.5V", "TerminalBlock_Phoenix",
     "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal", "C474881",
     69.5, 7.4, 180, {"1": "BAT+", "2": "GND"}),
    # Microphone filter and its quiet supply
    ("R1", "680", *R, "C17798", 55.5, 70.5, 90, {"1": "MIC_OUT", "2": "FILT1"}),
    ("C1", "220nF", *C, "C5378", 55.5, 66.6, 90, {"1": "FILT1", "2": "GND"}),
    ("R2", "680", *R, "C17798", 52.4, 69.55, 180, {"1": "FILT1", "2": "AUDIO"}),
    ("C2", "220nF", *C, "C5378", 51.45, 66.2, 90, {"1": "AUDIO", "2": "GND"}),
    ("C4", "22uF", *C, "C45783", 60.58, 70.8, 90, {"1": "MIC_VCC", "2": "GND"}),
    ("R6", "100", *R, "C17408", 63.4, 70.8, 90, {"1": "MIC_VCC", "2": "+5V"}),
    # Screen: level shifter (its B side faces the screen) and backlight resistor
    ("U1", "SN74LVC245A", "Package_SO", "TSSOP-20_4.4x6.5mm_P0.65mm", "C7848", 30.0, 30.0, 180,
     {"1": "+3V3", "2": "D13", "3": "D11", "4": "D9", "5": "D8", "6": "GND", "7": "GND", "8": "GND",
      "9": "GND", "10": "GND", "15": "TFT_RST", "16": "DC", "17": "SDA", "18": "SCL", "19": "GND",
      "20": "+3V3", **unused("U1", {11: "B8", 12: "B7", 13: "B6", 14: "B5"})}),
    ("C5", "100nF", *C, "C49678", 27.0, 36.0, 0, {"1": "+3V3", "2": "GND"}),
    ("R3", "100", *R, "C17408", 16.0, 9.54, 180, {"1": "+5V", "2": "LED+"}),
    # Knob and switches. The switches' levers stick out of the right edge.
    ("RV1", "10k knob", "Potentiometer_THT", "Potentiometer_Alps_RK09K_Single_Vertical", "C351173",
     75.5, 27.0, 90, {"1": "+5V", "2": "KNOB", "3": "GND", "MP": "GND"}),
    ("SW1", "JS202011AQN", *SLIDE, "C221662", 95.2, 17.0, 90,
     {"1": "GND", "2": "MODE", **unused("SW1", {3: "PIANO", 4: "4", 5: "5", 6: "6"})}),
    ("SW2", "JS202011AQN", *SLIDE, "C221662", 95.2, 35.0, 90,
     {"1": "VBAT", "2": "EN", "3": "GND", **unused("SW2", {4: "4", 5: "5", 6: "6"})}),
    # Battery: reverse protection, then the boost converter
    ("Q1", "AO3401A", "Package_TO_SOT_SMD", "SOT-23", "C15127", 70.0, 53.0, 0,
     {"1": "GND", "2": "VBAT", "3": "BAT+"}),
    ("C7", "22uF", *C, "C45783", 66.4, 44.2, 180, {"1": "VBAT", "2": "GND"}),
    ("L1", "1uH", "Inductor_SMD", "L_Sunlord_SWPA4030S", "C42193", 70.0, 48.0, 0,
     {"1": "VBAT", "2": "SW"}),
    ("U2", "TPS61023", "Package_TO_SOT_SMD", "SOT-563", "C919459", 70.0, 43.0, 0,
     {"1": "FB", "2": "EN", "3": "VBAT", "4": "GND", "5": "SW", "6": "+5V"}),
    ("R4", "732k", *R, "C17816", 69.2, 39.9, 270, {"1": "+5V", "2": "FB"}),
    ("R5", "100k", *R, "C96346", 66.7, 39.9, 90, {"1": "FB", "2": "GND"}),
    ("C8", "22uF", *C, "C45783", 73.6, 43.0, 270, {"1": "+5V", "2": "GND"}),
    ("C9", "22uF", *C, "C45783", 76.0, 43.0, 270, {"1": "+5V", "2": "GND"}),
    # At the Nano
    ("C3", "100nF", *C, "C49678", 35.94, 75.6, 0, {"1": "+5V", "2": "GND"}),
]

# Pin-1-anchored parts: place so that pad "1" lands exactly on (x, y).
ANCHOR_PIN1 = {"J1", "J2", "J3", "J5", "J7", "RV1", "SW1", "SW2"}

# Where each reference label goes (None hides it; the board has its own labels).
REF_POS = {**{r: None for r in ("J1", "J2", "J3", "J5", "J7", "J8", "RV1", "SW1", "SW2")},
           "R1": (57.7, 70.5), "C1": (57.7, 66.6), "R2": (52.4, 71.4), "C2": (49.3, 66.2),
           "C4": (60.6, 68.5), "R6": (63.4, 68.5), "U1": (30, 25.6), "C5": (27, 37.7),
           "R3": (16.0, 11.3), "Q1": (72.4, 54.6), "C7": (63.8, 44.2), "L1": (73.6, 48),
           "U2": (66.6, 42.2), "R4": (69.2, 37.5), "R5": (66.7, 37.5), "C8": (73.6, 45.4),
           "C9": (76.0, 45.4), "C3": (39.0, 75.6), "C6": (90.4, 18.2),
           "C10": (90.4, 9.2), "U3": (83.9, 12.0), "R7": (87.0, 18.5)}

footprints = {}
for ref, value, lib, name, lcsc, x, y, rot, padnets in PARTS:
    fp = pcbnew.FootprintLoad(FPLIB + lib + ".pretty", name)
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
        m.m_Filename = "${KIPRJMOD}/3d/knob.wrl"
        fp.Models().clear()
        fp.Add3DModel(m)
    board.Add(fp)
    footprints[ref] = fp


def pad_xy(ref, num):
    p = next(p for p in footprints[ref].Pads() if p.GetNumber() == str(num))
    v = p.GetPosition()
    return round(pcbnew.ToMM(v.x), 2), round(pcbnew.ToMM(v.y), 2)


# Sanity-check the sockets' directions.
assert pad_xy("J1", 2) == (NANO_X + 2.54, NANO_YD), pad_xy("J1", 2)
assert pad_xy("J3", 2) == (SCREEN_X, SCREEN_Y + 2.54), pad_xy("J3", 2)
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

HOLES = [(3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5)]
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


def via(x, y, name):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(mm(x, y))
    v.SetDrill(pcbnew.FromMM(0.4))
    v.SetWidth(F, pcbnew.FromMM(0.8))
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
fixed([P("U2", 5), (70.0, 43.0), (70.0, 44.5), (71.5, 46.0), P("L1", 2)], "SW", 0.3)
fixed([P("U2", 3), (68.5, 43.5), (68.5, 48.0)], "VBAT", 0.35)
fixed([P("U2", 2), (67.8, 43.0)], "EN", 0.25)
fixed([P("U2", 1), (69.2, 42.4), P("R4", 2)], "FB", 0.25)
fixed([P("U2", 4), (72.6, 43.5), P("C8", 2), P("C9", 2)], "GND", 0.35)
fixed([P("Q1", 2), (67.4, P("Q1", 2)[1]), (67.4, 49.0), P("L1", 1)], "VBAT", 0.8)
fixed([P("Q1", 3), (73.0, 53.0)], "BAT+", 0.8)
fixed([P("U3", 9), (87.75, 9.6), (88.0, 9.35), P("J7", 1)], "SPK1", 0.3)
fixed([P("U3", 10), (87.25, 9.3), (86.0, 8.05), P("J7", 2)], "SPK2", 0.3)
fixed([P("U3", 7), (89.0, 11.75), (89.8, 12.55), P("C10", 1)], "+5V", 0.25)
fixed([P("U3", 8), (89.0, 11.25), (89.0, 11.75)], "+5V", 0.25)
for pin in (3, 11, 15):         # ground pins, by way of the pad underneath
    fixed([(87.0, 12.0), P("U3", pin)], "GND", 0.25)
for x1, y1, x2, y2, name in [(70.4, 38.2, 77.2, 42.62, "+5V"), (68.3, 38.2, 71.0, 39.6, "+5V"),
                             (66.8, 43.9, 69.0, 49.8, "VBAT")]:
    zone([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], name, F, 0.2, priority=2, solid=True)
    router.copper.append((board_net(name), 0, x1, y1, x2, y2, 0.0))
GND_VIAS = [(72.4, 45.0), (73.6, 46.0), (75.2, 46.0), (64.4, 45.6), (64.4, 43.0)]
for x, y in GND_VIAS:
    via(x, y, "GND")
    router.copper.append(("GND", None, x, y, x, y, 0.4))

router.add_pad("/EN", 0, (67.7, 42.9, 67.9, 43.1))        # carry on from the end of that track
router.add_pad("/BAT+", 0, (72.9, 52.9, 73.1, 53.1))
joined = {"/BAT+": [[pad_index["Q1", "3"], len(router.pads["/BAT+"]) - 1]],
          "/SPK1": [[pad_index["U3", "9"], pad_index["J7", "1"]]],
          "/SPK2": [[pad_index["U3", "10"], pad_index["J7", "2"]]],
          "/EN": [[pad_index["U2", "2"], len(router.pads["/EN"]) - 1]],
          "/FB": [[pad_index["U2", "1"], pad_index["R4", "2"]]],
          "/SW": [[pad_index["U2", "5"], pad_index["L1", "2"]]],
          "/VBAT": [[pad_index[p] for p in (("U2", "3"), ("L1", "1"), ("C7", "1"), ("Q1", "2"))]],
          "+5V": [[pad_index[p] for p in (("U2", "6"), ("R4", "1"), ("C8", "1"), ("C9", "1"))],
                  [pad_index[p] for p in (("U3", "7"), ("U3", "8"), ("C10", "1"))]],
          "GND": [[pad_index[p] for p in (("U2", "4"), ("C8", "2"), ("C9", "2"))],
                  [pad_index["U3", p] for p in ("3", "11", "15", "17")]]}
ORDER = ["FB", "EN", "MIC_OUT", "FILT1", "AUDIO", "MIC_VCC", "SPK1", "SPK2", "SD_MODE", "BAT+", "VBAT", "LED+",
         "SCL", "SDA", "DC", "TFT_RST", "D8", "D9", "D11", "D13", "LRC", "BCLK", "DIN", "MODE",
         "KNOB", "+3V3", "+5V", "GND"]
tracks, vias = router.route([board_net(n) for n in ORDER],
                            lambda n: WIDTHS.get(n.lstrip("/"), 0.25), joined,
                            avoid={(board_net(n), pad_index["U2", p]) for n, p in
                                   (("FB", "1"), ("EN", "2"), ("VBAT", "3"), ("GND", "4"), ("SW", "5"), ("+5V", "6"))} |
                                  {("/BAT+", pad_index["Q1", "3"]), ("+5V", pad_index["U3", "7"]),
                                   ("+5V", pad_index["U3", "8"])})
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
box(9.2, 3.2, 59.6, 48.8)
text("SCREEN", 36, 14.5, 2.0)
text("KMR-1.8 SPI, plugs in here, picture facing up", 36, 18, 1.0)
text("LED-", 14.0, 6.2, 0.8)
text("GND", 13.9, SCREEN_Y + 15 * 2.54, 0.8)
text("ARDUINO NANO", 26, 62.6, 1.8)
text("<- USB this end", 26, 66, 1.1)
text("D12", NANO_X, 58.2, 0.8)
text("D13", NANO_X, 68.5, 0.8)
text("TX1", NANO_X + 35.56, 58.2, 0.8)
text("VIN", NANO_X + 35.56, 68.5, 0.8)
box(50.4, 55.6, 65.6, 77.0)
text("MICROPHONE", 58, 57.4, 1.0)
text("faces up", 58, 59.2, 0.9)
for i, name in enumerate(MIC):
    text(name, MIC_X + i * 2.54, 78.4, 0.8, rot=90)
text("SPEAKER", 80.0, 4.6, 0.9)
text("BATTERY 3 x AA", 67.0, 15.6, 0.9)
text("+", P("J8", 1)[0], 13.6, 1.5)
text("-", P("J8", 2)[0], 13.6, 1.5)
text("left: tuner", 80.5, 30.2, 0.9)
text("right: metronome speed", 80.5, 32.0, 0.9)
text("GUITAR", 93.2, 18.4, 0.9, rot=90)
text("PIANO", 93.2, 10.6, 0.9, rot=90)
text("ON", 92.2, 36.6, 0.9)
text("OFF", 92.0, 28.6, 0.9)
text("Pitch detector", 83, 62, 2.4)
text("guitar and piano tuner, metronome", 83, 66, 1.0)
B_SILK = pcbnew.B_SilkS
text("Pitch detector", 50, 34, 3.0, B_SILK)
text("guitar and piano tuner, metronome", 50, 39, 1.5, B_SILK)
text("3 x AA (4.5 V) or USB", 50, 42.5, 1.5, B_SILK)

# Save, then reload to fill the ground pours (filling a board built in
# memory crashes pcbnew).
pcbnew.SaveBoard(OUT, board)
filled = pcbnew.LoadBoard(OUT)
pcbnew.ZONE_FILLER(filled).Fill(filled.Zones())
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
