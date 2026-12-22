#pragma once
#include <stdio.h>
#include <stdint.h>
#define PROGMEM
#define PSTR(text) text
#define pgm_read_byte(address) (*(const uint8_t *)(address))
inline char *dtostrf(double v, int width, int decimals, char *out) { sprintf(out, "%*.*f", width, decimals, v); return out; }
