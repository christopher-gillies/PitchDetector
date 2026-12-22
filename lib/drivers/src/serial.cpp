#include "serial.h"
#include <avr/io.h>
#include <stdlib.h>

void serialStart() {
  // Speed = 16,000,000 / (8 * (UBRR0 + 1)) = 117,647, which is 2.1% off 115,200. That is close enough:
  // every letter starts the timing afresh.
  UCSR0A = _BV(U2X0);                       // divide by 8 instead of 16
  UBRR0 = 16;
  UCSR0C = _BV(UCSZ01) | _BV(UCSZ00);       // 8 bits per letter, no parity, 1 stop bit
  UCSR0B = _BV(RXEN0) | _BV(TXEN0);         // receive and send, without interrupts
}

void serialLetter(char c) {
  while (!(UCSR0A & _BV(UDRE0))) {}         // wait until there is room for a letter
  UDR0 = c;
}

void serialPrint(const char *text) {
  while (*text) serialLetter(*text++);
}

void serialPrint_P(const char *text) {      // the same, but the text is in program space
  while (char c = pgm_read_byte(text++)) serialLetter(c);
}

void serialNumber(float value, uint8_t decimals) {
  char text[16];
  if (value > 999999 || value < -999999) { serialPrint_P(PSTR("too big")); return; }   // must fit in text
  if (decimals > 6) decimals = 6;
  serialPrint(dtostrf(value, 1, decimals, text));     // number to text, at least 1 letter wide
}

void serialNewLine() { serialLetter('\r'); serialLetter('\n'); }

char serialRead() {
  return UCSR0A & _BV(RXC0) ? UDR0 : 0;
}
