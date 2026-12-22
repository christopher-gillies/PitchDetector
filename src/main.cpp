// PitchDetector: chromatic tuner and metronome for guitar and piano on an Uno or Nano (ATmega328P).
// Audio in: A0 (mic amp through the two-stage RC filter).
// Display: 1.8" 128x160 ST7735 SPI screen (KMR-1.8). It needs 3.3 V signals: use a 74LVC245 in between.
// Metronome: knob on A1 (fully left = tuner), clicks through a MAX98357A I2S amp on D3, D4, D5.
// Mode: D2 open = piano (all notes), D2 wired to GND = guitar (nearest of 6 strings).
//       Or a push button from D2 to GND: each press changes between the two.
// Serial (115200): send 'g' for guitar, 'p' for piano, 'a' to follow the D2 pin again.
//
// How it runs: loop() reads the knob, then does one pass of the metronome or one pass of the tuner.
//   Tuner pass:     capture() -> detectPitch() -> Tracker -> noteFor() -> show()
//   Metronome pass: if the beat is due, click() and move the block; else update the speed shown
// The pitch math is in pitch.h, so it can also be tested on a desktop computer.
//
// Shared hardware (only one mode runs at a time):
//   Timer0  Arduino's millis()
//   Timer1  tuner: starts each audio sample. Metronome: the beat clock
//   Timer2  metronome: the amp's bit clock on D3
//   ADC     tuner: microphone on A0, by interrupt. Knob on A1, read between passes
//   SPI     the screen, on D11 and D13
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
// volatile: the interrupt routines change these while the main code watches them.
static volatile uint16_t count;
static volatile bool full;
static volatile int16_t lowest, highest;
static volatile int32_t total;
static int16_t baseline = 512;  // resting level, re-measured every frame
static uint8_t shift = 2;       // scales the 10-bit reading into 8 bits; small = more gain

// Timer1 fires at the sample rate and starts a reading. ADC_vect runs when the reading is ready.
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

// Records BUFFER_SIZE samples at the chosen range's rate and waits until they are all in.
// Nothing else happens meanwhile: the chip has no time to spare, and too little memory for
// a second buffer.
static void capture(uint8_t range) {
  Serial.flush();               // no serial interrupts while sampling
  uint16_t ticks = RANGES[range].ticks;
  // ADC clock divider. 13 ADC clocks PLUS about 150 cycles of interrupt code must fit
  // inside one sample period, or samples are silently dropped and notes read sharp.
  uint8_t div = ticks > 1900 ? 7 : 5;   // 128 or 32
  count = 0; full = false; lowest = 1023; highest = 0; total = 0;
  TCCR1A = 0; TCCR1B = 0; TCNT1 = 0;                       // stop and clear the timer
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
  // Automatic volume: pick how far to scale the next frame down so it just fits in 8 bits.
  uint8_t next = peak > 250 ? 3 : peak > 125 ? 2 : peak > 62 ? 1 : 0;
  bool clipped = next > shift;
  shift = next;
  quiet = peak < QUIET_PEAK / 2;
  if (quiet) { tracker.reset(); return 0; }
  if (clipped) return 0;        // too loud for the old gain: take another frame
  return tracker.update(detectPitch(buffer, rangeRate(tracker.range)));
}

// ---- Metronome knob and clock ---------------------------------------------
// Knob: left leg 5 V, middle A1, right leg GND. The pull-up means no knob = tuner.
#define KNOB_PIN A1
#define MIN_BPM 40
#define MAX_BPM 240
#define STEP_BPM 5

static int16_t readKnob() {     // 0..1023, average of 8. Not while capture() is running
  ADCSRA = _BV(ADEN) | _BV(ADIF) | 7;       // no interrupt
  ADMUX = _BV(REFS0) | (KNOB_PIN - A0);
  int16_t sum = 0;
  for (uint8_t i = 0; i < 9; i++) {
    ADCSRA |= _BV(ADSC);
    while (ADCSRA & _BV(ADSC)) {}
    if (i) sum += ADC;          // the first reading after switching inputs is unreliable
  }
  return sum / 8;
}

