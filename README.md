# PitchDetector

A tuner for guitar and piano, and a metronome, on an Arduino Uno or Nano (ATmega328P). It listens through a microphone, finds the pitch and shows the note, and how flat or sharp it is, on a 1.8" TFT color screen (KMR-1.8 SPI, ST7735).

![Example screens: in tune, flat, sharp and metronome](hardware/screen.png)

## Wiring diagrams

### Arduino Uno with TFT screen

![Arduino Uno schematic](hardware/uno-schematic.png)

![Arduino Uno breadboard layout](hardware/uno-breadboard.png)

### Arduino Nano with TFT screen

![Arduino Nano schematic](hardware/nano-schematic.png)

![Arduino Nano breadboard layout](hardware/nano-breadboard.png)

**Printable step-by-step build sheet:** [`hardware/build-sheet.pdf`](hardware/build-sheet.pdf). Six pages with a box to tick for every part, wire and check. `python3 hardware/build_sheet.py` regenerates it.

This compact layout uses two half-size breadboards. The Nano, screen and amp plug straight in, and only the speaker hangs on wires. Five of the screen's pins share rows with the level shifter, so they need no jumpers.

- **On board 2 the + rail carries 3.3 V.** Never join it to a 5 V rail.
- **Level shifter input A8 (pin 9) must go to 3.3 V here, not GND.** Its output shares a row with the screen's VCC, so grounding A8 would be a short circuit.

The breadboard drawings are tidied versions, not exact hole positions from the [build photo](hardware/build-photo.jpg), which shows the earlier build without the screen. Resistor stripes are not drawn as a color code.

## Connections and parts

| Part | Connection |
|---|---|
| Mic amp OUT | R1, R2 low-pass filter, then `A0` |
| Mic amp VCC / GND | 5 V / GND |
| TFT screen | `D8`, `D9`, `D11`, `D13` through the 74LVC245 level shifter ([details](#tft-screen-connections)) |
| Speaker amp (MAX98357A) | LRC to `D4`, BCLK to `D3`, DIN to `D5`, VIN to 5 V, GND to GND. Leave GAIN and SD open |
| Speaker | The amp's screw terminals. Neither speaker wire may touch GND |
| Knob (optional) | Left leg to 5 V, middle to `A1`, right leg to GND |
| Mode (optional) | `D2` to GND = guitar; left open = piano |

| Part | Value |
|---|---|
| R1, R2 (filter) | 650 Ω, as read on a multimeter |
| C1, C2 (filter, cylindrical) | 0.22 µF |
| C3, C4 (power smoothing, orange, marked `104`) | 0.1 µF |
| C5 (next to the 74LVC245) | 0.1 µF |
| R3 (screen backlight) | 100 Ω |
| U2 (level shifter) | SN74LVC245A, DIP-20 |
| Knob (potentiometer) | 10 kΩ is ideal; 1 kΩ to 100 kΩ works |
| Speaker | 4 to 8 Ω |
| TFT screen | KMR-1.8 SPI, ST7735, 128x160 |

Together R1, R2, C1 and C2 cut off at about 420 Hz (-3 dB). Higher notes are quieter but still detected.

### TFT screen connections

The screen needs 3.3 V signals. The 74LVC245 runs on 3.3 V and accepts the Arduino's 5 V signals.

For the Uno:

| Arduino | 74LVC245 in | 74LVC245 out | Screen pin |
|---|---|---|---|
| `D13` | A1 (pin 2) | B1 (pin 18) | SCL |
| `D11` | A2 (pin 3) | B2 (pin 17) | SDA |
| `D8` | A3 (pin 4) | B3 (pin 16) | RESET |
| `D9` | A4 (pin 5) | B4 (pin 15) | A0 |

The compact Nano layout swaps the last two: `D9` goes to A3 (B3 to screen A0) and `D8` goes to A4 (B4 to screen RESET). The code is the same.

- **3.3 V:** screen VCC, and 74LVC245 VCC (pin 20) and DIR (pin 1). **Never connect either VCC to 5 V.**
- **GND:** screen GND, CS and LED-, and 74LVC245 GND (pin 10), OE (pin 19) and the unused inputs A5 to A8 (pins 6 to 9). Compact Nano layout: A8 goes to 3.3 V instead.
- **Backlight:** 5 V through R3 to LED+.
- Leave `D10` and the SD card pins (SD_CS, MOSI, MISO, SCK) unconnected.

## Reading the display

The screen shows the note and octave, the measured and goal frequencies, how far off you are in cents (100 cents = one piano key to the next), and a needle that should sit over the green mark.

- **Green, IN TUNE:** within 5 cents
- **Blue, TUNE UP:** flat, so tighten
- **Red, TUNE DOWN:** sharp, so loosen
- **Gray, PLAY NOTE:** the note has stopped; the last reading stays up

The bottom line shows the six guitar strings, or the piano key number.

If the picture has stray pixels at the edges, add `build_flags = -DTFT_TAB=INITR_GREENTAB` to `platformio.ini`. If it is upside down, use `-DTFT_ROTATION=3`.

At 115200 baud the serial monitor also prints the octave and exact error, e.g. `E2  82.41 Hz  +0.1 cents`. Send `g` for guitar, `p` for piano, or `a` to follow the `D2` pin.

## Metronome

Turn the knob away from fully left to start the metronome; turn it back for the tuner. The speed runs from 40 to 240 beats per minute in steps of 5, shown on the screen with its musical name. The tuner is off while the metronome runs, because the microphone would hear the clicks.

- Knob works backwards? Swap its two outer wires.
- Louder or softer: add `build_flags = -DCLICK_VOLUME=100` to `platformio.ini` (0 to 255, normally 64). High values can overload a USB port.
- With no knob connected, it stays a tuner.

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
