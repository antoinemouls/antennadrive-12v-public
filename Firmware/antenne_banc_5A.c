/* PCB antenne R6 - firmware de banc. Oscillateur interne usine 8 MHz. */
#define F_CPU 1000000UL
#include <avr/io.h>
#include <avr/power.h>
#include <avr/wdt.h>
#include <stdbool.h>
#include <stdint.h>

#ifndef OVERCURRENT_ADC
#define OVERCURRENT_ADC 51 /* ~5 A a 5 V et 50 mOhm. A etalonner. */
#endif
#ifndef OVERCURRENT_UP_ADC
#define OVERCURRENT_UP_ADC OVERCURRENT_ADC
#endif
#ifndef OVERCURRENT_DOWN_ADC
#define OVERCURRENT_DOWN_ADC OVERCURRENT_ADC
#endif
#ifndef OVERCURRENT_MS
#define OVERCURRENT_MS 15
#endif
#ifndef MAX_RUN_UP_MS
#define MAX_RUN_UP_MS 8000
#endif
#ifndef MAX_RUN_DOWN_MS
#define MAX_RUN_DOWN_MS 8000
#endif

_Static_assert(OVERCURRENT_UP_ADC > 0 && OVERCURRENT_UP_ADC <= 1023, "Up threshold out of range");
_Static_assert(OVERCURRENT_DOWN_ADC > 0 && OVERCURRENT_DOWN_ADC <= 1023, "Down threshold out of range");
_Static_assert(MAX_RUN_UP_MS > 0 && MAX_RUN_UP_MS <= UINT16_MAX, "Up duration out of range");
_Static_assert(MAX_RUN_DOWN_MS > 0 && MAX_RUN_DOWN_MS <= UINT16_MAX, "Down duration out of range");

enum {
    RELAY_K1 = _BV(PB1),
    RELAY_K2 = _BV(PB0),
    RELAY_UP = RELAY_K1,   /* Hypothese a verifier sur le moteur. */
    RELAY_DOWN = RELAY_K2,
    ANT_FILTER_MS = 25,
    POWER_SETTLE_MS = 250,
    REVERSE_PAUSE_MS = 500,
    START_BLANK_MS = 50,
};

_Static_assert(POWER_SETTLE_MS <= UINT8_MAX, "POWER_SETTLE_MS must fit in settle_ms");
_Static_assert(OVERCURRENT_MS > 0 && OVERCURRENT_MS <= UINT8_MAX, "Overcurrent duration out of range");

typedef enum { WAITING, MOVING, REVERSAL_PAUSE } State;

static void drive(uint8_t relay)
{
    PORTB = (relay == RELAY_K1 || relay == RELAY_K2) ? relay : 0;
}

static uint16_t read_current(void)
{
    ADCSRA |= _BV(ADSC);
    while (ADCSRA & _BV(ADSC)) {}
    return ADC;
}

int main(void)
{
    PORTB = 0;
    DDRB = RELAY_K1 | RELAY_K2;
    MCUSR &= (uint8_t)~_BV(WDRF);
    wdt_disable();
    clock_prescale_set(clock_div_8);

    /* ADC3 = PB3, reference VCC, ADC clock 125 kHz. */
    ADMUX = _BV(MUX1) | _BV(MUX0);
    DIDR0 = _BV(ADC3D);
    ADCSRA = _BV(ADEN) | _BV(ADPS1) | _BV(ADPS0);
    (void)read_current();

    /* Timer0 CTC, 125 timer ticks per millisecond. */
    TCCR0A = _BV(WGM01);
    OCR0A = 124;
    TIFR = _BV(OCF0A);
    TCCR0B = _BV(CS01);

    State state = WAITING;
    uint16_t run_ms = 0, pause_ms = 0;
    uint8_t settle_ms = 0;
    uint8_t ant_samples = 0, high_current_ms = 0;
    bool ant_raw_previous = false, ant_stable = false;
    bool request_pending = true;

    for (;;) {
        while (!(TIFR & _BV(OCF0A))) {}
        TIFR = _BV(OCF0A);

        bool ant_raw = (PINB & _BV(PB2)) != 0;
        if (ant_raw != ant_raw_previous) {
            ant_raw_previous = ant_raw;
            ant_samples = 1;
        } else if (ant_samples < ANT_FILTER_MS) {
            ++ant_samples;
        }
        if (ant_samples >= ANT_FILTER_MS && ant_stable != ant_raw) {
            ant_stable = ant_raw;
            request_pending = true;
        }

        if (settle_ms < POWER_SETTLE_MS) {
            ++settle_ms;
            continue;
        }

        switch (state) {
        case MOVING:
            ++run_ms;
            if (request_pending || run_ms >= (ant_stable ? MAX_RUN_UP_MS : MAX_RUN_DOWN_MS)) {
                drive(0);
                state = REVERSAL_PAUSE;
                pause_ms = 0;
                break;
            }
            if (run_ms < START_BLANK_MS) {
                break;
            }
            if (read_current() >= (ant_stable ? OVERCURRENT_UP_ADC : OVERCURRENT_DOWN_ADC)) {
                ++high_current_ms;
            } else {
                high_current_ms = 0;
            }
            if (high_current_ms >= OVERCURRENT_MS) {
                drive(0);
                state = REVERSAL_PAUSE;
                pause_ms = 0;
            }
            break;

        case REVERSAL_PAUSE:
            if (++pause_ms >= REVERSE_PAUSE_MS) {
                state = WAITING;
            }
            break;

        case WAITING:
            if (request_pending && ant_samples >= ANT_FILTER_MS) {
                request_pending = false;
                run_ms = 0;
                high_current_ms = 0;
                drive(ant_stable ? RELAY_UP : RELAY_DOWN);
                state = MOVING;
            }
            break;
        }
    }
}
