"""3D-printed case for the pitch detector PCBs, laid out like a handheld game console.

Usage:  pip install manifold3d numpy pillow     (once, in a virtual environment)
        python3 case/generate_case.py plugin        for pcb/plugin
        python3 case/generate_case.py soldered      for pcb/soldered (thinner)
Writes case/stl/<version>/*.stl, checks that the parts fit, and (with KiCad
installed) draws the pictures in docs/case/<version>/.

Six parts, all printable without supports and already lying the right way:
shell (face and walls, printed face down), bottom, battery door, knob, button and
panel (a thin frame for around the screen, to print in another color and glue in).
Seven M3 screws go up through the bottom into the shell, five of them through the
PCB. The batteries and the speaker sit below the PCB (toward the player), not
under it, so the case stays thin. The battery door hooks in on one side and has
one screw.

Coordinates in this file: x and y as on the PCB (mm from its top left corner, y
toward the player), z = 0 at the top of the PCB. y is flipped when solids are
made, so the finished parts are not mirror images.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from manifold3d import CrossSection, Manifold, OpType
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VERSION = sys.argv[1] if len(sys.argv) > 1 else "plugin"
assert VERSION in ("plugin", "soldered"), __doc__
PLUGIN = VERSION == "plugin"

# ------------------------------------------------------ measure these ---
# Marked (m): measure your own part and change the number before printing.
HOLDER = (58, 48, 16)          # (m) 3 x AA holder: width, depth, height
SPEAKER = (20, 40, 5.8)        # (m) speaker: width, depth, height (MikroE 8 ohm 2 W: 40 x 20 x 5.8)
SCREEN_WINDOW = (27.6, 16.5, 63.6, 46.5)   # (m) left, top, right, bottom of the visible picture
SCREEN_GLASS = 15.2            # (m) top of the glass above the PCB, module plugged in
MIC = (62.0, 74.0)             # (m) middle of the microphone capsule
MIC_TOP = 18.6 if PLUGIN else 7.0   # (m) top of the capsule above the PCB
AMP_TERMINAL = (75.5, 3.5, 86.0, 12.0, 21.3)   # (m) screw terminal on the amp module: x, y, x, y, top
KNOB = (18.0, 72.0)            # shaft, from the PCB
SHAFT_D, SHAFT_TOP = 6.0, 15.0 # Alps RK09K1130A8G
KNOB_FIT = 0.15                # (m) added to the knob's hole; more = looser
BUTTON, BUTTON_TOP = (79.0, 66.0), 5.0      # push button on the PCB, and the top of its stem
POWER = 45.0                   # power switch: x
PORT = (3.3, 17.3) if PLUGIN else (5.8, 16.2)    # USB plug or programming plug: x from, to
PORT_Z = (10.5, 18.5) if PLUGIN else (-0.8, 6.2)

# ------------------------------------------------------- the case itself ---
PCB_W, PCB_H, PCB_T = 90.0, 90.0, 1.6
GAP, WALL = 1.3, 2.4           # around the PCB (the switch lever sticks out 0.9)
BAY = 52.0                     # room below the PCB for batteries and speaker
TOP_IN = 17.4 if PLUGIN else 15.6           # under side of the face (USB socket: 16.5, screen: 15.2)
TOP = TOP_IN + 2.0
PANEL = 0.8                    # thickness of the panel around the screen
CHAMBER = 2.6                  # room under the PCB for solder joints
FLOOR = 2.0
Z_FLOOR = -PCB_T - CHAMBER     # inside of the bottom
Z_BOTTOM = Z_FLOOR - FLOOR
HOLES = [(25.0, 4.0), (86.5, 29.0), (3.5, 50.0), (3.5, 86.5), (86.5, 86.5)]
BAY_HOLES = [(2.3, 138.0), (71.5, 138.0)]
OPENING = (6.2, 91.8, 66.9, 140.8)          # battery door
HOLDER_AT = (37.6, 116.3)      # middle of the battery holder
SPEAKER_AT = (80.7, 114.0)     # middle of the speaker, under the face
DOOR_SCREW = (71.4, 116.3)
SCREW_PILOT = 2.6              # M3 cuts its own thread in this
CORNERS = (6, 6, 14, 6)        # radius: top left, top right, bottom right, bottom left
OUTSIDE = (-GAP - WALL, -GAP - WALL, PCB_W + GAP + WALL, PCB_H + BAY + WALL)
INSIDE = (-GAP, -GAP, PCB_W + GAP, PCB_H + BAY)
PANEL_AT = (14.6, 10.5, 70.6, 52.0)
PANEL_CORNERS = (2.5, 2.5, 8, 2.5)
N = 64


def box(x1, y1, z1, x2, y2, z2):
    return Manifold.cube((x2 - x1, y2 - y1, z2 - z1)).translate((x1, -y2, z1))


def cyl(x, y, z1, z2, d1, d2=None):
    return Manifold.cylinder(z2 - z1, d1 / 2, (d2 or d1) / 2, N).translate((x, -y, z1))


def rounded(x1, y1, x2, y2, r, z1, z2):
    """A box with rounded corners. r: one radius, or (top left, top right, bottom right, bottom left)."""
    a, b, c, d = r if isinstance(r, tuple) else (r,) * 4
    spots = ((x1 + a, y1 + a, a), (x2 - b, y1 + b, b), (x2 - c, y2 - c, c), (x1 + d, y2 - d, d))
    return Manifold.extrude(CrossSection.batch_hull(
        [CrossSection.circle(q, N).translate((x, -y)) for x, y, q in spots]), z2 - z1).translate((0, 0, z1))


def body(d, z1, z2):
    """The case's outline moved out by d (in, if negative), from z1 to z2."""
    return rounded(*grow(OUTSIDE, d), tuple(q + d for q in CORNERS), z1, z2)


