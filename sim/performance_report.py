#!/usr/bin/env python3
"""Performance report: tuner accuracy against background noise and note volume (US Letter PDF).

    python3 sim/performance_report.py            # runs the simulation (about a minute), then writes the report
    python3 sim/performance_report.py --reuse    # redraws it from the saved sim/performance.csv

Writes sim/performance.csv, sim/performance-report.pdf and the two charts in the README.
Needs g++ and Chromium. The numbers come from "host_test report", which runs the real src/pitch.h.
"""
import csv, os, shutil, subprocess, sys, tempfile
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, 'performance.csv')
GROUPS = ['guitar', 'piano A0-G#1', 'piano A1-C5', 'piano C#5-C7']
TITLES = ['Guitar, all six strings', 'Piano A0 to G♯1 (lowest keys)', 'Piano A1 to C5 (middle)', 'Piano C♯5 to C7 (high)']
NOISES = ['No noise', 'Quiet room, 40 dB', 'People talking, 60 dB', 'Noisy room, 70 dB', 'Very loud, 80 dB']
VOLUMES = [5, 10, 20, 40, 80]
INK, INK2, GRID, RIGHT, NONE, WRONG = '#191919', '#666666', '#dddddd', '#257de0', '#d4d4d4', '#f47230'
FONT = 'font-family="Liberation Sans,Arial,Helvetica,sans-serif"'


def simulate():
    exe = os.path.join(HERE, '..', 'build', 'host_test_report')
    os.makedirs(os.path.dirname(exe), exist_ok=True)
    subprocess.run(['g++', '-O2', '-o', exe, os.path.join(HERE, 'host_test.cpp'), '-lm'], check=True)
    jobs = [subprocess.Popen([exe, 'report', str(g)], stdout=subprocess.PIPE, text=True) for g in range(4)]
    out = [j.communicate()[0] for j in jobs]
    assert all(j.returncode == 0 for j in jobs)
    with open(CSV, 'w') as f:
        f.write('test,group,x,volume,notes,right,wrong,median_cents,p95_cents\n' + ''.join(out))


def load():
    ratio, grid = {}, {}
    for r in csv.DictReader(line for line in open(CSV) if not line.startswith('#')):
        v = {k: float(r[k]) for k in ('notes', 'right', 'wrong', 'median_cents', 'p95_cents')}
        if r['test'] == 'ratio':
            ratio.setdefault(r['group'], {})[int(float(r['x']))] = v
        else:
            grid.setdefault(r['group'], {})[int(float(r['x'])), int(float(r['volume']))] = v
    return ratio, grid


def text(x, y, s, size=12, anchor='start', weight=400, color=INK):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{color}" {FONT}>{escape(str(s))}</text>'


def rule(x1, y1, x2, y2, color=GRID, w=1, dash=''):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{w}" stroke-dasharray="{dash}"/>'


def svg(w, h, body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}"><rect width="{w}" height="{h}" fill="#fff"/>{body}</svg>'


