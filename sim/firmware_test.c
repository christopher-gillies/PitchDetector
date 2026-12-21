/* Runs the COMPILED firmware on a simulated ATmega328P (simavr), feeds a tone into A0
 * and reads the tuner's serial output. Exit code 1 if any reading is wrong.
 * Also decodes what the firmware sends to the ST7735 screen and checks it stays in bounds.
 * Usage: firmware_test firmware.elf [folder]     (folder: save each screen as a .ppm picture) */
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
static double got, cents; static char name[8]; static int have; static avr_cycle_count_t start, when;
static unsigned minsp = 0xffff;
static void on_adc(struct avr_irq_t *i, uint32_t v, void *p) {
  double t = avr->cycle / 16e6, s = 0, sum = 0;
  for (int h = 1; h <= 6; h++) { double x = 6.28318530718*freq*h*FILTER_RC, g = pow(.6, h-1)/sqrt(pow(1-x*x,2)+9*x*x);
    s += g*sin(6.28318530718*freq*h*t + h); sum += pow(.6, h-1); }
  avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_ADC_GETIRQ, ADC_IRQ_ADC0), (uint32_t)(2500 + 30 + amp*s/sum + (rand()%11-5)));
}
/* ---- ST7735 screen: D9 (PORTB bit 1) low = command, high = data */
#define SW 160
#define SH 128
static uint16_t screen[SH][SW]; static int cmd, narg, col0, col1, row0, row1, cx, cy, hi; static long outside, pixels;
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
static void save(const char *dir, const char *n) {
  char f[512]; snprintf(f, sizeof f, "%s/%s.ppm", dir, n); FILE *o = fopen(f, "wb"); if (!o) { perror(f); exit(2); }
  fprintf(o, "P6 %d %d 255\n", SW, SH);
  for (int y = 0; y < SH; y++) for (int x = 0; x < SW; x++) { int c = screen[y][x]; fputc((c >> 11) * 255 / 31, o); fputc((c >> 5 & 63) * 255 / 63, o); fputc((c & 31) * 255 / 31, o); }
  fclose(o);
}
static int lit(void) { int n = 0; for (int y = 0; y < SH; y++) for (int x = 0; x < SW; x++) n += screen[y][x] != 0; return n; }
static void on_tx(struct avr_irq_t *i, uint32_t v, void *p) {
  if (v == '\n') { line[len] = 0; len = 0; double f, c; char n[8];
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
static int run(double seconds) {
  avr_cycle_count_t end = avr->cycle + (avr_cycle_count_t)(seconds*16e6);
  while (avr->cycle < end && !have) { int st = avr_run(avr); real_spi_speed(); if (st == cpu_Done || st == cpu_Crashed) return -1;
    unsigned sp = avr->data[R_SPL] | (avr->data[R_SPH] << 8); if (avr->cycle > 1600000 && sp < minsp) minsp = sp; }
  return 0;
}
int main(int ac, char **av) {
  if (ac < 2) { puts("usage: firmware_test firmware.elf [folder]"); return 2; }
  struct { const char *n; double f; char mode; double cents; } T[] = {
    {"E2",82.41,'g',0},{"A2",110,'g',-30},{"D3",146.83,'g',12},{"G3",196,'g',0},{"B3",246.94,'g',-8},{"E4",329.63,'g',25},
    {"A0",27.5,'p',0},{"C2",65.41,'p',10},{"C4",261.63,'p',0},{"A4",440,'p',-15},{"C5",523.25,'p',0},{"C6",1046.5,'p',8},{"C7",2093,'p',0} };
  int bad = 0; avr_global_logger_set(quiet);
  for (unsigned k = 0; k < sizeof T/sizeof *T; k++) {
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
    freq = T[k].f*pow(2, T[k].cents/1200); amp = 900; have = 0; len = 0; start = avr->cycle;
    int crash = run(4); double err = have ? 1200*log2(got/freq) : 999;
    int ok = !crash && have && !strcmp(name, T[k].n) && fabs(err) < 5 && fabs(cents - T[k].cents) < 5;
    int drawn = pixels >= SW * SH && !outside && lit() > 1000; ok = ok && drawn;
    if (ac > 2) save(av[2], T[k].n);
    if (!drawn) printf("  Screen problem: %ld pixels sent, %ld out of bounds, %d lit\n", pixels, outside, lit());
    printf("  %s %s %-3s played %8.2f Hz (%+.0f cents)  read %-3s %8.2f Hz %+.1f cents  after %.2f s%s\n", ok?"PASS":"FAIL", T[k].mode=='g'?"guitar":"piano ",
      T[k].n, freq, T[k].cents, have?name:"-", got, cents, have?(when-start)/16e6:0., crash?"  CRASHED":""); bad += !ok; got = cents = 0;
  }
  /* Same run, no restart: let C7 fade, then play A4. Old pixels must not be left behind. */
  amp = 0; have = 0; run(3); if (ac > 2) save(av[2], "faded");
  freq = 440; amp = 900; have = 0; run(4); if (ac > 2) save(av[2], "changed");
  int again = have && !strcmp(name, "A4") && !outside; bad += !again;
  printf("  %s note change without restart: read %s\n", again ? "PASS" : "FAIL", have ? name : "-");
  printf("  Deepest stack reached address %u (RAM ends at 2303)\n", minsp);
  printf("%s\n", bad ? "FAILED" : "ALL PASSED"); return bad ? 1 : 0;
}