def frustum(low, z1, high, z2):
    pts = [(x, -y, z) for (x1, y1, x2, y2), z in ((low, z1), (high, z2)) for x in (x1, x2) for y in (y1, y2)]
    return Manifold.hull_points(np.array(pts, float))


def grow(r, d):
    return r[0] - d, r[1] - d, r[2] + d, r[3] + d


def text(s, x, y, size, z1, z2):
    """Letters `size` mm tall, centred on x, y."""
    px = 12                                                   # dots per mm
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", int(size * px / .73))
    l, t, r, b = font.getbbox(s)
    im = Image.new("1", (r - l + 4, b - t + 4))
    ImageDraw.Draw(im).text((2 - l, 2 - t), s, 1, font)
    a = np.array(im)
    rects = []
    for j, row in enumerate(a):
        edges = np.flatnonzero(np.diff(np.concatenate([[0], row.astype(int), [0]])))
        for i, k in zip(edges[::2], edges[1::2]):
            y0 = -j - 1
            rects.append([(i, y0 - .01), (k, y0 - .01), (k, y0 + 1), (i, y0 + 1)])
    c = CrossSection.non_zero(rects).translate((-a.shape[1] / 2, a.shape[0] / 2)).scale((1 / px, 1 / px))
    return Manifold.extrude(c.simplify(0.05), z2 - z1).translate((x, -y, z1))


