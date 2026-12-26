"""Check every pin of the PCB against the circuit.

Usage:  python3 pcb/check_board.py plugin|soldered
Reads pcb/<version>/pitch_detector.kicad_pcb and compares its nets with the circuit as
written below. The expected list is written independently of
generate_pcb.py, from the breadboard wiring (hardware/build-sheet.pdf, the pin
numbers in src/main.cpp) and the parts' datasheets. It also checks that each
module's pins sit where the module's pins really are.
"""
import os
import sys
from collections import defaultdict

import pcbnew

VERSION = sys.argv[1] if len(sys.argv) > 1 else "plugin"
assert VERSION in ("plugin", "soldered"), __doc__
PLUGIN = VERSION == "plugin"
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), VERSION)

# Pin 1 first. Nano: from the USB end (Arduino's datasheet A000005). Screen, amp and
# microphone: as printed on them, checked on photos of the real modules.
NANO_D_ROW = "D12 D11 D10 D9 D8 D7 D6 D5 D4 D3 D2 GND1 RST1 RX0 TX1".split()
NANO_A_ROW = "D13 3V3 REF A0 A1 A2 A3 A4 A5 A6 A7 5V RST2 GND2 VIN".split()
SCREEN = "LED- LED+ SD_CS MOSI MISO SCK CS SCL SDA A0 RESET NC1 NC2 NC3 VCC GND".split()
# MAX98357AETE+T (Analog Devices datasheet, page 15); 17 is the pad underneath
AMP = "DIN GAIN GND1 SD NC1 NC2 VDD1 VDD2 OUTP OUTN GND2 NC3 NC4 LRC GND3 BCLK EP".split()
MIC = "OUT GND VCC".split()
AMP_MODULE = "LRC BCLK DIN GAIN SD GND VIN".split()
# ATmega328P in TQFP-32 (Microchip DS40002061, figure 1-1), pin 1 first, as port names
MCU = ("PD3 PD4 GND1 VCC1 GND2 VCC2 XTAL1 XTAL2 PD5 PD6 PD7 PB0 PB1 PB2 PB3 PB4 "
       "PB5 AVCC ADC6 AREF GND3 ADC7 PC0 PC1 PC2 PC3 PC4 PC5 RESET PD0 PD1 PD2").split()
MICAMP = "IN+ GND IN- OUT VCC".split()             # MAX4466, SC-70-5 (MAX4465-MAX4469 datasheet, page 6)
PORT = "MISO VCC SCK MOSI RST GND".split()         # the usual 6-pin AVR programming connector
LDO = "GND OUT IN".split()                         # XC6206 in SOT-23
# Which port each Arduino pin is (Arduino's own pin map for the ATmega328P)
ARDUINO = {"D2": "PD2", "D3": "PD3", "D4": "PD4", "D5": "PD5", "D8": "PB0", "D9": "PB1", "D11": "PB3", "D12": "PB4",
           "D13": "PB5", "A0": "PC0", "A1": "PC1"}
# 74LVC245 (TI SCAS218): 1 DIR, 2-9 A1-A8, 10 GND, 11-18 B8-B1, 19 OE, 20 VCC
SHIFTER = "DIR A1 A2 A3 A4 A5 A6 A7 A8 GND B8 B7 B6 B5 B4 B3 B2 B1 OE VCC".split()
BOOST = "FB EN VIN GND SW VOUT".split()          # TPS61023, TI SLVSF14B section 5

pin = {}
modules = [("Screen", "J3", SCREEN), ("U1", "U1", SHIFTER), ("U2", "U2", BOOST)]
if PLUGIN:
    modules += [("Nano", "J1", NANO_D_ROW), ("Nano", "J2", NANO_A_ROW), ("Amp", "J4", AMP_MODULE), ("Mic", "J5", MIC)]
else:
    modules += [("Amp", "U3", AMP), ("MCU", "U4", MCU), ("LDO", "U5", LDO), ("MicAmp", "U6", MICAMP), ("Port", "J9", PORT)]
for name, ref, pins in modules:
    pin.update({f"{name}.{n}": (ref, str(i + 1)) for i, n in enumerate(pins)})
if not PLUGIN:
    pin.update({"Nano." + a: pin["MCU." + b] for a, b in ARDUINO.items()})

