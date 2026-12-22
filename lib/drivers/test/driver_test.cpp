// Tests the drivers on your computer, with a pretend chip (fake_chip/) in place of the real registers.
// Run it with ./run_tests.sh, which also builds it with each screen option.
#include <stdlib.h>
#include <string.h>
#include "../src/clock.h"
#include "../src/pins.h"
#include "../src/screen.h"
#include "../src/serial.h"

static int bad;
static void check(bool ok, const char *what) { printf("  %s %s\n", ok ? "PASS" : "FAIL", what); bad += !ok; }

// ---- A pretend screen: turns the commands into a picture, the way the real one does ----
#if defined(SCREEN_GREEN_TAB)
static const int FIRST_X = 1, FIRST_Y = 2;
#else
static const int FIRST_X = 0, FIRST_Y = 0;
#endif
static uint16_t picture[SCREEN_HEIGHT][SCREEN_WIDTH];
static long pixels, outside;
static void look() {
  int x0 = 0, x1 = 0, y0 = 0, y1 = 0;
  for (Step &s : steps) {
    if (s.command == 0x2A) { x0 = s.data[0] << 8 | s.data[1]; x1 = s.data[2] << 8 | s.data[3]; }
    if (s.command == 0x2B) { y0 = s.data[0] << 8 | s.data[1]; y1 = s.data[2] << 8 | s.data[3]; }
    if (s.command != 0x2C) continue;
    int x = x0, y = y0;
    if (s.data.size() != 2u * (x1 - x0 + 1) * (y1 - y0 + 1)) outside++;      // must fill the rectangle exactly
    for (size_t i = 0; i + 1 < s.data.size(); i += 2) {
      int px = x - FIRST_X, py = y - FIRST_Y;
      if (px < 0 || py < 0 || px >= SCREEN_WIDTH || py >= SCREEN_HEIGHT) outside++;
      else picture[py][px] = s.data[i] << 8 | s.data[i + 1];
      pixels++;
      if (++x > x1) { x = x0; y++; }
    }
  }
  steps.clear();
}
static void wipe(uint16_t color) {
  steps.clear(); pixels = outside = 0;
  for (auto &row : picture) for (uint16_t &p : row) p = color;
}
// Is the picture `in` inside this rectangle and `out` everywhere else?
static bool only(int left, int top, int width, int height, uint16_t in, uint16_t out) {
  for (int y = 0; y < SCREEN_HEIGHT; y++) for (int x = 0; x < SCREEN_WIDTH; x++) {
    bool inside = x >= left && x < left + width && y >= top && y < top + height;
    if (picture[y][x] != (inside ? in : out)) return false;
  }
  return !outside;
}
// Does the picture show this letter, 6 x 8, with # for ink? Ink is `ink`; the rest is black.
static bool shows(const char *rows, int left, int top, int size, uint16_t ink) {
  for (int y = 0; y < 8 * size; y++) for (int x = 0; x < 6 * size; x++)
    if (picture[top + y][left + x] != (rows[y / size * 6 + x / size] == '#' ? ink : BLACK)) return false;
  return true;
}
static const char *LETTER_A = "  #   " " # #  " "#   # " "#   # " "##### " "#   # " "#   # " "      ";
static const char *SHARP    = " # #  " " # #  " "##### " " # #  " "##### " " # #  " " # #  " "      ";

// ---- The tests ------------------------------------------------------------
static void testPins() {
  bool ok = true;
  for (int pin = 0; pin < 20; pin++) {
    uint8_t *ports[] = { &PORTD, &PORTB, &PORTC }, *directions[] = { &DDRD, &DDRB, &DDRC }, *ins[] = { &PIND, &PINB, &PINC };
    int group = pin < 8 ? 0 : pin < 14 ? 1 : 2, bit = 1 << (pin - (group == 0 ? 0 : group == 1 ? 8 : 14));
    for (int start : { 0x00, 0xFF }) {                     // the other pins must not change
      for (int g = 0; g < 3; g++) *ports[g] = *directions[g] = *ins[g] = start;
      pinHigh(pin);        ok &= *ports[group] == (start | bit);
      pinLow(pin);         ok &= *ports[group] == (start & ~bit);
      pinOutput(pin);      ok &= *directions[group] == (start | bit);
      pinInputPullup(pin); ok &= *directions[group] == (start & ~bit) && *ports[group] == (start | bit);
      ok &= pinIsHigh(pin) == (start != 0);
      for (int g = 0; g < 3; g++) if (g != group) ok &= *ports[g] == start && *directions[g] == start;
    }
  }
  check(ok, "pins: all 20 change only themselves");
  PORTB = PORTC = PORTD = DDRB = DDRC = DDRD = 0;
}

