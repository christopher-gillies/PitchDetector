#!/usr/bin/env python3
"""Printable step-by-step build sheet for the compact Nano layout (US Letter).

    python3 hardware/build_sheet.py     # writes hardware/build-sheet.pdf

Needs Chromium. The pictures come from draw.py. Every wire is listed below by its
two holes, and the script stops if that list and the drawing ever disagree.
"""
import math, os, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode = True
import draw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'build-sheet.pdf')

# (board, column, row) of both ends, what the table says, color name, badge position along the wire
WIRES = [
    ((1, 'a', 12), (1, 'L+', 12), 'a12 (Nano 5V)', 'Left + rail', 'red', .5),
    ((1, 'a', 14), (1, 'L-', 14), 'a14 (Nano GND)', 'Left − rail', 'black', .5),
    ((1, 'j', 12), (1, 'R-', 12), 'j12 (Nano GND)', 'Right − rail', 'black', .5),
    ((1, 'L+', 2), (1, 'R+', 3), 'Left + rail', 'Right + rail', 'red', .3),
    ((1, 'a', 30), (1, 'L+', 30), 'a30 (mic VCC)', 'Left + rail', 'red', .5),
    ((1, 'a', 29), (1, 'L-', 28), 'a29 (mic GND)', 'Left − rail', 'black', .5),
    ((1, 'b', 16), (1, 'b', 4), 'b16 (filter)', 'b4 (Nano A0)', 'yellow', .4),
    ((1, 'j', 22), (1, 'R+', 22), 'j22 (knob, outer leg)', 'Right + rail', 'red', .5),
    ((1, 'j', 24), (1, 'R-', 24), 'j24 (knob, outer leg)', 'Right − rail', 'black', .4),
    ((1, 'f', 23), (1, 'c', 5), 'f23 (knob, middle leg)', 'c5 (Nano A1)', 'brown', .16),
    ((2, 'L+', 6), (2, 'a', 6), 'Left + rail', 'a6 (chip DIR)', 'orange', .5),
    ((2, 'd', 6), (2, 'h', 6), 'd6', 'h6 (chip VCC)', 'orange', .5),
    ((2, 'L+', 15), (2, 'a', 14), 'Left <b>+</b> rail', 'a14 (chip A8). <b>Not&nbsp;−!</b>', 'orange', .5),
    ((2, 'i', 6), (2, 'i', 15), 'i6', 'i15 (screen VCC)', 'orange', .5),
    ((2, 'L-', 11), (2, 'a', 11), 'Left − rail', 'a11 (chip A5)', 'black', .5),
    ((2, 'L-', 12), (2, 'a', 12), 'Left − rail', 'a12 (chip A6)', 'black', .5),
    ((2, 'L-', 14), (2, 'a', 13), 'Left − rail', 'a13 (chip A7)', 'black', .5),
    ((2, 'L-', 16), (2, 'a', 15), 'Left − rail', 'a15 (chip GND)', 'black', .5),
    ((2, 'd', 15), (2, 'g', 16), 'd15', 'g16 (screen GND)', 'black', .5),
    ((2, 'h', 7), (2, 'h', 16), 'h7 (chip OE, screen CS)', 'h16', 'black', .5),
    ((2, 'L-', 2), (2, 'g', 1), 'Left − rail', 'g1 (screen LED−)', 'black', .5),
    ((2, 'L-', 24), (2, 'f', 24), 'Left − rail', 'f24 (amp GND)', 'black', .5),
    ((1, 'R-', 17), (2, 'L-', 17), 'Right − rail', 'Left − rail', 'black', .75),
    ((1, 'b', 2), (2, 'L+', 4), '<b>b2 (Nano 3V3)</b>', 'Left + rail', 'orange', .5),
    ((1, 'R+', 6), (2, 'a', 2), 'Right + rail (5 V)', 'a2 (to R3)', 'red', .8),
    ((1, 'R+', 26), (2, 'f', 25), 'Right + rail (5 V)', 'f25 (amp VIN)', 'red', .3),
    ((1, 'c', 1), (2, 'a', 7), 'c1 (Nano D13)', 'a7', 'blue', .5),
    ((1, 'i', 2), (2, 'a', 8), 'i2 (Nano D11)', 'a8', 'green', .9),
    ((1, 'i', 4), (2, 'a', 9), 'i4 (Nano D9)', 'a9', 'purple', .84),
    ((1, 'i', 5), (2, 'a', 10), 'i5 (Nano D8)', 'a10', 'cyan', .76),
    ((1, 'i', 8), (2, 'f', 21), 'i8 (Nano D5)', 'f21 (amp DIN)', 'gray', .8),
    ((1, 'i', 9), (2, 'f', 19), 'i9 (Nano D4)', 'f19 (amp LRC)', 'lime', .8),
    ((1, 'i', 10), (2, 'f', 20), 'i10 (Nano D3)', 'f20 (amp BCLK)', 'dark gray', .8),
]
KEY = {frozenset(w[:2]): i + 1 for i, w in enumerate(WIRES)}
assert len(KEY) == len(WIRES)

