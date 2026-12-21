"""Generate a KiCad simulation schematic of the board's analog parts.

Usage:  python3 pcb/sim/generate_sim_schematic.py
Writes pcb/sim/audio_power_sim.kicad_sch and .kicad_pro. Open that project in
KiCad and use Inspect -> Simulator -> Run.

Three separate circuits from the board: the microphone filter (R1, C1, R2, C2),
the microphone's supply filter (R6, C4) and the battery protection (Q1). Each
has its own source standing in for the rest of the board. The checks in
audio_power_sim.py run on this schematic with --kicad.
"""
import os
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from kicad_sch import (G, Q, dump, effects, key, lib_symbol, on_segment,  # noqa: E402
                       pins_of, place, stroke)

OUT = os.path.join(HERE, "audio_power_sim.kicad_sch")
PROJECT = "audio_power_sim"
NS = uuid.UUID("7c1d2e90-54ab-4f0e-9b63-d18a7f20c6e5")


def uid(*parts):
    return str(uuid.uuid5(NS, "/".join(parts)))


ROOT_UUID = uid("root")
MODELS = "pitch_models.lib"          # found next to the schematic

def lib(name, pins):
    return {"Sim.Library": MODELS, "Sim.Name": name, "Sim.Pins": pins}


# ref: (lib_id, value, (x, y), rotation, mirror, {sim fields},
#       {field: text centre relative to (x, y)})
Y1, Y2, Y3 = 45.72, 86.36, 127.0             # the three circuits' top wires
SIDE = {"Reference": (3.81, -1.27), "Value": (4.445, 1.27)}
ABOVE = {"Reference": (0, -2.54), "Value": (0, 2.54)}


def source(y, volts, ac=None):
    params = f"dc={volts}" + (f" ac={ac}" if ac else "")
    return ("Simulation_SPICE:VDC", params, (25.4, y + 15.24), 0, None,
            {"Sim.Device": "V", "Sim.Type": "DC", "Sim.Pins": "1=+ 2=-", "Sim.Params": params},
            {"Reference": (-6.35, -1.27), "Value": (-8.89, 1.27)})


def part(kind, value, x, y, across):
    return (f"Device:{kind}", value, (x, y if across else y + 8.89), 90 if across else 0, None, {},
            ABOVE if across else SIDE)


PARTS = {
    "V1": source(Y1, 2.5, 1),
    "R1": part("R", "680", 50.8, Y1, True), "C1": part("C", "220n", 63.5, Y1, False),
    "R2": part("R", "680", 78.74, Y1, True), "C2": part("C", "220n", 91.44, Y1, False),
    "V2": source(Y2, 4.95, 1),
    "R6": part("R", "100", 50.8, Y2, True), "C4": part("C", "12u", 63.5, Y2, False),
    "R7": part("R", "5k", 91.44, Y2, False),
    "V3": source(Y3, 4.5),
    "Q1": ("Transistor_FET:AO3401A", "AO3401A", (55.88, Y3 + 2.54), 90, None,
           lib("AO3401A_SIM", "1=G 2=S 3=D"), {"Reference": (0, -6.35), "Value": (0, -8.89)}),
    "R8": part("R", "15", 91.44, Y3, False),
}

syms = {ref: lib_symbol(p[0]) for ref, p in PARTS.items()}
pinpos = {}
names = {}
for ref, (lib_id, _v, (x, y), rot, mir, _s, _f) in PARTS.items():
    names[ref] = {}
    for p in pins_of(syms[ref]):
        dx, dy = place(p["x"], p["y"], rot, mir)
        pinpos[(ref, p["number"])] = (round(x + dx, 3), round(y + dy, 3))
        names[ref][p["name"]] = names[ref][p["number"]] = p["number"]


def P(ref, pin):
    return pinpos[(ref, names[ref][pin])]