def shell():
    s = body(0, Z_FLOOR, TOP - 1.2) + Manifold.batch_hull([body(0, TOP - 1.3, TOP - 1.2), body(-1.2, TOP - .1, TOP)])
    if PLUGIN:              # the amp module's screw terminal is taller than the rest: a bump over that corner
        x1, y1, x2, y2, z = AMP_TERMINAL
        x3, y0 = OUTSIDE[2], OUTSIDE[1]
        bump = Manifold.batch_hull([rounded(x1 - 5.5, y0, x3, y2 + 4.3, (2, 6, 2, 2), TOP - 2, TOP - 1.9),
                                    rounded(x1 - 2.5, y0 + 1.2, x3 - 1.2, y2 + 1.8, (2, 4.8, 2, 2), z + 1.6, z + 1.7)])
        s += bump - box(x1 - 9, y0 - 1, TOP - 3, x3 + 1, y2 + 9, TOP - 1.5)
    s -= body(-WALL, Z_FLOOR - 1, TOP_IN)
    if PLUGIN:
        s -= box(x1 - .8, y1 - 2.5, TOP_IN - 1, x2 + .8, y2 + .5, z + .3)
    # pillars that press on the PCB and take the screws
    for x, y in HOLES + BAY_HOLES:
        s += cyl(x, y, 0, TOP_IN + .5, 6.0)
        s -= cyl(x, y, -1, 14, SCREW_PILOT)
    # the panel around the screen, then the screen's window: a sloped frame down to just above the glass
    x1, y1, x2, y2 = SCREEN_WINDOW
    s -= rounded(*PANEL_AT, PANEL_CORNERS, TOP - PANEL, TOP + 1)
    top, z1, slope = TOP - PANEL, SCREEN_GLASS + .5, 3.5 if PLUGIN else 1.5
    if z1 < TOP_IN:
        s += frustum(grow(SCREEN_WINDOW, 1.6), z1, grow(SCREEN_WINDOW, 1.6 + slope * (TOP_IN + .5 - z1) / (top - z1)),
                     TOP_IN + .5)
    k = 0.01 / (top - z1) * slope
    s -= box(*SCREEN_WINDOW[:2], 0, *SCREEN_WINDOW[2:], z1 + .01)
    s -= frustum(grow(SCREEN_WINDOW, -k), z1 - .01, grow(SCREEN_WINDOW, slope + k), top + .01)
    # microphone: a round raised grille that matches the button, and a sleeve down to the capsule
    s += cyl(*MIC, TOP - .5, TOP + .8, 14, 13)
    s += cyl(*MIC, max(MIC_TOP - 4, 4.0), TOP_IN + .5, 15)
    s -= cyl(*MIC, MIC_TOP - 5, max(MIC_TOP + .4, TOP_IN), 12.4)
    for i in range(-2, 3):
        for j in range(-2, 3):
            if math.hypot(i, j) < 2.3:
                s -= cyl(MIC[0] + 2.2 * i, MIC[1] + 2.2 * j, TOP_IN - .1, TOP + 1, 1.5)
    # speaker: three low walls to sit in (the case's side is the fourth), slanted slots above it
    x, y = SPEAKER_AT
    w, h = SPEAKER[0] / 2 + .3, SPEAKER[1] / 2 + .3
    frame = box(x - w - 1.4, y - h - 1.4, TOP_IN - 4, PCB_W + GAP + .5, y + h + 1.4, TOP_IN + .5) - \
        box(x - w, y - h, TOP_IN - 5, PCB_W + GAP, y + h, TOP_IN)
    s += frame ^ body(-.5, TOP_IN - 5, TOP)
    slots = [box(-9.5, 5.2 * i - 1, TOP_IN - 1, 9.5, 5.2 * i + 1, TOP + 1) for i in range(-3, 4)]
    slots = Manifold.batch_boolean(slots, OpType.Add).rotate((0, 0, 28)).translate((x, -y, 0))
    s -= slots ^ box(x - 8.3, y - 18.5, 0, x + 8.3, y + 18.5, 99)
    # knob and button
    s -= cyl(*KNOB, TOP_IN - 1, TOP + 1, 11.2)
    s -= cyl(*BUTTON, TOP_IN - 1, TOP + 1, 11.6)
    # top edge: USB or programming plug, and the power switch with sloped sides for a fingertip
    s -= box(PORT[0], -GAP - WALL - 1, PORT_Z[0], PORT[1], -GAP + 1, PORT_Z[1])
    yi, yo = -GAP, -GAP - WALL
    s -= Manifold.hull_points(np.array([(POWER + sx * (5.5 + e), -y, 2.2 + sz * (4 + e))
                                        for y, e in ((yi + .5, 0), (yo - .1, 2.4)) for sx in (-1, 1)
                                        for sz in (-1, 1)], float))
    # labels, 0.6 mm deep
    for t, x, y, size in (("OFF", 35.5, 3.5, 2.4), ("ON", 54, 3.5, 2.4), ("PITCH DETECTOR", 38.5, 57.0, 3.4),
                          ("TUNER", 8.0, 87.5, 2.4), ("SPEED", 28.0, 87.5, 2.4), ("GUITAR / PIANO", 80.0, 76.5, 1.8),
                          ("MIC", 62, 84, 2.4)):
        s -= text(t, x, y, size, TOP - .6, TOP + 1)
    s -= text("USB" if PLUGIN else "PROGRAM", 10.3, 3.5, 2.4 if PLUGIN else 1.9, TOP - .6, TOP + 1)
    return s


