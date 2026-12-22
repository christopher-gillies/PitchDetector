"""SPICE simulation of the board's analog parts: microphone filter, the
microphone's supply filter, battery protection and the boost power stage.

Usage:  python3 pcb/sim/audio_power_sim.py           all the checks
        python3 pcb/sim/audio_power_sim.py --kicad   the KiCad simulation schematic too
Uses ngspice's shared library (libngspice, installed with KiCad).

The boost converter's control loop is not public, so it is not modeled: the
power stage runs at the fixed duty cycle that gives 5 V. That checks currents
and ripple for L1, C7, C8, C9, not how the chip reacts to sudden changes.
The digital parts are covered by run_tests.sh, which runs the firmware.
"""
import ctypes
import ctypes.util
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
lib = ctypes.CDLL(ctypes.util.find_library("ngspice") or "libngspice.so.0")
CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
_quiet = CB(lambda text, *a: (print(text.decode()) if os.environ.get("SPICE_LOG") else None, 0)[1])
lib.ngSpice_Init(_quiet, _quiet, None, None, None, None, None)
lib.ngSpice_Command.argtypes = [ctypes.c_char_p]
TMP = tempfile.TemporaryDirectory()
ok_all = True


def simulate(text, analysis, vectors):
    """Run one analysis; returns rows of [x, value1, value2, ...]."""
    lines = text.strip().splitlines()
    arr = (ctypes.c_char_p * (len(lines) + 1))(*[s.encode() for s in lines], None)
    lib.ngSpice_Command(b"remcirc")
    lib.ngSpice_Circ(arr)
    lib.ngSpice_Command(analysis.encode())
    out = os.path.join(TMP.name, "out")
    for f in (out, out + ".data"):              # ngspice versions differ on the name
        if os.path.exists(f):
            os.remove(f)
    lib.ngSpice_Command(f"wrdata {out} {vectors}".encode())
    with open(out if os.path.exists(out) else out + ".data") as f:
        rows = [[float(x) for x in line.split()] for line in f]
    return [[r[0]] + r[1::2] for r in rows]


def check(ok, what, value):
    global ok_all
    ok_all &= bool(ok)
    print(f"  {'PASS' if ok else 'FAIL'}  {what:<58} {value}")


def near(rows, x):
    return min(rows, key=lambda r: abs(r[0] - x))


# ------------------------------------------------- microphone filter ---
def filter_circuit(r, c):
    return f"""filter
VMIC mic 0 DC 2.5 AC 1
ROUT mic mic_out 10
R1 mic_out filt1 {r}
C1 filt1 0 {c}
R2 filt1 audio {r}
C2 audio 0 {c}
RADC audio 0 100Meg
.end
"""


def check_filter(rows, name, reference=None):
    print(f"\n{name}")
    gain = {f: near(rows, f)[1] for f in (27.5, 82.41, 440, 1000, 2093, 4186, 11994)}
    db = {f: 20 * math.log10(g) for f, g in gain.items()}
    check(db[27.5] > -0.1, "A0 (27.5 Hz) passes untouched", f"{db[27.5]:.2f} dB")
    check(db[440] > -6, "A4 (440 Hz) keeps at least half its strength", f"{db[440]:.2f} dB")
    check(db[2093] > -20, "C7 (2093 Hz, highest note) still gets through", f"{db[2093]:.1f} dB")
    check(db[11994] < -30, "above half the fastest sampling rate (12 kHz) is removed", f"{db[11994]:.1f} dB")
    if reference:
        worst = max(abs(20 * math.log10(a[1] / b[1])) for a, b in zip(rows, reference) if a[0] <= 4186)
        check(worst < 1, "within 1 dB of the breadboard's filter, up to C8", f"{worst:.2f} dB")
    return gain


def check_supply(rows, name):
    print(f"\n{name}")
    for f, limit in ((1000, -15), (20000, -40), (1e6, -40)):
        d = 20 * math.log10(near(rows, f)[1])
        check(d < limit, f"5 V ripple at {f:g} Hz reaching the microphone", f"{d:.0f} dB")


def check_battery(rows, name):
    """rows: battery voltage swept, protected voltage, battery current (A)"""
    print(f"\n{name}")
    good, back = near(rows, 4.5), near(rows, -4.5)
    check(good[0] - good[1] < 0.06, "3 fresh AA: voltage lost in Q1", f"{1000 * (good[0] - good[1]):.0f} mV")
    low = near(rows, 2.7)
    check(low[0] - low[1] < 0.06, "3 empty AA (2.7 V): voltage lost in Q1", f"{1000 * (low[0] - low[1]):.0f} mV")
    check(abs(back[1]) < 0.05 and abs(back[2]) < 1e-5, "batteries in backwards: voltage and current let through",
          f"{1000 * back[1]:.1f} mV, {1e6 * abs(back[2]):.2f} uA")