# Two-pin parts by pin number: R and C pin 1 is the top (or left after
# turning), D pin 1 is K. Sources: 1 is +.
WIRES = {
    "MIC": [[P("V1", "1"), (25.4, Y1), P("R1", "1")]],
    "FILT1": [[P("R1", "2"), P("R2", "1")], [(63.5, Y1), P("C1", "1")]],
    "AUDIO": [[P("R2", "2"), (106.68, Y1)], [(91.44, Y1), P("C2", "1")]],
    "P5V": [[P("V2", "1"), (25.4, Y2), P("R6", "1")]],
    "MIC_VCC": [[P("R6", "2"), (106.68, Y2)], [(63.5, Y2), P("C4", "1")], [(91.44, Y2), P("R7", "1")]],
    "BAT": [[P("V3", "1"), (25.4, Y3), P("Q1", "D")]],
    "VBAT": [[P("Q1", "S"), (106.68, Y3)], [(91.44, Y3), P("R8", "1")]],
    "GND": [],
}
GROUNDS = []


def ground(pin_xy):
    to = (pin_xy[0], pin_xy[1] + G)
    WIRES["GND"].append([pin_xy, to])
    GROUNDS.append(to)


for ref, pin in [("V1", "2"), ("C1", "2"), ("C2", "2"), ("V2", "2"), ("C4", "2"), ("R7", "2"),
                 ("V3", "2"), ("Q1", "G"), ("R8", "2")]:
    ground(P(ref, pin))
PWR_FLAG_AT = GROUNDS[0]

# Every net named (KiCad hands these names to ngspice).
LABELS = [("MIC", (35.56, Y1)), ("FILT1", (68.58, Y1)), ("AUDIO", (106.68, Y1)),
          ("P5V", (35.56, Y2)), ("MIC_VCC", (106.68, Y2)),
          ("BAT", (35.56, Y3)), ("VBAT", (106.68, Y3))]

# ----------------------------------------------------------- wiring ---
segments = []
for net, lines in WIRES.items():
    for line in lines:
        segments += [(net, key(a), key(b)) for a, b in zip(line, line[1:]) if key(a) != key(b)]
stops = {}
for net, a, b in segments:
    stops.setdefault(net, set()).update({a, b})
stops["GND"] |= set(GROUNDS)
for net, p in LABELS:
    stops[net].add(key(p))
split = []
for net, a, b in segments:
    pts = sorted([a, b] + [s for s in stops[net] if on_segment(s, a, b)])
    split += [(net, p, q) for p, q in zip(pts, pts[1:])]
segments = split

ends = {}
for net, a, b in segments:
    for p in (a, b):
        ends.setdefault(p, set()).add(net)
errors = [f"nets {n} meet at {p}" for p, n in ends.items() if len(n) > 1]
errors += [f"{ref} pin {num} sits on a {net} wire" for net, a, b in segments
           for (ref, num), pp in pinpos.items() if on_segment(key(pp), a, b)]
errors += [f"{ref} pin {num} is not wired" for (ref, num), pp in pinpos.items()
           if key(pp) not in ends]
errors += [f"label {n} is off its wire" for n, p in LABELS if n not in ends.get(key(p), ())]
assert not errors, "\n".join(errors)

# --------------------------------------------------------------- build ---
items = []
lib_syms = {}


def instance(ref, lib_id, value, x, y, rot, mir, sim, fields, power=False):
    sym = lib_symbol(lib_id)
    lib_syms[lib_id] = sym
    inst = ["symbol", ["lib_id", Q(lib_id)], ["at", x, y, rot]]
    if mir:
        inst.append(["mirror", mir])
    inst += [["unit", 1], ["exclude_from_sim", "no"], ["in_bom", "no"], ["on_board", "no"],
             ["dnp", "no"], ["uuid", Q(uid("symbol", ref))]]
    ang = 90 if rot in (90, 270) else 0
    for k, v in [("Reference", ref), ("Value", value), ("Footprint", ""),
                 ("Datasheet", ""), ("Description", "")] + list(sim.items()):
        if fields.get(k) is not None:
            dx, dy = fields[k]
            inst.append(["property", Q(k), Q(v), ["at", x + dx, y + dy, ang],
                         effects(hide=power and k == "Reference")])
        else:
            inst.append(["property", Q(k), Q(v), ["at", x, y, 0], effects(hide=True)])
    for p in pins_of(sym):
        inst.append(["pin", Q(p["number"]), ["uuid", Q(uid("pin", ref, p["number"]))]])
    inst.append(["instances", ["project", Q(PROJECT),
                 ["path", Q("/" + ROOT_UUID), ["reference", Q(ref)], ["unit", 1]]]])
    items.append(inst)


