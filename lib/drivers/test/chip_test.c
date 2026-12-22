/* Runs the example program (examples/hello) on a simulated ATmega328P (simavr) and checks what the
 * drivers do with the real registers: times, speeds and pin levels, measured in the chip's own cycles.
 * Usage: chip_test hello.elf
 *        chip_test any.elf log     prints the screen's start-up commands, to compare two programs */
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <simavr/sim_avr.h>
#include <simavr/sim_elf.h>
#include <simavr/avr_uart.h>
#include <simavr/avr_ioport.h>
#include <simavr/avr_spi.h>
#define MS 16000.0                      /* cycles in a millisecond */
static avr_t *avr;
static int bad, logging, command = -1, pixels_started; static long count, pixels, outside;
static avr_cycle_count_t command_at, reset_low, reset_high, reset_time, first_command, after_reset, after_wake, bytes_at;
static char line[80]; static int len; static avr_cycle_count_t tick[8]; static int ticks, hello, echo, open_, low_;
static int x0, x1, y0, y1, x, y, high_byte; static unsigned short screen[128][160];
static void check(int ok, const char *what, double value, const char *unit) { printf("  %s %s: %.2f %s\n", ok ? "PASS" : "FAIL", what, value, unit); bad += !ok; }

static void on_spi(struct avr_irq_t *irq, uint32_t v, void *p) {
  v &= 0xff; bytes_at = avr->cycle;
  if (!(avr->data[0x25] & 2)) {         /* D9 low: a command */
    if (command == 0x01) after_reset = avr->cycle - command_at;
    if (command == 0x11) after_wake = avr->cycle - command_at;
    if (command < 0) first_command = avr->cycle;
    if (logging && !pixels_started) printf("%s%02X", command < 0 ? "" : "\n", v);
    command = v; command_at = avr->cycle; count = 0;
    if (v == 0x2C) { pixels_started = 1; x = x0; y = y0; }
    return;
  }
  if (logging && !pixels_started) printf(" %02X", v);
  int n = count++;
  if (command == 0x2A || command == 0x2B) { int *a = command == 0x2A ? (n < 2 ? &x0 : &x1) : (n < 2 ? &y0 : &y1); *a = n % 2 ? *a << 8 | v : v; }
  if (command == 0x2C) {
    if (n % 2 == 0) { high_byte = v; return; }
    pixels++; if (x < 160 && y < 128 && y <= y1) screen[y][x] = high_byte << 8 | v; else outside++;
    if (++x > x1) { x = x0; y++; }
  }
}
static void on_reset_pin(struct avr_irq_t *irq, uint32_t v, void *p) {
  if (!v) reset_low = avr->cycle; else if (reset_low) { reset_high = avr->cycle; reset_time = reset_high - reset_low; }
}
static void on_serial(struct avr_irq_t *irq, uint32_t v, void *p) {
  if (v != '\n') { if (v >= ' ' && len < 79) line[len++] = v; return; }
  line[len] = 0; len = 0; int n; char u[4];
  if (!strcmp(line, "Hello")) hello = 1;
  if (!strcmp(line, "You sent x")) echo = 1;
  if (sscanf(line, "%d %3s", &n, u) == 2 && !strcmp(u, "s") && n == ticks && ticks < 8) tick[ticks++] = avr->cycle;
}
static void quiet(struct avr_t *a, const int l, const char *f, va_list v) { }
/* simavr 1.6 makes every SPI byte take 100 us. The real chip needs 16 cycles at this speed. */
static void real_spi_speed(void) {
  static avr_io_t *spi; if (!spi) for (spi = avr->io_port; spi && strcmp(spi->kind, "spi"); spi = spi->next) {}
  for (avr_cycle_timer_slot_p t = avr->cycle_timers.timer; t; t = t->next)
    if (t->param == spi && t->when > avr->cycle + 16) { avr_cycle_timer_t f = t->timer; avr_cycle_timer_cancel(avr, f, spi); avr_cycle_timer_register(avr, 16, f, spi); return; }
}
static void run(double ms) {
  for (avr_cycle_count_t end = avr->cycle + (avr_cycle_count_t)(ms * MS); avr->cycle < end; ) {
    int s = avr_run(avr); real_spi_speed();
    if (s == cpu_Done || s == cpu_Crashed) { puts("  FAIL the program crashed"); bad++; return; }
  }
}
static void d2(int level) {
  avr_ioport_external_t e = { .name = 'D', .mask = 4, .value = level ? 4 : 0 };
  avr_ioctl(avr, AVR_IOCTL_IOPORT_SET_EXTERNAL('D'), &e); avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), 2), level);
}
/* White dots where the program writes "open" or "low". */
static int dots(void) { int n = 0; for (int r = 94; r < 102; r++) for (int c = 104; c < 128; c++) n += screen[r][c] == 0xFFFF; return n; }

