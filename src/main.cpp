#include <Arduino.h>
#include <avr/io.h>
#include <avr/pgmspace.h>
#include <Adafruit_NeoPixel.h>

#define LED_PIN    6      // Data pin connected to the NeoPixel
#define LED_COUNT  12      // Number of pixels in the ring

//#include <avr/pgmspace.h>
//https://github.com/kosme/fix_fft

#define WINDOW_SIZE 512
#define OVERLAP 256
#define SAMPLE_RATE 2048
#define MIN_TAU 8
#define MAX_TAU 78
#define BUFFER_SIZE (WINDOW_SIZE + MAX_TAU)

#define NOISE      0
#define A          1
#define A_SHARP_B_FLAT 2
#define B          3
#define C          4
#define C_SHARP_D_FLAT 5
#define D          6
#define D_SHARP_E_FLAT 7
#define E          8
#define F_T          9
#define F_SHARP_G_FLAT 10
#define G          11
#define G_SHARP_A_FLAT 12

Adafruit_NeoPixel pixel(LED_COUNT, LED_PIN, NEO_GRB + NEO_KHZ800);
uint8_t red, green, blue;

uint16_t delayval = 50; // animation step delay in ms

void light_leds(uint8_t key) {
    
        //count up the pixels one by one
        for(int i=0; i<key; i++) {
            //generate_random_color(&red, &green, &blue);
            float t = (float)i / (LED_COUNT - 1);
            red   = (uint8_t)(0   + t * (128 - 0));
            green = (uint8_t)(255 + t * (0   - 255));
            blue  = (uint8_t)(0   + t * (128 - 0));

            pixel.setPixelColor(i, pixel.Color(red, green, blue)); // Set pixel to gradient color
            pixel.show();                                  // Update the strip
            // draw tail
            for (int k = 1; k <= key; k++) {
                int idx = i - k;
                if (idx < 0) break;

                float fade = 1.0 - (float)k / (key + 1);
                uint8_t r = red   * fade;
                uint8_t g = green * fade;
                uint8_t b = blue  * fade;

                pixel.setPixelColor(idx, pixel.Color(r, g, b));
            }

            pixel.show();
            delay(delayval);

        }
        //count down the pixels one by one
        for(int i=key-1; i>=0; i--) {
        // generate_random_color(&red, &green, &blue);
            float t = (float)i / (LED_COUNT - 1);
            red   = (uint8_t)(0   + t * (128 - 0));
            green = (uint8_t)(255 + t * (0   - 255));
            blue  = (uint8_t)(0   + t * (128 - 0));
            pixel.setPixelColor(i, pixel.Color(red, green, blue)); // Set pixel to gradient color
            pixel.show();                                   // Update the strip
            delay(delayval/2);                                    // Wait for a bit
            pixel.setPixelColor(i, pixel.Color(0, 0, 0));   // Turn off pixel
            pixel.show();
            delay(delayval/4);
        }
}