# The circuit: each net and everything on it.
# AO3401A: 1=G 2=S 3=D. Knob: 1 = fully left, 2 = wiper, 3 = fully right. The firmware
# (knobTempo() in src/main.cpp) needs 5 V at fully left.
# Switches (C&K JS202011): 2 is common; the lever at the pin 1 end joins 1 and 2.
CIRCUIT = {
    "battery +":       ["J8.1", "Q1.3"],
    "protected +":     ["Q1.2", "C7.1", "L1.1", "U2.VIN", "SW2.1"],
    "enable":          ["SW2.2", "U2.EN"],
    "switching node":  ["L1.2", "U2.SW"],
    "feedback":        ["U2.FB", "R4.2", "R5.1"],
    "5 V":             ["U2.VOUT", "R4.1", "C8.1", "C9.1", "C6.1", "C3.1",
                        "RV1.1", "R3.1", "R6.2"],
    "3.3 V":           ["U1.VCC", "U1.DIR", "C5.1", "Screen.VCC"],
    "microphone +":    ["R6.1", "C4.1"],
    "microphone out":  ["R1.1"],
    "filter middle":   ["R1.2", "C1.1", "R2.1"],
    "audio":           ["R2.2", "C2.1", "Nano.A0"],
    "knob":            ["RV1.2", "Nano.A1"],
    "mode":            ["Nano.D2", "SW1.1"],
    "SPI clock 5 V":   ["Nano.D13", "U1.A1", "C22.1"],
    "SPI data 5 V":    ["Nano.D11", "U1.A2"],
    "screen A0 5 V":   ["Nano.D9", "U1.A3"],
    "screen reset 5 V": ["Nano.D8", "U1.A4"],
    "SPI clock":       ["U1.B1", "Screen.SCL"],
    "SPI data":        ["U1.B2", "Screen.SDA"],
    "screen A0":       ["U1.B3", "Screen.A0"],
    "screen reset":    ["U1.B4", "Screen.RESET"],
    "backlight":       ["R3.2", "Screen.LED+"],
    "I2S clock":       ["Nano.D3", "Amp.BCLK", "C21.1"],
    "I2S side":        ["Nano.D4", "Amp.LRC"],
    "I2S data":        ["Nano.D5", "Amp.DIN"],
    "speaker 1":       ["J7.1"],
    "speaker 2":       ["J7.2"],
    "ground":          ["J8.2", "Q1.1", "C7.2", "SW2.3", "U2.GND", "R5.2", "C8.2", "C9.2", "C6.2",
                        "C3.2", "RV1.3", "RV1.MP", "SW1.2", "C1.2", "C2.2",
                        "C4.2", "C5.2", "C21.2", "C22.2", "U1.GND", "U1.OE", "U1.A5", "U1.A6", "U1.A7", "U1.A8",
                        "Screen.LED-", "Screen.CS", "Screen.GND"],
}
if PLUGIN:
    EXTRA = {"5 V": ["Nano.5V", "Amp.VIN"], "3.3 V": ["Nano.3V3"], "microphone +": ["Mic.VCC"],
             "microphone out": ["Mic.OUT"], "speaker 1": ["J6.1"], "speaker 2": ["J6.2"],
             "ground": ["Nano.GND1", "Nano.GND2", "Amp.GND", "Mic.GND"]}
else:
    # Capsule pin 1 is the one joined to its can. The amplifier is the usual non-inverting one:
    # its + input sits at half the supply (R11, R12), R13 and R14 set the gain, C18 keeps it at 1 for DC.
    EXTRA = {
        "5 V": ["MCU.VCC1", "MCU.VCC2", "MCU.AVCC", "C14.1", "LDO.IN", "C15.1", "Port.VCC", "R8.1", "Amp.VDD1", "Amp.VDD2",
                "R7.1", "C10.1"],
        "3.3 V": ["LDO.OUT", "C19.1"], "speaker 1": ["Amp.OUTP"], "speaker 2": ["Amp.OUTN"], "amp mode": ["Amp.SD", "R7.2"],
        "SPI clock 5 V": ["Port.SCK"], "SPI data 5 V": ["Port.MOSI"], "program out": ["Nano.D12", "Port.MISO"],
        "reset": ["MCU.RESET", "R8.2", "Port.RST"], "reference": ["MCU.AREF", "C13.1"],
        "crystal 1": ["MCU.XTAL1", "Y1.1", "C11.1"], "crystal 2": ["MCU.XTAL2", "Y1.3", "C12.1"],
        "microphone +": ["R9.1", "MicAmp.VCC", "C20.1"], "capsule supply": ["R9.2", "C16.1", "R10.1", "R11.1"],
        "capsule": ["R10.2", "MK1.2", "C17.1"], "amp in": ["C17.2", "R11.2", "R12.1", "MicAmp.IN+"],
        "amp feedback": ["MicAmp.IN-", "R13.1", "R14.1"], "gain leg": ["R14.2", "C18.1"],
        "microphone out": ["MicAmp.OUT", "R13.2"],
        "ground": ["MCU.GND1", "MCU.GND2", "MCU.GND3", "C14.2", "LDO.GND", "C15.2", "C19.2", "Port.GND", "C13.2", "C11.2",
                   "C12.2", "Y1.2", "Y1.4", "MK1.1", "C16.2", "R12.2", "MicAmp.GND", "C18.2", "C20.2",
                   "Amp.GND1", "Amp.GND2", "Amp.GND3", "Amp.EP", "C10.2"]}
for cname, members in EXTRA.items():
    CIRCUIT.setdefault(cname, []).extend(members)


def resolve(name):
    if name in pin:
        return pin[name]
    ref, num = name.rsplit(".", 1)
    return ref, num