SUPPLY = """supply filter
V5 p5 0 DC 4.95 AC 1
R6 p5 mic_vcc 100
C4 mic_vcc 0 12u
RESR mic_vcc 0 5k
.end
"""
BATTERY = f"""battery protection
.include {os.path.join(HERE, "pitch_models.lib")}
VBAT bat 0 DC 4.5
XQ1 bat 0 vbat AO3401A_SIM
RLOAD vbat 0 15
.end
"""


# ------------------------------- the soldered board's microphone amplifier ---
# MAX4466 as a single-pole op amp: 600 kHz gain-bandwidth (its datasheet), output 100 ohm.
MIC_AMP = """microphone amplifier
V5 p5 0 DC 4.95 AC {supply}
R6 p5 vcc 100
C4 vcc 0 12u
R9 vcc bias 1k
C16 bias 0 12u
R10 bias raw 2.2k
ICAP raw 0 DC 0.3m AC {capsule}
C17 raw in 100n
R11 bias in 1meg
R12 in 0 1meg
GOP 0 pole in fb 1
RP pole 0 100k
CP pole 0 265.26n
EOUT o 0 pole 0 1
ROUT o out 100
R13 fb out 100k
R14 fb low 1.5k
C18 low 0 12u
R1 out filt1 680
C1 filt1 0 220n
R2 filt1 audio 680
C2 audio 0 220n
.end
"""


def check_mic_amp():
    print("\nSoldered board's microphone amplifier (MAX4466, R9-R14, C16-C18)")
    # 1 A of capsule signal makes 2.2 kV across R10: divide it out to get the voltage gain
    rows = simulate(MIC_AMP.format(supply=0, capsule=1), "ac dec 100 10 100k", "vm(out) vm(raw)")
    gain = {f: near(rows, f)[1] / near(rows, f)[2] for f in (27.5, 440, 2093, 4186)}
    check(60 < gain[440] < 70, "gain at A4 (the module can be set from 25 to 125)", f"{gain[440]:.0f}")
    check(gain[27.5] > .7 * gain[440], "gain at A0 (27.5 Hz)", f"{gain[27.5]:.0f}")
    check(gain[4186] > .7 * gain[440], "gain at C8 (4186 Hz)", f"{gain[4186]:.0f}")
    dc = simulate(MIC_AMP.format(supply=0, capsule=1), "op", "v(out) v(raw)")[0]
    check(1.8 < dc[1] < 2.8, "output rests near half the supply", f"{dc[1]:.2f} V")
    check(dc[2] > 2, "capsule supply left at 0.3 mA (it needs about 2 V)", f"{dc[2]:.2f} V")
    # A soft note is a few tens of mV here; the 5 V line's ripple must stay far below that
    noise = simulate(MIC_AMP.format(supply=1, capsule=0), "ac dec 100 10 100k", "vm(audio)")
    for f, limit in ((440, .5), (1000, .1)):
        check(near(noise, f)[1] < limit, f"10 mV of 5 V ripple at {f} Hz, at the ADC", f"{10 * near(noise, f)[1]:.2f} mV")


# --------------------------------------------------- the ADC's sampling ---
def adc():
    """The ADC's 14 pF capacitor, charged to the far end each time, is connected for 1.5 ADC
    clocks. How far does the reading land from the real voltage? 1 step = 5 V / 1024."""
    rows = simulate(f"""adc
VMIC mic 0 DC 2.5
R1 mic filt1 680
C1 filt1 0 220n IC=2.5
R2 filt1 audio 680
C2 audio 0 220n IC=2.5
RSW1 audio pin 10k
S1 pin cap on 0 SW1
CSH cap 0 14p IC=0
S2 cap 0 off 0 SW1
VON on 0 PULSE(0 1 20u 10n 10n 3u 41.7u)
VOFF off 0 PULSE(0 1 5u 10n 10n 3u 41.7u)
.model SW1 SW (VT=0.5 VH=0.1 RON=1 ROFF=1e12)
.end
""", "tran 20n 2m 1.9m 20n uic", "v(cap) v(on)")
    ends = [a[1] for a, b in zip(rows, rows[1:]) if a[2] > 0.5 >= b[2]]
    print("\nReading the filter with the Arduino's ADC, 24,000 times a second")
    err = max(abs(v - 2.5) for v in ends) / (5 / 1024)
    check(err < 0.5, "worst reading error, in ADC steps", f"{err:.2f}")


