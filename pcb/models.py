"""Simple 3D models (VRML) of the plug-in modules and the knob, for the renders.

Usage:  python3 pcb/models.py
Writes pcb/3d/*.wrl. Sizes come from photos of the real modules, with the
2.54 mm pin spacing as the ruler, and from the Alps RK09K drawing. They are for
looking at and for checking the fit, not exact copies.

Each model's origin is pin 1 of its socket (or of the knob), as placed by the
KiCad footprint before it is turned: x right, y up, z above the board, in mm.
"""
import math
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "3d")
SOCKET = 8.5                     # the module's pin strip rests on top of the socket
STRIP = 2.5
BOARD_Z = SOCKET + STRIP         # underside of a plugged-in module's board
T = 1.6                          # its thickness
BLUE, PURPLE, BLACK, WHITE = (.02, .16, .42), (.22, .06, .30), (.05, .05, .06), (.9, .9, .88)
SILVER, GREEN, GOLD, GLASS = (.75, .75, .78), (.1, .55, .25), (.85, .65, .2), (.02, .02, .03)


def faces(points, polygons, color):
    """One solid, as a list of corners (mm) and the faces between them."""
    c = " ".join(f"{v:.2f}" for v in color)
    pts = ", ".join(" ".join(f"{v / 2.54:.4f}" for v in p) for p in points)
    idx = ", ".join(", ".join(str(i) for i in f) + ", -1" for f in polygons)
    return (f"Shape {{ appearance Appearance {{ material Material {{ diffuseColor {c} specularColor .2 .2 .2 "
            f"shininess .3 }} }} geometry IndexedFaceSet {{ solid FALSE coord Coordinate {{ point [ {pts} ] }} "
            f"coordIndex [ {idx} ] }} }}\n")


def prism(corners, z1, z2, color):
    """A flat shape, corners anticlockwise from above, from height z1 to z2."""
    n = len(corners)
    return faces([(*p, z1) for p in corners] + [(*p, z2) for p in corners],
                 [range(n - 1, -1, -1), range(n, 2 * n)] +
                 [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], color)


def box(x1, y1, z1, x2, y2, z2, color):
    x1, x2, y1, y2 = min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)
    return prism([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], z1, z2, color)


def cylinder(x, y, z1, z2, d, color, n=32):
    return prism([(x + d / 2 * math.cos(2 * math.pi * i / n), y + d / 2 * math.sin(2 * math.pi * i / n))
                  for i in range(n)], z1, z2, color)


def pins(n, dx, dy, x=0.0, y=0.0):
    """A module's pin strip on a socket, with solder dots on top of its board."""
    x2, y2 = x + dx * (n - 1), y + dy * (n - 1)
    out = box(min(x, x2) - 1.2, min(y, y2) - 1.2, SOCKET, max(x, x2) + 1.2, max(y, y2) + 1.2, BOARD_Z, BLACK)
    return out + "".join(cylinder(x + i * dx, y + i * dy, BOARD_Z + T, BOARD_Z + T + .6, 1.6, SILVER)
                         for i in range(n))


def save(name, *parts):
    with open(os.path.join(OUT, name + ".wrl"), "w") as f:
        f.write("#VRML V2.0 utf8\n" + "".join(parts))


top = BOARD_Z + T
os.makedirs(OUT, exist_ok=True)
# In the sockets' own footprints the pins run down (-y) from pin 1.
# Nano: the USB end is up; the second row (D13 ...) is 15.24 mm to the left.
save("nano", pins(15, 0, -2.54), pins(15, 0, -2.54, x=-15.24),
     box(-16.62, 3.9, BOARD_Z, 1.38, -39.3, top, BLUE),
     box(-11.5, 5.2, top, -3.8, -3.8, top + 3.9, SILVER),            # USB socket
     box(-10.6, -13, top, -4.6, -19, top + 1.0, BLACK),              # ATmega328P
     box(-9.4, -24, top, -5.8, -27.5, top + 1.6, SILVER))            # reset button
save("screen", pins(16, 0, -2.54),
     box(-1.1, 3.9, BOARD_Z, 48.9, -41.9, top, BLUE),
     box(2.9, -2.0, top, 48.9, -37.3, top + 2.4, WHITE),
     box(4.4, -3.2, top + 2.4, 42.6, -36.0, top + 2.6, GLASS),
     box(7.0, -5.0, top + 2.6, 42.0, -33.0, top + 2.65, (.05, .12, .10)),
     box(12, 3.9, BOARD_Z - 2.8, 38, -13, BOARD_Z, SILVER))          # SD card slot underneath
save("mic", pins(3, 0, -2.54),
     box(-1.6, 5.0, BOARD_Z, 19.4, -10.1, top, (.45, .03, .30)),
     cylinder(12.2, -2.54, top, top + 6.0, 9.7, SILVER), cylinder(12.2, -2.54, top + 6.0, top + 6.1, 8.0, BLACK))
save("amp", pins(7, 0, -2.54),
     box(-1.4, 1.3, BOARD_Z, 18.1, -16.6, top, PURPLE),
     box(11.6, -3.4, top, 19.0, -11.8, top + 8.5, GREEN),            # screw terminal
     *[cylinder(15.3, y, top + 8.5, top + 8.6, 2.6, SILVER) for y in (-5.9, -9.4)],
     box(4.6, -6.2, top, 7.6, -9.2, top + .8, BLACK))
save("capsule", cylinder(0, 0, 0.2, 6.7, 9.7, SILVER), cylinder(0, 0, 6.7, 6.8, 8.0, BLACK))
# Knob RK09K1130A8G: 6 mm shaft, 15 mm from the board to the tip
save("knob", box(1.0, 2.4, 0, 12.4, -7.4, 6.8, (.25, .35, .6)), cylinder(7.5, -2.5, 6.8, 7.6, 7.0, SILVER),
     cylinder(7.5, -2.5, 7.6, 15.0, 6.0, BLACK),
     *[cylinder(0, -2.5 * i, -2.5, 1.0, .9, SILVER) for i in range(3)])
print("wrote", OUT)
