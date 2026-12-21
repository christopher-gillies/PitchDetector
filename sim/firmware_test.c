/* Runs the COMPILED firmware on a simulated ATmega328P (simavr), feeds a tone into A0
 * and reads the tuner's serial output. Exit code 1 if any reading is wrong.
 * Usage: firmware_test firmware.elf */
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
static void on_tx(struct avr_irq_t *i, uint32_t v, void *p) {
  if (v == '\n') { line[len] = 0; len = 0; double f, c; char n[8];
    if (sscanf(line, "%7s %lf Hz %lf cents", n, &f, &c) == 3 && !have) { strcpy(name, n); got = f; cents = c; have = 1; when = avr->cycle; } }
  else if (v >= ' ' && len < 127) line[len++] = v;
}
static void quiet(struct avr_t *a, const int l, const char *f, va_list v) { }
static int run(double seconds) {
  avr_cycle_count_t end = avr->cycle + (avr_cycle_count_t)(seconds*16e6);
  while (avr->cycle < end && !have) { int st = avr_run(avr); if (st == cpu_Done || st == cpu_Crashed) return -1;
    unsigned sp = avr->data[R_SPL] | (avr->data[R_SPH] << 8); if (avr->cycle > 1600000 && sp < minsp) minsp = sp; }
  return 0;
}
int main(int ac, char **av) {
  if (ac < 2) { puts("usage: firmware_test firmware.elf"); return 2; }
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
    avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), 2), T[k].mode == 'g' ? 0 : 1);
    freq = T[k].f*pow(2, T[k].cents/1200); amp = 900; have = 0; len = 0; start = avr->cycle;
    int crash = run(4); double err = have ? 1200*log2(got/freq) : 999;
    int ok = !crash && have && !strcmp(name, T[k].n) && fabs(err) < 5 && fabs(cents - T[k].cents) < 5;
    printf("  %s %s %-3s played %8.2f Hz (%+.0f cents)  read %-3s %8.2f Hz %+.1f cents  after %.2f s%s\n", ok?"PASS":"FAIL", T[k].mode=='g'?"guitar":"piano ",
      T[k].n, freq, T[k].cents, have?name:"-", got, cents, have?(when-start)/16e6:0., crash?"  CRASHED":""); bad += !ok; got = cents = 0;
  }
  printf("  Deepest stack reached address %u (RAM ends at 2303)\n", minsp);
  printf("%s\n", bad ? "FAILED" : "ALL PASSED"); return bad ? 1 : 0;
}
