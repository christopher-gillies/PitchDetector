#pragma once
#include "io.h"
#define ISR(name) void name()                 // the test calls it like a normal function
inline void sei() { SREG |= 0x80; }
inline void cli() { SREG &= 0x7F; }
