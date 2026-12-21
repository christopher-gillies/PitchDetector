# PitchDetector

A tuner for guitar and piano on an Arduino Uno or Nano (ATmega328P). It listens through a microphone, finds the pitch and shows the note, and how flat or sharp it is, on a 12-LED WS2812 strip.

## Wiring

| Part | Connection |
|---|---|
| Mic amp OUT | R1, R2 low-pass filter, then `A0` |
| Mic amp VCC / GND | 5 V / GND |
| WS2812 strip DIN | `D6` (plus 5 V and GND) |
| Mode (optional) | `D2` to GND = guitar; left open = piano |

| Part | Value |
|---|---|
| R1, R2 (filter) | 650 Ω, as read on a multimeter |
| C1, C2 (filter, cylindrical) | 0.22 µF |
| C3, C4 (power smoothing, orange, marked `104`) | 0.1 µF |

Together R1, R2, C1 and C2 cut off at about 420 Hz (-3 dB). Higher notes are quieter but still detected.

### Arduino Uno

![Arduino Uno schematic](hardware/uno-schematic.png)

![Arduino Uno breadboard layout](hardware/uno-breadboard.png)

### Arduino Nano

![Arduino Nano schematic](hardware/nano-schematic.png)

![Arduino Nano breadboard layout](hardware/nano-breadboard.png)

The breadboard drawings are tidied versions, not exact hole positions from the [build photo](hardware/build-photo.jpg). Resistor stripes are not drawn as a color code.

## Reading the display

LED 1 is A, then A♯, B, C, C♯, D, D♯, E, F, F♯, G, and LED 12 is G♯.

- **Green:** in tune (within 5 cents; 100 cents = one piano key to the next)
- **Blue:** flat, so tighten. Extra dim LEDs trail toward the lower notes.
- **Red:** sharp, so loosen. Extra dim LEDs trail toward the higher notes.

At 115200 baud the serial monitor also prints the octave and exact error, e.g. `E2  82.41 Hz  +0.1 cents`. Send `g` for guitar, `p` for piano, or `a` to follow the `D2` pin.

## Range

Designed for A0 to C7 (27.5 to 2093 Hz). Above about C♯7 it gives no reading or the wrong octave. Play one note at a time. It measures against standard equal temperament, not a piano's stretched tuning, so use it to check a piano rather than to tune one professionally.

## Calibration

Many boards' clocks are off by up to about 0.5% (9 cents). Play a true 440 Hz tone; if it reads 442, add `build_flags = -DCLOCK_CAL=0.99548f` (true ÷ displayed) to `platformio.ini`. Do this once per board.

## Build and test

```sh
pio run -e uno -t upload    # or -e nano
./run_tests.sh                          # run before every push
```

The firmware test needs simavr: `sudo apt install g++ libsimavr-dev libelf-dev`.
