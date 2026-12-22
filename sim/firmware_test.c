/* Runs the COMPILED firmware on a simulated ATmega328P (simavr), feeds a tone into A0
 * and reads the tuner's serial output. Exit code 1 if any reading is wrong.
 * Also decodes what the firmware sends to the ST7735 screen and checks it stays in bounds.
 *
 * How it works: simavr runs the real program one instruction at a time. The on_... functions are
 * called when the chip uses its pins, and play the part of the hardware around it:
 *   on_adc     microphone, filter (A0) and knob (A1)
 *   on_spi     the screen: rebuilds the picture from the bytes sent
 *   on_tx      the serial cable: picks out the note and BPM lines
 *   watch_amp  the speaker amp: decodes the I2S bits and times the beats
 * All times come from the simulated chip's own clock (16 million cycles = 1 second), so the speed
 * of your computer does not affect the results.
 *
 * Usage: firmware_test firmware.elf [all|tuner|noise|metronome] [folder]     (folder: save each screen as a .ppm picture) */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <simavr/sim_avr.h>
#include <simavr/sim_elf.h>
#include <simavr/avr_adc.h>
#include <simavr/avr_uart.h>
#include <simavr/avr_ioport.h>
#include <simavr/avr_spi.h>
#define FILTER_RC (650*0.22e-6)   /* ohms x farads, one filter stage */
static avr_t *avr; static double freq, amp; static char line[128]; static int len;
static int bpm_; static double got, cents; static char name[8]; static int have; static avr_cycle_count_t start, when;
static unsigned minsp = 0xffff;
static double knob = 5000;        /* mV on A1. 5000 = fully left = tuner */
/* Background sound for the noise part, like people talking at 60 dB: pink noise of 15 mV (3 ADC steps) and mains hum.
 * host_test.cpp explains the numbers. */
#define PARTIALS 48
static int noisy; static double pf[PARTIALS], pa[PARTIALS], pp[PARTIALS];
static void make_noise(void) {
  double sq = 0;
  for (int k = 0; k < PARTIALS; k++) { pf[k] = 6.28318530718 * 30 * pow(8000 / 30., (k + rand() / (RAND_MAX + 1.)) / PARTIALS); pp[k] = rand() % 628 / 100.;
    double x = pf[k] * FILTER_RC; pa[k] = 1 / sqrt(pow(1-x*x,2) + 9*x*x); sq += pa[k] * pa[k] / 2; }
  for (int k = 0; k < PARTIALS; k++) pa[k] *= 15 / sqrt(sq);
}
static double noise(double t) {
  double v = 0, h = 6.28318530718 * 60 * t; if (!noisy) return 0;
  for (int k = 0; k < PARTIALS; k++) v += pa[k] * sin(pf[k] * t + pp[k]);
  return v + 6 * (sin(h) + .5 * sin(2*h + 1) + .3 * sin(3*h + 2));
}
/* The chip is taking a reading: give it the voltages, in mV, at this moment. The tone has six
 * overtones, passed through the RC filter, plus a small offset and noise. */