void TIMER0_COMPA_vect();      // the clock's interrupt
static void testClock() {
  clockStart();
  check(OCR0A == 249 && TCCR0B == 3 && (SREG & 0x80), "clock: 16 MHz / 64 / 250 = 1000 times a second");
  uint32_t t = millis();
  for (int i = 0; i < 70000; i++) TIMER0_COMPA_vect();
  check(millis() - t == 70000, "clock: counts past 65,535");
  SREG = 0; millis();
  check(!(SREG & 0x80), "clock: millis() leaves interrupts off if they were off");
  SREG = 0x80; millis();
  check(SREG & 0x80, "clock: millis() turns interrupts on again if they were on");
}

static void testSerial() {
  serialStart();
  double baud = 16e6 / (8 * (UBRR0 + 1));
  check(baud > 115200 * .975 && baud < 115200 * 1.025, "serial: speed within 2.5% of 115200");
  char text[] = "one ";
  serialPrint(text); serialPrint_P(PSTR("two ")); serialNumber(82.41f, 2); serialLetter(' ');
  serialNumber(-0.14f, 1); serialLetter(' '); serialNumber(240, 0); serialNewLine();
  check(sent == "one two 82.41 -0.1 240\r\n", "serial: text and numbers");
  sent = ""; serialNumber(3e9f, 2);
  check(sent == "too big", "serial: a huge number does not overflow");
  waiting = "gp";
  check(serialRead() == 'g' && serialRead() == 'p' && serialRead() == 0, "serial: reads letters, then 0");
}

static const Step *find(int number) { for (Step &s : steps) if (s.command == number) return &s; return nullptr; }
static void testStart() {
  steps.clear(); waited = 0;
  screenStart();
  check(waited > 1000 && (PORTB & 1) && steps[0].command == 0x01, "screen start: reset is released before the first command");
  check(SPCR == (_BV(SPE) | _BV(MSTR)) && SPSR.set == 1 && (DDRB & 0x2F) == 0x2F && (PORTB & 4), "screen start: SPI on, its pins are outputs");
  // How much data each command takes, from the datasheet
  struct { int command; size_t count; } NEED[] = { {0x01,0}, {0x11,0}, {0xB1,3}, {0xB2,3}, {0xB3,6}, {0xB4,1}, {0xC0,3}, {0xC1,1},
    {0xC2,2}, {0xC3,2}, {0xC4,2}, {0xC5,1}, {0x20,0}, {0x3A,1}, {0xE0,16}, {0xE1,16}, {0x13,0}, {0x29,0}, {0x36,1} };
  bool ok = steps.size() == sizeof NEED / sizeof *NEED;
  for (auto &n : NEED) ok &= find(n.command) && find(n.command)->data.size() == n.count;
  check(ok, "screen start: every command once, with the right amount of data");
  check(find(0x01)->waitAfter >= 120 && find(0x11)->waitAfter >= 120, "screen start: waits 120 ms or more after reset and wake-up");
  int want = 0xA0;
#ifdef SCREEN_UPSIDE_DOWN
  want = 0x60;
#endif
#if defined(SCREEN_GREEN_TAB) || defined(SCREEN_SWAP_RED_BLUE)
  want |= 8;
#endif
  check(find(0x3A)->data[0] == 5 && find(0x36)->data[0] == want, "screen start: 16-bit color, right way up");
}