// Returns the speed in beats per minute, or 0 for the tuner.
// The knob must move a little past a step's edge to change it, so the speed never flickers.
static uint8_t knobTempo() {
  const uint8_t STEPS = (MAX_BPM - MIN_BPM) / STEP_BPM + 1, WIDTH = 960 / STEPS, SLACK = 6;
  static bool on = false;
  static int16_t step = -1;
  int16_t raw = readKnob();     // 1023 = fully left, 0 = fully right
  if (raw > 1000) on = false; else if (raw < 980) on = true;
  if (!on) { step = -1; return 0; }
  int16_t turned = max(970 - raw, 0);   // how far right of the starting point
  if (step < 0 || turned < step * WIDTH - SLACK || turned >= (step + 1) * WIDTH + SLACK)
    step = min(turned / WIDTH, STEPS - 1);
  return MIN_BPM + step * STEP_BPM;
}

// Timer1 counts 64 us steps. It keeps time even while click() has interrupts off.
#define TICKS_PER_MINUTE 937500UL
static void startBeatClock() { TIMSK1 = 0; TCCR1A = 0; TCCR1B = _BV(CS12) | _BV(CS10); }

// ---- Click sound: I2S to the MAX98357A ---------------------------------------
// The chip has no I2S hardware. Timer2 makes a steady bit clock on D3 (the amp needs under
// 12 ns of jitter); the loop only has to change the data in the half clock while it is low.
// 16 MHz / 62 = 258 kHz bit clock, / 32 bits = 8065 samples per second (amp accepts 7.6-8.4 kHz).
#define I2S_BCLK 3              // must be D3 (OC2B)
#define I2S_LRC 4
#define I2S_DIN 5
#ifndef CLICK_VOLUME
#define CLICK_VOLUME 64         // 0..255. High values can overload a USB port
#endif
#define WAKE_FRAMES 80          // the amp needs up to 7.5 ms to wake
#define CLICK_FRAMES 240        // 30 ms, fading out

// Sends one click. I2S is a stream of 16-bit samples, highest bit first, left then right. The amp
// reads DIN each time BCLK goes up, and LRC says which side the word belongs to.
// Takes about 41 ms with interrupts off, so millis() falls behind. The beat uses Timer1 instead.
static void click() {
  static const int8_t WAVE[8] = { 0, 90, 127, 90, 0, -90, -127, -90 };   // 1008 Hz
  uint8_t rest = PORTD & ~(_BV(I2S_LRC) | _BV(I2S_DIN));
  uint16_t loud = 0;            // fades to 0
  int16_t sample = 0;
  TCCR2B = 0; TCCR2A = 0; TCNT2 = 0; OCR2A = 61; OCR2B = 30;   // 62 steps: 31 high, 31 low
  cli();                        // one interrupt would miss a bit
  TIFR2 = _BV(OCF2B);
  TCCR2A = _BV(COM2B1) | _BV(WGM21) | _BV(WGM20);
  TCCR2B = _BV(WGM22) | _BV(CS20);
  for (uint16_t f = 0; f < WAKE_FRAMES + CLICK_FRAMES + 8; f++) {
    for (uint8_t side = 0; side < 2; side++) {              // left, then right: same sound
      uint16_t word = sample;
      uint8_t lr = side ? _BV(I2S_LRC) : 0;
      for (uint8_t bit = 16; bit; bit--) {
        if (bit == 1) lr ^= _BV(I2S_LRC);                   // LRC changes one bit early
        uint8_t out = rest | lr;
        if (word & 0x8000) out |= _BV(I2S_DIN);
        word <<= 1;
        while (!(TIFR2 & _BV(OCF2B))) {}                    // clock just went low
        PORTD = out;
        TIFR2 = _BV(OCF2B);
      }
    }
    if (f == WAKE_FRAMES) loud = (uint16_t)CLICK_VOLUME << 8;
    sample = WAVE[f & 7] * (int16_t)(uint8_t)(loud >> 8);
    loud -= loud >> 5;          // 1/32 softer each time: a natural fade
  }
  TCCR2A = 0; TCCR2B = 0;       // no clock: the amp goes to standby
  PORTD = rest;
  sei();
}

