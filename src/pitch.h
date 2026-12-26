// pitch.h - pitch detection shared by the firmware AND the simulator.
// Nothing here touches the chip, so the desktop tests run exactly this code.
//
// How a pitch is found, by autocorrelation (comparing the sound with a delayed copy of itself):
//   1. Take 593 samples of sound (BUFFER_SIZE) and smooth them: average each 3 neighbors.
//   2. Slide the sound along itself by 8, 9, 10 ... 78 samples ("lags", called tau) and score how
//      well it matches. A steady note repeats, so it matches best when slid by one whole wave.
//   3. frequency = sample rate / best lag.
//   4. The Tracker picks a sample rate at which one wave of the note is 8 to 78 samples long.
//   5. noteFor() turns the frequency into a piano key number and an error in cents.
#pragma once
#include <stdint.h>
#include <math.h>

#define WINDOW_SIZE 512   // samples compared at each lag
#define MIN_TAU 8         // shortest repeat length tried, in samples
#define MAX_TAU 78        // longest repeat length tried, in samples
#define SMOOTH 3          // neighboring samples averaged before comparing
#define BUFFER_SIZE (WINDOW_SIZE + MAX_TAU + SMOOTH)

#ifndef CLOCK_CAL
#define CLOCK_CAL 1.0f    // true pitch / displayed pitch. See README.md, "Calibration".
#endif
#ifndef A4_HZ
#define A4_HZ 440.0f
#endif

#define QUIET_PEAK 24     // 10-bit ADC steps from top to bottom; anything smaller counts as silence

// ---- Sample-rate ranges ------------------------------------------------
// Low notes need slow sampling, high notes need fast sampling.
// rate = 16 MHz / ticks. Each range is trusted only between lo and hi (Hz).
// The two fastest ranges hear only 22 to 31 ms at a time, less than one wave of the lowest piano notes, and
// can mistake a strong overtone (300 Hz inside an A0) for a note. So they are trusted only for high notes.
// The ranges overlap, so a note near an edge does not jump back and forth between two of them.
// Filling the buffer takes 0.29 s in the slowest range and 0.025 s in the fastest.
struct Range { uint16_t ticks; float lo, hi; };
static const Range RANGES[] = {
  { 7812,   26.6f,  140.0f },  //  2048 Hz
  { 3906,   53.0f,  290.0f },  //  4096 Hz
  { 1953,  106.0f,  580.0f },  //  8193 Hz
  {  976,  480.0f, 1200.0f },  // 16393 Hz
  {  667,  800.0f, 2300.0f },  // 23988 Hz. Faster than this drops samples on a 16 MHz chip
};
#define NUM_RANGES ((uint8_t)(sizeof(RANGES) / sizeof(RANGES[0])))
static inline float rangeRate(uint8_t r) { return 16000000.0f / RANGES[r].ticks * CLOCK_CAL; }

static inline int16_t max3(int16_t loudest, int8_t a, int8_t b, int8_t c) {
  int16_t s = (int16_t)a + b + c;
  if (s < 0) s = -s;
  return s > loudest ? s : loudest;
}

