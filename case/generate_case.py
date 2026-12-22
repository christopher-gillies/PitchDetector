"""3D-printed case for the pitch detector PCB.

Usage:  pip install manifold3d numpy pillow     (once, in a virtual environment)
        python3 case/generate_case.py
Writes case/stl/*.stl, checks that the parts fit, and (with KiCad installed)
draws the pictures in docs/case/.

Four parts, all printable without supports and already lying the right way:
shell (top and walls, printed face down), bottom, battery door, knob.
Six M3 screws go up through the bottom into the shell, four of them through the
PCB. The batteries and the speaker sit behind the PCB, not under it, so the case
stays thin. The battery door hooks in on one side and has one screw.

Coordinates in this file: x and y as on the PCB (mm from its top left corner, y
toward the player), z = 0 at the top of the PCB. y is flipped when solids are
made, so the finished parts are not mirror images.
"""
import math
import os
import shutil
import subprocess
import tempfile

import numpy as np
from manifold3d import CrossSection, Manifold, OpType
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# ------------------------------------------------------ measure these ---
# Marked (m): measure your own part and change the number before printing.
HOLDER = (58, 48, 16)          # (m) 3 x AA holder: width, depth, height
SPEAKER = (20, 40, 5.8)        # (m) speaker: width, depth, height (MikroE 8 ohm 2 W: 40 x 20 x 5.8)
SCREEN_WINDOW = (17, 11, 53, 41)   # (m) left, top, right, bottom of the visible picture
SCREEN_GLASS = 15.2            # (m) top of the glass above the PCB, module plugged in
MIC = (58.04, 62.8)            # (m) middle of the microphone capsule
MIC_TOP = 18.6                 # (m) top of the capsule above the PCB
KNOB = (78.0, 20.0)            # shaft, from the PCB
SHAFT_D, SHAFT_TOP = 6.0, 30.0 # Alps RK09K1130A70
KNOB_FIT = 0.15                # (m) added to the knob's hole; more = looser
USB = (63.42, 14.5)            # middle of the Nano's USB socket: y, z
SWITCHES = (14.5, 32.5)        # slide switches: y

# ------------------------------------------------------- the case itself ---
PCB_W, PCB_H, PCB_T = 100.0, 80.0, 1.6
GAP, WALL = 1.3, 2.4           # around the PCB (the switch levers stick out 0.9)
BACK = 53.5                    # room behind the PCB for batteries and speaker
TOP_IN, TOP = 17.4, 19.8       # under and over side of the top (USB socket: 16.5)
CHAMBER = 3.5                  # room under the PCB for solder joints
FLOOR = 3.0
Z_FLOOR = -PCB_T - CHAMBER     # inside of the bottom
Z_BOTTOM = Z_FLOOR - FLOOR
HOLES = [(3.5, 3.5), (96.5, 3.5), (3.5, 76.5), (96.5, 76.5)]
REAR_HOLES = [(3.5, -48.5), (75.0, -48.5)]
OPENING = (8.5, -51.5, 70.5, -1.5)      # battery door
HOLDER_AT = (40.3, -26.5)      # middle of the battery holder
SPEAKER_AT = (90.7, -27.0)     # middle of the speaker, under the top
DOOR_SCREW = (75.0, -26.5)
SCREW_PILOT = 2.6              # M3 cuts its own thread in this
N = 64


def box(x1, y1, z1, x2, y2, z2):
    return Manifold.cube((x2 - x1, y2 - y1, z2 - z1)).translate((x1, -y2, z1))


def cyl(x, y, z1, z2, d1, d2=None):
    return Manifold.cylinder(z2 - z1, d1 / 2, (d2 or d1) / 2, N).translate((x, -y, z1))