# darker colors, so wires stay visible on a black-and-white printer
for n, c in dict(YEL='#9a6a00', GRN='#0c6340', CYN='#0c6f7d', ORG='#b35208', LIM='#577300', GRY='#6c727a', PUR='#5f2f91', BLU='#1a4cae', RED='#b51d1d').items():
    setattr(draw, n, c)
_W, _place, _tft, _amp, _H = draw.W, draw.place, draw.tft, draw.amp, draw.H


def along(p, t):
    d = [math.dist(a, b) for a, b in zip(p, p[1:])]
    left = t * sum(d)
    for (a, b), n in zip(zip(p, p[1:]), d):
        if left <= n:
            return a[0] + (b[0] - a[0]) * left / n, a[1] + (b[1] - a[1]) * left / n
        left -= n
    return p[-1]


def picture(box, bold=(), faint=(), modules=False):
    """The Nano drawing cropped to box, with only the asked-for wires; bold ones get number badges."""
    holes, board, seen, badges = {}, [0], [], []

    def place(x):
        _place(x)
        board[0] += 1
        for c in draw.col:
            for r in range(1, 31):
                if c[0] in 'LR' and r % 6 == 1:
                    continue
                a, b = _H(c, r)
                holes[round(a, 2), round(b, 2)] = (board[0], c, r)

    def W(p, c):
        ends = frozenset(holes[round(q[0], 2), round(q[1], 2)] for q in (p[0], p[-1]))
        n = KEY[ends]           # KeyError: the drawing has a wire that is not in the list
        seen.append(n)
        if n in bold:
            x, y = along(p, WIRES[n - 1][5])
            badges.append(draw.C(x, y, 9.5, '#fff', c, 2) + draw.T(x, y + 4, n, 11, 'middle', '700'))
            return _W(p, c)
        return draw.L(p, '#b9b9b9', 3, 14) if n in faint else ''

    hide = lambda f: f if modules else (lambda *a, **k: ('', {}))
    draw.W, draw.place, draw.tft, draw.amp = W, place, hide(_tft), hide(_amp)
    s = draw.nano()
    draw.W, draw.place, draw.tft, draw.amp = _W, _place, _tft, _amp
    assert sorted(seen) == list(range(1, len(WIRES) + 1)), 'the drawing and the wire list differ'
    x0, y0, x1, y1 = box
    body = s[s.index('>') + 1:s.rindex('</svg>')]
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0} {y0} {x1-x0} {y1-y0}">{body}{"".join(badges)}</svg>'


