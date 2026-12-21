// PitchDetector: chromatic tuner for guitar and piano on an Uno or Nano (ATmega328P).
// Audio in: A0 (mic amp through the two-stage RC filter).
// Display: 1.8" 128x160 ST7735 SPI screen (KMR-1.8). It needs 3.3 V signals: use a 74LVC245 in between.
// Mode: D2 open = piano (all notes), D2 wired to GND = guitar (nearest of 6 strings).
// Serial (115200): send 'g' for guitar, 'p' for piano, 'a' to follow the D2 pin again.
#include <Arduino.h>
#include <Adafruit_ST7735.h>
#include "pitch.h"

#define TFT_DC 9                // screen pin A0
#define TFT_RST 8               // screen pin RESET
#define TFT_CS -1               // screen pin CS goes to GND. SDA is D11, SCL is D13. Leave D10 unused.
#ifndef TFT_TAB
#define TFT_TAB INITR_BLACKTAB  // stray pixels at the edges? try INITR_GREENTAB
#endif
#ifndef TFT_ROTATION
#define TFT_ROTATION 1          // 3 turns the picture upside down
#endif
#define MODE_PIN 2
#define IN_TUNE_CENTS 5.0f
#define HOLD_MS 1500            // after this long without a note, gray out the last one

static Adafruit_ST7735 tft(TFT_CS, TFT_DC, TFT_RST);
static Tracker tracker;

// ---- Audio capture: fill one buffer, stop, then do the math -------------
static int8_t buffer[BUFFER_SIZE];
static volatile uint16_t count;
static volatile bool full;
static volatile int16_t lowest, highest;
static volatile int32_t total;
static int16_t baseline = 512;  // resting level, re-measured every frame
static uint8_t shift = 2;       // scales the 10-bit reading into 8 bits; small = more gain

ISR(TIMER1_COMPA_vect) { ADCSRA |= _BV(ADSC); }   // start one reading

ISR(ADC_vect) {
  int16_t raw = ADC;
  if (full) return;
  if (raw < lowest) lowest = raw;
  if (raw > highest) highest = raw;
  total += raw;
  int16_t v = (raw - baseline) >> shift;
  buffer[count] = v > 127 ? 127 : v < -127 ? -127 : v;
  if (++count >= BUFFER_SIZE) { full = true; TIMSK1 = 0; }
}

static void capture(uint8_t range) {
  Serial.flush();               // no serial interrupts while sampling
  uint16_t ticks = RANGES[range].ticks;
  // ADC clock divider. 13 ADC clocks PLUS about 150 cycles of interrupt code must fit
  // inside one sample period, or samples are silently dropped and notes read sharp.
  uint8_t div = ticks > 1900 ? 7 : 5;   // 128 or 32
  count = 0; full = false; lowest = 1023; highest = 0; total = 0;
  TCCR1A = 0; TCCR1B = 0; TCNT1 = 0;
  OCR1A = ticks - 1;
  TIFR1 = _BV(OCF1A); TIMSK1 = _BV(OCIE1A);
  ADMUX = _BV(REFS0);           // 5 V reference, input A0
  ADCSRA = _BV(ADEN) | _BV(ADIF) | _BV(ADIE) | div;
  TCCR1B = _BV(WGM12) | _BV(CS10);                         // go
  while (!full) {}
  TCCR1B = 0;
}

// Returns a trusted pitch in Hz, or 0. Sets quiet when there is no sound.
static float listen(bool &quiet) {
  capture(tracker.range);
  baseline = total / BUFFER_SIZE;
  int16_t peak = max(highest - baseline, baseline - lowest);
  uint8_t next = peak > 250 ? 3 : peak > 125 ? 2 : peak > 62 ? 1 : 0;
  bool clipped = next > shift;
  shift = next;
  quiet = peak < QUIET_PEAK / 2;
  if (quiet) { tracker.reset(); return 0; }
  if (clipped) return 0;        // too loud for the old gain: take another frame
  return tracker.update(detectPitch(buffer, rangeRate(tracker.range)));
}

static const char NAMES[12][3] PROGMEM = { "A","A#","B","C","C#","D","D#","E","F","F#","G","G#" };
static uint8_t octave(int16_t key) { return (key + 8) / 12; }

// ---- Display (160 x 128) ---------------------------------------------------
// Only what changed is redrawn. Never call these while capture() is running.
#define BLACK 0x0000
#define WHITE 0xFFFF
#define GRAY 0x7BEF
#define GREEN 0x07E0
#define RED 0xF9E7              // sharp
#define BLUE 0x4DFF             // flat
#define METER_Y 74
#define METER_X(c) (80 + (int16_t)lroundf((c) * 1.4f))   // -50..50 cents -> 10..150

static void at(int16_t x, int16_t y, uint8_t size, uint16_t color) {
  tft.setCursor(x, y); tft.setTextSize(size); tft.setTextColor(color, BLACK);
}
static void printName(int16_t key) {
  tft.print((const __FlashStringHelper *)NAMES[noteLed(key)]);
  tft.print(octave(key));
}
static void printNumber(float v, uint8_t width, uint8_t decimals) {   // right-aligned
  char b[12];
  tft.print(dtostrf(v, width, decimals, b));
}

