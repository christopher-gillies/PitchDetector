// How the screen works: it has its own memory for the picture. We send bytes over two wires: SDA carries
// the bits and SCL says when to read each one (this is called SPI, and the chip does it by itself).
// A third wire, A0, tells the screen what a byte is: low = a command, high = data for that command.
//
// To draw, send three commands:
//   COLUMNS  first and last column of a rectangle
//   ROWS     first and last row
//   PIXELS   then a color for every pixel, left to right and top to bottom
// Everything here, letters too, is drawn that way.
//
// docs/st7735.md explains the wires, every command and the start-up, with diagrams.
#include "screen.h"
#include "font.h"
#include "pins.h"
#include "clock.h"

// Command numbers, from the ST7735 datasheet
#define SOFT_RESET   0x01
#define WAKE_UP      0x11
#define NORMAL_MODE  0x13
#define INVERT_OFF   0x20
#define DISPLAY_ON   0x29
#define COLUMNS      0x2A
#define ROWS         0x2B
#define PIXELS       0x2C
#define DIRECTION    0x36
#define COLOR_FORMAT 0x3A

// The screen's memory is a little larger than the glass. On "green tab" screens the glass does not
// start at 0,0 of the memory.
#ifdef SCREEN_GREEN_TAB
#define FIRST_COLUMN 1
#define FIRST_ROW 2
#else
#define FIRST_COLUMN 0
#define FIRST_ROW 0
#endif

// ---- Sending bytes ---------------------------------------------------------
static void send(uint8_t byte) {
  SPDR = byte;                          // the chip now sends the 8 bits by itself, in 1 us
  while (!(SPSR & _BV(SPIF))) {}        // wait until they are out
}

// A command and its data, for example  command(COLUMNS, 0, 10, 0, 20);
static void command(uint8_t number) {
  pinLow(SCREEN_A0);
  send(number);
  pinHigh(SCREEN_A0);                   // whatever follows is data
}
template <typename... More> static void command(uint8_t number, More... data) {
  command(number);
  uint8_t inOrder[] = { (send(data), (uint8_t)0)... };    // calls send() once for each value
  (void)inOrder;
}

// Tells the screen which rectangle the next pixels fill. It must be inside the screen.
static void startPixels(uint8_t left, uint8_t top, uint8_t width, uint8_t height) {
  left += FIRST_COLUMN; top += FIRST_ROW;
  command(COLUMNS, 0, left, 0, left + width - 1);
  command(ROWS, 0, top, 0, top + height - 1);
  command(PIXELS);
}

static void sendPixels(uint16_t count, uint16_t color) {
  uint8_t high = color >> 8, low = color;
  while (count--) { send(high); send(low); }
}