def bottom():
    s = Manifold.batch_hull([body(-1, Z_BOTTOM, Z_BOTTOM + .1), body(0, Z_BOTTOM + 1, Z_FLOOR)])
    s += body(-WALL - .25, Z_FLOOR - .1, Z_FLOOR + 2.4) - body(-WALL - 1.65, Z_FLOOR - 1, Z_FLOOR + 4)
    for x, y in HOLES:
        s += cyl(x, y, Z_FLOOR - .1, -PCB_T, 8)
    for x, y in BAY_HOLES:
        s += cyl(x, y, Z_FLOOR - .1, -.1, 7.4) ^ body(-WALL - .25, Z_FLOOR - 1, 1)
    x, y = DOOR_SCREW
    s += cyl(x, y, Z_FLOOR - .1, Z_FLOOR + 6, 7.4) + box(OPENING[2], y - 8, Z_FLOOR - .1, x + 6, y + 8, Z_FLOOR + 2)
    s -= box(OPENING[0], OPENING[1], Z_BOTTOM - 1, OPENING[2], OPENING[3], Z_FLOOR + 4)
    s -= box(OPENING[2] - 1, y - 6, Z_BOTTOM - 1, x + 4.2, y + 6, Z_BOTTOM + 1.8)
    s -= cyl(x, y, Z_BOTTOM, Z_FLOOR + 5, SCREW_PILOT)
    for x, y in HOLES + BAY_HOLES:                     # M3 x 16, head sunk into the bottom
        s -= cyl(x, y, Z_BOTTOM - 1, 1, 3.4)
        s -= cyl(x, y, Z_BOTTOM - 1, Z_BOTTOM + 2.5, 6.2) + cyl(x, y, Z_BOTTOM + 2.49, Z_BOTTOM + 3.9, 6.2, 3.4)
    return s


def door():
    x1, y1, x2, y2 = grow(OPENING, -.3)
    x, y = DOOR_SCREW
    s = box(x1, y1, Z_BOTTOM, x2, y2, Z_FLOOR) + box(x2 - 1, y - 5.7, Z_BOTTOM, x + 3.9, y + 5.7, Z_BOTTOM + 1.6)
    # hook on the left: its underside slopes, so that it prints without support
    z = Z_FLOOR
    s += Manifold.hull_points(np.array([(px, -py, pz) for py in (y - 12, y + 12) for px, pz in (
        (x1 + .5, z - .5), (x1 + 2, z - .5), (x1 + 2, z + 3.6), (x1, z), (x1 - 2.6, z + 2.6), (x1 - 2.6, z + 3.6))], float))
    s -= cyl(x, y, Z_BOTTOM - 1, Z_FLOOR, 3.4) + cyl(x, y, Z_BOTTOM - .01, Z_BOTTOM + 1.3, 6.2, 3.6)
    s -= text("3 x AA", 0, 0, 6, 0, .6).mirror((1, 0, 0)).translate((HOLDER_AT[0], -HOLDER_AT[1], Z_BOTTOM - .1))
    return s


