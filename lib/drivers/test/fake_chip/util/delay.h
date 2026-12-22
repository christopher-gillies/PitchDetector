#pragma once
#include "../avr/io.h"
inline void _delay_ms(double ms) { waited += ms; if (!steps.empty()) steps.back().waitAfter += ms; }