def rounded(x1, y1, x2, y2, r, z1, z2):
    s = CrossSection.square((x2 - x1 - 2 * r, y2 - y1 - 2 * r)).translate((x1 + r, -y2 + r))
    return Manifold.extrude(CrossSection.batch_hull(
        [s.translate((r * math.cos(a), r * math.sin(a))) for a in np.linspace(0, 2 * math.pi, N, False)]),
        z2 - z1).translate((0, 0, z1))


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
    out = (-GAP - WALL, -BACK - WALL, PCB_W + GAP + WALL, PCB_H + GAP + WALL)
    s = rounded(*out, 6, Z_FLOOR, TOP - 1) + rounded(*out, 6, TOP - 1, TOP).trim_by_plane((0, 0, -1), -TOP)
    # softened top edge
    edge = Manifold.batch_hull([rounded(*out, 6, Z_FLOOR, TOP - 1.2), rounded(*grow(out, -1.2), 4.8, TOP - .1, TOP)])
    s = (s ^ edge) - rounded(*grow(out, -WALL), 3.6, Z_FLOOR - 1, TOP_IN)
    # pillars that press on the PCB's corners and take the screws
    for x, y in HOLES + REAR_HOLES:
        s += cyl(x, y, 0, TOP_IN + .5, 6.0)
        s -= cyl(x, y, -1, 14, SCREW_PILOT)
    # screen: a sloped frame reaching down to just above the glass
    z1, slope = SCREEN_GLASS + .5, 4.0
    top_open = grow(SCREEN_WINDOW, slope)
    s += frustum(grow(SCREEN_WINDOW, 1.6), z1, grow(SCREEN_WINDOW, 1.6 + slope * (TOP_IN + .5 - z1) / (TOP - z1)),
                 TOP_IN + .5)
    k = 0.01 / (TOP - z1) * slope
    s -= frustum(grow(SCREEN_WINDOW, -k), z1 - .01, grow(top_open, k), TOP + .01)
    # microphone: a sleeve around the capsule and small holes in the top
    s += cyl(*MIC, MIC_TOP - 4, TOP_IN + .5, 15)
    s -= cyl(*MIC, MIC_TOP - 5, MIC_TOP + .4, 12.4)
    for i in range(-2, 3):
        for j in range(-2, 3):
            if math.hypot(i, j) < 2.3:
                s -= cyl(MIC[0] + 2.2 * i, MIC[1] + 2.2 * j, TOP_IN - .1, TOP + 1, 1.5)
    # speaker: three low walls to sit in (the case's side is the fourth), slots above it
    x, y = SPEAKER_AT
    w, h = SPEAKER[0] / 2 + .3, SPEAKER[1] / 2 + .3
    s += box(x - w - 1.4, y - h - 1.4, TOP_IN - 4, PCB_W + GAP + .5, y + h + 1.4, TOP_IN + .5) - \
        box(x - w, y - h, TOP_IN - 5, PCB_W + GAP, y + h, TOP_IN)
    for i in range(-4, 5):
        s -= box(x - SPEAKER[0] * .32, y + 3.6 * i - .9, TOP_IN - 1, x + SPEAKER[0] * .32, y + 3.6 * i + .9, TOP + 1)
    # knob
    s -= cyl(*KNOB, TOP_IN - 1, TOP + 1, 11.2)
    # USB socket and the plug's grip
    y, z = USB
    s -= box(-GAP - WALL - 1, y - 7, z - 4, -GAP + 1, y + 7, z + 4)
    # slide switches: a window with sloped sides, so that a fingertip reaches the lever
    xi, xo = PCB_W + GAP, PCB_W + GAP + WALL
    for y in SWITCHES:
        s -= Manifold.hull_points(np.array([(x, -(y + sy * (5.5 + e)), 2.2 + sz * (4 + e))
                                            for x, e in ((xi - .5, 0), (xo + .1, 2.4)) for sy in (-1, 1)
                                            for sz in (-1, 1)], float))
    # labels, 0.6 mm deep
    for t, x, y, size in (("PIANO", 96.3, 10.5, 2.2), ("GUITAR", 95.6, 18.5, 2.2), ("OFF", 97.8, 28.5, 2.2),
                          ("ON", 98.4, 36.5, 2.2), ("TUNER", 69, 35.5, 2.6), ("SPEED", 87, 35.5, 2.6)):
        s -= text(t, x, y, size, TOP - .6, TOP + 1)
    return s


