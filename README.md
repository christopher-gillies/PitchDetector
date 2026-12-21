# PitchDetector

A tuner for guitar and piano, and a metronome, on an Arduino Uno or Nano (ATmega328P). It listens through a microphone, finds the pitch and shows the note, and how flat or sharp it is, on a 1.8" TFT color screen (KMR-1.8 SPI, ST7735).

![Example screens: in tune, flat, sharp and metronome](hardware/screen.png)

## Performance summary

| | Quiet room (40 dB) | People talking (60 dB) | Noisy room (70 dB) | Typical error | 95% of errors under |
|---|---|---|---|---|---|
| Guitar, all six strings | 100% | 100% | 86% | 0.4 cents | 1.0 cents |
| Piano A0 to G♯1 (lowest) | 100% | 100% | 100% | 1.6 cents | 2.3 cents |
| Piano A1 to C5 (middle) | 100% | 100% | 100% | 0.6 cents | 1.8 cents |
| Piano C♯5 to C7 (high) | 100% | 100% | 100% | 0.7 cents | 2.6 cents |

The percentages are notes read correctly at normal volume, from about 290 simulated notes each; the errors are for the quiet room. The 14% of guitar notes missed in the noisy room showed nothing rather than a wrong note.

- **Recording of a real piano** (A0 to A1): all 44 readings inside a note are right, on average about 5 cents from the true pitch. These lowest notes read a little sharp because real strings' overtones are sharp.
- **How loud a note must be:** about 18 dB (8 times) stronger than the noise for guitar, 15 dB for low and middle piano, 9 dB for high piano.
- **Above C♯7** readings are unreliable.

