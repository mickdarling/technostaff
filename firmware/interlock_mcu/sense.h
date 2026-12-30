/* Turns raw pin readings into what the interlock wants: photodiode pulses into gaps, ADC counts into degrees. */
#ifndef SENSE_H
#define SENSE_H

#include <stdint.h>

#include "interlock_fsm.h"

/* One photodiode. sense_pulse() runs in the timer's interrupt, about 50,000 times a second at most. */
typedef struct {
    volatile uint32_t edges, last_us, longest_us;
} sense_light_t;

void sense_pulse(sense_light_t *p, uint32_t at_us);
/* Once a millisecond, with that interrupt masked. ``high`` is the pin's level now. */
void sense_take(sense_light_t *p, uint32_t now_us, int high, ilk_light_t *out);

/* 10 kohm NTC, B = 3977 K (Vishay NTCLE100E3103), to ground with 10 kohm to the ADC's reference; 12 bits.
 * Tenths of a degree, or ILK_TEMP_BAD for an open or shorted sensor. */
int32_t sense_ntc(uint32_t counts);

#endif
