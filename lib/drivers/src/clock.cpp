#include "clock.h"
#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/delay.h>

// volatile: the interrupt changes it behind the main program's back.
static volatile uint32_t milliseconds;

// Runs by itself 1000 times a second.
ISR(TIMER0_COMPA_vect) { milliseconds++; }

void clockStart() {
  // 16,000,000 cycles a second / 64 = 250,000 steps a second. 250 steps = 1 ms exactly.
  TCCR0A = _BV(WGM01);                // count up to OCR0A, then start again at 0
  TCCR0B = _BV(CS01) | _BV(CS00);     // one step every 64 cycles
  TCNT0 = 0;
  OCR0A = 250 - 1;                    // 0 to 249 is 250 steps
  TIMSK0 = _BV(OCIE0A);               // run the interrupt above each time
  sei();                              // interrupts on
}

uint32_t millis() {
  // The number is 4 bytes, and the chip reads 1 byte at a time. Interrupts are off meanwhile, so it
  // cannot change halfway. Restoring SREG turns them on again only if they were on before.
  uint8_t before = SREG;
  cli();
  uint32_t now = milliseconds;
  SREG = before;
  return now;
}

void waitMs(uint16_t ms) {
  while (ms--) _delay_ms(1);
}