100 cents = one piano key to the next. The full tuner has not been measured on real hardware yet. [Full report](sim/performance-report.pdf) · [How it was tested](#performance-report-noise-and-volume)

## Wiring diagrams

### Arduino Uno with TFT screen

![Arduino Uno schematic](hardware/uno-schematic.png)

![Arduino Uno breadboard layout](hardware/uno-breadboard.png)

### Arduino Nano with TFT screen

![Arduino Nano schematic](hardware/nano-schematic.png)

![Arduino Nano breadboard layout](hardware/nano-breadboard.png)

**Printable step-by-step build sheet:** [`hardware/build-sheet.pdf`](hardware/build-sheet.pdf). Eight pages with a box to tick for every part, wire and check; the last two cover the software. `python3 hardware/build_sheet.py` regenerates it.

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

## Software overview

The program does one job at a time, chosen by the knob. The main loop reads the knob, then does one pass of the tuner or of the metronome.

![Flowchart: the knob chooses a tuner pass or a metronome pass, and each returns to reading the knob](hardware/software-flow.svg)

### How the tuner finds a note

1. **Record.** A timer starts each microphone reading at an exact rate. Loud and soft sounds are scaled to fit 8 bits.
2. **Find the frequency by autocorrelation.** The recording is smoothed a little, then compared with a copy of itself delayed by 8 to 78 samples. A note repeats once per wave, so the first strong match gives the length of one wave, and that gives the frequency ([details below](#finding-the-frequency-by-autocorrelation)).
3. **Check the range.** Low notes need slow sampling and high notes fast sampling, so there are five rates from 2,048 to 23,988 samples per second. It starts at the fastest and steps down until the note fits, then stays there. The two fastest rates are trusted only for high notes (above 480 and 800 Hz), because they hear less than one wave of a very low note and could mistake one of its overtones for the note.
4. **Name the note.** The frequency is turned into the nearest piano key, or the nearest of the six guitar strings, and an error in cents.
5. **Show it.** Only the parts of the screen that changed are redrawn. The reading also goes out over USB serial.

### Finding the frequency by autocorrelation

The tuner finds the frequency by **autocorrelation**, which means comparing a sound with a delayed copy of itself. A steady note is one wave repeated over and over, so the copy lines up with the original when the delay is exactly one wave. The length of that delay gives the frequency.

![Worked example for the note A5: sliding the sound, scoring each distance, and the resulting frequency](hardware/finding-the-wavelength.svg)

First, each sample is averaged with the next two. A real piano's low notes are mostly high overtones, which are slightly sharp and make the match so narrow that its top falls between two samples. Averaging weakens them.

1. **Slide.** Take 512 samples of the recording and compare them with the samples a little later: 8 later, then 9, and so on up to 78.
2. **Score.** At each distance, multiply the two sets sample by sample and add up the results. Where they rise and fall together, the total is large and positive; where one rises as the other falls, it is negative. Dividing by the loudness of both sets makes a perfect match 100% for loud and soft notes alike.
3. **Take the first strong peak.** The sound also matches after 2 waves, 3 waves and so on. Picking the highest peak could therefore land an octave or more too low. The program takes the first peak that reaches 87% of the best one. If the best is under 80%, there is no clear note and it shows nothing.
4. **Measure between samples.** One wave is rarely a whole number of samples. A parabola through the peak and its two neighbors finds the true top. In the example, 27 samples alone would read 888 Hz, 17 cents sharp. The parabola gives 27.26 samples, which is 880.1 Hz.
5. **Divide.** Frequency = samples per second ÷ samples in one wave.

One wave has to be 8 to 78 samples long to be found. That is why low notes need slower sampling, and why there are five rates. The code is `detectPitch()` in `src/pitch.h`.

### How the metronome keeps time

- Timer1 counts in 64 µs steps. Each beat is timed from when the last one was due, so small delays never add up.
- The ATmega328P has no I2S output for the amp, so Timer2 makes the steady bit clock on `D3` while the program sets the data on `D5` and `D4`. Interrupts are off for the 41 ms this takes.

| File | What it does |
|---|---|
| `src/main.cpp` | Recording, screen, knob, metronome and main loop |
| `src/pitch.h` | Pitch detection and note math. No Arduino code, so it also runs in the desktop test |
| `platformio.ini` | Board and library settings |
| `run_tests.sh` | Runs every test |
| `sim/` | The [tests and simulator](#simulation-overview) |
| `hardware/` | Diagrams, build sheet and the scripts that draw them |

| Chip part | Tuner | Metronome |
|---|---|---|
| Timer1 | Starts each microphone reading | Beat clock |
| Timer2 | Not used | Bit clock for the amp |
| ADC | Microphone (`A0`) and knob (`A1`) | Knob (`A1`) |
| SPI | Screen | Screen |

It uses 73% of the Uno's program space (77% on the Nano) and 58% of the memory.

## Build and upload

Install [PlatformIO](https://platformio.org/install/cli) once, for example with `pipx install platformio`. Then, in the project folder:

```sh
pio run -e nano                 # build only (use -e uno for an Uno)
pio run -e nano -t upload       # build and upload over USB
pio device monitor              # watch the readings; Ctrl+C to stop
```

- Upload fails on a Nano clone? Set `board = nanoatmega328` in `platformio.ini`.
- "Permission denied" on Linux? Run `sudo usermod -aG dialout $USER`, then log out and back in.

## Simulation overview

`./run_tests.sh` checks the software with no hardware connected. Run it before every push.

| | 1. Desktop test | 2. Simulated chip |
|---|---|---|
| File | `sim/host_test.cpp` | `sim/firmware_test.c` |
| Runs | The real `pitch.h`, on your computer | The real compiled program, on a simulated ATmega328P ([simavr](https://github.com/buserror/simavr)) |
| Good for | Accuracy over thousands of notes, with and without noise | Timing, screen, knob, sound and memory |

**1. Desktop test.** It invents notes with overtones, fading, noise and the effect of the R1, R2, C1, C2 filter, and turns them into the readings the Arduino would see. It plays 1,800 guitar notes, 8,800 piano notes (100 per key) and 1,800 frames of noise.

| Must pass | Read correctly | 95% of errors under |
|---|---|---|
| Each guitar string | 98% | 5 cents |
| Piano A0 to G♯1 | 90% | 10 cents |
| Piano A1 to C5 | 97% | 10 cents |
| Piano C♯5 to C7 | 95% | 10 cents |

Notes above C7 are reported but not required to pass.

Next come low piano notes made to sound like the [real recording](#example-recording-a-real-piano): its measured overtones (almost no fundamental, most energy around overtones 5 to 14), slightly sharp overtones, fading, leftover sound 14 dB below the note, and the flicker of its readings during silence. At least 95% must be right and at most 2% wrong, at three loudness levels. The recording itself is replayed too: at least 42 of its 44 readings inside a note must be right, with none wrong.

It then repeats the guitar and piano notes with realistic noise: pink room noise, 60 Hz mains hum, the thump of each pluck or hammer, and other guitar strings ringing along.

- **Three rooms:** quiet (40 dB), people talking (60 dB) and noisy (70 dB), at normal and loud volume. At least 95% must be right, with 95% of errors under 10 cents. For normal volume in the noisy room, only wrong notes count. No room may give more than 2% wrong notes.
- **Quieter and quieter notes:** from 24 dB above the noise to 6 dB below it. At least 95% must be right down to 18 dB, and at most 5% wrong down to 0 dB, where note and noise are equally strong.

The room levels are estimates for a MAX4466 microphone board at its highest gain.

**2. Simulated chip.** The test plays the part of everything wired to the chip:

- **Microphone:** feeds 13 notes from A0 to C7 into `A0`. Each must be named correctly and be within 5 cents.
- **Noise:** plays six of the notes again, more quietly, with the sound of people talking. Each must be within 10 cents, and no note may appear when nobody is playing.
- **Screen:** rebuilds the picture from the bytes sent and checks that nothing is drawn outside it. The example screens at the top of this page were made this way.
- **Knob:** turns `A1` to five positions and checks the speed, including that a tiny movement does not change it.
- **Speaker amp:** decodes the sound data. Beats must be within 2 ms, the click must be about 1,008 Hz, and no bits may be lost or late.
- **Memory:** reports how close the stack comes to the variables.

It tests the Uno and Nano builds in six jobs, as many at once as your computer has processors. Both tests together take two to three minutes.

### Performance report: noise and volume

[`sim/performance-report.pdf`](sim/performance-report.pdf) shows how accuracy changes with background noise and note volume. In short, a note must be about 18 dB (8 times) stronger than the noise to be read reliably. Below that, the tuner usually shows nothing instead of a wrong note. Very soft notes are the weak spot.

![Share of notes read correctly, not shown, or wrong, as notes get quieter compared with the noise](sim/performance-volume.svg)

![Typical and 95% error in cents, as notes get quieter compared with the noise](sim/performance-error.svg)

`python3 sim/performance_report.py` runs it again and rewrites the report.

### Example recording: a real piano

`sim/recording/` holds a real piano playing A0, B0, C1, D1, E1, F1, G1 and A1 into the microphone (10.6 seconds, recorded December 2025).

| File | What it holds |
|---|---|
| `piano-a0-a1.txt` | The sound: one 8-bit reading (0 to 255, resting near 128) per line, 2,049 per second |
| `labels.csv` | The true notes: first sample, end sample (not included), note, piano key number and frequency |
| `classification.csv` | What `src/pitch.h` answered for each 593-sample frame, next to the label |

In the `source` column of `labels.csv`, `original` notes (A0, B0) were labeled when the recording was analyzed. `inferred` notes were labeled later from the measured pitch and the order of the scale, so they are not an independent check. All start and end points were set from the loudness.

Of the 44 frames that lie fully inside a note, all are right. Frames that touch the edge of a note are not scored. The recording has one sample rate, so this tests only the slowest range, without the range search or automatic volume.

```sh
g++ -O2 -Wall -o build/recording_test sim/recording_test.cpp -lm
./build/recording_test sim/recording > sim/recording/classification.csv
```

**What the simulations cannot check:** your wiring, voltages, the level shifter, the real microphone and room noise, how loud the speaker is, or your board's clock error (see [Calibration](#calibration)). Use the meter checks in the build sheet for the wiring.

```sh
sudo apt install g++ libsimavr-dev libelf-dev   # once
./run_tests.sh
./run_tests.sh -v                               # also list every piano key
./run_tests.sh --rc 1000 0.1                    # try another filter: ohms, microfarads

# save the simulated screens as pictures, after a run
mkdir -p build/shots
./build/firmware_test .pio/build/uno/firmware.elf all build/shots
```