def panels(draw, legend, ylabel):
    """Four small charts with the same axes, one per group of notes."""
    s = legend
    for g in range(4):
        x, y = 48 + (g % 2) * 440, 78 + (g // 2) * 232
        s += text(x, y - 14, TITLES[g], 13.5, weight=700) + draw(GROUPS[g], x, y, 380, 150)
    return svg(880, 540, s + text(48, 28, ylabel, 12.5, color=INK2)
               + text(440, 528, 'How much louder the note is than the noise, in decibels (left = loud note, right = quiet note)', 12.5, 'middle', color=INK2))


def shares(ratio):
    """Stacked columns: read correctly, nothing shown, wrong note."""
    def draw(g, x, y, w, h):
        s = ''
        for v in (0, 50, 100):
            s += rule(x, y + h - v / 100 * h, x + w, y + h - v / 100 * h) + text(x - 6, y + h - v / 100 * h + 4, f'{v}%', 11, 'end', color=INK2)
        dbs = sorted(ratio[g], reverse=True)
        step = w / len(dbs)
        for i, db in enumerate(dbs):
            r, bottom = ratio[g][db], y + h
            for v, c in ((r['right'], RIGHT), (100 - r['right'] - r['wrong'], NONE), (r['wrong'], WRONG)):
                tall = v / 100 * h
                if tall > .4:
                    gap = 2 if tall > 4 and bottom < y + h else 0
                    s += f'<rect x="{x + i * step + (step - 22) / 2:.1f}" y="{bottom - tall:.1f}" width="22" height="{tall - gap:.1f}" fill="{c}"/>'
                bottom -= tall
            s += text(x + (i + .5) * step, y + h + 16, f'{db:+d}'.replace('-', '−').replace('+0', '0'), 11, 'middle', color=INK2)
        return s
    key, x = '', 420
    for c, n in ((RIGHT, 'right note'), (NONE, 'nothing shown'), (WRONG, 'wrong note')):
        key += f'<rect x="{x}" y="18" width="12" height="12" fill="{c}"/>' + text(x + 18, 28, n, 12.5, color=INK2)
        x += 40 + len(n) * 7
    return panels(draw, key, 'Share of notes')


def errors(ratio, top=20):
    """Lines: typical error and the error 95% of readings stay under."""
    def draw(g, x, y, w, h):
        s = ''
        fy = lambda v: y + h - min(v, top) / top * h
        for v in (0, 10, 20):
            s += rule(x, fy(v), x + w, fy(v)) + text(x - 6, fy(v) + 4, v, 11, 'end', color=INK2)
        s += rule(x, fy(5), x + w, fy(5), INK2, 1.5, '6 4') + text(x + w, fy(5) - 5, 'IN TUNE range, 5 cents', 10.5, 'end', color=INK2)
        dbs = sorted(ratio[g], reverse=True)
        step = w / len(dbs)
        for k, c, dash in (('p95_cents', WRONG, '6 4'), ('median_cents', RIGHT, '')):
            pts = []
            for i, db in enumerate(dbs):
                v = ratio[g][db]
                if v['right'] < 10 or v[k] < 0 or v[k] > top:   # too few readings to judge, or off the chart
                    break
                pts.append((x + (i + .5) * step, fy(v[k])))
            s += '<polyline points="' + ' '.join(f'{a:.1f},{b:.1f}' for a, b in pts) + f'" fill="none" stroke="{c}" stroke-width="2" stroke-dasharray="{dash}" stroke-linejoin="round"/>'
            s += ''.join(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="4" fill="{c}" stroke="#fff" stroke-width="1.5"/>' for a, b in pts)
        for i, db in enumerate(dbs):
            s += text(x + (i + .5) * step, y + h + 16, f'{db:+d}'.replace('-', '−').replace('+0', '0'), 11, 'middle', color=INK2)
        return s
    key = (rule(420, 24, 448, 24, RIGHT, 2) + '<circle cx="434" cy="24" r="4" fill="%s"/>' % RIGHT + text(455, 28, 'typical error', 12.5, color=INK2)
           + rule(560, 24, 588, 24, WRONG, 2, '6 4') + '<circle cx="574" cy="24" r="4" fill="%s"/>' % WRONG + text(595, 28, '95% of readings are closer than this', 12.5, color=INK2))
    return panels(draw, key, 'Error in cents')


def limit(rows):
    """The quietest level at which this and every louder level is read at least 95% correctly."""
    best = None
    for db in sorted(rows, reverse=True):
        if rows[db]['right'] < 95:
            break
        best = db
    return best


def least(v):
    return 'every note was' if v == 100 else f'at least {int(v)}% of notes were'


def heat(cells):
    """Table of noise level against volume; darker = more notes read correctly."""
    s = '<table class="heat"><tr><th></th>' + ''.join(f'<th>{v}%</th>' for v in VOLUMES) + '</tr>'
    for i, n in enumerate(NOISES):
        s += f'<tr><th>{n}</th>'
        for v in VOLUMES:
            c = cells[i, v]
            k = c['right'] / 100
            mix = lambda a, b: round(a + (b - a) * k)
            wrong = f'<small>{c["wrong"]:.0f}% wrong</small>' if c['wrong'] >= 1 else ''
            s += f'<td style="background:rgb({mix(255, 37)},{mix(255, 125)},{mix(255, 224)});color:{"#fff" if k > .6 else INK}"><b>{c["right"]:.0f}</b>{wrong}</td>'
        s += '</tr>'
    return s + '</table>'


CSS = '''@page{size:Letter;margin:0}*{box-sizing:border-box}body{margin:0;font:9.5pt/1.32 "Liberation Sans",Arial,sans-serif;color:#191919;-webkit-print-color-adjust:exact}
section{width:8.5in;height:11in;padding:.55in;position:relative;break-after:page;overflow:hidden}section:last-child{break-after:auto}
h1{font-size:17pt;margin:0 0 4pt}h2{font-size:12pt;margin:13pt 0 4pt}h3{font-size:9.5pt;margin:7pt 0 3pt}p{margin:0 0 5pt}ul{margin:0 0 5pt;padding-left:14pt}li{margin-bottom:3pt}.sub{color:#555}
svg{display:block;width:100%;height:auto}table{border-collapse:collapse;width:100%}td,th{padding:3pt 4pt;border-bottom:.5pt solid #aaa;text-align:left}th{background:#ececec}.num td:not(:first-child),.num th:not(:first-child){text-align:right}
.two{display:grid;grid-template-columns:1fr 1fr;gap:4pt 16pt}.heat{font-size:8pt}.heat td{text-align:center;border:1.5pt solid #fff;width:13%;height:23pt;padding:1pt}.heat th:not(:first-child){text-align:center}.heat th{background:none;border:0;font-weight:400}.heat small{display:block;font-size:6.2pt}
code{font-family:"Liberation Mono",monospace;font-size:8.6pt}footer{position:absolute;left:.55in;right:.55in;bottom:.32in;font-size:7.5pt;color:#555;display:flex;justify-content:space-between}'''


def pages(ratio, grid, share_chart, error_chart):
    lim = {g: limit(ratio[g]) for g in GROUPS}
    worst = max((ratio[g][db]['wrong'], db, g) for g in GROUPS for db in ratio[g] if db >= 0)
    soft = max((grid[g][i, v]['wrong'], TITLES[k], v, NOISES[i]) for k, g in enumerate(GROUPS) for i in range(5) for v in VOLUMES)
    total = int(sum(v['notes'] for part in (ratio, grid) for g in part.values() for v in g.values()))
    rows = ''.join(f'<tr><td>{t}</td><td>{lim[g]:+d} dB</td><td>{ratio[g][lim[g]]["right"]:.0f}%</td><td>{ratio[g][lim[g]]["median_cents"]:.1f}</td><td>{ratio[g][lim[g]]["p95_cents"]:.1f}</td>'
                   f'<td>{max(ratio[g][d]["wrong"] for d in ratio[g] if d >= 0):.1f}%</td></tr>' for g, t in zip(GROUPS, TITLES))
    talk = min(grid[g][2, v]['right'] for g in GROUPS for v in (40, 80))
    noisy = min(grid[g][3, v]['right'] for g in GROUPS for v in (80,))
    p1 = f'''<h1>Tuner performance: noise and note volume</h1><p class="sub">PitchDetector. Simulated results from {total:,} computer-made notes. Not yet measured on real hardware.</p>
<h2>Main results</h2><ul>
<li><b>The note has to stand out from the noise.</b> All notes are read reliably (at least 95% right) when they are {max(lim.values())} dB louder than the noise. The high piano keys still work at {lim[GROUPS[3]]} dB.</li>
<li><b>When it cannot hear the note, it usually shows nothing.</b> In the test below, no more than {worst[0]:.1f}% of notes were wrong as long as the note was at least as strong as the noise.</li>
<li><b>Very soft notes are the weak spot.</b> The most wrong notes in any test was {soft[0]:.0f}%: {soft[1]}, at {soft[2]}% volume, {soft[3].lower()}. See page 3.</li>
<li><b>With people talking (60 dB)</b>, {least(talk)} right at 40% volume or more. <b>In a noisy room (70 dB)</b>, {least(noisy)} right at 80% volume.</li></ul>
<h2>What the tuner shows as notes get quieter</h2>{share_chart}
<h2>Where each group stops being reliable</h2><table class="num"><tr><th>Notes</th><th>Quietest reliable level</th><th>Right there</th><th>Typical error, cents</th><th>95% are within, cents</th><th>Most wrong notes, 0 dB and up</th></tr>{rows}</table>'''
    p2 = f'''<h1>How far off the readings are</h1><p>Only correctly named notes are counted. 100 cents is one piano key to the next. A line stops where fewer than 10% of notes were read, or where it goes above 20 cents. Guitar errors stay near 5 cents even with loud notes, because the other strings ring along.</p>{error_chart}
<h2>How to read the decibels</h2><table><tr><th>Note compared with noise</th><th>Meaning</th></tr>
<tr><td>+30 dB</td><td>The note is about 32 times stronger than the noise</td></tr><tr><td>+20 dB</td><td>10 times stronger</td></tr><tr><td>+12 dB</td><td>4 times stronger</td></tr><tr><td>+6 dB</td><td>Twice as strong</td></tr><tr><td>0 dB</td><td>Equally strong</td></tr><tr><td>−6 dB</td><td>The noise is twice as strong as the note</td></tr></table>
<p style="margin-top:6pt">Strength is measured at the Arduino’s input, after the R1, R2, C1, C2 filter, at the moment the note is struck.</p>'''
    p3 = '''<h1>Noise and volume together</h1><p>Each number is the percentage of notes read correctly. Across: the note’s volume at the microphone, as a share of the loudest it can record. Down: the noise in the room. The rest showed nothing, except where a share of wrong notes is given.</p><div class="two">''' \
        + ''.join(f'<div><h3>{t}</h3>{heat(grid[g])}</div>' for g, t in zip(GROUPS, TITLES)) + f'''</div>
<h2>What this means in use</h2><ul><li>Hold the microphone close to the instrument. Moving closer raises the note but not the room noise, so it helps more than anything else.</li>
<li>If the screen says PLAY NOTE while you play, play louder or move closer.</li><li>High piano notes at low volume are lost even in a silent room, because the filter weakens them.</li></ul>
<h2>How it was measured</h2><ul><li>The real detection code (<code>src/pitch.h</code>) ran on made-up notes with overtones and fading. Each note had up to 14 tries to get a reading.</li>
<li>The noise is room noise (pink noise, 30 Hz to 8 kHz), 60 Hz mains hum, microphone hiss, the thump of each pluck or hammer and, for guitar, the other strings ringing along.</li>
<li>About 290 notes per result, so a percentage can be off by a few points by chance.</li></ul>
<h2>Limits</h2><ul><li>The decibel labels for rooms are estimates for a MAX4466 microphone board at its highest gain. A lower gain setting weakens the note and the noise alike.</li>
<li>Real speech and music have pitches of their own and may be harder than this noise. The board’s clock error (up to about 9 cents, fixed by calibration) is not included.</li></ul>
<p class="sub">To repeat it: <code>python3 sim/performance_report.py</code>. The data is in <code>sim/performance.csv</code>.</p>'''
    return [p1, p2, p3]


def main():
    if '--reuse' not in sys.argv:
        simulate()
    ratio, grid = load()
    a, b = shares(ratio), errors(ratio)
    for n, s in (('performance-volume.svg', a), ('performance-error.svg', b)):
        open(os.path.join(HERE, n), 'w').write(s)
    ps = pages(ratio, grid, a, b)
    body = ''.join(f'<section>{p}<footer><span>PitchDetector performance report, simulated. From sim/performance_report.py.</span><span>Page {i} of {len(ps)}</span></footer></section>' for i, p in enumerate(ps, 1))
    exe = shutil.which('chromium') or shutil.which('chromium-browser') or shutil.which('google-chrome')
    assert exe, 'Chromium not found'
    out = os.path.join(HERE, 'performance-report.pdf')
    with tempfile.TemporaryDirectory(dir=os.environ.get('SHEET_TMP')) as d:
        page = os.path.join(d, 'report.html')
        open(page, 'w').write(f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Tuner performance: noise and note volume</title><style>{CSS}</style><body>{body}</body></html>')
        subprocess.run([exe, '--headless', '--disable-gpu', f'--user-data-dir={d}/profile', '--no-pdf-header-footer', f'--print-to-pdf={out}', 'file://' + page],
                       check=True, timeout=60, stderr=subprocess.DEVNULL)
    print('wrote', out)


if __name__ == '__main__':
    main()