static const char NAMES[12][3] PROGMEM = { "A","A#","B","C","C#","D","D#","E","F","F#","G","G#" };
// The octave number goes up at C, not at A: B3 is followed by C4.
static uint8_t octave(int16_t key) { return (key + 8) / 12; }

// ---- Display (160 x 128) ---------------------------------------------------
// Only what changed is redrawn. Never call these while capture() is running.
// Colors are 16-bit: 5 bits red, 6 green, 5 blue.
#define BLACK 0x0000
#define WHITE 0xFFFF
#define GRAY 0x7BEF
#define GREEN 0x07E0
#define RED 0xF9E7              // sharp
#define BLUE 0x4DFF             // flat
#define METER_Y 74
#define METER_X(c) (80 + (int16_t)lroundf((c) * 1.4f))   // -50..50 cents -> 10..150

// Sets position, size (1 = 6x8 pixels per letter) and color for the next print.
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

// The parts of the tuner screen that never change.
static void drawBackground() {
  tft.fillScreen(BLACK);
  at(118, 2, 1, GRAY); tft.print(F("A4=")); tft.print((int)A4_HZ);
  at(144, 34, 1, GRAY); tft.print(F("Hz"));
  at(120, 57, 1, GRAY); tft.print(F("cents"));
  for (int8_t c = -50; c <= 50; c += 10)
    tft.drawFastVLine(METER_X(c), METER_Y + 16, c % 50 ? 4 : 7, GRAY);
  tft.fillRect(METER_X(-IN_TUNE_CENTS), METER_Y + 16, METER_X(IN_TUNE_CENTS) - METER_X(-IN_TUNE_CENTS) + 1, 3, GREEN);
}

// The big letter, with its sharp sign and octave number.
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

// Clears the last reading and shows GUITAR or PIANO.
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

// Shows a reading. blue = flat (tighten), green = in tune, red = sharp (loosen)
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

// One line on serial, e.g. "E2  82.41 Hz  +0.1 cents". The simulated-chip test reads this too.
static void report(const Note &n, float hz) {
  Serial.print((const __FlashStringHelper *)NAMES[noteLed(n.key)]);
  Serial.print(octave(n.key));
  Serial.print(F("  ")); Serial.print(hz, 2);
  Serial.print(F(" Hz  ")); if (n.cents >= 0) Serial.print('+');
  Serial.print(n.cents, 1); Serial.println(F(" cents"));
}

// Guitar or piano? D2 works with a wire or slide switch (low = guitar) or with a push button (each
// press changes it). Low for over 2 seconds, or already when the power comes on, counts as a wire.
// The interrupt catches presses shorter than one tuner pass.
static volatile bool pressed;
static bool wired;
ISR(INT0_vect) { pressed = true; }

static void startMode() {
  pinMode(MODE_PIN, INPUT_PULLUP);
  delay(2);                             // let the pull-up raise the pin
  wired = digitalRead(MODE_PIN) == LOW;
  EICRA = _BV(ISC01);                   // INT0 when D2 falls
  EIFR = _BV(INTF0);
  EIMSK = _BV(INT0);
}

// A letter sent over serial wins until the next press, or until 'a'.
static char forced = 'a';
static bool guitarMode() {
  static bool guitar, down;
  static uint32_t downSince, lastPress;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == 'g' || ch == 'p' || ch == 'a') forced = ch;
  }
  bool press = pressed && !down;        // a contact bouncing as it is let go is not a press
  pressed = false;
  bool low = digitalRead(MODE_PIN) == LOW;
  uint32_t now = millis();
  if (press && !wired && now - lastPress > 250) {
    guitar = forced == 'a' ? !guitar : forced == 'p';
    forced = 'a';
    lastPress = now;
  }
  if (low && !down) downSince = now;
  if (low && now - downSince > 2000) wired = true;
  if (!low && wired) wired = guitar = false;      // the wire was taken away: piano
  down = low;
  return forced == 'g' || (forced == 'a' && (wired || guitar));
}