def knob():
    """A low disc with a raised cross; the notch in the cross is the pointer."""
    x, y = KNOB
    z1, z2 = 8.4, TOP + .6
    s = cyl(x, y, z1, z2 + .5, 10) + cyl(x, y, z2, z2 + 2.2, 25) + \
        box(x - 11, y - 3.8, z2 + 2, x + 11, y + 3.8, z2 + 4) + box(x - 3.8, y - 11, z2 + 2, x + 3.8, y + 11, z2 + 4)
    s -= box(x - .8, y - 12, z2 + 3.2, x + .8, y - 3, z2 + 5)
    s -= cyl(x, y, z1 - 1, SHAFT_TOP + .5, SHAFT_D + KNOB_FIT) + cyl(x, y, z1 - .01, z1 + .8, 7.4, SHAFT_D + KNOB_FIT)
    return s


def panel():
    s = rounded(*grow(PANEL_AT, -.15), tuple(r - .15 for r in PANEL_CORNERS), TOP - PANEL + .01, TOP)
    hole = grow(SCREEN_WINDOW, 3.5 if PLUGIN else 1.5)
    s -= box(*hole[:2], TOP - 2, *hole[2:], TOP + 1)
    return s


def button():
    """Drops into the face from inside: its cone keeps it from falling out, its stem rests on the switch."""
    x, y = BUTTON
    return cyl(x, y, TOP_IN - .4, TOP + 1.6, 11) + cyl(x, y, TOP_IN - 2.4, TOP_IN - .3, 14.4, 11) + \
        cyl(x, y, BUTTON_TOP + .1, TOP_IN - 2, 6)


def contents():
    """The PCB and what is on it, as simple solids: for checking the fit."""
    h = 12.6 if PLUGIN else 0
    c = {"PCB": rounded(0, 0, PCB_W, PCB_H, 3, -PCB_T, 0),
         "solder joints": box(1.8, 9.5, -PCB_T - 2.4, 82, 46, -PCB_T) + box(70, 9.5, -PCB_T - 2.4, 89.5, 24.5, -PCB_T) + box(8.0, 54, -PCB_T - 2.4, 80.5, 87.5, -PCB_T) +
         box(30, 1.5, -PCB_T - 2.4, 82.5, 10, -PCB_T),
         "screen": box(20.5, 8.6, 8.2, 70.5, 54.4, 12.6) + box(24.5, 14.5, 12.6, 70.5, 49.8, SCREEN_GLASS),
         "screen socket": box(20.2, 11.1, 0, 23.0, 52, 11),
         "knob body": box(10.0, 65, 0, 21.0, 79, 7.6),
         "battery terminal": box(25.3, 77.2, 0, 35.7, 88, 14.5),
         "speaker plug": box(74, 82.4, 0, 80.2, 87.4, 10),
         "push button": box(74.0, 62.7, 0, 84.0, 69.3, 3.6) + cyl(*BUTTON, 3.5, BUTTON_TOP, 3.5),
         "power switch": box(POWER - 4.6, 1.1, 0, POWER + 4.6, 8.8, 3.7) + box(POWER - 1.8, -.9, 1, POWER + 1.8, 1.1, 2.6),
         "microphone": cyl(*MIC, h, MIC_TOP, 9.7),
         "batteries": box(HOLDER_AT[0] - HOLDER[0] / 2, HOLDER_AT[1] - HOLDER[1] / 2, Z_FLOOR + .01,
                          HOLDER_AT[0] + HOLDER[0] / 2, HOLDER_AT[1] + HOLDER[1] / 2, Z_FLOOR + HOLDER[2]),
         "speaker": box(SPEAKER_AT[0] - SPEAKER[0] / 2, SPEAKER_AT[1] - SPEAKER[1] / 2, TOP_IN - SPEAKER[2],
                        SPEAKER_AT[0] + SPEAKER[0] / 2, SPEAKER_AT[1] + SPEAKER[1] / 2, TOP_IN)}
    if PLUGIN:
        x1, y1, x2, y2, z = AMP_TERMINAL
        c["microphone"] += box(54.4, 66.8, 0, 69.6, 87.8, 12.6)
        c["Nano"] = box(1.2, 1.6, 0, 19.4, 44.9, 12.6) + box(6.3, .3, 12.6, 14.3, 9.3, 16.5)
        c["amplifier"] = box(71.8, 5, 8.5, 89.8, 24.4, 13.4) + box(71.8, 21.7, 0, 89.8, 24.4, 9) + \
            box(x1 + 1, y1 + .5, 12.6, x2 - 1, y2 - .5, z)
        c["amplifier's socket"] = box(77.7, .9, 0, 82.9, 3.5, 8.5)
    else:
        c["programming port"] = box(7.1, .4, 0, 14.9, 15, 5.3)
    for x, y in HOLES:
        c["PCB"] -= cyl(x, y, -3, 1, 3.2)
    return c