for ref, (lib_id, value, (x, y), rot, mir, sim, fields) in PARTS.items():
    instance(ref, lib_id, value, x, y, rot, mir, sim, fields)
for i, (x, y) in enumerate(GROUNDS):
    instance(f"#PWR{i + 1:02d}", "power:GND", "GND", x, y, 0, None, {},
             {"Value": (0, 3.81)}, power=True)
instance("#FLG01", "power:PWR_FLAG", "PWR_FLAG", PWR_FLAG_AT[0] - G, PWR_FLAG_AT[1], 0, None,
         {}, {}, power=True)
WIRES_FLAG = [(key((PWR_FLAG_AT[0] - G, PWR_FLAG_AT[1])), PWR_FLAG_AT)]
segments += [("GND", a, b) for a, b in WIRES_FLAG]

for net, a, b in segments:
    items.append(["wire", ["pts", ["xy", a[0], a[1]], ["xy", b[0], b[1]]], stroke(),
                  ["uuid", Q(uid("wire", net, str(a), str(b)))]])
degree = {}
for net, a, b in segments:
    for p in (a, b):
        degree[p] = degree.get(p, 0) + 1
for k in [key(v) for v in pinpos.values()] + GROUNDS:
    if k in degree:
        degree[k] += 1
for p, d in sorted(degree.items()):
    if d >= 3:
        items.append(["junction", ["at", p[0], p[1]], ["diameter", 0], ["color", 0, 0, 0, 0],
                      ["uuid", Q(uid("junction", str(p)))]])
for net, (x, y) in LABELS:
    items.append(["global_label", Q(net), ["shape", "passive"], ["at", x, y, 90],
                  ["fields_autoplaced", "yes"], effects(justify="left"),
                  ["uuid", Q(uid("label", net))],
                  ["property", Q("Intersheetrefs"), Q("${INTERSHEET_REFS}"),
                   ["at", x, y, 0], effects(hide=True)]])

NOTES = [
    ("Pitch detector: simulation of the analog parts", 15.24, 17.78, 2.5),
    ("Inspect > Simulator > Run, then click wires to plot them: AUDIO shows what the filter lets\n"
     "through, MIC_VCC how much 5 V ripple reaches the microphone. For the battery protection add\n"
     "a DC sweep of V3 from -4.5 to 4.5 V and plot VBAT.", 15.24, 27.94, 1.27),
    ("Microphone filter.\nV1 stands in for the\nmicrophone's output;\nAUDIO goes to the Nano's A0.", 124.46, Y1 + 12.7, 1.27),
    ("Microphone supply filter.\nC4 is a 22 uF part, about 12 uF\nwith 5 V across it.\nR7 stands in for the microphone.", 124.46, Y2 + 12.7, 1.27),
    ("Battery protection.\n3 x AA; make V3 negative for\nbatteries put in backwards.\nR8 stands in for the 5 V converter.", 124.46, Y3 + 12.7, 1.27),
    (".ac dec 100 10 1meg", 15.24, 167.64, 1.5),
]
for i, (s, x, y, size) in enumerate(NOTES):
    items.append(["text", Q(s), ["exclude_from_sim", "no"], ["at", x, y, 0],
                  effects(size, "left bottom"), ["uuid", Q(uid("text", str(i)))]])

sch = ["kicad_sch", ["version", "20250114"], ["generator", Q("generate_sim_schematic.py")],
       ["generator_version", Q("9.0")], ["uuid", Q(ROOT_UUID)], ["paper", Q("A4")],
       ["title_block", ["title", Q("Pitch detector: analog simulation")]],
       ["lib_symbols"] + list(lib_syms.values())]
sch += items
sch += [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]
with open(OUT, "w") as f:
    f.write(dump(sch) + "\n")
pro = os.path.join(HERE, PROJECT + ".kicad_pro")
if not os.path.exists(pro):
    with open(pro, "w") as f:
        f.write('{\n  "meta": {\n    "filename": "audio_power_sim.kicad_pro",\n    "version": 3\n  }\n}\n')
print("wrote", OUT, f"({len(segments)} wires)")
