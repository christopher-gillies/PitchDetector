# PitchDetector

A tuner for guitar and piano, and a metronome, on an Arduino [Uno](datasheets/arduino-uno.pdf) or [Nano](datasheets/arduino-nano.pdf) ([ATmega328P](datasheets/atmega328p.pdf)). It listens through a microphone, finds the pitch and shows the note, and how flat or sharp it is, on a 1.8" TFT color screen (KMR-1.8 SPI, ST7735).

![Example screens: in tune, flat, sharp and metronome](hardware/screen.png)

| The finished breadboard build, reading a piano's lowest A | The tuner naming a piano's low notes | The metronome, from 40 to 240 beats per minute |
|---|---|---|
| <img src="docs/demo/working-build.jpg" width="300" alt="Working breadboard build beside a piano: Nano, microphone, knob, level shifter, amp, speaker, and the screen showing A0 at +5 cents"> | [<img src="docs/demo/tuner.webp" width="225" alt="The screen changing from note to note as low piano keys are played">](docs/demo/tuner.mp4)<br>[Watch it with sound](docs/demo/tuner.mp4) | [<img src="docs/demo/metronome.webp" width="225" alt="The metronome speeding up as the knob is turned">](docs/demo/metronome.mp4)<br>[Watch it with sound](docs/demo/metronome.mp4) |

## Performance summary

| | Quiet room (40 dB) | People talking (60 dB) | Noisy room (70 dB) | Typical error | 95% of errors under |
|---|---|---|---|---|---|
| Guitar, all six strings | 100% | 100% | 50% | 0.3 cents | 0.9 cents |
| Piano A0 to G♯1 (lowest) | 100% | 100% | 100% | 1.7 cents | 2.3 cents |
| Piano A1 to C5 (middle) | 100% | 100% | 100% | 0.6 cents | 1.7 cents |
| Piano C♯5 to C7 (high) | 100% | 100% | 100% | 0.3 cents | 0.9 cents |

The percentages are notes read correctly at normal volume, from about 290 simulated notes each; the errors are for the quiet room. The half of the guitar notes missed in the noisy room showed nothing rather than a wrong note; played twice as loud, 96% are read.

- **Recording of a real piano** (A0 to A1): all 44 readings inside a note are right, on average about 5 cents from the true pitch. These lowest notes read a little sharp because real strings' overtones are sharp.
- **How loud a note must be:** about 21 dB (11 times) stronger than the noise for guitar, 15 dB for low and middle piano, 12 dB for high piano.
- **Above C♯7** readings are unreliable.

