// A pretend ATmega328P for driver_test.cpp. The registers are plain variables, except the three that
// do something when used: SPDR and UDR0 write down what is sent, and UCSR0A says if a letter waits.
#pragma once
#include <stdint.h>
#include <string>
#include <vector>
#define _BV(bit) (1 << (bit))

inline uint8_t PORTB, PORTC, PORTD, DDRB, DDRC, DDRD, PINB, PINC, PIND;
inline uint8_t SPCR, TCCR0A, TCCR0B, TCNT0, OCR0A, TIMSK0, UCSR0B, UCSR0C, SREG;
inline uint16_t UBRR0;
enum { SPE = 6, MSTR = 4, SPI2X = 0, SPIF = 7, WGM01 = 1, CS00 = 0, CS01 = 1, OCIE0A = 1,
       U2X0 = 1, UDRE0 = 5, RXC0 = 7, UCSZ00 = 1, UCSZ01 = 2, TXEN0 = 3, RXEN0 = 4 };

// What went to the screen: every command with its data, and the waits in between.
struct Step { int command; std::vector<uint8_t> data; double waitAfter; };
inline std::vector<Step> steps;
inline double waited;                         // milliseconds, in all
inline std::string sent, waiting;             // serial letters out, and letters for the program to read

struct SpiData { void operator=(uint8_t byte) {
  if (PORTB & 2) steps.back().data.push_back(byte);       // screen pin A0 (D9) high = data
  else steps.push_back({ byte, {}, 0 });
} };
inline SpiData SPDR;
struct SpiStatus { uint8_t set; void operator=(uint8_t v) { set = v; } operator uint8_t() { return set | _BV(SPIF); } };
inline SpiStatus SPSR;                        // a byte is always sent at once

struct SerialData {
  void operator=(char c) { sent += c; }
  operator char() { char c = waiting[0]; waiting.erase(0, 1); return c; }
};
inline SerialData UDR0;
struct SerialStatus { uint8_t set; void operator=(uint8_t v) { set = v; }
  operator uint8_t() { return set | _BV(UDRE0) | (waiting.empty() ? 0 : _BV(RXC0)); } };
inline SerialStatus UCSR0A;
