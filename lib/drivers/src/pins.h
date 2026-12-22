// pins.h - switch pins on and off, by the numbers printed on the Uno and Nano.
//
//   pinOutput(9);              // D9 drives something
//   pinHigh(9); pinLow(9);     // 5 V, 0 V
//   pinInputPullup(2);         // D2 listens, and reads high when nothing is connected
//   if (pinIsHigh(2)) ...
//
// The chip groups its pins in three "ports" of up to 8 pins:
//   port D = D0 to D7     port B = D8 to D13     port C = A0 to A5
// Each port has three registers, with one bit per pin:
//   DDRx   1 = output, 0 = input
//   PORTx  output: 1 = 5 V, 0 = 0 V. Input: 1 = pull-up on
//   PINx   what the pin reads now
#pragma once
#include <avr/io.h>
#include <stdint.h>

enum { A0 = 14, A1, A2, A3, A4, A5 };     // analog pins carry on after D13

// Always give these a fixed pin number: then each call becomes a single chip instruction.
#define PIN_FUNCTION static inline __attribute__((always_inline))

PIN_FUNCTION uint8_t pinBit(uint8_t pin) { return 1 << (pin < 8 ? pin : pin < 14 ? pin - 8 : pin - 14); }

PIN_FUNCTION void pinHigh(uint8_t pin) {
  if (pin < 8) PORTD |= pinBit(pin); else if (pin < 14) PORTB |= pinBit(pin); else PORTC |= pinBit(pin);
}
PIN_FUNCTION void pinLow(uint8_t pin) {
  if (pin < 8) PORTD &= ~pinBit(pin); else if (pin < 14) PORTB &= ~pinBit(pin); else PORTC &= ~pinBit(pin);
}
PIN_FUNCTION void pinOutput(uint8_t pin) {
  if (pin < 8) DDRD |= pinBit(pin); else if (pin < 14) DDRB |= pinBit(pin); else DDRC |= pinBit(pin);
}
PIN_FUNCTION void pinInputPullup(uint8_t pin) {
  if (pin < 8) DDRD &= ~pinBit(pin); else if (pin < 14) DDRB &= ~pinBit(pin); else DDRC &= ~pinBit(pin);
  pinHigh(pin);
}
PIN_FUNCTION bool pinIsHigh(uint8_t pin) {
  return (pin < 8 ? PIND : pin < 14 ? PINB : PINC) & pinBit(pin);
}
