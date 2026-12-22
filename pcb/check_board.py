"""Check every pin of the PCB against the circuit.

Usage:  python3 pcb/check_board.py
Reads pcb/pitch_detector.kicad_pcb and compares its nets with the circuit as
written below. The expected list is written independently of
generate_pcb.py, from the breadboard wiring (hardware/build-sheet.pdf, the pin
numbers in src/main.cpp) and the parts' datasheets. It also checks that each
module's pins sit where the module's pins really are.
"""
import os
import sys
from collections import defaultdict

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))

# Pin 1 first. Nano: from the USB end (Arduino's datasheet A000005). Screen, amp and
# microphone: as printed on them, checked on photos of the real modules.
NANO_D_ROW = "D12 D11 D10 D9 D8 D7 D6 D5 D4 D3 D2 GND1 RST1 RX0 TX1".split()
NANO_A_ROW = "D13 3V3 REF A0 A1 A2 A3 A4 A5 A6 A7 5V RST2 GND2 VIN".split()
SCREEN = "LED- LED+ SD_CS MOSI MISO SCK CS SCL SDA A0 RESET NC1 NC2 NC3 VCC GND".split()
# MAX98357AETE+T (Analog Devices datasheet, page 15); 17 is the pad underneath
AMP = "DIN GAIN GND1 SD NC1 NC2 VDD1 VDD2 OUTP OUTN GND2 NC3 NC4 LRC GND3 BCLK EP".split()
MIC = "OUT GND VCC".split()
# 74LVC245 (TI SCAS218): 1 DIR, 2-9 A1-A8, 10 GND, 11-18 B8-B1, 19 OE, 20 VCC
SHIFTER = "DIR A1 A2 A3 A4 A5 A6 A7 A8 GND B8 B7 B6 B5 B4 B3 B2 B1 OE VCC".split()
BOOST = "FB EN VIN GND SW VOUT".split()          # TPS61023, TI SLVSF14B section 5

pin = {}
for name, ref, pins in (("Nano", "J1", NANO_D_ROW), ("Nano", "J2", NANO_A_ROW), ("Screen", "J3", SCREEN),
                        ("Amp", "U3", AMP), ("Mic", "J5", MIC), ("U1", "U1", SHIFTER), ("U2", "U2", BOOST)):
    pin.update({f"{name}.{n}": (ref, str(i + 1)) for i, n in enumerate(pins)})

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
    "5 V":             ["U2.VOUT", "R4.1", "C8.1", "C9.1", "Nano.5V", "Amp.VDD1", "Amp.VDD2", "R7.1", "C6.1", "C10.1", "C3.1",
                        "RV1.1", "R3.1", "R6.2"],
    "3.3 V":           ["Nano.3V3", "U1.VCC", "U1.DIR", "C5.1", "Screen.VCC"],
    "microphone +":    ["R6.1", "C4.1", "Mic.VCC"],
    "microphone out":  ["Mic.OUT", "R1.1"],
    "filter middle":   ["R1.2", "C1.1", "R2.1"],
    "audio":           ["R2.2", "C2.1", "Nano.A0"],
    "knob":            ["RV1.2", "Nano.A1"],
    "mode":            ["Nano.D2", "SW1.2"],
    "SPI clock 5 V":   ["Nano.D13", "U1.A1"],
    "SPI data 5 V":    ["Nano.D11", "U1.A2"],
    "screen A0 5 V":   ["Nano.D9", "U1.A3"],
    "screen reset 5 V": ["Nano.D8", "U1.A4"],
    "SPI clock":       ["U1.B1", "Screen.SCL"],
    "SPI data":        ["U1.B2", "Screen.SDA"],
    "screen A0":       ["U1.B3", "Screen.A0"],
    "screen reset":    ["U1.B4", "Screen.RESET"],
    "backlight":       ["R3.2", "Screen.LED+"],
    "I2S clock":       ["Nano.D3", "Amp.BCLK"],
    "I2S side":        ["Nano.D4", "Amp.LRC"],
    "I2S data":        ["Nano.D5", "Amp.DIN"],
    "speaker 1":       ["Amp.OUTP", "J7.1"],
    "speaker 2":       ["Amp.OUTN", "J7.2"],
    "amp mode":        ["Amp.SD", "R7.2"],
    "ground":          ["J8.2", "Q1.1", "C7.2", "SW2.3", "U2.GND", "R5.2", "C8.2", "C9.2", "Nano.GND1",
                        "Nano.GND2", "Amp.GND1", "Amp.GND2", "Amp.GND3", "Amp.EP", "C6.2", "C10.2",
                        "C3.2", "RV1.3", "RV1.MP", "SW1.1", "C1.2", "C2.2",
                        "C4.2", "C5.2", "Mic.GND", "U1.GND", "U1.OE", "U1.A5", "U1.A6", "U1.A7", "U1.A8",
                        "Screen.LED-", "Screen.CS", "Screen.GND"],
}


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


# Seen from above. Nano: USB end at the left edge, D12 above D13, rows 0.6 inch apart.
expect("Nano D row", offset(at("J1", 1), at("J1", 15)), (35.56, 0))
expect("Nano rows", offset(at("J1", 1), at("J2", 1)), (0, 15.24))
# Screen, picture up and upright: pins down its left side, LED- at the top.
expect("Screen pins", offset(at("J3", 1), at("J3", 16)), (0, 38.1))
# Knob: pins toward the player, the fully-left one at the left.
expect("Knob pins", offset(at("RV1", 1), at("RV1", 3)), (5.0, 0))
# Microphone, capsule up, pins toward the bottom edge: OUT at the left.
expect("Microphone pins", offset(at("J5", 1), at("J5", 3)), (5.08, 0))

# 4. The modules, as outlines around their pins, do not run into each other or a tall part.
# Sizes were measured on photos, using the 2.54 mm pin spacing as the ruler.
def around(ref, left, top, right, bottom):
    x, y = at(ref, 1)
    return x + left, y + top, x + right, y + bottom


boxes = {"Nano": around("J1", -3.9, -1.4, 39.4, 16.7), "Screen": around("J3", -1.1, -3.9, 49.9, 41.9),
         "Microphone": around("J5", -5.0, -19.4, 10.1, 1.6),
         "Knob": around("RV1", -2.5, -11.5, 7.5, 1.0), "Battery terminal": around("J8", -7.6, -5.4, 2.6, 4.8)}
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
print(f"OK: {len(CIRCUIT)} nets, {pins} pins, no shorts, no stray connections, "
      f"module pins and outlines fit")