static void testFill() {
  wipe(BLACK); screenClear(WHITE); look();
  check(only(0, 0, 160, 128, WHITE, BLACK) && pixels == 160 * 128, "fill: the whole screen");
  wipe(BLACK); screenFill(10, 20, 30, 5, 0x1234); look();
  check(only(10, 20, 30, 5, 0x1234, BLACK), "fill: a rectangle, and nothing around it");
  wipe(BLACK); screenFill(159, 127, 1, 1, WHITE); look();
  check(only(159, 127, 1, 1, WHITE, BLACK), "fill: one pixel in the last corner");
  wipe(BLACK); screenFill(-5, -5, 10, 10, WHITE); look();
  check(only(0, 0, 5, 5, WHITE, BLACK), "fill: cut off at the top left");
  wipe(BLACK); screenFill(155, 120, 50, 50, WHITE); look();
  check(only(155, 120, 5, 8, WHITE, BLACK), "fill: cut off at the bottom right");
  wipe(BLACK);
  screenFill(160, 0, 5, 5, WHITE); screenFill(0, 128, 5, 5, WHITE); screenFill(-9, 0, 9, 5, WHITE);
  screenFill(5, 5, 0, 5, WHITE); screenFill(5, 5, 5, -1, WHITE);
  check(steps.empty(), "fill: outside the screen or empty sends nothing");
  check(COLOR(255, 0, 0) == 0xF800 && COLOR(0, 255, 0) == 0x07E0 && COLOR(0, 0, 255) == 0x001F && COLOR(255, 255, 255) == WHITE, "colors: red, green, blue, white");
}

// The worked example in docs/st7735.md, byte by byte.
static void testExample() {
  wipe(BLACK); screenFill(10, 20, 3, 2, COLOR(255, 0, 0));
  uint8_t x = 10 + FIRST_X, y = 20 + FIRST_Y;
  std::vector<uint8_t> columns = { 0, x, 0, (uint8_t)(x + 2) }, rows = { 0, y, 0, (uint8_t)(y + 1) },
    red = { 0xF8, 0, 0xF8, 0, 0xF8, 0, 0xF8, 0, 0xF8, 0, 0xF8, 0 };
  check(steps.size() == 3 && steps[0].command == 0x2A && steps[0].data == columns && steps[1].command == 0x2B
        && steps[1].data == rows && steps[2].command == 0x2C && steps[2].data == red, "fill: the bytes of the example in docs/st7735.md");
}

static void testText() {
  wipe(0x5555); screenAt(10, 20, 1, WHITE); screenPrint_P(PSTR("A#")); look();
  check(shows(LETTER_A, 10, 20, 1, WHITE) && shows(SHARP, 16, 20, 1, WHITE) && pixels == 96, "text: A# at size 1");
  bool ok = true;
  for (int size = 1; size <= 16; size++) {
    wipe(0x5555); screenAt(3, 0, size, 0x07E0); screenLetter('A'); look();
    ok &= shows(LETTER_A, 3, 0, size, 0x07E0) && pixels == 48 * size * size && !outside;
  }
  check(ok, "text: A at every size from 1 to 16");
  wipe(0x5555); screenAt(10, 20, 2, WHITE); screenPrint_P(PSTR("8")); screenAt(10, 20, 2, WHITE); screenPrint_P(PSTR(" ")); look();
  check(only(10, 20, 12, 16, BLACK, 0x5555), "text: a space wipes out the old letter");
  char memory[] = "Hz 1"; static uint16_t first[SCREEN_HEIGHT][SCREEN_WIDTH];
  wipe(BLACK); screenAt(0, 0, 2, WHITE); screenPrint(memory); look(); memcpy(first, picture, sizeof first);
  wipe(BLACK); screenAt(0, 0, 2, WHITE); screenPrint_P(PSTR("Hz 1")); look();
  check(!memcmp(first, picture, sizeof first), "text: the same from memory and from program space");
  wipe(BLACK); screenAt(148, 0, 1, WHITE); screenPrint_P(PSTR("AAA")); look();
  check(pixels == 2 * 48 && !outside, "text: the letter that does not fit is left out");
  wipe(BLACK); screenAt(-1, 0, 1, WHITE); screenLetter('A'); screenAt(0, 121, 1, WHITE); screenLetter('A');
  check(steps.empty(), "text: nothing is drawn past the left or bottom edge");
  ok = true;
  for (int c = 0; c < 256; c++) { wipe(BLACK); screenAt(0, 0, 1, WHITE); screenLetter(c); look(); ok &= pixels == 48 && !outside; }
  check(ok, "text: any letter code is safe");
}

int main() {
  testPins(); testClock(); testSerial(); testStart(); testFill(); testExample(); testText();
  printf("%s\n", bad ? "FAILED" : "ALL PASSED");
  return bad ? 1 : 0;
}
