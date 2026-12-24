/* AntennaDrive 12V R6: ANT input test with the motor disconnected. */
#define F_CPU 1000000UL
#include <avr/io.h>
#include <avr/power.h>
#include <avr/wdt.h>
#include <stdbool.h>
#include <stdint.h>

enum {
    RELAY_K1 = _BV(PB1),
    RELAY_K2 = _BV(PB0),
    ANT_INPUT = _BV(PB2),
    ANT_FILTER_MS = 25,
    POWER_SETTLE_MS = 250,
};

int main(void)
{
    PORTB = 0;
    DDRB = RELAY_K1 | RELAY_K2;
    MCUSR &= (uint8_t)~_BV(WDRF);
    wdt_disable();
    clock_prescale_set(clock_div_8);

    /* Timer0 CTC: sample ANT once per millisecond at 1 MHz. */
    TCCR0A = _BV(WGM01);
    OCR0A = 124;
    TIFR = _BV(OCF0A);
    TCCR0B = _BV(CS01);

    uint8_t settle_ms = 0;
    uint8_t ant_samples = 0;
    bool ant_raw_previous = false;

    for (;;) {
        while (!(TIFR & _BV(OCF0A))) {}
        TIFR = _BV(OCF0A);

        bool ant_raw = (PINB & ANT_INPUT) != 0;
        if (ant_raw != ant_raw_previous) {
            ant_raw_previous = ant_raw;
            ant_samples = 1;
        } else if (ant_samples < ANT_FILTER_MS) {
            ++ant_samples;
        }

        if (settle_ms < POWER_SETTLE_MS) {
            ++settle_ms;
            continue;
        }

        if (ant_samples >= ANT_FILTER_MS) {
            PORTB = ant_raw ? RELAY_K1 : 0;
        }
    }
}