// Piano key frequencies in Hz (rounded to nearest int)
// Index 0 = noise
const int16_t piano_key_freqs[] PROGMEM = {
    0,     // noise
    28,    // A0
    29,    // A#0/Bb0
    31,    // B0
    33,    // C1
    35,    // C#1/Db1
    37,    // D1
    39,    // D#1/Eb1
    41,    // E1
    44,    // F1
    46,    // F#1/Gb1
    49,    // G1
    52,    // G#1/Ab1
    55,    // A1
    58,    // A#1/Bb1
    62,    // B1
    65,    // C2
    69,    // C#2/Db2
    73,    // D2
    78,    // D#2/Eb2
    82,    // E2
    87,    // F2
    93,    // F#2/Gb2
    98,    // G2
    104,   // G#2/Ab2
    110,   // A2
    117,   // A#2/Bb2
    123,   // B2
    131,   // C3
    139,   // C#3/Db3
    147,   // D3
    156,   // D#3/Eb3
    165,   // E3
    175,   // F3
    185,   // F#3/Gb3
    196,   // G3
    208,   // G#3/Ab3
    220,   // A3
    233,   // A#3/Bb3
    247,   // B3
    262,   // C4 (Middle C)
    277,   // C#4/Db4
    294,   // D4
    311,   // D#4/Eb4
    330,   // E4
    349,   // F4
    370,   // F#4/Gb4
    392,   // G4
    415,   // G#4/Ab4
    440,   // A4
    466,   // A#4/Bb4
    494,   // B4
    523,   // C5
    554,   // C#5/Db5
    587,   // D5
    622,   // D#5/Eb5
    659,   // E5
    698,   // F5
    740,   // F#5/Gb5
    784,   // G5
    831,   // G#5/Ab5
    880,   // A5
    932,   // A#5/Bb5
    988,   // B5
    1047,  // C6
    1109,  // C#6/Db6
    1175,  // D6
    1245,  // D#6/Eb6
    1319,  // E6
    1397,  // F6
    1480,  // F#6/Gb6
    1568,  // G6
    1661,  // G#6/Ab6
    1760,  // A6
    1865,  // A#6/Bb6
    1976,  // B6
    2093,  // C7
    2217,  // C#7/Db7
    2349,  // D7
    2489,  // D#7/Eb7
    2637,  // E7
    2794,  // F7
    2960,  // F#7/Gb7
    3136,  // G7
    3322,  // G#7/Ab7
    3520,  // A7
    3729,  // A#7/Bb7
    3951,  // B7
    4186   // C8
};



int8_t buffer[BUFFER_SIZE];
int8_t realBuffer[BUFFER_SIZE];
uint16_t bufferIndex = 0;
bool bufferFull = false;
char stringBuffer[100];

ISR(TIMER1_COMPA_vect) {
  // Start ADC conversion
  ADCSRA |= (1 << ADSC);
}

ISR(ADC_vect) {
  // Read ADC result (10-bit, 0–1023)
  //uint16_t raw = ADC;
  //buffer[bufferIndex++] = (int16_t)raw;
  int16_t raw = (uint16_t) ADCH; // since left adjusted, read high byte only
  raw = raw - 128; // convert 0-255 to -128 to 127
  buffer[bufferIndex++] = raw;
  if (bufferIndex >= BUFFER_SIZE) {
    bufferIndex = 0;
    bufferFull = true;
    // Copy completed frame to realBuffer for processing in loop()
    //void *memcpy(void *dest, const void *src, size_t n);
    memcpy(realBuffer, buffer, BUFFER_SIZE * sizeof(int8_t));
    //memmove(buffer, buffer + OVERLAP, (BUFFER_SIZE-OVERLAP) * sizeof(int8_t));

  }
}



int16_t acf(int8_t * real, int16_t tau) {
    int16_t res = 0;
    for(int16_t i = 0; i < WINDOW_SIZE; i++) {
        res += real[i] * real[i + tau] >> 4;
    }
    return res;
}

int16_t find_best_tau(int8_t * real) {
    int16_t best_acf = 0;
    int16_t best_tau = -1;
    int16_t acf_0 = acf(real,0);
    for(int16_t tau = MIN_TAU; tau <= MAX_TAU; tau++) {
        int16_t current_acf = acf(real, tau);
        if(current_acf > best_acf) {
            best_acf = current_acf;
            best_tau = tau;
        }
    }
    if(2 * best_acf > acf_0) {
        return best_tau;
    } else {
        return -1;
    }
}


uint8_t getMainKey(uint16_t keyIndex) {
    // noise index
    if (keyIndex == 0) return NOISE;

    switch (keyIndex % 12) {
        case 1: return A;          // A
        case 2: return A_SHARP_B_FLAT;  // A#/Bb
        case 3: return B;          // B
        case 4: return C;          // C
        case 5: return C_SHARP_D_FLAT;  // C#/Db
        case 6: return D;          // D
        case 7: return D_SHARP_E_FLAT;  // D#/Eb
        case 8: return E;          // E
        case 9: return F_T;          // F
        case 10: return F_SHARP_G_FLAT; // F#/Gb
        case 11: return G;         // G
        case 0: return G_SHARP_A_FLAT; // G#/Ab

        default:
            return NOISE; // unreachable with %12, but safe fallback
    }
}