def bottom():
    inside = (-GAP, -BACK, PCB_W + GAP, PCB_H + GAP)
    s = Manifold.batch_hull([rounded(*grow(inside, WALL - 1), 5, Z_BOTTOM, Z_BOTTOM + .1),
                             rounded(*grow(inside, WALL), 6, Z_BOTTOM + 1, Z_FLOOR)])
    lip = grow(inside, -.25)
    s += rounded(*lip, 3.4, Z_FLOOR - .1, Z_FLOOR + 3) - rounded(*grow(lip, -1.4), 2, Z_FLOOR - 1, Z_FLOOR + 4)
    for x, y in HOLES:
        s += cyl(x, y, Z_FLOOR - .1, -PCB_T, 8)
    for x, y in REAR_HOLES:
        s += cyl(x, y, Z_FLOOR - .1, -.1, 8)
    x, y = DOOR_SCREW
    s += cyl(x, y, Z_FLOOR - .1, Z_FLOOR + 6, 7.4)
    s -= box(OPENING[0], OPENING[1], Z_BOTTOM - 1, OPENING[2], OPENING[3], Z_FLOOR + 4)
    s -= box(OPENING[2] - 1, y - 6, Z_BOTTOM - 1, x + 4.2, y + 6, Z_BOTTOM + 1.8)
    s -= cyl(x, y, Z_BOTTOM, Z_FLOOR + 5, SCREW_PILOT)
    for x, y in HOLES + REAR_HOLES:                    # M3 x 16, head sunk into the bottom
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
    x, y = KNOB
    z1, z2, z3 = 12.0, TOP + .8, SHAFT_TOP + 2.4
    s = cyl(x, y, z1, z2 + .5, 10) + cyl(x, y, z2, z3 - 1.2, 22) + cyl(x, y, z3 - 1.2, z3, 22, 19.6)
    for i in range(24):
        a = 2 * math.pi * i / 24
        s -= cyl(x + 11.4 * math.cos(a), y + 11.4 * math.sin(a), z2 - 1, z3 - 1.3, 1.8)
    s -= box(x - .7, y - 9.8, z3 - .7, x + .7, y - 2, z3 + 1)          # pointer
    s -= cyl(x, y, z1 - 1, SHAFT_TOP + .5, SHAFT_D + KNOB_FIT) + cyl(x, y, z1 - .01, z1 + .8, 7.4, SHAFT_D + KNOB_FIT)
    return s