board = pcbnew.LoadBoard(os.path.join(HERE, "pitch_detector.kicad_pcb"))
pad_net = {}
pad_pos = {}
for fp in board.GetFootprints():
    for p in fp.Pads():
        key = (fp.GetReference(), p.GetNumber())
        pad_net.setdefault(key, set()).add(p.GetNetname())
        pos = p.GetPosition()
        pad_pos.setdefault(key, (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)))

# A pin with nothing connected sits alone on a net KiCad names
# "unconnected-(...)": count that as no net.
pads_on = {}
for key, ns in pad_net.items():
    for n in ns:
        pads_on[n] = pads_on.get(n, 0) + 1
for key, ns in pad_net.items():
    pad_net[key] = {"" if n.startswith("unconnected-(") and pads_on[n] == 1 else n
                    for n in ns}

errors = []

# 1. Each circuit net is one board net, and no two circuit nets share one.
seen = {}
for cname, members in CIRCUIT.items():
    boardnets = set()
    for m in members:
        key = resolve(m)
        if key not in pad_net:
            errors.append(f"{cname}: {m} ({key[0]} pad {key[1]}) not on the board")
            continue
        boardnets |= pad_net[key]
    if len(boardnets) != 1 or "" in boardnets:
        errors.append(f"{cname}: pins are on board nets {sorted(boardnets)}")
        continue
    bn = boardnets.pop()
    if bn in seen:
        errors.append(f"{cname} and {seen[bn]} are shorted (both on {bn})")
    seen[bn] = cname

# 2. Nothing else is connected: every pad with a net is in the circuit.
expected = {resolve(m) for ms in CIRCUIT.values() for m in ms}
for key, ns in pad_net.items():
    if ns - {""} and key not in expected:
        errors.append(f"{key[0]} pad {key[1]} is on net {sorted(ns)} but should be unconnected")

# 3. Module geometry: pin pitch, row spacing, and which end is which.
def at(ref, n):
    return pad_pos[(ref, str(n))]


def expect(label, got, want):
    if any(abs(a - b) > 0.01 for a, b in zip(got, want)):
        errors.append(f"{label}: is {got}, should be {want}")


def offset(a, b):
    return tuple(round(q - p, 3) for p, q in zip(a, b))


# Seen from above. Screen, picture up and upright: pins down its left side, LED- at the top.
expect("Screen pins", offset(at("J3", 1), at("J3", 16)), (0, 38.1))
# Knob: pins toward the player, the fully-left one at the left.
expect("Knob pins", offset(at("RV1", 1), at("RV1", 3)), (5.0, 0))
if PLUGIN:
    # Nano: USB end at the top edge, D12 right of D13, rows 0.6 inch apart.
    expect("Nano D row", offset(at("J1", 1), at("J1", 15)), (0, 35.56))
    expect("Nano rows", offset(at("J1", 1), at("J2", 1)), (-15.24, 0))
    # Amp, parts up, screw terminal toward the top edge: LRC at the left.
    expect("Amp pins", offset(at("J4", 1), at("J4", 7)), (15.24, 0))
    # Microphone, capsule up, pins toward the bottom edge: OUT at the left.
    expect("Microphone pins", offset(at("J5", 1), at("J5", 3)), (5.08, 0))


# 4. The modules, as outlines around their pins, do not run into each other or a tall part.
# Sizes were measured on photos, using the 2.54 mm pin spacing as the ruler.
def around(ref, left, top, right, bottom):
    x, y = at(ref, 1)
    return x + left, y + top, x + right, y + bottom


boxes = {"Screen": around("J3", -1.1, -3.9, 49.9, 41.9), "Knob": around("RV1", -5.0, -14.0, 5.0, 1.0),
         "Button": (75.9, 62.9, 82.1, 69.1), "Battery terminal": around("J8", -2.6, -5.4, 7.7, 5.3),
         "Speaker plug": around("J7", -2.0, -1.8, 4.0, 2.9)}
if PLUGIN:
    boxes.update({"Nano": around("J1", -16.7, -3.9, 1.4, 39.4), "Amp": around("J4", -1.4, -19.0, 16.6, 1.4),
                  "Microphone": around("J5", -5.0, -19.4, 10.1, 1.6), "Speaker socket": around("J6", -1.3, -1.3, 3.8, 1.3)})
else:
    boxes.update({"Microphone": (57.1, 69.1, 66.9, 78.9), "Programming port": around("J9", -6.8, -12.6, 1.8, 1.0)})
names = list(boxes)
for i, a in enumerate(names):
    for b in names[i + 1:]:
        A, B = boxes[a], boxes[b]
        if min(A[2], B[2]) - max(A[0], B[0]) > 0 and min(A[3], B[3]) - max(A[1], B[1]) > 0:
            errors.append(f"{a} and {b} overlap")

pins = sum(len(m) for m in CIRCUIT.values())
if errors:
    print("PROBLEMS:")
    for e in errors:
        print("  -", e)
    sys.exit(1)
print(f"{VERSION} OK: {len(CIRCUIT)} nets, {pins} pins, no shorts, no stray connections, "
      f"module pins and outlines fit")
