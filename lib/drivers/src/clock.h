// clock.h - how much time has passed.
//
//   clockStart();                           // once, at the start. Also turns interrupts on
//   uint32_t t = millis();                  // milliseconds since then
//   if (millis() - t > 1500) ...            // subtract like this: stays right when it wraps to 0 (49 days)
//   waitMs(10);                             // do nothing for 10 ms
//
// Uses Timer0. millis() stands still while interrupts are off; waitMs() does not need them.
#pragma once
#include <stdint.h>

void clockStart();
uint32_t millis();
void waitMs(uint16_t ms);
