# PitchDetector

An Arduino Uno project that listens to audio on an analog input, estimates the fundamental pitch using time-domain autocorrelation, works out the nearest piano note, and shows it on a 12-pixel NeoPixel ring with a short "chase" animation. The number of LEDs that light up gives the note's position in the octave.

## Hardware

| Component | Connection |
|---|---|
| Arduino Uno (ATmega328P, 16 MHz) | — |
| Audio source (e.g. electret mic with amplifier, biased to ~2.5 V) | `A0` (ADC0) |
| WS2812 / NeoPixel ring, 12 LEDs | Data → `D6`, plus 5 V and GND |
| Debug outputs (configured, currently unused) | `D8`–`D11` (PB0–PB3) |

The ADC uses AVcc (5 V) as its reference, so the audio signal should sit around mid-rail with a swing of up to ±2.5 V.

## How it works

1. **Sampling (interrupt-driven).** Timer1 runs in CTC mode (prescaler 8) and fires at `SAMPLE_RATE` = 2048 Hz. Each compare-match interrupt starts an ADC conversion. The ADC interrupt reads the left-adjusted 8-bit result (`ADCH`), shifts it to a signed range (−128…127), and stores it in a ring buffer.
2. **Buffering.** When `BUFFER_SIZE` (`WINDOW_SIZE + MAX_TAU` = 590) samples have been collected, the buffer is copied into `realBuffer` and `bufferFull` is set.
3. **Signal power.** `loop()` adds up the scaled squared samples. If the result is ≤ 100, the frame counts as silence or noise.
4. **Pitch estimation.** `find_best_tau()` computes the autocorrelation over a 512-sample window for every lag τ from `MIN_TAU` (8) to `MAX_TAU` (78) and picks the lag with the highest correlation. That peak must be more than half the zero-lag energy, or the frame is rejected as unpitched. Frequency = `SAMPLE_RATE / τ`.
   - With these settings the detectable range is about **26 Hz – 256 Hz** (roughly A0 to C4), and resolution is coarse at the high end because τ is a whole number.
5. **Note lookup.** `lookupClosestKey()` searches a PROGMEM table of the 88 piano key frequencies (A0 = index 1 … C8 = index 88) for the closest match. `getMainKey()` reduces that index to a pitch class from 1 to 12.
6. **Display.** `light_leds(n)` runs a green-to-purple gradient up the ring with a fading tail for *n* pixels, then clears it back down. Brightness is fixed at 10/255.

| LEDs lit | Note |
|---|---|
| 1 | A |
| 2 | A♯/B♭ |
| 3 | B |
| 4 | C |
| 5 | C♯/D♭ |
| 6 | D |
| 7 | D♯/E♭ |
| 8 | E |
| 9 | F |
| 10 | F♯/G♭ |
| 11 | G |
| 12 | G♯/A♭ |

## Serial output

At 115200 baud, each analysed frame prints something like:

```
BUFFER FULL:
Power: 742
Power: 742, freq: 110, closest key: 25
```

Silent or unpitched frames print `freq: Noise`.

## Building and uploading

The project uses [PlatformIO](https://platformio.org/) (`env:uno`, `atmelavr`, Arduino framework). The only library dependency, **Adafruit NeoPixel**, is installed automatically.

```sh
pio run                 # build
pio run -t upload       # flash the Uno
pio device monitor      # serial monitor at 115200 baud
```

You can also use the PlatformIO toolbar in VS Code.

## Configuration

These are the main constants in `src/main.cpp`:

| Constant | Default | Purpose |
|---|---|---|
| `LED_PIN` | 6 | NeoPixel data pin |
| `LED_COUNT` | 12 | Number of pixels in the ring |
| `SAMPLE_RATE` | 2048 | ADC sample rate (Hz); Timer1 `OCR1A` is derived from it |
| `WINDOW_SIZE` | 512 | Autocorrelation window length (samples) |
| `MIN_TAU` / `MAX_TAU` | 8 / 78 | Lag search range: sets the max and min detectable frequency |
| `delayval` | 50 ms | Animation step delay |
| power threshold | 100 | Minimum frame power before a pitch is reported (in `loop()`) |

To detect higher notes, raise `SAMPLE_RATE` and/or lower `MIN_TAU`. Keep `BUFFER_SIZE` within the Uno's 2 KB of SRAM: the code uses two buffers of that size.

## Project layout

```
platformio.ini     PlatformIO environment (Uno, Adafruit NeoPixel)
src/main.cpp       All firmware: sampling ISRs, autocorrelation, note lookup, LED display
include/, lib/, test/   PlatformIO default folders (empty apart from their READMEs)
```

## Known limitations

- `acf()` and the power sum add up into `int16_t`, which can overflow on loud input and corrupt the pitch or power result. Using `int32_t` accumulators would avoid this.
- The ADC ISR copies into `realBuffer` while `loop()` may still be reading it, and `light_leds()` blocks for up to about a second, so frames are skipped and can occasionally be torn.
- `OVERLAP` is defined but not used; frames do not overlap.
- Some comments in `setup()` are out of date: the timer runs at 2048 Hz, not 8 kHz, so `OCR1A` is 975, not 249. The brightness comment says about 20%, but 10/255 is about 4%.