def contents():
    """The PCB and what is on it, as simple solids: for checking the fit."""
    c = {"PCB": rounded(0, 0, PCB_W, PCB_H, 3, -PCB_T, 0),
         "solder joints": box(7.6, 5.5, -PCB_T - 3, 92.4, 76, -PCB_T) + box(6, 8, -PCB_T - 3, 99.5, 72.4, -PCB_T),
         "screen": box(9.9, 3.1, 8.2, 59.9, 48.9, 12.6) + box(13.9, 9, 12.6, 59.9, 44.3, SCREEN_GLASS),
         "screen socket": box(9.6, 5.6, 0, 12.4, 46.5, 11),
         "Nano": box(1.6, 54.4, 0, 44.8, 72.5, 12.6) + box(.3, 59.5, 12.6, 9.3, 67.4, 16.5),
         "microphone": box(50.4, 55.6, 0, 65.5, 76.6, 12.6) + cyl(*MIC, 12.6, MIC_TOP, 9.7),
         "knob body": box(73, 13, 0, 83, 26, 7.6),
         "battery terminal": box(61.8, 2, 0, 72.2, 12.8, 14.5),
         "speaker plug": box(83.8, 2.2, 0, 90.2, 7.2, 10),
         "batteries": box(HOLDER_AT[0] - HOLDER[0] / 2, HOLDER_AT[1] - HOLDER[1] / 2, Z_FLOOR + .01,
                          HOLDER_AT[0] + HOLDER[0] / 2, HOLDER_AT[1] + HOLDER[1] / 2, Z_FLOOR + HOLDER[2]),
         "speaker": box(SPEAKER_AT[0] - SPEAKER[0] / 2, SPEAKER_AT[1] - SPEAKER[1] / 2, TOP_IN - SPEAKER[2],
                        SPEAKER_AT[0] + SPEAKER[0] / 2, SPEAKER_AT[1] + SPEAKER[1] / 2, TOP_IN)}
    for x, y in HOLES:
        c["PCB"] -= cyl(x, y, -3, 1, 3.2)
    for i, y in enumerate(SWITCHES):
        c[f"switch {i + 1}"] = box(94.8, y - 4.6, 0, 98.9, y + 4.6, 3.7) + box(98.9, y - 1.8, 1, 100.9, y + 1.8, 2.6)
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
    # The loaded PCB goes in from below, straight up: look for collisions on the way
    up = [t for n, t in things.items() if n not in ("batteries", "speaker")]
    loaded = Manifold.batch_boolean(up, OpType.Add)
    pairs += [("shell", parts["shell"], f"PCB on its way in, {d} mm down", loaded.translate((0, 0, -d)))
              for d in range(1, 41)]
    for a, p, b, q in pairs:
        v = (p ^ q).volume()
        if v > .05:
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
    docs = os.path.join(ROOT, "docs", "case")
    os.makedirs(docs, exist_ok=True)
    colors = {"shell": (.16, .22, .30), "bottom": (.30, .36, .44), "door": (.80, .45, .15), "knob": (.85, .50, .15)}
    d3 = os.path.join(ROOT, "pcb", "3d")
    on = [[r, os.path.join(d3, n + ".wrl")] for r, n in (("J1", "nano"), ("J3", "screen"), ("J5", "mic"))]
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(d3, os.path.join(tmp, "3d"))
        solids = {n: (p, colors[n]) for n, p in parts.items()}
        solids["batteries"] = (things["batteries"], (.1, .1, .1))
        solids["speaker"] = (things["speaker"], (.12, .12, .13))
        apart = {"knob": 52, "shell": 34, "bottom": -24, "door": -50, "batteries": -36, "speaker": 14}
        for n, (p, c) in solids.items():
            write_wrl(p, os.path.join(tmp, n + ".wrl"), c)
            write_wrl(p.translate((0, 0, apart[n])), os.path.join(tmp, n + "_x.wrl"), c)
        with open(os.path.join(tmp, "scene.py"), "w") as f:
            f.write(SCENE)
        jobs = []
        import json
        for name, files, view, zoom in (
                ("closed", ["shell", "bottom", "door", "knob"], "320,0,335", ".55"),
                ("back", ["shell", "bottom", "door", "knob"], "140,0,205", ".45"),
                ("top", ["shell", "bottom", "door", "knob"], "0,0,0", ".45"),
                ("exploded", [n + "_x" for n in solids], "300,0,50", ".38")):
            path = os.path.join(tmp, name + ".kicad_pcb")
            extras = json.dumps({"on": on, "at": [os.path.join(tmp, f + ".wrl") for f in files]})
            subprocess.run(["python3", os.path.join(tmp, "scene.py"), os.path.join(ROOT, "pcb", "pitch_detector.kicad_pcb"),
                            path, extras], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            jobs.append(subprocess.Popen(["kicad-cli", "pcb", "render", "--side", "top", "--perspective", "--rotate", view,
                                          "--zoom", zoom, "--quality", "basic", "-w", "1200", "-h", "930", "-o",
                                          os.path.join(docs, name + ".png"), path], stdout=subprocess.DEVNULL))
        assert all(j.wait() == 0 for j in jobs)
    for f in os.listdir(docs):                          # white background instead of a see-through one
        if f.endswith(".png"):
            im = Image.open(os.path.join(docs, f)).convert("RGBA")
            Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB").save(os.path.join(docs, f))


if __name__ == "__main__":
    parts = {"shell": shell(), "bottom": bottom(), "door": door(), "knob": knob()}
    things = contents()
    errors = check(parts, things)
    stl = os.path.join(HERE, "stl")
    os.makedirs(stl, exist_ok=True)
    for n, p in parts.items():
        q = p.rotate((180, 0, 0)) if n in ("shell", "knob") else p      # printed face down
        b = q.bounding_box()
        q = q.translate((-(b[0] + b[3]) / 2, -(b[1] + b[4]) / 2, -b[2]))
        write_stl(q, os.path.join(stl, n + ".stl"))
        print(f"{n:7} {b[3] - b[0]:6.1f} x {b[4] - b[1]:5.1f} x {b[5] - b[2]:5.1f} mm, {p.volume() / 1000:5.1f} cm3")
    if errors:
        raise SystemExit("PROBLEMS:\n  " + "\n  ".join(errors))
    print("OK: every part is one closed solid, nothing overlaps, the loaded PCB slides in from below")
    if shutil.which("kicad-cli"):
        pictures(parts, things)
        print("wrote docs/case")
