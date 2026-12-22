// screen.h - the 1.8" color screen (ST7735, 160 x 128), lying on its side.
//
//   screenStart();                               // once, at the start. Takes 1.2 seconds
//   screenClear(BLACK);
//   screenFill(10, 20, 50, 5, RED);              // a rectangle: left, top, width, height
//   screenAt(10, 40, 2, WHITE);                  // where the next text goes, its size and its color
//   screenPrint_P(PSTR("Hello"));                // fixed text. PSTR keeps it in program space
//   screenPrint(buffer);                         // text in memory
//
// 0,0 is the top left corner. A letter is 6 x 8 pixels at size 1, 12 x 16 at size 2, and so on, with a
// black background, so new text covers the old. A letter that does not fit on the screen is left out.
//
// Wiring: SCL = D13, SDA = D11, A0 = D9, RESET = D8, CS = GND, all through a 5 V to 3.3 V level shifter.
// D11 and D13 are fixed by the chip. Leave D10 unconnected.
#pragma once
#include <stdint.h>
#include <avr/pgmspace.h>

#ifndef SCREEN_A0
#define SCREEN_A0 9
#endif
#ifndef SCREEN_RESET
#define SCREEN_RESET 8
#endif
// If the picture is wrong, add one of these to build_flags in platformio.ini:
//   -DSCREEN_UPSIDE_DOWN      turns the picture around
//   -DSCREEN_GREEN_TAB        stray pixels at the edges
//   -DSCREEN_SWAP_RED_BLUE    red shows as blue

#define SCREEN_WIDTH 160
#define SCREEN_HEIGHT 128

// Colors are 16 bits: 5 red, 6 green, 5 blue. COLOR(255, 0, 0) is red.
#define COLOR(r, g, b) ((uint16_t)(((r) >> 3) << 11 | ((g) >> 2) << 5 | (b) >> 3))
#define BLACK 0x0000
#define WHITE 0xFFFF

void screenStart();
void screenClear(uint16_t color);
void screenFill(int16_t left, int16_t top, int16_t width, int16_t height, uint16_t color);
void screenAt(int16_t left, int16_t top, uint8_t size, uint16_t color);
void screenLetter(char c);
void screenPrint(const char *text);
void screenPrint_P(const char *text);