int main(int argc, char **argv) {
  elf_firmware_t program; memset(&program, 0, sizeof program); logging = argc > 2;
  if (argc < 2 || elf_read_firmware(argv[1], &program)) { puts("usage: chip_test program.elf [log]"); return 2; }
  avr_global_logger_set(quiet); avr = avr_make_mcu_by_name("atmega328p"); avr_init(avr); avr->log = LOG_NONE; avr->frequency = 16000000;
  avr_load_firmware(avr, &program);
  uint32_t flags = 0; avr_ioctl(avr, AVR_IOCTL_UART_GET_FLAGS('0'), &flags); flags &= ~AVR_UART_FLAG_STDIO; avr_ioctl(avr, AVR_IOCTL_UART_SET_FLAGS('0'), &flags);
  avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_SPI_GETIRQ(0), SPI_IRQ_OUTPUT), on_spi, 0);
  avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_OUTPUT), on_serial, 0);
  avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('B'), 0), on_reset_pin, 0);
  d2(1);
  if (logging) { while (!pixels_started && avr->cycle < 48e6) run(1); puts(""); return 0; }

  run(4600);
  check(reset_time / MS >= 0.01, "reset pin held low (10 us or more)", reset_time / MS, "ms");
  check((first_command - reset_high) / MS >= 120, "wait after reset (120 or more)", (first_command - reset_high) / MS, "ms");
  check(after_reset / MS >= 120, "wait after the reset command (120 or more)", after_reset / MS, "ms");
  check(after_wake / MS >= 120, "wait after the wake-up command (120 or more)", after_wake / MS, "ms");
  check((avr->data[0x4C] & 0x5F) == 0x50 && (avr->data[0x4D] & 1), "SPI: we are in charge, mode 0, highest bit first", 16 / 2., "MHz");
  double baud = 16e6 / ((avr->data[0xC0] & 2 ? 8 : 16) * ((avr->data[0xC5] << 8 | avr->data[0xC4]) + 1.));
  check(baud > 115200 * .975 && baud < 115200 * 1.025, "serial speed", baud, "baud");
  check(hello && ticks >= 3, "serial text received, seconds counted", ticks, "lines");
  double second = ticks >= 3 ? (tick[ticks - 1] - tick[0]) / MS / (ticks - 1) : 0;
  check(second > 999.5 && second < 1000.5, "millis(): one second lasts", second, "ms");
  check(!outside && pixels > 160 * 128 * 2, "pixels sent, none outside the screen", pixels, "");
  int edges = 1; for (int c = 0; c < 160; c++) edges &= screen[0][c] == 0xFFFF && screen[127][c] == 0xFFFF && (c == 0 || c == 159 || screen[1][c] == 0);
  for (int r = 0; r < 128; r++) edges &= screen[r][0] == 0xFFFF && screen[r][159] == 0xFFFF;
  check(edges, "white frame, pixels wide", 1, "");
  check(screen[60][30] == 0xF800 && screen[60][70] == 0x07E0 && screen[60][110] == 0x001F, "red, green and blue blocks", 3, "");
  open_ = dots(); d2(0); run(1100); low_ = dots(); d2(1); run(1100);
  check(open_ != low_ && dots() == open_, "D2 to ground is noticed, and letting go too", open_ - low_, "dots differ");
  avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_INPUT), 'x'); run(50);
  check(echo, "a letter sent to the chip comes back", echo, "");
  printf("%s\n", bad ? "FAILED" : "ALL PASSED"); return bad ? 1 : 0;
}