int16_t lookupClosestKey(int16_t freq) {
    int16_t closest_index = 0;
    int min_diff = 32767; // large initial value

    // loop through all keys (skip index 0 = noise)
    for (uint16_t i = 1; i < sizeof(piano_key_freqs)/sizeof(piano_key_freqs[0]); i++) {
      int16_t key_freq = (int16_t) pgm_read_word(&(piano_key_freqs[i]));  
      int16_t diff = abs(freq - key_freq);
        if (diff < min_diff) {
            min_diff = diff;
            closest_index = i;
        }
    }

    // If frequency is below ~20 Hz, treat as noise
    if (freq < 20) {
        return 0;
    }

    return closest_index;
}


void setup() {
  Serial.begin(115200);
  Serial.println("Starting Audio Frequency Detector...");
  // --- Configure ADC ---
  //ADMUX = (1 << REFS0);       // Reference = AVcc, input = ADC0 (A0)
  ADMUX = (1 << REFS0)    // AVcc as reference
      | (1 << ADLAR)    // Left adjust result
      | (0 << MUX0);    // Select ADC0 channel
  
  //1.1 reference voltage, 8 bit resolution, ADC0
  //ADMUX = (1 << REFS1) | (1 << REFS0) | (1 << ADLAR)  | (0 << MUX0); 
  //ADMUX = (1 << REFS1) | (1 << REFS0)  | (0 << MUX0);

  ADCSRA = (1 << ADEN)        // Enable ADC
         | (1 << ADIE)        // Enable ADC interrupt
         | (1 << ADPS2) | (1 << ADPS1) | (1 << ADPS0); // Prescaler = 128 → 125kHz ADC clock

  // --- Configure Timer1 for SAMPLE_RATE (2048 Hz) ---
  cli();
  TCCR1A = 0;
  TCCR1B = 0;
  TCNT1  = 0;
  OCR1A = (16000000 / (8 * SAMPLE_RATE)) - 1; // 975
  TCCR1B |= (1 << WGM12);   // CTC mode
  TCCR1B |= (1 << CS11);    // Prescaler = 8
  TIMSK1 |= (1 << OCIE1A);  // Enable compare interrupt
  sei();

  DDRB |= (1 << PB0) | (1 << PB1) | (1 << PB2) | (1 << PB3); // Set PB0, PB1, PB2, PB3 as output (for debugging)

    pixel.setBrightness(10); // Set brightness to about 4% (max = 255)
    pixel.begin();        // Initialize the NeoPixel
    pixel.show();         // Turn off all pixels at start

}

void loop() {
  //static uint16_t lastFrequency = 0;
  if (bufferFull) {
    bufferFull = false;
    Serial.println("\r\nBUFFER FULL:");
    
    int16_t power = 0;
    for (int i = 0; i < BUFFER_SIZE; i++) { 
        power += (int16_t)(realBuffer[i] * realBuffer[i]) >> 4;
    }
    
    sprintf(stringBuffer, "Power: %d\n", power);
    Serial.print(stringBuffer);


    int16_t best_freq = SAMPLE_RATE / find_best_tau(realBuffer);
    int16_t closestKey = lookupClosestKey(best_freq);
    if(best_freq < 0) {
        sprintf(stringBuffer, "Power: %d, freq: Noise\n", power);
        delay(100); // small delay to avoid overwhelming serial output

    } else if(power > 100) {
        sprintf(stringBuffer, "Power: %d, freq: %d, closest key: %d\n", power, best_freq, closestKey);
        light_leds(getMainKey(closestKey));
    } else {
        sprintf(stringBuffer, "Power: %d, freq: Noise\n", power);
        delay(100); // small delay to avoid overwhelming serial output
    }
    Serial.print(stringBuffer);

    
  }
}