static void on_adc(struct avr_irq_t *i, uint32_t v, void *p) {
  double t = avr->cycle / 16e6, s = 0, sum = 0;
  for (int h = 1; h <= 6; h++) { double x = 6.28318530718*freq*h*FILTER_RC, g = pow(.6, h-1)/sqrt(pow(1-x*x,2)+9*x*x);
    s += g*sin(6.28318530718*freq*h*t + h); sum += pow(.6, h-1); }
  avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_ADC_GETIRQ, ADC_IRQ_ADC0), (uint32_t)(2500 + 30 + amp*s/sum + noise(t) + (rand()%11-5)));
  avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_ADC_GETIRQ, ADC_IRQ_ADC1), (uint32_t)knob);
}
/* ---- ST7735 screen: D9 (PORTB bit 1) low = command, high = data */
#define SW 160
#define SH 128
static uint16_t screen[SH][SW]; static int cmd, narg, col0, col1, row0, row1, cx, cy, hi; static long outside, pixels;
/* One byte sent to the screen. 0x2A and 0x2B set the area to fill, 0x2C starts the pixels (2 bytes each). */
static void on_spi(struct avr_irq_t *i, uint32_t v, void *p) {
  v &= 0xff;
  if (!(avr->data[0x25] & 2)) { cmd = v; narg = 0; if (v == 0x2C) { cx = col0; cy = row0; } return; }
  int n = narg++;
  if (cmd == 0x2A || cmd == 0x2B) { int *a = cmd == 0x2A ? (n < 2 ? &col0 : &col1) : (n < 2 ? &row0 : &row1); *a = n % 2 ? *a << 8 | v : v; }
  else if (cmd == 0x2C) {
    if (n % 2 == 0) { hi = v; return; }
    pixels++;
    if (cx < SW && cy < SH && cy <= row1) screen[cy][cx] = hi << 8 | v; else outside++;
    if (++cx > col1) { cx = col0; cy++; }
  }
}
/* Saves the simulated screen as a picture. */
static void save(const char *dir, const char *n) {
  char f[512]; snprintf(f, sizeof f, "%s/%s.ppm", dir, n); FILE *o = fopen(f, "wb"); if (!o) { perror(f); exit(2); }
  fprintf(o, "P6 %d %d 255\n", SW, SH);
  for (int y = 0; y < SH; y++) for (int x = 0; x < SW; x++) { int c = screen[y][x]; fputc((c >> 11) * 255 / 31, o); fputc((c >> 5 & 63) * 255 / 63, o); fputc((c & 31) * 255 / 31, o); }
  fclose(o);
}
/* How many pixels are not black. */
static int lit(void) { int n = 0; for (int y = 0; y < SH; y++) for (int x = 0; x < SW; x++) n += screen[y][x] != 0; return n; }
/* One letter from the serial port. Keeps the first note reading since have was last cleared. */
static void on_tx(struct avr_irq_t *i, uint32_t v, void *p) {
  if (v == '\n') { line[len] = 0; len = 0; double f, c; char n[8]; int b; char u[4]; if (sscanf(line, "%d %3s", &b, u) == 2 && !strcmp(u, "BPM")) bpm_ = b;

    if (sscanf(line, "%7s %lf Hz %lf cents", n, &f, &c) == 3 && !have) { strcpy(name, n); got = f; cents = c; have = 1; when = avr->cycle; } }
  else if (v >= ' ' && len < 127) line[len++] = v;
}
static void quiet(struct avr_t *a, const int l, const char *f, va_list v) { }
/* simavr 1.6 makes every SPI byte take 100 us. The real chip needs 16 cycles at the 8 MHz used here. */
static void real_spi_speed(void) {
  static avr_t *owner; static avr_io_t *spi;
  if (owner != avr) { owner = avr; for (spi = avr->io_port; spi && strcmp(spi->kind, "spi"); spi = spi->next) {} }
  for (avr_cycle_timer_slot_p t = avr->cycle_timers.timer; t; t = t->next)
    if (t->param == spi && t->when > avr->cycle + 16) {
      avr_cycle_timer_t fn = t->timer; avr_cycle_timer_cancel(avr, fn, spi); avr_cycle_timer_register(avr, 16, fn, spi); return;
    }
}
/* ---- MAX98357A amp. Timer2 makes the bit clock: up at 0, down at 31 of every 62 cycles. simavr does not
 * show that on the pin, so work it out from when the timer starts. LRC is D4, DIN is D5. */
static struct { int on, prev, lr, n, left; unsigned w; avr_cycle_count_t t0, rise; long bits, late, frames, badframe, bursts; int peak; double hz;
  long first, zc, cross0, cross1; int lastsign; double beat[64]; int beats, sounding; } amp_;
