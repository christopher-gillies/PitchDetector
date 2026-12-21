// PitchDetector: chromatic tuner for guitar and piano on an Uno or Nano (ATmega328P).
// Audio in: A0 (mic amp through the two-stage RC filter). LEDs: WS2812 data on D6.
// Mode: D2 open = piano (all notes), D2 wired to GND = guitar (nearest of 6 strings).
// Serial (115200): send 'g' for guitar, 'p' for piano, 'a' to follow the D2 pin again.
#include <Arduino.h>
#include <Adafruit_NeoPixel.h>
#include "pitch.h"

#define LED_PIN 6
#ifndef LED_COUNT
#define LED_COUNT 12            // 12+: one LED per note. Fewer: a flat/sharp meter.
#endif
#define MODE_PIN 2
#define IN_TUNE_CENTS 5.0f
#define HOLD_MS 1500            // keep showing a note this long after it fades

static Adafruit_NeoPixel strip(LED_COUNT, LED_PIN, NEO_GRB + NEO_KHZ800);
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

// ---- Display -------------------------------------------------------------
// blue = flat (tighten), green = in tune, red = sharp (loosen)
static void show(const Note &n) {
  strip.clear();
  if (n.key) {
    float off = fabsf(n.cents);
    uint32_t c = off <= IN_TUNE_CENTS ? strip.Color(0, 255, 0)
               : n.cents < 0 ? strip.Color(0, 0, 255) : strip.Color(255, 0, 0);
#if LED_COUNT >= 12
    int8_t led = noteLed(n.key), side = n.cents < 0 ? -1 : 1;   // LED 0 = A ... 11 = G#
    uint8_t extra = off <= IN_TUNE_CENTS ? 0 : off <= 20 ? 1 : 2;
    for (uint8_t i = 0; i <= extra; i++) {
      int8_t p = led + side * i;
      if (p >= 0 && p < 12) strip.setPixelColor(p, i ? (c >> 2) & 0x3F3F3F : c);
    }
#else
    int8_t mid = LED_COUNT / 2;
    int8_t p = off <= IN_TUNE_CENTS ? mid : mid + (int8_t)lroundf(constrain(n.cents, -50, 50) / 50 * mid);
    if (off > IN_TUNE_CENTS && p == mid) p += n.cents < 0 ? -1 : 1;
    strip.setPixelColor(constrain(p, 0, LED_COUNT - 1), c);
#endif
  }
  strip.show();
}

static const char NAMES[12][3] PROGMEM = { "A","A#","B","C","C#","D","D#","E","F","F#","G","G#" };

static void report(const Note &n, float hz) {
  Serial.print((const __FlashStringHelper *)NAMES[noteLed(n.key)]);
  Serial.print((n.key + 8) / 12);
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
  strip.begin();
  strip.setBrightness(20);
  strip.show();
  Serial.println(F("Tuner ready"));
}

void loop() {
  static uint32_t lastHeard = 0;
  static bool lit = false;
  bool quiet;
  float hz = listen(quiet);
  Note n = noteFor(hz, guitarMode());
  if (n.key) {
    lastHeard = millis();
    lit = true;
    show(n);
    report(n, hz);
  } else if (lit && millis() - lastHeard > HOLD_MS) {
    lit = false;
    show(n);                    // clears the strip
  }
}
