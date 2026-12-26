# Drivers

Four small drivers for the ATmega328P (Arduino Uno or Nano, or the bare chip at 16 MHz). They need no Arduino framework and no other library. Each one is short enough to read in a few minutes, and the comments explain what every register does.

| File | What it does | Uses |
|---|---|---|
| [`pins.h`](src/pins.h) | Switches pins on and off, and reads them, by their Uno and Nano numbers | Nothing else |
| [`clock.h`](src/clock.h), [`clock.cpp`](src/clock.cpp) | Counts milliseconds, and waits | Timer0 |
| [`serial.h`](src/serial.h), [`serial.cpp`](src/serial.cpp) | Text to and from the computer over USB | D0, D1 |
| [`screen.h`](src/screen.h), [`screen.cpp`](src/screen.cpp) | Rectangles and text on a 1.8" ST7735 screen | D8, D9, D10, D11, D13 |

Read them in that order. `font.h` holds the letter shapes.

**Datasheets:** the registers are described in the [ATmega328P datasheet](../../datasheets/atmega328p.pdf): pins in chapter 14, Timer0 in 15, SPI in 19 and the serial port in 20. The screen's commands are in chapter 10 of the [ST7735R datasheet](../../datasheets/st7735r.pdf).

## Example

```cpp
#include "clock.h"
#include "screen.h"

int main() {
  clockStart();
  screenStart();
  screenClear(BLACK);
  screenAt(20, 12, 4, WHITE);           // left, top, size, color
  screenPrint_P(PSTR("Hello"));
  screenFill(20, 56, 36, 20, COLOR(255, 0, 0));   // left, top, width, height, color
  for (;;) {}
}
```

[`examples/hello`](examples/hello/main.cpp) uses all four drivers. Try it first on a new screen: `pio run -e hello -t upload`. With more than one USB serial device plugged in, add `--upload-port` and the [Uno's port](../../README.md#build-and-upload).

`PSTR("...")` keeps fixed text in the chip's 32 KB of program space instead of its 2 KB of memory. Functions ending in `_P` read from there.

## How a picture gets on the screen

1. The program says which rectangle it will fill: the `COLUMNS` and `ROWS` commands.
2. It sends `PIXELS`, then a 2-byte color for each pixel, left to right and top to bottom.

A letter is the same thing: a rectangle of 6 × 8 pixels, some in the text color and some black. At size 2, each pixel is sent twice across and each row twice down.

`D9` tells the screen what each byte is: low for a command, high for data. The start-up settings are the ones Adafruit's library sends.

**[How the ST7735 works, and how the driver talks to it](docs/st7735.md)** has the whole story: the wires, the timing, sequence diagrams, and every command.

## Limits

- The picture is always sideways, 160 × 128.
- Text has a black background. A letter that does not fit on the screen is left out.
- Sending text makes the program wait, 87 µs a letter. Only 2 received letters are kept until `serialRead()`.

## Tests

```sh
lib/drivers/test/run_tests.sh
```

| | On your computer | On a simulated chip |
|---|---|---|
| File | [`driver_test.cpp`](test/driver_test.cpp) | [`chip_test.c`](test/chip_test.c) |
| How | The registers are replaced by [pretend ones](test/fake_chip) that write down what is sent | The compiled example runs in simavr |
| Checks | Every pin, the clock, serial text, the start-up commands, rectangles cut off at each edge, and letters pixel by pixel at 16 sizes. Repeated for each screen option | Real times: the reset pulse, the waits, one second of `millis()`. Also serial speed, screen contents, `D2`, and a letter sent both ways |

They cannot check a real screen, its wiring or its colors.

## License

The letter shapes come from Adafruit's GFX library. [`LICENSE-ADAFRUIT.txt`](LICENSE-ADAFRUIT.txt) must go along with the code, and with products that use it.
