// pitch.h - pitch detection shared by the firmware AND the simulator.
// No Arduino calls in here, so the desktop tests run exactly this code.
#pragma once
#include <stdint.h>
#include <math.h>

#define WINDOW_SIZE 512   // samples compared at each lag
#define MIN_TAU 8         // shortest repeat length tried, in samples
#define MAX_TAU 78        // longest repeat length tried, in samples
#define BUFFER_SIZE (WINDOW_SIZE + MAX_TAU + 1)

#ifndef CLOCK_CAL
#define CLOCK_CAL 1.0f    // true pitch / displayed pitch. See README.md, "Calibration".
#endif
#ifndef A4_HZ
#define A4_HZ 440.0f
#endif

#define QUIET_PEAK 24     // 10-bit ADC steps; anything smaller counts as silence

// ---- Sample-rate ranges ------------------------------------------------
// Low notes need slow sampling, high notes need fast sampling.
// rate = 16 MHz / ticks. Each range is trusted only between lo and hi (Hz).
struct Range { uint16_t ticks; float lo, hi; };
static const Range RANGES[] = {
  { 7812,   26.6f,  140.0f },  //  2048 Hz
  { 3906,   53.0f,  290.0f },  //  4096 Hz
  { 1953,  106.0f,  580.0f },  //  8193 Hz
  {  976,  212.0f, 1200.0f },  // 16393 Hz
  {  667,  311.0f, 2300.0f },  // 23988 Hz. Faster than this drops samples on a 16 MHz chip
};
#define NUM_RANGES ((uint8_t)(sizeof(RANGES) / sizeof(RANGES[0])))
static inline float rangeRate(uint8_t r) { return 16000000.0f / RANGES[r].ticks * CLOCK_CAL; }

// ---- One frame of audio -> frequency -----------------------------------
// Removes the average, then returns Hz, or 0 if there is no clear pitch.
// Not re-entrant: it keeps its score table in static memory.
static float detectPitch(int8_t *x, float rate) {
  static int16_t score[MAX_TAU + 2];       // match score, -10000..10000
  int32_t sum = 0;
  for (uint16_t i = 0; i < BUFFER_SIZE; i++) sum += x[i];
  int8_t mean = (int8_t)(sum / BUFFER_SIZE);
  for (uint16_t i = 0; i < BUFFER_SIZE; i++) {
    int16_t v = (int16_t)x[i] - mean;
    x[i] = v > 127 ? 127 : v < -127 ? -127 : v;
  }

  int32_t e0 = 0, et = 0;                  // energy of the fixed and shifted windows
  for (uint16_t i = 0; i < WINDOW_SIZE; i++) e0 += (int16_t)x[i] * x[i];
  if (e0 == 0) return 0;
  for (uint16_t i = 0; i < WINDOW_SIZE; i++) et += (int16_t)x[i + MIN_TAU - 1] * x[i + MIN_TAU - 1];

  for (uint8_t t = MIN_TAU - 1; t <= MAX_TAU + 1; t++) {
    int32_t s = 0;                         // 32-bit: 16-bit overflows on loud notes
    const int8_t *a = x, *b = x + t;

    for (uint16_t i = 0; i < WINDOW_SIZE; i++) s += (int16_t)(*a++) * (*b++);
    score[t] = et > 0 ? (int16_t)(10000.0f * s / sqrtf((float)e0 * (float)et)) : 0;
    if (t <= MAX_TAU) et += (int16_t)x[t + WINDOW_SIZE] * x[t + WINDOW_SIZE] - (int16_t)x[t] * x[t];
  }

  // Interpolated peak heights matter: at short lags the true peak falls between samples.
  float best = 0;
  for (uint8_t pass = 0; pass < 2; pass++) {
    for (uint8_t t = MIN_TAU; t <= MAX_TAU; t++) {
      int16_t l = score[t - 1], c = score[t], r = score[t + 1];
      if (!(c > l && c >= r)) continue;
      float curve = (float)l - 2.0f * c + r;
      float d = 0.5f * ((float)l - r) / curve;
      float h = c - 0.25f * ((float)l - r) * d;
      if (pass == 0) { if (h > best) best = h; }
      else if (h >= 0.93f * best) return rate / (t + d);   // FIRST strong peak, not the biggest
    }
    if (best < 8000) return 0;             // under 80% match: not a clear note
  }
  return 0;
}

// ---- Picks the sample-rate range ---------------------------------------
// Starts fast, steps down until a pitch fits, then stays there.
struct Tracker {
  uint8_t range;
  Tracker() : range(NUM_RANGES - 1) {}
  void reset() { range = NUM_RANGES - 1; }
  // Feed the result of one frame. Returns the pitch if trusted, else 0 (try again).
  float update(float f) {
    if (f > RANGES[range].hi && range < NUM_RANGES - 1) { range++; return 0; }
    if (f >= RANGES[range].lo && f <= RANGES[range].hi) return f;
    range = range ? range - 1 : NUM_RANGES - 1;
    return 0;
  }
};

// ---- Frequency -> note --------------------------------------------------
struct Note { int16_t key; float cents; };  // key: 1 = A0 ... 88 = C8; cents: + is sharp
static const uint8_t GUITAR_KEYS[6] = { 20, 25, 30, 35, 39, 44 };  // E2 A2 D3 G3 B3 E4

static Note noteFor(float hz, bool guitar) {
  Note n = { 0, 0 };
  if (hz <= 0) return n;
  float k = 49.0f + 12.0f * logf(hz / A4_HZ) / 0.69314718f;   // 49 = A4
  int16_t key = (int16_t)floorf(k + 0.5f);
  if (guitar) {
    float bestd = 1e9f;
    for (uint8_t i = 0; i < 6; i++) {
      float d = fabsf(k - GUITAR_KEYS[i]);
      if (d < bestd) { bestd = d; key = GUITAR_KEYS[i]; }
    }
    if (bestd > 3.0f) return n;             // over 3 semitones from any string
  } else if (key < 1 || key > 88) return n;
  n.key = key;
  n.cents = 100.0f * (k - key);
  return n;
}
static inline uint8_t noteLed(int16_t key) { return (uint8_t)((key - 1) % 12); } // 0 = A ... 11 = G#
