"""Export JLCPCB fabrication and assembly files, plus 3D renders.

Usage:  python3 pcb/export_jlcpcb.py plugin|soldered      (after pcb/generate_pcb.py)

Writes to pcb/<version>/jlcpcb/:
  pitch_detector_gerbers.zip   upload this as the PCB
  bom.csv                     assembly parts list (with LCSC part numbers)
  cpl.csv                     assembly placement (pick-and-place) file
and renders (3D views, the schematics as PNG and PDF, and actual_size.pdf,
a 1:1 print of the board) to docs/pcb/<version>/.
"""
import csv
import os
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict

import pcbnew

VERSION = sys.argv[1] if len(sys.argv) > 1 else "plugin"
assert VERSION in ("plugin", "soldered"), __doc__
PCB = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(PCB)
HERE = os.path.join(PCB, VERSION)
BOARD = os.path.join(HERE, "pitch_detector.kicad_pcb")
OUT = os.path.join(HERE, "jlcpcb")
RENDERS = os.path.join(ROOT, "docs", "pcb", VERSION)

LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"


def run(*args):
    subprocess.run(["kicad-cli", *args], check=True, stdout=subprocess.DEVNULL)


os.makedirs(OUT, exist_ok=True)
os.makedirs(RENDERS, exist_ok=True)

# Gerbers and drill files, zipped together
with tempfile.TemporaryDirectory() as tmp:
    run("pcb", "export", "gerbers", "--layers", LAYERS, "--no-protel-ext",
        "-o", tmp + "/", BOARD)
    # Separate PTH and NPTH files (the 3.2 mm mounting holes are NPTH), as
    # JLCPCB's KiCad guide asks.
    run("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "absolute",
        "--excellon-units", "mm", "--excellon-separate-th",
        "--generate-map", "--map-format", "gerberx2",
        "-o", tmp + "/", BOARD)
    zip_base = os.path.join(OUT, "pitch_detector_gerbers")
    shutil.make_archive(zip_base, "zip", tmp)

# BOM and CPL from the footprints' LCSC fields
# Corrections between KiCad's footprint orientation and JLCPCB's models. The
# sockets, SOT-23 and Phoenix MKDS terminal were checked in JLCPCB's assembly
# preview on the singing picture frame's board. The others come from comparing
# pads and outlines of JLCPCB's own (EasyEDA) footprints with KiCad's. The slide
# switches need none: their lever is on the same side in both.
JLC_ROTATION_OFFSETS = {"PinSocket_1x": -90, "SOT-23": 180, "TerminalBlock_Phoenix_MKDS": 180,
                        "SOT-563": 180, "TSSOP-20": -90, "TQFN-16": -90, "Potentiometer_Alps_RK09K": -90,
                        "JST_PH_B2B": 180,
                        # Usual corrections for these packages, not compared with JLCPCB's drawings:
                        "TQFP-32": -90, "SOT-353": 180}


def jlc_rotation_offset(footprint_name):
    for prefix, offset in JLC_ROTATION_OFFSETS.items():
        if footprint_name.startswith(prefix):
            return offset
    return 0


board = pcbnew.LoadBoard(BOARD)
groups = defaultdict(list)
placements = []
for fp in board.GetFootprints():
    ref = fp.GetReference()
    if not fp.HasField("LCSC"):
        continue  # mounting holes
    lcsc = fp.GetFieldText("LCSC")
    name = fp.GetFPID().GetLibItemName().wx_str()
    # One row per LCSC part: JLCPCB rejects a part number that appears on
    # more than one line ("multiple lines match the same part number").
    groups[lcsc].append((ref, fp.GetValue(), name))
    # JLCPCB places parts by their centre. Headers, the terminal and the button
    # have their KiCad origin on pin 1, so use the middle of the pads instead.
    xs = [p.GetPosition().x for p in fp.Pads()]
    ys = [p.GetPosition().y for p in fp.Pads()]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    placements.append([
        ref,
        f"{pcbnew.ToMM(cx):.3f}mm",
        f"{-pcbnew.ToMM(cy):.3f}mm",  # Gerber Y axis points up
        "Top" if fp.GetLayer() == pcbnew.F_Cu else "Bottom",
        f"{(fp.GetOrientationDegrees() + jlc_rotation_offset(name)) % 360:.0f}",
    ])


def refkey(r):
    head = r.rstrip("0123456789")
    return head, int(r[len(head):])