/* The amp reads one bit. Checks 16 bits per word, the same sound left and right, and silence while it wakes. */
static void i2s_bit(int d) {
  int lr = d >> 4 & 1, din = d >> 5 & 1; amp_.bits++;
  amp_.w = amp_.w << 1 | din; amp_.n++;
  if (lr == amp_.lr) return;
  /* LRC moved: this bit is the last (16th) of the word */
  if (amp_.n != 16) amp_.badframe++;
  int v = (short)amp_.w; amp_.n = 0; amp_.w = 0;
  if (!amp_.lr) amp_.left = v;
  else { if (v != amp_.left) amp_.badframe++;
    amp_.frames++; amp_.first++;
    if (abs(v) > amp_.peak) amp_.peak = abs(v);
    if (v && !amp_.sounding) { amp_.sounding = 1; if (amp_.first < 61) amp_.badframe++;   /* amp still asleep */
      if (amp_.beats < 64) { amp_.beat[amp_.beats++] = avr->cycle / 16e6; }
      amp_.zc = 0; amp_.lastsign = 0; }
    int sg = v > 0 ? 1 : v < 0 ? -1 : 0;
    if (sg > 0 && amp_.lastsign < 0) { if (!amp_.zc++) amp_.cross0 = amp_.frames; amp_.cross1 = amp_.frames; }
    if (sg) amp_.lastsign = sg; }
  amp_.lr = lr;
}
/* Called after every instruction. Data that changes too close to the clock edge counts as a late bit. */
static void watch_amp(void) {
  int d = avr->data[0x2B], on = (avr->data[0xB0] & 0x23) == 0x23 && (avr->data[0xB1] & 7) == 1;
  if (on && !amp_.on) { amp_.t0 = avr->cycle; amp_.rise = amp_.t0 + 62; amp_.n = 0; amp_.w = 0; amp_.lr = 0; amp_.first = 0; amp_.sounding = 0; amp_.bursts++; }
  if (on) {
    if (d != amp_.prev) { int ph = (avr->cycle - amp_.t0) % 62; if (ph < 31 || ph > 56) amp_.late++; }
    if (avr->cycle >= amp_.rise) { i2s_bit(amp_.prev); amp_.rise += 62; }
  }
  amp_.on = on; amp_.prev = d;
}
/* Runs the chip for this long, or until a note is read. Also notes how deep the stack gets. Returns -1 on a crash. */
static int run(double seconds) {
  avr_cycle_count_t end = avr->cycle + (avr_cycle_count_t)(seconds*16e6);
  while (avr->cycle < end && !have) { int st = avr_run(avr); real_spi_speed(); watch_amp(); if (st == cpu_Done || st == cpu_Crashed) return -1;
    unsigned sp = avr->data[R_SPL] | (avr->data[R_SPH] << 8); if (avr->cycle > 1600000 && sp < minsp) minsp = sp; }
  return 0;
}
int main(int ac, char **av) {
  if (ac < 2) { puts("usage: firmware_test firmware.elf [all|tuner|noise|metronome] [folder]"); return 2; }
  const char *part = ac > 2 ? av[2] : "all"; int all = !strcmp(part, "all"), tuner = all || !strcmp(part, "tuner"), metro = all || !strcmp(part, "metronome"), noise_part = all || !strcmp(part, "noise"); setvbuf(stdout, 0, _IOLBF, 0);
  /* Notes to play: name, true pitch, guitar or piano, and how far out of tune. The chip restarts for each. */
  struct { const char *n; double f; char mode; double cents; } T[] = {
    {"E2",82.41,'g',0},{"A2",110,'g',-30},{"D3",146.83,'g',12},{"G3",196,'g',0},{"B3",246.94,'g',-8},{"E4",329.63,'g',25},
    {"A0",27.5,'p',0},{"C2",65.41,'p',10},{"C4",261.63,'p',0},{"A4",440,'p',-15},{"C5",523.25,'p',0},{"C6",1046.5,'p',8},{"C7",2093,'p',0} };
  int bad = 0; avr_global_logger_set(quiet); make_noise();
  for (noisy = noise_part; noisy >= 0; noisy--) {      /* first with background noise, then without */
  if (!noisy && !tuner && !metro) break;
  for (unsigned k = noisy || tuner ? 0 : sizeof T/sizeof *T - 1; k < sizeof T/sizeof *T; k++) {   /* metronome only: just the last one, to start up */
    if (noisy && !strchr("\1\3\6\7\11\15", k + 1)) continue;                 /* E2 D3 E4 A0 C4 C7 */
    elf_firmware_t fw; memset(&fw, 0, sizeof fw);
    if (elf_read_firmware(av[1], &fw)) { puts("cannot read firmware"); return 2; }
    avr = avr_make_mcu_by_name("atmega328p"); avr_init(avr); avr->log = LOG_NONE; avr->frequency = 16000000;
    avr_load_firmware(avr, &fw); avr->vcc = avr->avcc = avr->aref = 5000;
    uint32_t fl = 0; avr_ioctl(avr, AVR_IOCTL_UART_GET_FLAGS('0'), &fl); fl &= ~AVR_UART_FLAG_STDIO; avr_ioctl(avr, AVR_IOCTL_UART_SET_FLAGS('0'), &fl);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_ADC_GETIRQ, ADC_IRQ_OUT_TRIGGER), on_adc, 0);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_OUTPUT), on_tx, 0);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_SPI_GETIRQ(0), SPI_IRQ_OUTPUT), on_spi, 0);
    memset(screen, 0, sizeof screen); outside = pixels = 0;
    /* hold D2 low for guitar; a plain pin signal would be overridden by the chip's own pull-up */
    avr_ioport_external_t d2 = { .name = 'D', .mask = 4, .value = T[k].mode == 'g' ? 0 : 4 };
    avr_ioctl(avr, AVR_IOCTL_IOPORT_SET_EXTERNAL('D'), &d2);
    freq = T[k].f*pow(2, T[k].cents/1200); amp = noisy ? 500 : 900; have = 0; len = 0; start = avr->cycle;
    int crash = run(4); double err = have ? 1200*log2(got/freq) : 999;
    int ok = !crash && have && !strcmp(name, T[k].n) && fabs(err) < (noisy ? 10 : 5) && fabs(cents - T[k].cents) < (noisy ? 10 : 5);
    int drawn = pixels >= SW * SH && !outside && lit() > 1000; ok = ok && drawn;
    if (ac > 3) save(av[3], T[k].n);
    if (!drawn) printf("  Screen problem: %ld pixels sent, %ld out of bounds, %d lit\n", pixels, outside, lit());
    printf("  %s%s %s %-3s played %8.2f Hz (%+.0f cents)  read %-3s %8.2f Hz %+.1f cents  after %.2f s%s\n", ok?"PASS":"FAIL", noisy?" in noise,":"", T[k].mode=='g'?"guitar":"piano ",
      T[k].n, freq, T[k].cents, have?name:"-", got, cents, have?(when-start)/16e6:0., crash?"  CRASHED":""); bad += !ok; got = cents = 0;
  }
  if (noisy) {                                          /* nobody playing: it must not invent a note */
    amp = 0; have = 0; run(.5); have = 0; run(4); bad += have;
    printf("  %s in noise, nobody playing for 4 s: %s\n", have ? "FAIL" : "PASS", have ? name : "no note shown");
  } }
  noisy = 0;
  /* Same run, no restart: let C7 fade, then play A4. Old pixels must not be left behind. */
  if (tuner) {
  amp = 0; have = 0; run(3); if (ac > 3) save(av[3], "faded");
  freq = 440; amp = 900; have = 0; run(4); if (ac > 3) save(av[3], "changed");
  int again = have && !strcmp(name, "A4") && !outside; bad += !again;
  printf("  %s note change without restart: read %s\n", again ? "PASS" : "FAIL", have ? name : "-");
  }
  /* A short press on a button from D2 to ground: piano to guitar (F4 then reads as the string E4), and back. */
  if (tuner) for (int k = 0; k < 2; k++) {
    avr_ioport_external_t d2 = { .name = 'D', .mask = 4, .value = 0 };
    amp = 0; have = 0; run(1.6);
    avr_ioctl(avr, AVR_IOCTL_IOPORT_SET_EXTERNAL('D'), &d2); avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), 2), 0); have = 0; run(.04);
    d2.value = 4; avr_ioctl(avr, AVR_IOCTL_IOPORT_SET_EXTERNAL('D'), &d2); avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), 2), 1); have = 0; run(.5);
    freq = 349.23; amp = 900; have = 0; run(4);
    const char *wantname = k ? "F4" : "E4"; int ok = have && !strcmp(name, wantname) && !outside; bad += !ok;
    printf("  %s button pressed for 40 ms, now %s: F4 reads as %s\n", ok ? "PASS" : "FAIL", k ? "piano" : "guitar", have ? name : "-");
  }
  /* Metronome: turn the knob, listen to the amp, then turn it back and tune again. */
  if (metro) {
  /* Knob voltages in mV and the speeds they should give. 2900 to 2912 is a tiny move that must not change it. */
  double turn[] = { 4750, 2900, 2912, 1500, 20 }; int expect[] = { 40, 120, 120, 180, 240 }; amp = 0;
  for (unsigned k = 0; k < 5; k++) {
    knob = turn[k]; have = 0; run(2);
    while (amp_.on) run(.001);                 /* start listening between clicks */
    memset(&amp_, 0, sizeof amp_);
    for (int j = 0; j < 62 && amp_.beats < 9; j++) run(.1);
    while (amp_.on) run(.001);                 /* let the last click finish before measuring its tone */
    double sum = 0, worst = 0, want = 60. / bpm_; int n = amp_.beats - 1;
    if (n > 0) sum = (amp_.beat[n] - amp_.beat[0]) / n;
    for (int j = 0; j < n; j++) worst = fmax(worst, fabs(amp_.beat[j+1] - amp_.beat[j] - want));
    double tone = amp_.zc > 1 ? (amp_.zc - 1) * 16e6 / 62 / 32 / (amp_.cross1 - amp_.cross0) : 0;
    int ok = bpm_ == expect[k] && n >= 3 && fabs(60 / sum - bpm_) < .1 && worst < .002 && !amp_.badframe && !amp_.late && !outside && fabs(tone - 1008) < 15 && amp_.peak > 4000 && amp_.peak <= 8128;
    printf("  %s metronome %3d BPM  heard %.2f, worst beat off by %.2f ms, %.0f Hz click, peak %d/32767, %ld bad frames, %ld late bits\n", ok ? "PASS" : "FAIL", bpm_, n > 0 ? 60 / sum : 0., worst * 1e3, tone, amp_.peak, amp_.badframe, amp_.late);
    bad += !ok; if (ac > 3) { char b[16]; snprintf(b, 16, "bpm%d", k); save(av[3], b); }
  }
  knob = 5000; freq = 440; amp = 900; have = 0; run(4); if (ac > 3) save(av[3], "back");
  int back = have && !strcmp(name, "A4") && !outside; bad += !back;
  printf("  %s knob back to tuner: read %s\n", back ? "PASS" : "FAIL", have ? name : "-");
  }
  printf("  Deepest stack reached address %u (RAM ends at 2303)\n", minsp);
  printf("%s\n", bad ? "FAILED" : "ALL PASSED"); return bad ? 1 : 0;
}
