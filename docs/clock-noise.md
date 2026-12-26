# Noisy clock wires: silent metronome, white screen

Two faults on the first breadboard build (Arduino Nano, December 25, 2026), and the 100 pF capacitors that fixed them.

| | Silent metronome | White screen |
|---|---|---|
| **What happened** | The metronome screen worked, but there were no clicks | After a while the picture turned solid white, only in the metronome |
| **Clock wire** | BCLK, Nano `D3` to the speaker amp | SCL, Nano `D13` to the 74LVC245 |
| **Fix** | **C6**: 100 pF from BCLK to GND, at the amp | **C7**: 100 pF from the 74LVC245's pin 2 (A1) to pin 6 (GND) |
| **Holes, Nano layout** | board 2, `g20` to `g24` | board 2, `b7` to `b11` |
| **On the circuit boards** | C21 | C22 |

The capacitors are ceramic, marked `101`, and go either way round. **Don't use a `104`** (0.1 µF): it is 1,000 times bigger and would stop the clock.

## What was probably wrong

A clock wire tells the other chip when to read each bit. On a long jumper wire the voltage can overshoot and bounce at each step ("ringing"), or pick up a pulse from a wire beside it. The chip then counts one step as two, and everything after it is out of place.

- **Amp:** with extra BCLK pulses the sound data makes no sense, so it stays silent.
- **Screen:** its CS pin is tied to GND, so it never gets a fresh start. After one extra pulse, every later byte is shifted, and picture data can be taken for a command such as "reset" or "sleep". The program sets the screen up only at power-on, so it stays white.

A small capacitor at the receiving end slows the steps slightly and absorbs the bounce.

This is worked out from the tests below. The signals were not looked at with an oscilloscope.

## How we found it

**Silent metronome**

1. The amp had 4.9 V, and the speaker crackled at power-on: power and speaker were fine.
2. Touching a voltmeter from GND to BCLK made the clicks appear, exactly on the beat. So the program, the other two signals and the amp all worked.
3. Pressing with something that isn't metal did nothing, so it was not a loose pin. The meter and its leads were adding a little capacitance.
4. A 100 pF capacitor in the same place did the same job for good.

**White screen**

1. In a video, the clicks carried on in perfect time after the screen went white. So the Nano had not crashed or restarted, only the screen had.
2. It also happened with the amp disconnected: not the amp's power pulses.
3. It never happened in the tuner. The metronome redraws the screen on every beat and also runs fast signals on `D3` to `D5`; the quiet tuner does neither. That pointed to the signal wires, not to the 3.3 V supply.
4. A 100 pF capacitor on SCL, the same fix as before, cured it.

## If it comes back

Turn the power off before changing anything.

1. Check that C6 and C7 are marked `101`, have short legs, and sit in the right rows.
2. Use shorter wires for BCLK (`D3`) and SCL (`D13`), and keep the amp's wires away from the screen's.
3. Put a 100 to 330 Ω resistor in series with the clock wire, right at the Nano. It stops the ringing where it starts.
4. Screen still turns white: put a 0.1 µF (`104`) capacitor from the screen's RESET to GND (74LVC245 pin 15 to pin 19), and check the 3.3 V and GND wires.

## On the circuit boards

Both boards have the same two capacitors, C21 at the amp and C22 at the level shifter (U1). Their clock tracks are under 10 cm and surrounded by ground copper, so they may not be needed, but they cost about a cent. Neither board has been built yet.