def check(parts, things):
    errors = []
    for n, p in parts.items():
        if p.is_empty() or p.status().name != "NoError" or len(p.decompose()) != 1:
            errors.append(f"{n} is not one closed solid")
    names = list(parts)
    pairs = [(a, parts[a], b, parts[b]) for i, a in enumerate(names) for b in names[i + 1:]]
    pairs += [(a, parts[a], b, t) for a in names for b, t in things.items()]
    pairs += [(a, things[a], b, things[b]) for a in ("batteries", "speaker") for b in things if b not in (a, "speaker")]
    others = [n for n in things if n not in ("batteries", "speaker", "PCB", "solder joints")]
    pairs += [(a, things[a], b, things[b]) for i, a in enumerate(others) for b in others[i + 1:]]
    # The loaded PCB goes in from below, straight up: look for collisions on the way
    up = [t for n, t in things.items() if n not in ("batteries", "speaker")]
    loaded = Manifold.batch_boolean(up, OpType.Add)
    pairs += [("shell", parts["shell"], f"PCB on its way in, {d} mm down", loaded.translate((0, 0, -d)))
              for d in range(1, 41)]
    for a, p, b, q in pairs:
        v = (p ^ q).volume()
        if v > .05 and {a, b} != {"screen", "screen socket"}:
            errors.append(f"{a} and {b} overlap by {v:.1f} mm3")
    return errors


def mesh(m):
    k = m.to_mesh()
    return np.asarray(k.vert_properties)[:, :3], np.asarray(k.tri_verts)


def write_stl(m, path):
    v, t = mesh(m)
    p = v[t]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(t), np.dtype([("f", "<f4", (4, 3)), ("a", "<u2")]))
    rec["f"][:, 0], rec["f"][:, 1:] = n, p
    with open(path, "wb") as f:
        f.write(b"pitch detector case".ljust(80) + np.uint32(len(t)).tobytes() + rec.tobytes())


def write_wrl(m, path, color):
    v, t = mesh(m)
    pts = ",".join("%.4f %.4f %.4f" % tuple(q / 2.54) for q in v)
    idx = ",".join("%d,%d,%d,-1" % tuple(q) for q in t)
    c = "%.2f %.2f %.2f" % color
    with open(path, "w") as f:
        f.write(f"#VRML V2.0 utf8\nShape {{ appearance Appearance {{ material Material {{ diffuseColor {c} "
                f"specularColor .1 .1 .1 shininess .2 }} }} geometry IndexedFaceSet {{ solid FALSE "
                f"coord Coordinate {{ point [{pts}] }} coordIndex [{idx}] }} }}\n")


SCENE = '''
import json, sys
import pcbnew
board, out, extras = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
b = pcbnew.LoadBoard(board)
def model(fp, path):
    m = pcbnew.FP_3DMODEL(); m.m_Filename = path; fp.Add3DModel(m)
for ref, path in extras["on"]:
    model(b.FindFootprintByReference(ref), path)
fp = pcbnew.FOOTPRINT(b); fp.SetReference("CASE"); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
fp.SetPosition(pcbnew.VECTOR2I(0, 0)); b.Add(fp)
for path in extras["at"]:
    model(fp, path)
b.Save(out)
'''