// ---- Starting --------------------------------------------------------------
void screenStart() {
  pinOutput(SCREEN_A0); pinOutput(SCREEN_RESET);
  pinOutput(11); pinOutput(13);         // SDA and SCL
  pinHigh(10); pinOutput(10);           // SPI stops working if D10 is an input and goes low
  SPCR = _BV(SPE) | _BV(MSTR);          // SPI on, and we are in charge of the clock
  SPSR = _BV(SPI2X);                    // full speed: 8 million bits a second

  pinHigh(SCREEN_RESET); waitMs(100);
  pinLow(SCREEN_RESET);  waitMs(100);
  pinHigh(SCREEN_RESET); waitMs(200);
  command(SOFT_RESET);   waitMs(150);
  command(WAKE_UP);      waitMs(500);

  // Voltages and timing for this kind of glass. The values and waits are the ones Adafruit's
  // library uses; the datasheet explains each number.
  command(0xB1, 0x01, 0x2C, 0x2D);                      // picture rate: normal,
  command(0xB2, 0x01, 0x2C, 0x2D);                      //   idle,
  command(0xB3, 0x01, 0x2C, 0x2D, 0x01, 0x2C, 0x2D);    //   and partial mode
  command(0xB4, 0x07);                                  // reverse the glass voltage line by line
  command(0xC0, 0xA2, 0x02, 0x84);                      // power
  command(0xC1, 0xC5);
  command(0xC2, 0x0A, 0x00);
  command(0xC3, 0x8A, 0x2A);
  command(0xC4, 0x8A, 0xEE);
  command(0xC5, 0x0E);
  command(INVERT_OFF);
  command(COLOR_FORMAT, 0x05);                          // 16 bits per pixel
  command(0xE0, 0x02, 0x1C, 0x07, 0x12, 0x37, 0x32, 0x29, 0x2D,    // brightness curves
                0x29, 0x25, 0x2B, 0x39, 0x00, 0x01, 0x03, 0x10);
  command(0xE1, 0x03, 0x1D, 0x07, 0x06, 0x2E, 0x2C, 0x29, 0x2D,
                0x2E, 0x2E, 0x37, 0x3F, 0x00, 0x00, 0x02, 0x10);
  command(NORMAL_MODE);  waitMs(10);
  command(DISPLAY_ON);   waitMs(100);

  // Which way up. Bit 5 lays the picture on its side; bits 7 and 6 flip it; bit 3 swaps red and blue.
#ifdef SCREEN_UPSIDE_DOWN
  uint8_t direction = 0x60;
#else
  uint8_t direction = 0xA0;
#endif
#if defined(SCREEN_GREEN_TAB) || defined(SCREEN_SWAP_RED_BLUE)
  direction |= 0x08;
#endif
  command(DIRECTION, direction);
}

// ---- Rectangles ------------------------------------------------------------
void screenFill(int16_t left, int16_t top, int16_t width, int16_t height, uint16_t color) {
  // Cut off whatever is outside the screen.
  int16_t right = left + width, bottom = top + height;      // one past the last pixel
  if (left < 0) left = 0;
  if (top < 0) top = 0;
  if (right > SCREEN_WIDTH) right = SCREEN_WIDTH;
  if (bottom > SCREEN_HEIGHT) bottom = SCREEN_HEIGHT;
  if (left >= right || top >= bottom) return;               // nothing left to draw
  startPixels(left, top, right - left, bottom - top);
  sendPixels((right - left) * (bottom - top), color);       // at most 20,480
}

void screenClear(uint16_t color) { screenFill(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, color); }

// ---- Text ------------------------------------------------------------------
static int16_t textLeft, textTop;
static uint8_t textSize = 1;
static uint16_t textColor = WHITE;

void screenAt(int16_t left, int16_t top, uint8_t size, uint16_t color) {
  textLeft = left; textTop = top; textSize = size; textColor = color;
}

// Draws one letter and moves on to the next place.
void screenLetter(char c) {
  int16_t left = textLeft, width = 6 * textSize, height = 8 * textSize;
  textLeft += width;
  if (c < ' ' || c > '~') c = '?';
  if (left < 0 || textTop < 0 || left + width > SCREEN_WIDTH || textTop + height > SCREEN_HEIGHT) return;

  uint8_t columns[6];                                       // the letter's 5 columns and an empty one
  for (uint8_t i = 0; i < 5; i++) columns[i] = pgm_read_byte(&FONT[c - ' '][i]);
  columns[5] = 0;

  startPixels(left, textTop, width, height);
  for (uint8_t row = 0; row < 8; row++)
    for (uint8_t again = 0; again < textSize; again++)      // size 3 draws every row 3 times...
      for (uint8_t i = 0; i < 6; i++)
        sendPixels(textSize, columns[i] >> row & 1 ? textColor : BLACK);    // ...and every pixel 3 wide
}

void screenPrint(const char *text) {
  while (*text) screenLetter(*text++);
}

void screenPrint_P(const char *text) {                      // the same, but the text is in program space
  while (char c = pgm_read_byte(text++)) screenLetter(c);
}