// ---- One frame of audio -> frequency -----------------------------------
// Removes the average, then returns Hz, or 0 if there is no clear pitch.
// Not re-entrant: it keeps its score table in static memory.
// Built for speed (O2), as the rest of the program is built for small size: 63 ms on the chip, not 210.
__attribute__((optimize("O2")))
static float detectPitch(int8_t *x, float rate, float *match = 0) {   // match: how well it fits, 10000 = perfect
  static int16_t score[MAX_TAU + 2];       // match score, -10000..10000
  // Step 1: center the wave on zero, or the constant part would match itself at every lag.
  int32_t sum = 0;
  for (uint16_t i = 0; i < BUFFER_SIZE; i++) sum += x[i];
  int8_t mean = (int8_t)(sum / BUFFER_SIZE);
  for (uint16_t i = 0; i < BUFFER_SIZE; i++) {
    int16_t v = (int16_t)x[i] - mean;
    x[i] = v > 127 ? 127 : v < -127 ? -127 : v;
  }

  // Smooth: add up each 3 neighbors, then scale the loudest sum to 127. A real piano's low notes are
  // mostly high overtones, which run sharp and make a match so narrow that its top falls between two
  // samples. Smoothing weakens them, so notes are found sooner and read less sharp.
  int16_t loudest = 1;
  for (uint16_t i = 0; i < BUFFER_SIZE - 2; i++) loudest = max3(loudest, x[i], x[i + 1], x[i + 2]);
  int16_t scale = 32512 / loudest;         // 127 * 256 / loudest, so sum * scale fits in 16 bits
  for (uint16_t i = 0; i < BUFFER_SIZE - 2; i++) x[i] = ((int16_t)x[i] + x[i + 1] + x[i + 2]) * scale / 256;

  // Step 2: score every lag. The score is divided by the loudness (energy) of both windows, so a
  // perfect match is 10000 for loud and soft notes alike, even while the note is dying away.
  int32_t e0 = 0, et = 0;                  // energy of the fixed and shifted windows
  for (uint16_t i = 0; i < WINDOW_SIZE; i++) e0 += (int16_t)x[i] * x[i];
  if (e0 == 0) return 0;
  for (uint16_t i = 0; i < WINDOW_SIZE; i++) et += (int16_t)x[i + MIN_TAU - 1] * x[i + MIN_TAU - 1];

  for (uint8_t t = MIN_TAU - 1; t <= MAX_TAU + 1; t++) {
    int32_t s = 0;                         // 32-bit: 16-bit overflows on loud notes
    const int8_t *a = x, *b = x + t;

    #define ADD_ONE s += (int16_t)(*a++) * (*b++);
    for (uint8_t i = WINDOW_SIZE / 8; i; i--) {   // 8 at a time: less time spent counting
      ADD_ONE ADD_ONE ADD_ONE ADD_ONE ADD_ONE ADD_ONE ADD_ONE ADD_ONE
    }
    score[t] = et > 0 ? (int16_t)(10000.0f * s / sqrtf((float)e0 * (float)et)) : 0;
    // Slide the energy window along by one sample instead of adding it all up again.
    if (t <= MAX_TAU) et += (int16_t)x[t + WINDOW_SIZE] * x[t + WINDOW_SIZE] - (int16_t)x[t] * x[t];
  }

  // Step 3: choose the peak. The sound also matches at 2, 3, 4 ... waves, so the tallest peak can be
  // an octave or more too low. Pass 0 finds the tallest height; pass 1 takes the first peak that
  // reaches 87% of it. If the match is nearly perfect there is no noise to weaken the true peak, so it takes
  // 93%: a strong overtone reaches 88% (G1 then reads as D3).
  // Interpolated peak heights matter: at short lags the true peak falls between samples.
  float best = 0;
  for (uint8_t pass = 0; pass < 2; pass++) {
    for (uint8_t t = MIN_TAU; t <= MAX_TAU; t++) {
      int16_t l = score[t - 1], c = score[t], r = score[t + 1];
      if (!(c > l && c >= r)) continue;
      // Fit a parabola through the three points: its top is d samples from t, with height h.
      float curve = (float)l - 2.0f * c + r;
      float d = 0.5f * ((float)l - r) / curve;
      float h = c - 0.25f * ((float)l - r) * d;
      if (pass == 0) { if (h > best) best = h; }
      else if (h >= (best > 9800 ? 0.93f : 0.87f) * best) return rate / (t + d);   // FIRST strong peak, not the biggest
    }
    if (match) *match = best;
    if (best < 8000) return 0;             // under 80% match: not a clear note
  }
  return 0;
}

// ---- Picks the sample-rate range ---------------------------------------
// Starts fast, steps down until a pitch fits, then stays there.
// Fast first because a low note in a fast range usually gives no pitch, or one outside lo to hi, and
// is rejected, while a high note in a slow range could be read an octave or more too low.
//
// A low note's overtones can match by 80 to 90% in a range too fast to hold one whole wave of the note
// itself: E1 then reads as B1, and C2 as C3. So a match under 90% is checked in the next slower range.
// If that range finds a note, it is the right one. If it finds nothing twice, the first answer stands.
#define SURE 9000
// Room noise, or the start of a note, can look like another note for one frame, but hardly ever twice in a
// row. So a new note must be read twice before it is shown: 0.1 s more for high notes, 0.35 s for the lowest.
struct Tracker {
  uint8_t range;
  float doubtful;       // the pitch being checked, 0 = none
  uint8_t foundIn;      // the range that found it
  uint8_t tries;        // checks that found nothing
  float seen;           // a new note, waiting for a second reading
  float checked;        // the last pitch shown: no need to check it again
  Tracker() { reset(); }
  void reset() { range = NUM_RANGES - 1; doubtful = checked = seen = 0; }
  static bool same(float a, float b) { return fabsf(a - b) < 0.03f * b; }   // within half a semitone
  // Feed the result of one frame. Returns the pitch if trusted, else 0 (try again).
  float update(float f, float match = 10000) {
    bool fits = f >= RANGES[range].lo && f <= RANGES[range].hi;
    if (fits && match < SURE && !same(f, checked) && !same(f, seen) && range && f * 12 <= rangeRate(range - 1)) {
      if (!doubtful) { doubtful = f; foundIn = range; }
      range--; tries = 0;        // (12 samples to a wave is enough for the slower range to measure it)
      return 0;
    }
    if (doubtful && !f && ++tries < 2) return 0;   // the start of a note can be unclear: check once more
    if (doubtful && !fits) { f = doubtful; range = foundIn; fits = true; }
    doubtful = 0;
    if (fits) {
      if (!same(f, checked) && !same(f, seen)) { seen = f; return 0; }
      return checked = f;
    }
    seen = 0;
    if (!range) checked = 0;    // searched every range and found nothing: the old note is over
    if (f > RANGES[range].hi && range < NUM_RANGES - 1) range++;
    else range = range ? range - 1 : NUM_RANGES - 1;
    return 0;
  }
};

// ---- Frequency -> note --------------------------------------------------
// Each piano key is 2^(1/12) times the one below, so the key number is a logarithm of the
// frequency. 0.69314718 is ln 2. The part after the decimal point is the error: 0.01 key = 1 cent.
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
// Position in the 12-note scale. The name is left over from the version with one LED per note.
static inline uint8_t noteLed(int16_t key) { return (uint8_t)((key - 1) % 12); } // 0 = A ... 11 = G#