def pictures(parts, things):
    docs = os.path.join(ROOT, "docs", "case", VERSION)
    os.makedirs(docs, exist_ok=True)
    colors = {"shell": (.74, .73, .69), "bottom": (.62, .61, .58), "door": (.52, .51, .49), "knob": (.13, .13, .14), "button": (.62, .10, .30), "panel": (.30, .31, .36)}
    d3 = os.path.join(ROOT, "pcb", "3d")
    on = [[r, os.path.join(d3, n + ".wrl")] for r, n in (("J1", "nano"), ("J3", "screen"), ("J4", "amp"), ("J5", "mic"))
          if PLUGIN or r == "J3"]
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(d3, os.path.join(tmp, "3d"))          # the boards look for ../3d
        os.makedirs(os.path.join(tmp, "board"))
        solids = {n: (p, colors[n]) for n, p in parts.items()}
        solids["batteries"] = (things["batteries"], (.1, .1, .1))
        solids["speaker"] = (things["speaker"], (.12, .12, .13))
        apart = {"knob": 52, "button": 46, "panel": 46, "shell": 34, "bottom": -24, "door": -50, "batteries": -36, "speaker": 14}
        for n, (p, c) in solids.items():
            write_wrl(p, os.path.join(tmp, n + ".wrl"), c)
            write_wrl(p.translate((0, 0, apart[n])), os.path.join(tmp, n + "_x.wrl"), c)
        with open(os.path.join(tmp, "scene.py"), "w") as f:
            f.write(SCENE)
        jobs = []
        for name, files, view, zoom in (
                ("closed", list(parts), "320,0,335", ".5"),
                ("back", list(parts), "140,0,205", ".45"),
                ("top", list(parts), "0,0,0", ".45"),
                ("exploded", [n + "_x" for n in solids], "300,0,50", ".36")):
            path = os.path.join(tmp, "board", name + ".kicad_pcb")
            extras = json.dumps({"on": on, "at": [os.path.join(tmp, f + ".wrl") for f in files]})
            subprocess.run(["python3", os.path.join(tmp, "scene.py"), os.path.join(ROOT, "pcb", VERSION, "pitch_detector.kicad_pcb"),
                            path, extras], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            jobs.append(subprocess.Popen(["kicad-cli", "pcb", "render", "--side", "top", "--perspective", "--rotate", view, "--pivot", "0,-2.8,0",
                                          "--zoom", zoom, "--quality", "basic", "-w", "1200", "-h", "930", "-o",
                                          os.path.join(docs, name + ".png"), path], stdout=subprocess.DEVNULL))
        assert all(j.wait() == 0 for j in jobs)
    for f in os.listdir(docs):                          # white background instead of a see-through one
        if f.endswith(".png"):
            im = Image.open(os.path.join(docs, f)).convert("RGBA")
            Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB").save(os.path.join(docs, f))


if __name__ == "__main__":
    parts = {"shell": shell(), "bottom": bottom(), "door": door(), "knob": knob(), "button": button(), "panel": panel()}
    things = contents()
    errors = check(parts, things)
    stl = os.path.join(HERE, "stl", VERSION)
    os.makedirs(stl, exist_ok=True)
    for n, p in parts.items():
        q = p.rotate((180, 0, 0)) if n in ("shell", "knob", "button", "panel") else p      # printed face down
        b = q.bounding_box()
        q = q.translate((-(b[0] + b[3]) / 2, -(b[1] + b[4]) / 2, -b[2]))
        write_stl(q, os.path.join(stl, n + ".stl"))
        print(f"{n:7} {b[3] - b[0]:6.1f} x {b[4] - b[1]:5.1f} x {b[5] - b[2]:5.1f} mm, {p.volume() / 1000:5.1f} cm3")
    if errors:
        raise SystemExit("PROBLEMS:\n  " + "\n  ".join(errors))
    print("OK: every part is one closed solid, nothing overlaps, the loaded PCB slides in from below")
    if shutil.which("kicad-cli"):
        pictures(parts, things)
        print("wrote docs/case/" + VERSION)