with open(os.path.join(OUT, "bom.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    rows = []
    for lcsc, parts in groups.items():
        parts.sort(key=lambda p: refkey(p[0]))
        values = list(dict.fromkeys(p[1] for p in parts))
        names = list(dict.fromkeys(p[2] for p in parts))
        assert len(names) == 1, f"{lcsc} used with different footprints: {names}"
        rows.append([" / ".join(values), ",".join(p[0] for p in parts), names[0], lcsc])
    for row in sorted(rows, key=lambda r: refkey(r[1].split(",")[0])):
        w.writerow(row)

with open(os.path.join(OUT, "cpl.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for row in sorted(placements, key=lambda r: refkey(r[0])):
        w.writerow(row)

# 3D renders (positive angles only: kicad-cli reads a leading '-' as an option)
VIEWS = [("top", ["--side", "top"]), ("bottom", ["--side", "bottom"]),
         ("angle", ["--side", "top", "--rotate", "310,0,25", "--perspective", "--zoom", "0.75"])]
# The same board with the modules plugged in (pcb/models.py makes the models)
full = pcbnew.LoadBoard(BOARD)
for ref, name in (("J1", "nano"), ("J3", "screen"), ("J4", "amp"), ("J5", "mic")):
    if full.FindFootprintByReference(ref) is None:
        continue
    m = pcbnew.FP_3DMODEL()
    m.m_Filename = os.path.join(PCB, "3d", name + ".wrl")
    full.FindFootprintByReference(ref).Add3DModel(m)
with tempfile.TemporaryDirectory() as tmp:
    shutil.copytree(os.path.join(PCB, "3d"), os.path.join(tmp, "3d"))      # the boards look for ../3d
    os.makedirs(os.path.join(tmp, "board"))
    assembled = os.path.join(tmp, "board", "assembled.kicad_pcb")
    full.Save(assembled)
    jobs = [(BOARD, *v) for v in VIEWS] + [(assembled, "assembled", VIEWS[2][1])]
    procs = [subprocess.Popen(["kicad-cli", "pcb", "render", *extra, "--quality", "basic", "-w", "1200",
                               "-h", "930", "-o", os.path.join(RENDERS, name + ".png"), path],
                              stdout=subprocess.DEVNULL) for path, name, extra in jobs]
    assert all(p.wait() == 0 for p in procs)

# The schematics, as PDF and PNG (pdftoppm is in poppler-utils)
for sch, name in [(os.path.join(HERE, "pitch_detector.kicad_sch"), "schematic"),
                  (os.path.join(PCB, "sim", "audio_power_sim.kicad_sch"), "../simulation")]:
    pdf = os.path.join(RENDERS, name + ".pdf")
    run("sch", "export", "pdf", "-o", pdf, sch)
    subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", pdf,
                    os.path.join(RENDERS, name)], check=True)

# Actual-size print (docs/pcb/actual_size.pdf): the board's outline, pad
# openings, holes, silkscreen and part outlines at 1:1 on US Letter, moved in from
# the page corner (where printers can't print) and with a 100 mm ruler to
# check the printer didn't scale it. Made from a copy: the board is unchanged.
SHIFT = (40.0, 40.0)                      # board's top-left corner on the page, mm
LAYER = pcbnew.Dwgs_User                  # drawing-only layer, never in the Gerbers


def mm(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def line(b, x1, y1, x2, y2, w=0.15):
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(mm(x1, y1))
    s.SetEnd(mm(x2, y2))
    s.SetLayer(LAYER)
    s.SetWidth(pcbnew.FromMM(w))
    b.Add(s)


def label(b, text, x, y, size=2.5, left=False):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(text)
    t.SetLayer(LAYER)
    t.SetTextSize(mm(size, size))
    t.SetTextThickness(pcbnew.FromMM(size * 0.12))
    t.SetPosition(mm(x, y))
    if left:
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    b.Add(t)


copy = pcbnew.LoadBoard(BOARD)
offset = mm(*SHIFT)
for item in (list(copy.GetFootprints()) + list(copy.GetDrawings()) +
             list(copy.GetTracks()) + list(copy.Zones())):
    item.Move(offset)
x0, y0 = SHIFT
label(copy, f"Pitch detector ({VERSION}) - PCB at actual size (top view)", x0, 22, 4.0, left=True)
label(copy, "US Letter, landscape. Print at 100% / \"Actual size\" (turn off \"Fit to page\").",
      x0, 30, 2.5, left=True)
label(copy, "Board: 90 x 90 mm. The ruler below must measure exactly 100 mm.",
      x0, 35, 2.5, left=True)
ry = y0 + 90 + 14                         # ruler under the board
line(copy, x0, ry, x0 + 100, ry, 0.25)
for i in range(101):
    h = 6 if i % 10 == 0 else 4 if i % 5 == 0 else 2.5
    line(copy, x0 + i, ry, x0 + i, ry - h, 0.25 if i % 10 == 0 else 0.15)
    if i % 10 == 0:
        label(copy, str(i), x0 + i, ry + 4, 2.5)
label(copy, "mm", x0 + 108, ry + 4, 2.5)
with tempfile.TemporaryDirectory() as tmp:
    tmp_board = os.path.join(tmp, "actual_size.kicad_pcb")
    copy.Save(tmp_board)
    with open(tmp_board) as f:                # US Letter page, landscape
        text = f.read()
    assert '(paper "A4")' in text
    with open(tmp_board, "w") as f:
        f.write(text.replace('(paper "A4")', '(paper "USLetter")', 1))
    run("pcb", "export", "pdf", "--mode-single", "--black-and-white", "--exclude-value",
        "--layers", "Edge.Cuts,F.Mask,F.Silkscreen,F.Fab,Dwgs.User",
        "--drill-shape-opt", "2", "-o", os.path.join(RENDERS, "actual_size.pdf"), tmp_board)

print("wrote", OUT, "and", RENDERS)