100 cents = one piano key to the next. The full tuner has not been measured on real hardware yet. [Full report](sim/performance-report.pdf) · [How it was tested](#performance-report-noise-and-volume)

**Want a finished one?** There are two [printed circuit boards](#printed-circuit-boards) ready for JLCPCB, one with plug-in modules and one fully soldered, and a [handheld 3D-printed case](#3d-printed-case) for each.

## Wiring diagrams

### Arduino Uno with TFT screen

![Arduino Uno schematic](hardware/uno-schematic.png)

![Arduino Uno breadboard layout](hardware/uno-breadboard.png)

### Arduino Nano with TFT screen

![Arduino Nano schematic](hardware/nano-schematic.png)

![Arduino Nano breadboard layout](hardware/nano-breadboard.png)

**Option: a guitar/piano button.** The same layout plus a 4-leg 6 × 6 mm push button in f18, i18, f20 and i20 of board 1, a wire from i11 (`D2`) to j18, and a wire from j20 to the right − rail. Each press changes between piano and guitar. The program is the same.

![Arduino Nano breadboard layout with a guitar/piano button](hardware/nano-breadboard-button.png)

**Printable step-by-step build sheet:** [`hardware/build-sheet.pdf`](hardware/build-sheet.pdf). Eight pages with a box to tick for every part, wire and check; the last two cover the software. `python3 hardware/build_sheet.py` regenerates it.

This compact layout uses two half-size breadboards. The Nano, screen and amp plug straight in, and only the speaker hangs on wires. Five of the screen's pins share rows with the level shifter, so they need no jumpers.

- **On board 2 the + rail carries 3.3 V.** Never join it to a 5 V rail.
- **Level shifter input A8 (pin 9) must go to 3.3 V here, not GND.** Its output shares a row with the screen's VCC, so grounding A8 would be a short circuit.

The breadboard drawings are tidied versions, not exact hole positions from the [build photo](hardware/build-photo.jpg), which shows the earlier build without the screen. The [photo at the top](docs/demo/working-build.jpg) shows the current one. Resistor stripes are not drawn as a color code.

## Connections and parts

**Datasheets** for every chip and board part are in [`datasheets/`](datasheets/README.md).

| Part | Connection |
|---|---|
| Mic amp ([MAX4466](datasheets/max4466.pdf)) OUT | R1, R2 low-pass filter, then `A0` |
| Mic amp VCC / GND | 5 V / GND |
| TFT screen | `D8`, `D9`, `D11`, `D13` through the 74LVC245 level shifter ([details](#tft-screen-connections)) |
| Speaker amp ([MAX98357A](datasheets/max98357a.pdf)) | LRC to `D4`, BCLK to `D3`, DIN to `D5`, VIN to 5 V, GND to GND. Leave GAIN and SD open |
| Speaker | The amp's screw terminals. Neither speaker wire may touch GND |
| Knob (optional) | Left leg to 5 V, middle to `A1`, right leg to GND |
| Mode (optional) | A wire from `D2` to GND = guitar; left open = piano. Or a push button from `D2` to GND: each press changes it |

| Part | Value |
|---|---|
| R1, R2 (filter) | 650 Ω, as read on a multimeter |
| C1, C2 (filter, cylindrical) | 0.22 µF |
| C3, C4 (power smoothing, orange, marked `104`) | 0.1 µF |
| C5 (next to the 74LVC245) | 0.1 µF |
| C6 (speaker amp BCLK to GND, right at the amp) | 100 pF, marked `101` |
| C7 (screen clock to GND, right at the 74LVC245: pin 2 to pin 6) | 100 pF, marked `101` |
| R3 (screen backlight) | 100 Ω |
| U2 (level shifter) | [SN74LVC245A](datasheets/sn74lvc245a.pdf), DIP-20 |
| Knob (potentiometer) | 10 kΩ is ideal; 1 kΩ to 100 kΩ works |
| Speaker | 4 to 8 Ω |
| TFT screen | KMR-1.8 SPI, [ST7735](datasheets/st7735r.pdf), 128x160 |

**Don't leave out C6 and C7.** Without C6 the metronome was silent; without C7 the screen went white after a while. Keep their legs short, and don't use a `104` (0.1 µF), which would swamp the clocks. The full story is in [Noisy clock wires](docs/clock-noise.md).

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

## Printed circuit boards

Two versions of the same tuner, with 3 × AA battery power added. Both boards are 90 × 90 mm, 2 layers, with the screen, knob, button and switch in the same places.

| | Plug-in | Fully soldered |
|---|---|---|
| | <img src="docs/pcb/plugin/assembled.png" alt="Plug-in board" width="380"> | <img src="docs/pcb/soldered/assembled.png" alt="Fully soldered board" width="380"> |
| Files | [`pcb/plugin/`](pcb/plugin) | [`pcb/soldered/`](pcb/soldered) |
| You plug in | Nano, screen, microphone, amplifier | Screen |
| Programming | USB, on the Nano | An Arduino Uno, through a 6-pin port |
| Readings over USB serial | Yes | No |
| Case thickness | 25.6 mm (29.2 mm at the bump over the amp) | 23.8 mm |
| If something breaks | Swap the module | Resolder a chip |
| Estimated cost each, 5 made | about $42 | about $29 |
| Estimated cost each, 30 made | about $30 | about $16 |

**Neither has been built yet.** They have been checked and simulated. Build the plug-in version first: if something is wrong, you can swap one module at a time to find it.

### Cost comparison

Prices per tuner in US dollars, looked up on December 21, 2026:

| | Plug-in, 5 | Soldered, 5 | Plug-in, 30 | Soldered, 30 |
|---|---|---|---|---|
| Parts JLCPCB solders | 3.66 | 8.45 | 3.10 | 6.73 |
| JLCPCB assembly fees (estimate) | 13.20 | 13.40 | 3.30 | 3.00 |
| Nano | 5.35 | – | 5.35 | – |
| Microphone module | 6.81 | – | 6.81 | – |
| Amplifier module | 5.95 | – | 5.36 | – |
| Screen | 7.00 | 7.00 | 6.00 | 6.00 |
| **Total** | **41.97** | **28.85** | **29.92** | **15.73** |

- **Not included:** the bare boards, shipping, tax, speaker, batteries and holder, screws, and the case.
- The part prices are JLCPCB's own. The fees are worked out from [published Economic assembly rates](https://github.com/fabPlane/gb-devcart/blob/main/docs/jlcpcb-pricing.md) ($9.71 setup and stencil, $3.07 for each part type that is not "basic"). Your quote will differ.
- Module prices: Nano from [eBay, 5 for $26.76](https://www.ebay.com/itm/406519476791), [screen](https://www.jameco.com/z/KMR-1-8-Hiletgo-1-8-inch-TFT-LCD-Display-Module-with-PCB-for-Arduino-ST7735R-SPI-128x160_2319151.html), [microphone](https://www.newark.com/adafruit-industries/1063/electret-microphone-amplifier-max4466/dp/53W5690) and [amplifier](https://www.adafruit.com/product/3006). The Adafruit amplifier comes without its header and terminal soldered on. Unbranded modules are often cheaper.

### Schematics

**Plug-in** ([PDF](docs/pcb/plugin/schematic.pdf))

[<img src="docs/pcb/plugin/schematic.png" alt="Schematic of the plug-in board" width="800">](docs/pcb/plugin/schematic.pdf)

**Fully soldered** ([PDF](docs/pcb/soldered/schematic.pdf))

[<img src="docs/pcb/soldered/schematic.png" alt="Schematic of the soldered board" width="800">](docs/pcb/soldered/schematic.pdf)

### Differences from the breadboard

- **Battery power:** 3 × AA (4.5 V) into the screw terminal. Q1 protects against batteries put in backwards, and U2 makes a steady 5 V as the batteries run down.
- **Guitar or piano** is a push button instead of a wire.
- **R1 and R2 are 680 Ω**, the nearest standard value to the 650 Ω measured on the breadboard. The clean, real-piano and noisy-room tests pass with them.
- **R6 and C4** keep noise on the 5 V line out of the microphone.
- **C21 and C22** (100 pF) are the breadboard's C6 and C7: they keep the amp's and the screen's clocks clean. The boards' short tracks may not need them; they are there for safety.
- **Soldered board only:** the bare ATmega328P chip with a 16 MHz crystal replaces the Nano. The microphone and speaker amplifiers are the same chips as on the modules. The microphone's gain is fixed at 68; the module can be set from 25 to 125. To change it, change R14 (gain = 1 + 100 kΩ ÷ R14).

Both run the same program as the breadboard.

### Putting it together

1. **Plug-in board:** all modules need their **pin headers already soldered on**, and the amplifier its green screw terminal. Buy them that way if you don't want to solder.
2. Plug each module into its labeled socket: screen picture up, Nano with USB at the top edge, microphone facing up, amplifier with its screw terminal toward the top edge.
3. **Plug-in board:** run two short solid wires from the amplifier's screw terminal to the FROM AMP socket beside it.
4. **Speaker:** plug it into SPEAKER, a 2-pin JST PH (2.0 mm) socket. Use a 4 to 8 Ω speaker; either wire can go on either pin.
5. **Battery holder:** red wire to **+**, black to **−**.
6. Turn the knob fully left for the tuner, and to the right for the metronome. The button changes between guitar and piano.

If the picture is upside down, add `build_flags = -DSCREEN_UPSIDE_DOWN` to `platformio.ini`. Switch the battery off while USB or the Uno is connected. The switch only controls the battery.

### Programming the soldered board with an Uno

The board has no USB and needs no bootloader. An Arduino Uno writes the program into the chip and powers the board while it does.

1. **Once:** plug in the Uno alone. In the Arduino IDE open *File > Examples > 11.ArduinoISP > ArduinoISP* and upload it to the Uno.
2. Switch the tuner's battery **off**.
3. Connect the Uno to the port on the tuner's top edge with six male-to-male jumper wires. This is the port as you look into it, face up:

   | | left | middle | right |
   |---|---|---|---|
   | **upper row** | MISO to Uno `D12` | SCK to Uno `D13` | RST to Uno `D10` |
   | **lower row** | VCC to Uno `5V` | MOSI to Uno `D11` | GND to Uno `GND` |

   **The first time, check two holes with a meter on continuity:** GND must beep to the battery terminal's −, and VCC must not. If the rows are the other way up, swap them.
4. Upload, with the Uno's own port name (`pio device list` shows it):

   ```sh
   pio run -e soldered -t upload --upload-port /dev/ttyACM0
   ```

If it says "not in sync" or "device signature", check the wires, then try a 10 µF capacitor from the Uno's `RESET` to `GND` (+ to `RESET`), added after step 1. The upload also sets the chip's fuses for the 16 MHz crystal, so a brand new chip works.

### Ordering from JLCPCB

The files are in [`pcb/plugin/jlcpcb/`](pcb/plugin/jlcpcb) and [`pcb/soldered/jlcpcb/`](pcb/soldered/jlcpcb). Use all three from the same folder.

1. **Print the board at actual size first:** [plug-in](docs/pcb/plugin/actual_size.pdf), [soldered](docs/pcb/soldered/actual_size.pdf) (US Letter, 100% scale; the ruler must measure 100 mm). Lay your modules on it. Their outlines were measured from photos, not datasheets.
2. Upload `pitch_detector_gerbers.zip`. The defaults are fine: 2 layers, 1.6 mm.
3. Turn on **PCB Assembly**, top side. Choose **Standard** if Economic won't solder the through-hole parts (sockets, knob, switch, terminal).
4. Upload `bom.csv` and `cpl.csv`, and check that every line found its part and is in stock.
5. **Check the placement preview** against the top view ([plug-in](docs/pcb/plugin/top.png), [soldered](docs/pcb/soldered/top.png)). Every part must sit on its pads, with its pin 1 mark in the same corner. Look closely at U1, U2, the knob, the switch and the sockets, and on the soldered board also at U3 to U6, Y1, MK1 and J9. **The turns for U4, U6, Y1, SW1, MK1 and J9 are the usual ones and could not be compared with JLCPCB's drawings**, so turn a part there if it is wrong.

<details><summary>Parts on the plug-in board</summary>

| Ref | Part | LCSC |
|---|---|---|
| C1, C2 | [220nF](datasheets/samsung-capacitors.pdf) | C5378 |
| C3, C5 | [100nF](datasheets/yageo-capacitors.pdf) | C49678 |
| C4, C6, C7, C8, C9 | [22uF](datasheets/samsung-capacitors.pdf) | C45783 |
| C21, C22 | [100pF](datasheets/samsung-capacitors.pdf) | C1790 |
| J1, J2 | [Nano D-row 1x15 F / Nano A-row 1x15 F](datasheets/hc-pm254-sockets.pdf) | C22373901 |
| J3 | [Screen 1x16 F](datasheets/hc-pm254-sockets.pdf) | C22373902 |
| J4 | [Amp 1x7 F](datasheets/hc-pm254-sockets.pdf) | C22373893 |
| J5 | [Mic 1x3 F](datasheets/hc-pm254-sockets.pdf) | C22373889 |
| J6 | [From amp 1x2 F](datasheets/hc-pm254-sockets.pdf) | C22373888 |
| J7 | [Speaker (JST PH)](datasheets/jst-ph.pdf) | C131337 |
| J8 | [Battery 3xAA 4.5V](datasheets/kf301-terminal.pdf) | C474881 |
| L1 | [1uH](datasheets/swpa-inductor.pdf) | C42193 |
| Q1 | [AO3401A](datasheets/ao3401a.pdf) | C15127 |
| R1, R2 | [680](datasheets/uniroyal-resistors.pdf) | C17798 |
| R3, R6 | [100](datasheets/uniroyal-resistors.pdf) | C17408 |
| R4 | [732k](datasheets/uniroyal-resistors.pdf) | C17816 |
| R5 | [100k](datasheets/yageo-resistors.pdf) | C96346 |
| RV1 | [10k knob](datasheets/rk09k-knob.pdf) | C470294 |
| SW1 | [Guitar/piano](datasheets/k2-1102sp-button.pdf) | C127509 |
| SW2 | [JS202011AQN](datasheets/js202011aqn-switch.pdf) | C221662 |
| U1 | [SN74LVC245A](datasheets/sn74lvc245a.pdf) | C7848 |
| U2 | [TPS61023](datasheets/tps61023.pdf) | C919459 |

</details>
<details><summary>Parts on the soldered board</summary>

| Ref | Part | LCSC |
|---|---|---|
| C1, C2 | [220nF](datasheets/samsung-capacitors.pdf) | C5378 |
| C3, C5, C10, C13, C14, C17, C20 | [100nF](datasheets/yageo-capacitors.pdf) | C49678 |
| C4, C6, C7, C8, C9, C16, C18 | [22uF](datasheets/samsung-capacitors.pdf) | C45783 |
| C11, C12 | [22pF](datasheets/samsung-capacitors.pdf) | C1804 |
| C15, C19 | [1uF](datasheets/samsung-capacitors.pdf) | C28323 |
| C21, C22 | [100pF](datasheets/samsung-capacitors.pdf) | C1790 |
| J3 | [Screen 1x16 F](datasheets/hc-pm254-sockets.pdf) | C22373902 |
| J7 | [Speaker (JST PH)](datasheets/jst-ph.pdf) | C131337 |
| J8 | [Battery 3xAA 4.5V](datasheets/kf301-terminal.pdf) | C474881 |
| J9 | [Programming 2x3 F](datasheets/programming-socket.pdf) | C56182 |
| L1 | [1uH](datasheets/swpa-inductor.pdf) | C42193 |
| MK1 | [GMI9767P](datasheets/gmi9767p-microphone.pdf) | C234014 |
| Q1 | [AO3401A](datasheets/ao3401a.pdf) | C15127 |
| R1, R2 | [680](datasheets/uniroyal-resistors.pdf) | C17798 |
| R3, R6 | [100](datasheets/uniroyal-resistors.pdf) | C17408 |
| R4 | [732k](datasheets/uniroyal-resistors.pdf) | C17816 |
| R5, R13 | [100k](datasheets/yageo-resistors.pdf) | C96346 |
| R7, R11, R12 | [1M](datasheets/uniroyal-resistors.pdf) | C17514 |
| R8 | [10k](datasheets/uniroyal-resistors.pdf) | C17414 |
| R9 | [1k](datasheets/uniroyal-resistors.pdf) | C17513 |
| R10 | [2.2k](datasheets/uniroyal-resistors.pdf) | C17520 |
| R14 | [1.5k](datasheets/uniroyal-resistors.pdf) | C4310 |
| RV1 | [10k knob](datasheets/rk09k-knob.pdf) | C470294 |
| SW1 | [Guitar/piano](datasheets/k2-1102sp-button.pdf) | C127509 |
| SW2 | [JS202011AQN](datasheets/js202011aqn-switch.pdf) | C221662 |
| U1 | [SN74LVC245A](datasheets/sn74lvc245a.pdf) | C7848 |
| U2 | [TPS61023](datasheets/tps61023.pdf) | C919459 |
| U3 | [MAX98357A](datasheets/max98357a.pdf) | C910544 |
| U4 | [ATmega328P-AU](datasheets/atmega328p.pdf) | C14877 |
| U5 | [XC6206P332MR](datasheets/xc6206.pdf) | C5446 |
| U6 | [MAX4466](datasheets/max4466.pdf) | C7456762 |
| Y1 | [16MHz](datasheets/crystal-16mhz.pdf) | C164049 |

</details>

### Opening it in KiCad, and the simulation

Open `pcb/plugin/pitch_detector.kicad_pro` or `pcb/soldered/pitch_detector.kicad_pro` in KiCad 9. **Alt+3** in the board editor shows it in 3D. The scripts make everything again (`plugin` or `soldered`):

```sh
python3 pcb/models.py                        # 3D models of the modules
python3 pcb/generate_schematic.py soldered   # the schematic
python3 pcb/generate_pcb.py soldered         # the board, routed (needs gcc)
python3 pcb/check_board.py soldered          # every pin against a separately written circuit list
python3 pcb/export_jlcpcb.py soldered        # JLCPCB files, pictures, PDFs
python3 pcb/sim/audio_power_sim.py --kicad   # SPICE simulation, for both boards
```

The second and third overwrite changes made by hand in KiCad.

The simulation checks the microphone filter against the breadboard's, the ADC's reading error, the microphone's supply, the soldered board's microphone amplifier, reversed batteries, and the 5 V converter's voltage, ripple and coil current. The converter's control loop is not modeled, so its reaction to sudden loads needs checking on a real board. To plot the filters in KiCad, open `pcb/sim/audio_power_sim.kicad_pro` and choose *Inspect → Simulator* ([drawing](docs/pcb/simulation.pdf)).

## 3D-printed case

| Plug-in | Fully soldered |
|---|---|
| <img src="docs/case/plugin/closed.png" alt="Case for the plug-in board" width="400"> | <img src="docs/case/soldered/closed.png" alt="Case for the soldered board" width="400"> |
| <img src="docs/case/plugin/exploded.png" alt="Plug-in version taken apart" width="400"> | <img src="docs/case/soldered/exploded.png" alt="Soldered version taken apart" width="400"> |

A handheld laid out like an old game console: 97 × 148 mm, and 25.6 mm thick for the plug-in board or 23.8 mm for the soldered one. The knob adds about 5 mm. The plug-in version has a bump over the amplifier's tall screw terminal. The batteries and speaker sit below the board instead of under it, which keeps the case thin; the 16 mm battery holder and the screen on its socket set the rest.

There are six parts for each version, in [`case/stl/plugin/`](case/stl/plugin) and [`case/stl/soldered/`](case/stl/soldered).

**Get a small speaker** no larger than 20 × 40 × 6 mm with a JST PH 2.0 plug. The case is drawn for MikroE's [8 Ω, 2 W cavity speaker](https://www.mikroe.com/blog/speaker-with-ph20-female-connector) (40 × 20 × 5.8 mm).

**Measure first.** These sizes are estimates. They are at the top of [`case/generate_case.py`](case/generate_case.py), marked `(m)`:

- battery holder: 58 × 48 × 16 mm
- speaker: 20 × 40 × 5.8 mm
- the screen's visible area and the height of its glass
- the microphone's position and height
- the position and height of the amplifier's screw terminal

Change them, then run (`plugin` or `soldered`):

```sh
python3 -m venv venv && venv/bin/pip install manifold3d numpy pillow
venv/bin/python case/generate_case.py plugin
```

The script also checks that nothing overlaps and that the loaded board slides in.

**Print** in PLA or PETG with 0.2 mm layers, no supports, lying as the files come: shell face down, knob, button and panel top down. Suggested colors: light gray shell, dark gray panel, black knob, magenta button. Print the knob first to test its fit on the shaft.

**Put together:**

1. Glue the panel into the shallow recess around the screen.
2. Stick the speaker into its frame under the face with thin double-sided tape around its rim, sound side toward the slots.
3. Tape the battery holder to the inside of its door, open side up.
4. Lay the shell face down and drop the button into its hole from inside.
5. Lower the board into the shell and connect the speaker and battery cables at its lower edge.
6. Close the bottom and fasten it with seven M3 × 16 mm screws. Five of them go through the board.
7. Hook the battery door in on one side and fasten the other with one M3 × 8 mm screw. Push the knob on.

**Selling it:** include the text of [`LICENSE-ADAFRUIT.txt`](lib/drivers/LICENSE-ADAFRUIT.txt) with the product, because the letters on the screen come from Adafruit's library. build and use one yourself first. Electronics sold as a finished product usually need radio-interference (EMC) compliance, such as FCC rules in the US and CE marking in the EU, so check what applies where you sell. Don't use Nintendo's names or logos on it or in the listing, and get advice if you copy the look more closely.

## Reading the display

The screen shows the note and octave, the measured and goal frequencies, how far off you are in cents (100 cents = one piano key to the next), and a needle that should sit over the green mark.

- **Green, IN TUNE:** within 5 cents
- **Blue, TUNE UP:** flat, so tighten
- **Red, TUNE DOWN:** sharp, so loosen
- **Gray, PLAY NOTE:** the note has stopped; the last reading stays up

The bottom line shows the six guitar strings, or the piano key number.

If the picture has stray pixels at the edges, add `build_flags = -DSCREEN_GREEN_TAB` to `platformio.ini`. If it is upside down, use `-DSCREEN_UPSIDE_DOWN`; if red shows as blue, `-DSCREEN_SWAP_RED_BLUE`.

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

The program is plain C++ and uses no Arduino code. It talks to the chip through a small [driver library](lib/drivers/README.md) with four parts: screen, serial port, clock and pins. [How the screen works](lib/drivers/docs/st7735.md) explains its protocol and commands, with sequence diagrams. The last version that used the Arduino framework is kept under the tag [`arduino-version`](https://github.com/christopher-gillies/PitchDetector/tree/arduino-version).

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
3. **Take the first strong peak.** The sound also matches after 2 waves, 3 waves and so on. Picking the highest peak could therefore land an octave or more too low. The program takes the first peak that reaches 87% of the best one (93% if the best is a nearly perfect match). If the best is under 80%, there is no clear note and it shows nothing. If it is 80 to 90%, it could be a strong overtone of a lower note, so the program checks it at the next slower rate first. A new note must also be read twice in a row before it is shown, because room noise can look like a note for a moment.
4. **Measure between samples.** One wave is rarely a whole number of samples. A parabola through the peak and its two neighbors finds the true top. In the example, 27 samples alone would read 888 Hz, 17 cents sharp. The parabola gives 27.26 samples, which is 880.1 Hz.
5. **Divide.** Frequency = samples per second ÷ samples in one wave.

One wave has to be 8 to 78 samples long to be found. That is why low notes need slower sampling, and why there are five rates. The code is `detectPitch()` in `src/pitch.h`.

### How the metronome keeps time

- Timer1 counts in 64 µs steps. Each beat is timed from when the last one was due, so small delays never add up.
- The ATmega328P has no I2S output for the amp, so Timer2 makes the steady bit clock on `D3` while the program sets the data on `D5` and `D4`. Interrupts are off for the 41 ms this takes.

| File | What it does |
|---|---|
| `src/main.cpp` | Recording, screen, knob, metronome and main loop |
| `src/pitch.h` | Pitch detection and note math. It never touches the chip, so it also runs in the desktop test |
| `lib/drivers/` | The [driver library](lib/drivers/README.md): screen, serial port, clock and pins, with an example and tests |
| `platformio.ini` | Board and library settings |
| `run_tests.sh` | Runs every test |
| `sim/` | The [tests and simulator](#simulation-overview) |
| `datasheets/` | [Datasheets](datasheets/README.md) of the parts |
| `hardware/` | Diagrams, build sheet and the scripts that draw them |

| Chip part | Tuner | Metronome |
|---|---|---|
| Timer0 | Milliseconds | Milliseconds |
| Timer1 | Starts each microphone reading | Beat clock |
| Timer2 | Not used | Bit clock for the amp |
| ADC | Microphone (`A0`) and knob (`A1`) | Knob (`A1`) |
| SPI | Screen | Screen |

It uses 41% of the Uno's program space (43% on the Nano) and 43% of the memory. With the Arduino framework it was 75%, 79% and 59%.

## Build and upload

Install [PlatformIO](https://platformio.org/install/cli) once, for example with `pipx install platformio`. Then, in the project folder:

```sh
pio run -e nano                 # build only (use -e uno for an Uno)
ls /dev/serial/by-id/           # find the Nano's port (Linux)
PORT=/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0
pio run -e nano -t upload --upload-port $PORT      # build and upload over USB
pio device monitor --port $PORT                    # watch the readings; Ctrl+C to stop
pio run -e hello -t upload      # a small program that tries out the screen on an Uno
```

The `PORT` above is what a Nano with a CH340 USB chip, common on clones, is called. If yours is listed under another name, use that. This name stays the same, while `/dev/ttyUSB0` can be a different device after replugging. On a Mac or Windows, or with no other USB serial device plugged in, you can leave out `--upload-port $PORT` and `--port $PORT`: PlatformIO finds the Nano.

- The fully soldered board has no USB: see [Programming it with an Uno](#programming-the-soldered-board-with-an-uno).
- No clicks, or the screen turns white? See [Noisy clock wires](docs/clock-noise.md).
- Upload fails with "protocol error" or "not in sync"? Another program may be using the port. `fuser -v $PORT` lists it: close it, or stop it if it is a service (`sudo systemctl stop NAME`), then upload again. If nothing is using the port and it is a Nano clone, set `board = nanoatmega328` in `platformio.ini`.
- "Permission denied" on Linux? Run `sudo usermod -aG dialout $USER`, then log out and back in.

## Simulation overview

`./run_tests.sh` checks the software with no hardware connected. Run it before every push. It starts with the [driver tests](lib/drivers/README.md#tests), then runs these two:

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
- **Quieter and quieter notes:** from 24 dB above the noise to 6 dB below it. At least 95% must be right down to 18 dB (80% for guitar at 18 dB), and at most 5% wrong down to 0 dB, where note and noise are equally strong.

The room levels are estimates for a MAX4466 microphone board at its highest gain.

**2. Simulated chip.** The test plays the part of everything wired to the chip:

- **Microphone:** feeds 13 notes from A0 to C7 into `A0`. Each must be named correctly and be within 5 cents.
- **Noise:** plays six of the notes again, more quietly, with the sound of people talking. Each must be within 10 cents, and no note may appear when nobody is playing.
- **Screen:** rebuilds the picture from the bytes sent and checks that nothing is drawn outside it. The example screens at the top of this page were made this way.
- **Knob:** turns `A1` to five positions and checks the speed, including that a tiny movement does not change it.
- **Button:** presses it for 40 ms and checks that the tuner changes to guitar, then back to piano.
- **Speaker amp:** decodes the sound data. Beats must be within 2 ms, the click must be about 1,008 Hz, and no bits may be lost or late.
- **Memory:** reports how close the stack comes to the variables.

It tests the Uno and Nano builds in six jobs, as many at once as your computer has processors. Both tests together take two to three minutes.

### Performance report: noise and volume

[`sim/performance-report.pdf`](sim/performance-report.pdf) shows how accuracy changes with background noise and note volume. In short, a note must be about 21 dB (11 times) stronger than the noise to be read reliably. Below that, the tuner usually shows nothing instead of a wrong note. Very soft notes are the weak spot.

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