def table(head, rows, cls=''):
    h = ''.join(f'<th>{c}</th>' for c in head)
    b = ''.join('<tr><td class="b"><i></i></td>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    return f'<table class="{cls}"><tr><th></th>{h}</tr>{b}</table>'


def wires(a, b):
    return table(('Wire', 'From', 'To', 'Color'),
                 [(f'<b>{i}</b>', *WIRES[i - 1][2:5]) for i in range(a, b + 1)])


def note(t):
    return f'<div class="note">{t}</div>'


sch = draw.sch(1)
PAGES = []
PAGES.append(('Tuner and metronome: build sheet',
 'Arduino Nano on two half-size breadboards. Work through the pages in order and tick each box as you go. '
 'Page 1: parts. 2: board 1. 3: board 2. 4: joining the boards. 5: checks with a meter. 6: screen, speaker and first run. 7 and 8: software.',
 f'<div class="sch">{sch}</div><h2>Step 1. Gather the parts</h2><div class="two"><div>' + table(('Part', 'Details'), [
    ('Arduino Nano', 'Header pins fitted; 5 V, ATmega328P'),
    ('Breadboards', '2 half-size, 30 rows each'),
    ('Screen', '1.8" SPI, ST7735, 16 pins'),
    ('74LVC245', 'SN74LVC245A, 20 legs'),
    ('Mic amp', 'MAX4466 type; OUT, GND, VCC'),
    ('Speaker amp', 'MAX98357A, header pins and green terminal fitted'),
    ('Speaker', '4–8 Ω, bare wire ends'),
    ('Jumper wires', '33, male to male')], 'n') + '</div><div>' + table(('Part', 'Details'), [
    ('Knob', 'Potentiometer, 10 kΩ ideal, 1–100 kΩ works'),
    ('R1, R2', 'The two that read 650 Ω'),
    ('R3', '100 Ω (brown black brown, or brown black black black)'),
    ('C1, C2', '0.22 µF, cylindrical'),
    ('C3, C4, C5', '0.1 µF, orange, marked 104'),
    ('C6, C7', '100 pF, orange, marked <b>101</b>, not 104'),
    ('Multimeter', 'For the checks on page 5'),
    ('USB cable', 'One that carries data, not only power')], 'n') + '</div></div><h2>Step 2. Load the code on the bare Nano</h2>'
 + table(('Do this', ''), [
    ('Upload', 'Nothing connected but USB. In the project folder, run the upload command on page 7.'),
    ('<b>Unplug</b>', 'Take the USB cable out. It stays out until page 5.')], 'n')))

PAGES.append(('Step 3. Board 1: Nano, microphone and knob',
 'USB unplugged. Row 1 is at the top. A hole name is its column letter, then its row number. Wire colors are only a suggestion.',
 '<div class="side"><div class="pic">' + picture((44, 128, 602, 898), range(1, 11)) + '</div><div><h2>Parts</h2>' + table(('Part', 'Holes', 'Note'), [
    ('Nano', 'Rows 1–15, d and h', 'USB at the top. D13 in d1, D12 in h1'),
    ('Mic amp', 'e28, e29, e30', 'OUT, GND, VCC from the top'),
    ('R1', 'd22 to d28', '650 Ω, either way round'),
    ('R2', 'e16 to e22', '650 Ω, either way round'),
    ('C1', 'a22, left − rail', '0.22 µF. Any stripe faces −'),
    ('C2', 'a16, left − rail', '0.22 µF. Any stripe faces −'),
    ('C3', 'Left + and − rails, row 5', '0.1 µF (104), either way round'),
    ('C4', 'Right + and − rails, row 30', '0.1 µF (104), either way round'),
    ('Knob', 'g22, g23, g24', 'Middle leg in g23')], 'n') + '<h2>Wires</h2>' + wires(1, 10)
 + note('<b>Read the names printed on your parts.</b> If the mic pins are in another order, or the knob legs are spaced differently, follow the names: '
        'mic OUT must reach R1, and the knob’s middle leg must reach wire 10.') + '</div></div>'
 + note('<b>Rails:</b> any hole on the same rail is fine; it need not be in the exact row drawn. Follow the + and − printed on your board, even if they are swapped compared with the picture. '
        'If a red or blue line has a break halfway down, that rail is in two parts: join them with an extra wire. '
        '<b>Optional:</b> a wire from i11 (Nano D2) to the right − rail selects guitar mode. Without it, piano mode. Or fit a push button: legs in f18, i18, f20 and i20, a wire from i11 to j18, and one from j20 to the right − rail. Each press changes the mode (drawing: nano-breadboard-button.png).')))

PAGES.append(('Step 4. Board 2: level shifter',
 'USB unplugged. Do not fit the screen or the speaker amp yet: the screen covers some of these holes.',
 '<div class="side big"><div class="pic">' + picture((644, 160, 1156, 898), range(11, 23)) + '</div><div><h2>Parts</h2>' + table(('Part', 'Holes', 'Note'), [
    ('74LVC245', 'Rows 6–15, e and f', '<b>Notch at the top.</b> Pin 1 (by the notch) in e6'),
    ('R3', 'd2 to g2', '100 Ω, across the gap'),
    ('C5', 'g6, g7', '0.1 µF (104), either way round'),
    ('C6', 'g20, g24', '100 pF (<b>101</b>, not 104), either way round. Short legs, touching nothing in rows 21–23'),
    ('C7', 'b7, b11', '100 pF (<b>101</b>, not 104), either way round. Short legs, touching nothing in rows 8–10')], 'n') + '<h2>Wires</h2>' + wires(11, 22)
 + note('<b>This board’s + rail is 3.3 V, not 5 V.</b> Never join it to board 1’s + rails. It would damage the screen.')
 + note('<b>Wire 13 goes to +, its neighbors go to −.</b> Chip input A8 (a14) shares its output row with the screen’s power pin, so grounding it would make a short circuit.')
 + '</div></div>'))

PAGES.append(('Step 5. Join the two boards',
 'USB still unplugged. Put board 1 on the left and board 2 on the right, touching. They are drawn apart so you can see the wires. Gray wires are already in.',
 '<div class="wide">' + picture((48, 100, 1160, 880), range(23, 34), range(1, 23)) + '</div>'
 + table(('Wire', 'From board 1', 'To board 2', 'Color'), [(f'<b>{i}</b>', *WIRES[i - 1][2:5]) for i in range(23, 34)])
 + note('<b>Check wire 24 twice.</b> It must start at b2, the Nano’s <b>3V3</b> pin. The two 5 V wires (25 and 26) go to a2 and f25, never to board 2’s + rail.')))

PAGES.append(('Step 6. Checks with a multimeter',
 'Do these before fitting the screen and speaker amp. To reach a hole, push a spare jumper into it and touch the probe to its other end.',
 '<h2>A. Unplugged: look for shorts</h2><p>Meter on continuity (beep), or on 2000 Ω, where a joined pair reads close to 0 and any higher reading counts as not joined. Turn the knob to the middle.</p>'
 + table(('Probe', 'And', 'Should be'), [
    ('Board 1 right + rail', 'Board 1 right − rail', '<b>Not joined</b>: no beep'),
    ('Board 2 left + rail', 'Board 2 left − rail', '<b>Not joined</b>: no beep'),
    ('Board 1 right + rail', 'Board 2 left + rail', '<b>Not joined</b>: no beep'),
    ('Board 2 g15 (screen VCC)', 'Board 2 left + rail', 'Joined'),
    ('Board 2 i1, i7, i16', 'Board 2 left − rail', 'Joined, all three'),
    ('Board 2 i2 (screen LED+)', 'Board 1 right + rail', 'About 100 Ω'),
    ('Board 1 left − rail', 'Board 2 left − rail', 'Joined')])
 + note('<b>If any “not joined” pair is joined, do not plug in the USB.</b> Recheck the wires on pages 2 to 4 first.')
 + '<h2>B. Plugged in: measure the voltages</h2><p>Meter on DC volts, 20 V range. Plug in the USB. Black probe on a − rail; red probe on each place below. Don’t let the probe touch two holes at once.</p>'
 + table(('Red probe', 'Should read', 'If not'), [
    ('Board 1 right + rail', '4.5 to 5.2 V', 'Wires 1 and 4'),
    ('Board 2 left + rail', '<b>3.2 to 3.4 V</b>', '<b>Unplug at once.</b> Wire 24'),
    ('Board 2 g15 (screen VCC)', '<b>3.2 to 3.4 V</b>', '<b>Unplug at once.</b> Wires 12, 13, 14'),
    ('Board 2 g8, g9, g10, g11', '<b>Never above 3.4 V</b>', '<b>Unplug at once.</b> Chip notch; wires 11 and 12'),
    ('Board 2 i2 (screen LED+)', '4.5 to 5.2 V (drops once the screen is in)', 'Wire 25, R3'),
    ('Board 2 g25 (amp VIN)', '4.5 to 5.2 V', 'Wire 26'),
    ('Board 1 a4 (Nano A0)', 'About 2.5 V in a quiet room', 'Mic amp, R1, R2, wire 7'),
    ('Board 1 b5 (Nano A1)', 'Near 5 V with the knob fully left, near 0 V fully right', 'If reversed, swap wires 8 and 9')])
 + note('<b>If anything gets hot or smells, unplug the USB.</b> When every box is ticked, <b>unplug the USB</b> and turn the page.')))

PAGES.append(('Step 7. Screen, speaker and first run',
 'Always unplug the USB before adding or moving a part.',
 '<div class="wide s">' + picture((640, 160, 1590, 898), (), range(1, 34), True) + '</div><h2>A. Screen</h2>'
 + table(('Do this', ''), [
    ('Unplug', 'USB out'),
    ('Fit the screen', 'All 16 pins in column j, rows 1–16. <b>LED− in j1, GND in j16.</b> Compare the names printed on the screen with the picture. If yours are in another order, stop.'),
    ('Plug in', 'Knob fully left. The screen lights up and shows PIANO (or GUITAR) and PLAY NOTE.'),
    ('Try the tuner', 'Play one note near the microphone. Its name and frequency appear.'),
    ('Unplug', 'USB out')], 'n')
 + '<h2>B. Speaker and metronome</h2>' + table(('Do this', ''), [
    ('Speaker wires', 'Into the green terminals: red to +, black to −. <b>Neither may touch ground</b>, any rail, or the other wire.'),
    ('Fit the amp', '7 pins in column j, rows 19–25. <b>LRC in j19, VIN in j25.</b>'),
    ('Plug in', 'Turn the knob right. The screen shows a speed from 40 to 240, and the speaker clicks on every beat.')], 'n')
 + '<h2>If something is wrong</h2><table class="n"><tr><th>You see</th><th>Check</th></tr>'
 + ''.join(f'<tr><td>{a}</td><td>{b}</td></tr>' for a, b in [
    ('Dark screen', 'Wires 21 and 25, R3'),
    ('Lit but blank or white', 'Wires 27 to 30, then 11, 12, 14, 19 and 20'),
    ('Turns white after a while, mostly in the metronome', 'C7 (must be marked 101), then wires 24, 27 and 30'),
    ('Tuner never reacts', 'Mic amp pin order, wires 5, 6 and 7, R1 and R2'),
    ('No clicks', 'C6 (must be marked 101), wires 22, 26, 31, 32 and 33, the solder on the amp’s pins, and the terminal screws'),
    ('Knob works backwards', 'Swap wires 8 and 9')]) + '</table>'))

FLOW = lambda *steps: '<div class="flow">' + '<b>→</b>'.join(f'<span>{s}</span>' for s in steps) + '</div>'
PAGES.append(('Software: overview, build and upload',
 'You need this page for step 2, and again if you ever change the code.',
 '<h2>Build and upload</h2><p>In a terminal, with only the USB cable connected to the Nano:</p><table class="cmd">'
 + ''.join(f'<tr><td><code>{a}</code></td><td>{b}</td></tr>' for a, b in [
    ('pipx install platformio', 'Once per computer, if <code>pio</code> is not installed'),
    ('git clone https://github.com/christopher-gillies/PitchDetector.git', 'Once, to get the code'),
    ('cd PitchDetector', 'Go to the project folder'),
    ('pio run -e nano', 'Build only'),
    ('ls /dev/serial/by-id/', 'Find the Nano’s port (Linux). Use its name in place of the one below if it differs'),
    ('<b>PORT=/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0</b>', 'The port of a Nano with a CH340 USB chip'),
    ('<b>pio run -e nano -t upload --upload-port $PORT</b>', '<b>Build and upload.</b> Ends with SUCCESS'),
    ('pio device monitor --port $PORT', 'Watch the readings. Ctrl+C stops it'),
    ('./run_tests.sh', 'Test on a simulated chip (setup is in the README)')]) + '</table>'
 + note('<b>Upload fails?</b> Another program may be using the port: <code>fuser -v $PORT</code> lists it. Close it, the monitor included. Then try another USB cable. Older Nano clones need <code>board = nanoatmega328</code> in <code>platformio.ini</code>. '
        '“Permission denied” on Linux: run <code>sudo usermod -aG dialout $USER</code>, then log out and back in.')
 + '<h2>How it works</h2><p>The program reads the knob, does one pass of the tuner or the metronome, and starts again.</p>'
 + '<p class="lab"><b>Tuner</b> (knob fully left)</p>' + FLOW('Record 593 samples from the microphone', 'Find the frequency by autocorrelation', 'Check it fits the sampling speed', 'Name the note, work out cents', 'Update the screen')
 + '<p class="lab"><b>Metronome</b> (knob turned right)</p>' + FLOW('Turn the knob position into a speed', 'Wait until the beat is due', 'Send the click to the amp', 'Move the block on the screen')
 + '<ul><li><b>Autocorrelation:</b> the recording is compared with a delayed copy of itself. The delay at which they line up is one wave, which gives the frequency. Page 8 explains it.</li>'
   '<li><b>Low and high notes:</b> there are five sampling speeds. It starts at the fastest and steps down until the note fits. A new note must be read twice in a row before it is shown.</li>'
   '<li><b>Steady beat:</b> each beat is timed from when the last one was due, so small delays never add up.</li></ul>'
 + '<div class="two"><div><h2>Files</h2><table class="n">' + ''.join(f'<tr><td>{a}</td><td>{b}</td></tr>' for a, b in [
    ('src/main.cpp', 'Recording, knob, metronome, layout'), ('src/pitch.h', 'Pitch and note math'),
    ('lib/drivers/', 'Screen, serial, clock, pins'),
    ('platformio.ini', 'Board and settings'), ('sim/', 'Tests and simulator'), ('hardware/', 'Diagrams and this sheet')])
 + '</table></div><div><h2>Nano pins</h2><table class="n">' + ''.join(f'<tr><td>{a}</td><td>{b}</td></tr>' for a, b in [
    ('A0, A1', 'Microphone, knob'), ('D2', 'To GND = guitar, open = piano'), ('D3, D4, D5', 'Amp BCLK, LRC, DIN'),
    ('D8, D9', 'Screen RESET, A0'), ('D11, D13', 'Screen SDA, SCL')]) + '</table></div></div>'
 + '<h2>Settings you can change</h2><p>Add a line such as <code>build_flags = -DCLICK_VOLUME=100</code> under <code>[env:nano]</code> in <code>platformio.ini</code>, then upload again. Put several on one line, with spaces between.</p>'
 + '<table class="cmd">' + ''.join(f'<tr><td><code>{a}</code></td><td>{b}</td></tr>' for a, b in [
    ('-DCLICK_VOLUME=100', 'Louder clicks: 0 to 255, normally 64. High values can overload a USB port'),
    ('-DSCREEN_GREEN_TAB', 'If there are stray pixels at the screen’s edges'),
    ('-DSCREEN_UPSIDE_DOWN', 'If the picture is upside down'),
    ('-DCLOCK_CAL=0.99548f', 'If a true 440 Hz tone reads 442: true ÷ displayed')]) + '</table>'))

PAGES.append(('Software: finding the frequency by autocorrelation',
 'Autocorrelation means comparing a sound with a delayed copy of itself. A steady note is one wave repeated over and over, so the copy lines up when the delay is exactly one wave. That delay gives the frequency. This is a worked example for the note A5.',
 '<div class="wide">' + draw.wave() + '</div><ul>' + ''.join(f'<li><b>{a}</b> {b}</li>' for a, b in [
    ('Slide.', 'Take 512 samples of the recording and compare them with the samples a little later: 8 later, then 9, and so on up to 78.'),
    ('Score.', 'Multiply the two sets sample by sample and add up the results. Where they rise and fall together, the total is large; where one rises as the other falls, it is negative. Dividing by the loudness makes a perfect match 100% for loud and soft notes alike.'),
    ('Take the first strong peak.', 'The sound also matches after 2 waves, 3 waves and so on, so picking the highest peak could land an octave or more too low. The program takes the first peak that reaches 87% of the best one (93% if the best is nearly perfect). If the best is under 80%, there is no clear note. If it is 80 to 90%, it is checked at the next slower speed first.'),
    ('Measure between samples.', 'One wave is rarely a whole number of samples. A parabola through the peak and its two neighbors finds the true top. Here, 27 samples alone would read 888 Hz, 17 cents sharp. The parabola gives 27.26 samples: 880.1 Hz.'),
    ('Five sampling speeds.', 'One wave has to be 8 to 78 samples long to be found, so low notes need slower sampling.')])
 + '</ul><p class="lab">The code is <code>detectPitch()</code> in <code>src/pitch.h</code>.</p>'))

CSS = '''@page{size:Letter;margin:0}*{box-sizing:border-box}body{margin:0;font:8.6pt/1.22 "Liberation Sans",Arial,sans-serif;color:#000;-webkit-print-color-adjust:exact}
section{width:8.5in;height:11in;padding:.5in;position:relative;break-after:page;overflow:hidden}section:last-child{break-after:auto}
h1{font-size:15pt;margin:0 0 3pt}h2{font-size:10.5pt;margin:8pt 0 3pt}.sub{color:#444;margin:0 0 7pt}p{margin:0 0 3pt}code{font:8pt "Liberation Mono",monospace}
table{border-collapse:collapse;width:100%}th{background:#e8e8e8;text-align:left}td,th{padding:2.6pt 3pt;border-bottom:.5pt solid #aaa;vertical-align:middle}
td.b{width:15pt}td.b i{display:block;width:8.5pt;height:8.5pt;border:.8pt solid #000}.n td:nth-child(2){font-weight:700;white-space:nowrap}table.n td:first-child:not(.b){font-weight:700;white-space:nowrap}
table.n tr td:first-child:not(.b)+td{font-weight:400;white-space:normal}
.note{background:#fff4d6;border:.8pt solid #b98a1c;padding:4pt 6pt;margin-top:7pt}.two{display:grid;grid-template-columns:1fr 1fr;gap:.2in}
.side{display:grid;grid-template-columns:3.75in 1fr;gap:.15in}.side.big{grid-template-columns:4.1in 1fr}.side h2:first-child{margin-top:0}svg{display:block;width:100%;height:auto}
.sch{border:.8pt solid #999;padding:3pt;width:6.1in;margin:0 auto}.wide{margin-bottom:6pt}.wide.s{width:5in;margin:0 auto}
.cmd td:first-child{white-space:nowrap;width:1%;padding-right:12pt}.lab{margin-top:6pt}ul{margin:7pt 0 0;padding-left:13pt}li{margin-bottom:2pt}
.flow{display:flex;align-items:stretch;gap:4pt}.flow span{flex:1;border:.8pt solid #000;border-radius:4pt;padding:4pt;text-align:center;display:flex;align-items:center;justify-content:center}.flow b{align-self:center}
footer{position:absolute;left:.5in;right:.5in;bottom:.3in;font-size:7.5pt;color:#555;display:flex;justify-content:space-between}'''


def main():
    n = len(PAGES)
    body = ''.join(f'<section><h1>{t}</h1><p class="sub">{s}</p>{b}<footer><span>PitchDetector, compact Nano layout. '
                   f'From hardware/build_sheet.py; the README has the full write-up.</span><span>Page {i} of {n}</span></footer></section>'
                   for i, (t, s, b) in enumerate(PAGES, 1))
    doc = f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Tuner and metronome: build sheet</title><style>{CSS}</style><body>{body}</body></html>'
    exe = shutil.which('chromium') or shutil.which('chromium-browser') or shutil.which('google-chrome')
    assert exe, 'Chromium not found'
    with tempfile.TemporaryDirectory(dir=os.environ.get('SHEET_TMP')) as d:
        page = os.path.join(d, 'sheet.html')
        open(page, 'w').write(doc)
        subprocess.run([exe, '--headless', '--disable-gpu', f'--user-data-dir={d}/profile', '--no-pdf-header-footer',
                        f'--print-to-pdf={OUT}', 'file://' + page], check=True, timeout=60, stderr=subprocess.DEVNULL)
    print('wrote', OUT)


if __name__ == '__main__':
    main()