// ---- Metronome screen ------------------------------------------------------
static void drawMetronome() {
  tft.fillScreen(BLACK);
  at(4, 2, 1, WHITE); tft.print(F("METRONOME"));
  at(62, 82, 2, GRAY); tft.print(F("BPM"));
  at(11, 119, 1, GRAY); tft.print(F("Knob fully left: tuner"));
}

// The speed in large digits, with its musical name below.
static void drawTempo(uint8_t bpm) {
  at(17, 18, 7, WHITE); printNumber(bpm, 3, 0);
  const __FlashStringHelper *name = bpm < 60 ? F("Largo") : bpm < 76 ? F("Adagio") : bpm < 108 ? F("Andante")
    : bpm < 120 ? F("Moderato") : bpm < 168 ? F("Allegro") : bpm < 200 ? F("Presto") : F("Prestissimo");
  static const __FlashStringHelper *shown;
  static bool first = true;
  uint8_t w = strlen_P((const char *)name) * 12;
  if (name != shown || first) tft.fillRect(0, 101, 160, 14, BLACK);
  shown = name; first = false;
  at(80 - w / 2, 101, 2, GREEN); tft.print(name);
}

// The block that jumps from side to side on each beat.
static void drawBeat(bool right, uint16_t color) { tft.fillRect(right ? 126 : 14, 80, 20, 16, color); }

// One pass: play the beat if it is due, else use the spare time to follow the knob.
static void metronome(uint8_t bpm, bool starting) {
  static uint16_t last;         // Timer1 time of the previous beat
  static uint8_t shownBpm;
  static uint16_t part;
  static bool side;
  if (starting) {
    startBeatClock(); drawMetronome();
    shownBpm = 0; part = 0; side = false; last = TCNT1;
  }
  uint16_t wait = TICKS_PER_MINUTE / bpm;
  uint16_t passed = TCNT1 - last;               // still right when the timer wraps past 65535
  if (passed >= wait) {
    click();
    // Count from when the beat was due, not from now, so small delays never add up.
    if (passed - wait > 1000) last += passed;     // the knob jumped to a faster speed
    else {
      last += wait;
      part += TICKS_PER_MINUTE % bpm;             // carry the fraction: no drift
      if (part >= bpm) { part -= bpm; last++; }
    }
    drawBeat(side, BLACK); side = !side; drawBeat(side, BLUE);
  } else if (bpm != shownBpm && wait - passed > 1100) {   // redrawing takes up to 70 ms
    drawTempo(bpm); shownBpm = bpm;
    Serial.print(bpm); Serial.println(F(" BPM"));
  }
}

void setup() {
  Serial.begin(115200);
  startMode();
  pinMode(KNOB_PIN, INPUT_PULLUP);
  pinMode(I2S_BCLK, OUTPUT); pinMode(I2S_LRC, OUTPUT); pinMode(I2S_DIN, OUTPUT);
  tft.initR(TFT_TAB);
  tft.setRotation(TFT_ROTATION);
  tft.setTextWrap(false);
  drawBackground();
  Serial.println(F("Tuner ready"));
}

// One pass of the metronome or of the tuner, depending on the knob.
void loop() {
  static uint32_t lastHeard = 0;
  static int8_t shownMode = -1;         // -1 = draw the mode again
  static uint8_t bpm = 0;               // 0 = tuner
  uint8_t before = bpm;
  bpm = knobTempo();
  if (bpm) { metronome(bpm, !before); pressed = false; return; }
  if (before) { drawBackground(); tracker.reset(); shownMode = -1; }   // back to the tuner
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
