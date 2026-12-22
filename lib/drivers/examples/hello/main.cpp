// The smallest program that uses every driver. Try it first on a new screen or board:
//     pio run -e hello -t upload        (Uno; it replaces the tuner until you upload that again)
// It should show "Hello" and three blocks, red, green and blue from left to right, with a white
// frame that touches all four edges. The number counts seconds. D2 to GND changes "open" to "low".
#include "clock.h"
#include "pins.h"
#include "screen.h"
#include "serial.h"
#include <stdlib.h>

int main() {
  clockStart();
  serialStart();
  pinInputPullup(2);
  screenStart();

  screenClear(WHITE);
  screenFill(1, 1, SCREEN_WIDTH - 2, SCREEN_HEIGHT - 2, BLACK);
  screenAt(20, 12, 4, WHITE);
  screenPrint_P(PSTR("Hello"));
  screenFill(20, 56, 36, 20, COLOR(255, 0, 0));
  screenFill(62, 56, 36, 20, COLOR(0, 255, 0));
  screenFill(104, 56, 36, 20, COLOR(0, 0, 255));
  serialPrint_P(PSTR("Hello"));
  serialNewLine();

  uint32_t next = millis();
  uint16_t seconds = 0;
  for (;;) {
    char c = serialRead();
    if (c) { serialPrint_P(PSTR("You sent ")); serialLetter(c); serialNewLine(); }
    if ((int32_t)(millis() - next) < 0) continue;     // not yet time
    next += 1000;
    char text[8];
    screenAt(20, 90, 2, WHITE);
    screenPrint(utoa(seconds, text, 10));
    screenAt(104, 94, 1, WHITE);
    screenPrint_P(pinIsHigh(2) ? PSTR("open") : PSTR("low "));
    serialNumber(seconds, 0); serialPrint_P(PSTR(" s")); serialNewLine();
    seconds++;
  }
}
