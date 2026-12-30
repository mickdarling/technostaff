#include "sense.h"

void sense_pulse(sense_light_t *p, uint32_t at_us) {
    uint32_t gap = at_us - p->last_us;
    if (gap > p->longest_us) p->longest_us = gap;
    p->last_us = at_us;
    p->edges++;
}

void sense_take(sense_light_t *p, uint32_t now_us, int high, ilk_light_t *out) {
    uint32_t open = now_us - p->last_us; /* the gap that is still running */
    out->edges = p->edges;
    out->gap_us = open > p->longest_us ? open : p->longest_us;
    out->high_us = high ? open : 0; /* no new pulse since then, and still light: it never went dark */
    if (open > 0x40000000u) p->last_us = now_us - 0x40000000u; /* dark for minutes: keep the difference from wrapping */
    p->edges = 0;
    p->longest_us = 0;
}

/* ADC counts at -20, -10, ... 120 degrees; tests/test_firmware.py recomputes them. */
static const uint16_t NTC[] = {3746, 3502, 3163, 2743, 2280, 1824, 1415, 1076, 809, 607, 456, 345, 263, 202, 157};
#define NTC_N (sizeof NTC / sizeof NTC[0])

int32_t sense_ntc(uint32_t counts) {
    if (counts > 4000 || counts < 60) return ILK_TEMP_BAD;
    if (counts >= NTC[0]) return -200;
    for (uint32_t i = 1; i < NTC_N; i++) {
        if (counts >= NTC[i]) {
            int32_t span = NTC[i - 1] - NTC[i], into = NTC[i - 1] - (int32_t)counts;
            return -200 + 100 * (int32_t)(i - 1) + (100 * into + span / 2) / span;
        }
    }
    return 1200;
}