static void drawBackground() {
  tft.fillScreen(BLACK);
  at(118, 2, 1, GRAY); tft.print(F("A4=")); tft.print((int)A4_HZ);
  at(144, 34, 1, GRAY); tft.print(F("Hz"));
  at(120, 57, 1, GRAY); tft.print(F("cents"));
  for (int8_t c = -50; c <= 50; c += 10)
    tft.drawFastVLine(METER_X(c), METER_Y + 16, c % 50 ? 4 : 7, GRAY);
  tft.fillRect(METER_X(-IN_TUNE_CENTS), METER_Y + 16, METER_X(IN_TUNE_CENTS) - METER_X(-IN_TUNE_CENTS) + 1, 3, GREEN);
}

static void drawNote(int16_t key, uint16_t color) {
  char sharp = pgm_read_byte(&NAMES[noteLed(key)][1]);
  at(6, 16, 6, color); tft.print((char)pgm_read_byte(&NAMES[noteLed(key)][0]));
  at(44, 14, 3, color); tft.print(sharp ? sharp : ' ');
  at(44, 40, 3, color); tft.print(octave(key));
}

static int16_t needleX = 80;
static void drawNeedle(int16_t x, uint16_t color) {
  if (needleX != x) tft.fillRect(needleX - 2, METER_Y, 5, 14, BLACK);
  tft.fillRect(x - 2, METER_Y, 5, 14, color);
  needleX = x;
}

static void drawStatus(const __FlashStringHelper *text, uint16_t color) {   // 9 characters
  at(26, 101, 2, color); tft.print(text);
}

// Bottom line. Guitar: the six strings, current one lit. Piano: which key.
static void drawFooter(int16_t key, bool guitar) {
  if (guitar) {
    for (uint8_t i = 0; i < 6; i++) {
      at(11 + i * 25, 119, 1, GUITAR_KEYS[i] == key ? WHITE : GRAY);
      printName(GUITAR_KEYS[i]);
    }
  } else if (key) {
    at(44, 119, 1, GRAY); tft.print(F("Key "));
    printNumber(key, 2, 0); tft.print(F(" of 88"));
  }
}

static int16_t shownKey = 0;    // note on the screen, 0 = none yet
static uint16_t shownColor = 0;

static void showMode(bool guitar) {
  shownKey = 0; shownColor = 0;
  at(4, 2, 1, WHITE); tft.print(guitar ? F("GUITAR") : F("PIANO "));
  tft.fillRect(0, 12, 116, 54, BLACK);        // old note and numbers
  tft.fillRect(116, 44, 44, 10, BLACK); tft.fillRect(0, METER_Y, 160, 14, BLACK);
  tft.fillRect(116, 14, 44, 18, BLACK);
  tft.fillRect(0, 119, 160, 8, BLACK);
  drawFooter(0, guitar);
  drawStatus(F("PLAY NOTE"), GRAY);
}

// blue = flat (tighten), green = in tune, red = sharp (loosen)
static void show(const Note &n, float hz, bool guitar) {
  bool ok = fabsf(n.cents) <= IN_TUNE_CENTS;
  uint16_t color = ok ? GREEN : n.cents < 0 ? BLUE : RED;
  if (n.key != shownKey || color != shownColor) {
    drawNote(n.key, color);
    drawStatus(ok ? F(" IN TUNE ") : n.cents < 0 ? F(" TUNE UP ") : F("TUNE DOWN"), color);
  }
  if (n.key != shownKey) {
    at(70, 34, 1, GRAY); tft.print(F("goal"));
    printNumber(A4_HZ * powf(2.0f, (n.key - 49) / 12.0f), 8, 2);
    drawFooter(n.key, guitar);
  }
  at(70, 14, 2, WHITE); printNumber(hz, 7, 2);
  int16_t whole = lroundf(n.cents);
  at(70, 50, 2, color); tft.print(whole < 0 ? '-' : '+'); tft.print(abs(whole));
  for (int16_t v = abs(whole); v < 100; v = v ? v * 10 : 10) tft.print(' ');   // pad to 3 digits
  drawNeedle(METER_X(constrain(n.cents, -50.0f, 50.0f)), color);
  shownKey = n.key; shownColor = color;
}

static void showFaded() {       // the note stopped: keep it readable, in gray
  drawNote(shownKey, GRAY);
  drawNeedle(needleX, GRAY);
  drawStatus(F("PLAY NOTE"), GRAY);
  shownColor = GRAY;
}

static void report(const Note &n, float hz) {
  Serial.print((const __FlashStringHelper *)NAMES[noteLed(n.key)]);
  Serial.print(octave(n.key));
  Serial.print(F("  ")); Serial.print(hz, 2);
  Serial.print(F(" Hz  ")); if (n.cents >= 0) Serial.print('+');
  Serial.print(n.cents, 1); Serial.println(F(" cents"));
}

static char forced = 'a';
static bool guitarMode() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == 'g' || ch == 'p' || ch == 'a') forced = ch;
  }
  return forced == 'g' || (forced == 'a' && digitalRead(MODE_PIN) == LOW);
}

void setup() {
  Serial.begin(115200);
  pinMode(MODE_PIN, INPUT_PULLUP);
  tft.initR(TFT_TAB);
  tft.setRotation(TFT_ROTATION);
  tft.setTextWrap(false);
  drawBackground();
  Serial.println(F("Tuner ready"));
}

void loop() {
  static uint32_t lastHeard = 0;
  static int8_t shownMode = -1;
  bool quiet;
  bool guitar = guitarMode();
  if (guitar != shownMode) { shownMode = guitar; showMode(guitar); }
  float hz = listen(quiet);
  Note n = noteFor(hz, guitar);
  if (n.key) {
    lastHeard = millis();
    show(n, hz, guitar);
    report(n, hz);
  } else if (shownKey && shownColor != GRAY && millis() - lastHeard > HOLD_MS) {
    showFaded();
  }
}
