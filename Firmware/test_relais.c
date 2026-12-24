#define F_CPU 1000000UL
#include <avr/io.h>
#include <avr/power.h>
#include <util/delay.h>

/* R6 bench test with motor disconnected and factory internal oscillator. */
int main(void)
{
    PORTB = 0;
    DDRB = _BV(PB0) | _BV(PB1);
    clock_prescale_set(clock_div_8);

    _delay_ms(2000);
    PORTB = _BV(PB1); /* K1 */
    _delay_ms(1500);
    PORTB = 0;
    _delay_ms(2000);
    PORTB = _BV(PB0); /* K2 */
    _delay_ms(1500);
    PORTB = 0;

    for (;;) {
        /* One sequence per power cycle. */
    }
}