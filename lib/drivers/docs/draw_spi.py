# Draws spi.svg, the timing of two bytes on the wires: python3 lib/drivers/docs/draw_spi.py
import os

BYTES = [(0x2C, 0, 'command 2C: pixels follow'), (0xF8, 1, 'data F8: first half of a red pixel')]
LEFT, BIT, GAP, HIGH = 112, 44, 56, 34            # sizes in the drawing
ROWS = {'A0': 92, 'SCL': 162, 'SDA': 232}         # the 0 V line of each wire
INK, BLUE, RED, GRAY = '#111', '#1f5fd0', '#c62828', '#666'


def text(x, y, s, size=13, anchor='middle', color=INK, weight=400):
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}" '
            f'font-family="Arial,Helvetica,sans-serif">{s}</text>')


def wire(points, color):
    return f'<polyline points="{" ".join(f"{x},{y}" for x, y in points)}" fill="none" stroke="{color}" stroke-width="2.4"/>'


def level(row, high):
    return ROWS[row] - (HIGH if high else 0)


out, a0, scl, sda = '', [], [], []
x = LEFT
a0.append((x - 14, level('A0', 1)))
scl.append((x - 14, level('SCL', 0)))
sda.append((x - 14, level('SDA', 0)))
end = 0
for number, (byte, is_data, label) in enumerate(BYTES):
    a0 += [(x - 8, a0[-1][1]), (x - 8, level('A0', is_data))]
    out += text(x + 4 * BIT, 34, label, 14, weight=700)
    out += f'<path d="M{x},44 v-4 h{8 * BIT} v4" fill="none" stroke="{GRAY}"/>'
    for i in range(8):
        bit = byte >> (7 - i) & 1
        left = x + i * BIT
        middle = left + BIT / 2
        sda += [(left, sda[-1][1]), (left, level('SDA', bit))]                  # changes while SCL is low
        scl += [(middle, level('SCL', 0)), (middle, level('SCL', 1)), (left + BIT, level('SCL', 1)), (left + BIT, level('SCL', 0))]
        out += f'<path d="M{middle},{level("SCL", 1)} V{ROWS["SDA"] + 6}" stroke="{RED}" stroke-dasharray="3 3"/>'
        out += text(middle, ROWS['SDA'] + 22, bit, 14, color=RED, weight=700)
        if i == 7:                                                            # A0 is read with the last bit
            out += f'<path d="M{middle},{ROWS["A0"] - HIGH - 4} V{level("SCL", 1)}" stroke="{BLUE}" stroke-dasharray="3 3"/>'
            out += f'<circle cx="{middle}" cy="{level("A0", is_data)}" r="4.5" fill="{BLUE}"/>'
    x += 8 * BIT
    end = x
    x += GAP
for points, row in ((a0, 'A0'), (scl, 'SCL'), (sda, 'SDA')):
    points.append((end + 14, points[-1][1]))
for name, pin in (('A0', 'D9'), ('SCL', 'D13'), ('SDA', 'D11')):
    out += text(14, ROWS[name] - 14, name, 15, 'start', weight=700) + text(54, ROWS[name] - 14, pin, 13, 'start', GRAY)
out += wire(a0, BLUE) + wire(scl, INK) + wire(sda, INK)
out += text(LEFT, 280, 'Red: the screen reads SDA each time SCL goes up, highest bit first.', 13, 'start', RED)
out += text(LEFT, 299, 'Blue: with the 8th bit it reads A0. Low = that byte was a command, high = data.', 13, 'start', BLUE)
W, H = end + 30, 314
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, 'spi.svg'), 'w') as f:
    f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<rect width="{W}" height="{H}" fill="#fff"/>{out}</svg>\n')
