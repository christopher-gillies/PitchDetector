// serial.h - text to and from the computer over USB, at 115200 baud.
//
//   serialStart();                          // once, at the start
//   serialPrint_P(PSTR("Ready"));           // fixed text. PSTR keeps it in program space, not in memory
//   serialPrint(buffer);                    // text in memory
//   serialNumber(82.41, 2);                 // a number with 2 decimals
//   serialNewLine();
//   char c = serialRead();                  // the next letter sent to us, or 0 if there is none
//
// Each letter takes 87 us, and the program waits for it. Up to 2 letters sent to us are kept until
// serialRead() is called.
#pragma once
#include <stdint.h>
#include <avr/pgmspace.h>

void serialStart();
void serialLetter(char c);
void serialPrint(const char *text);
void serialPrint_P(const char *text);
void serialNumber(float value, uint8_t decimals);
void serialNewLine();
char serialRead();