# --------------------------------------------------------- boost stage ---
def boost(vin, amps, what):
    """TPS61023's switches at 1 MHz; ceramics at their real value with 5 V across them."""
    vout, r_hi, r_lo = 4.95, 0.068, 0.047          # switch resistances, datasheet section 6.5
    duty = 1 - (vin - 0.1 * amps) / (vout + 0.12 * amps)
    rows = simulate(f"""boost
VIN bat 0 {vin}
RB bat vb 0.3
C7 vb 0 12u IC={vin}
L1 vb l1 1u IC={amps * vout / vin}
RL l1 sw 0.018
S1 sw 0 g 0 LOW
S2 sw out ng 0 HIGH
COUT out n1 18u IC={vout}
RESR n1 0 3m
RLOAD out 0 {vout / amps}
VG g 0 PULSE(0 1 0 5n 5n {duty * 1e-6:.4g} 1u)
VNG ng 0 PULSE(1 0 0 5n 5n {duty * 1e-6:.4g} 1u)
.model LOW SW (VT=0.5 VH=0.1 RON={r_lo} ROFF=1e7)
.model HIGH SW (VT=0.5 VH=0.1 RON={r_hi} ROFF=1e7)
.end
""", "tran 5n 400u 380u 5n uic", "v(out) i(l1)")
    v, i = [r[1] for r in rows], [r[2] for r in rows]
    print(f"\n{what}: {vin} V battery, {1000 * amps:.0f} mA at 5 V")
    mean = sum(v) / len(v)
    check(4.6 < mean < 5.3, "output voltage at that duty cycle", f"{mean:.2f} V")
    check(1000 * (max(v) - min(v)) < 50, "ripple on the 5 V", f"{1000 * (max(v) - min(v)):.0f} mV")
    check(max(i) < 2.7, "peak current in L1 (chip limits at 2.7 A or more)", f"{max(i):.2f} A")


def feedback():
    """Output voltage from R4 and R5 with every tolerance at its worst."""
    print("\nBoost output voltage set by R4 and R5")
    v = lambda ref, a, b: ref * (1 + 732 * a / (100 * b))
    lo, mid, hi = v(.580, .99, 1.01), v(.595, 1, 1), v(.610, 1.01, .99)
    check(lo > 4.5 and hi < 5.5, "between 4.5 V (16 MHz needs it) and 5.5 V (chips' limit)",
          f"{mid:.2f} V ({lo:.2f} to {hi:.2f})")


def kicad():
    """The same checks on audio_power_sim.kicad_sch, as KiCad's simulator would run it."""
    cir = os.path.join(TMP.name, "kicad.cir")
    subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "spice", "-o", cir,
                    os.path.join(HERE, "audio_power_sim.kicad_sch")], check=True, stdout=subprocess.DEVNULL)
    with open(cir) as f:
        text = f.read()
    a = "ac dec 100 10 1e6"
    check_filter(simulate(text, a, "vm(audio)"), "KiCad schematic: microphone filter")
    check_supply(simulate(text, a, "vm(mic_vcc)"), "KiCad schematic: microphone supply")
    check_battery(simulate(text, "dc v3 -4.5 4.5 0.1", "v(vbat) i(v3)"), "KiCad schematic: battery protection")


if __name__ == "__main__":
    sweep = "ac dec 100 10 1e6"
    old = simulate(filter_circuit(650, "220n"), sweep, "vm(audio)")
    new = simulate(filter_circuit(680, "220n"), sweep, "vm(audio)")
    check_filter(new, "Microphone filter: R1, R2 = 680 ohm, C1, C2 = 220 nF", old)
    adc()
    check_supply(simulate(SUPPLY, sweep, "vm(mic_vcc)"), "Microphone supply: R6 = 100 ohm, C4 = 22 uF (12 uF at 5 V)")
    check_battery(simulate(BATTERY, "dc vbat -4.5 4.5 0.1", "v(vbat) i(vbat)"),
                  "Battery protection: Q1, 300 mA load")
    check_mic_amp()
    feedback()
    boost(4.5, 0.1, "Tuner running")
    boost(2.7, 0.1, "Tuner, batteries nearly empty")
    boost(3.6, 0.5, "Loud metronome click")
    if "--kicad" in sys.argv:
        kicad()
    with open(os.path.join(HERE, "audio_power_sim.csv"), "w") as f:
        f.write("frequency_hz,filter_gain_db,breadboard_filter_gain_db\n")
        for a, b in list(zip(new, old))[::5]:
            f.write(f"{a[0]:.1f},{20 * math.log10(a[1]):.2f},{20 * math.log10(b[1]):.2f}\n")
    print("\nALL PASS" if ok_all else "\nSOME CHECKS FAILED")
    sys.exit(0 if ok_all else 1)
