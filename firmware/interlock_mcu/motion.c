#include "motion.h"

/* Either a register and what to write into it, or a number of readings: thrown away while the sensor settles, or summed
 * up. 208 readings a second, so 24 are at least 115 ms; ST waits 100. */
enum { SETTLE = 1, STILL, PUSHED };
#define SUMMED 8

static const struct {
    uint8_t at, value, kind, times;
} STEPS[] = {
    {0x12, 0x44, 0, 0},         /* both bytes of a number from the same moment */
    {0x14, 0x00, 0, 0},         /* no push, in case a reset came in the middle of one */
    {0x10, 0x58, 0, 0},         /* acceleration: 208 a second, 4 g */
    {0x11, 0x5c, 0, 0},         /* turning: 208 a second, 2,000 degrees a second */
    {0, 0, SETTLE, 24},
    {0, 0, STILL, SUMMED},
    {0x14, 0x04, 0, 0},         /* push the gyroscope */
    {0, 0, SETTLE, 24},
    {0, 0, PUSHED, SUMMED},
    {0x14, 0x00, 0, 0},
    {0x11, 0x54, 0, 0},         /* turning: 500 degrees a second */
    {0, 0, SETTLE, 24},
};
#define DONE (sizeof STEPS / sizeof STEPS[0])

static int32_t word(const uint8_t *b) {
    int32_t v = b[1] << 8 | b[0];
    return v > 32767 ? v - 65536 : v;
}

int motion_ask(const motion_t *m, uint8_t set[2]) {
    if (m->step >= DONE || STEPS[m->step].kind) return 0;
    set[0] = STEPS[m->step].at, set[1] = STEPS[m->step].value;
    return 1;
}

static void again(motion_t *m) {
    m->step = m->count = 0;
    for (int i = 0; i < 3; i++) m->still[i] = m->pushed[i] = 0;
}

/* 150 to 700 degrees a second on each axis, at 0.07 for a count. */
static int heard(const motion_t *m) {
    for (int i = 0; i < 3; i++) {
        int32_t by = (m->pushed[i] - m->still[i]) / SUMMED;
        if (by < 0) by = -by;
        if (by < 2143 || by > 10000) return 0;
    }
    return 1;
}

int motion_told(motion_t *m, int ok, const uint8_t raw[MOTION_BYTES], ilk_in_t *in) {
    uint32_t any = 0, kind = m->step < DONE ? STEPS[m->step].kind : 0;
    if (m->step < DONE && !kind) {
        if (ok) m->step++;
        else again(m);
        return 0;
    }
    if (!ok) return 0;
    for (uint32_t i = 0; i < MOTION_BYTES; i++) any |= raw[i];
    if (!any) { /* it lost its supply for a moment and has come back asleep */
        again(m);
        return 0;
    }
    if (m->step >= DONE) {
        /* The board stands on end in the sled: its long side, the sensor's Y, points up. Check on the bench. A quarter
         * turn about X takes that to the staff's Z, and the sensor's Z to the staff's -Y. Without the minus it would be
         * a mirror image: no matter for a lean, but the gyroscope would count every turn backwards. */
        in->gx = word(raw), in->gy = -word(raw + 4), in->gz = word(raw + 2);
        in->ax = word(raw + 6) / 2, in->ay = -word(raw + 10) / 2, in->az = word(raw + 8) / 2; /* 0.122 mg a count */
        return 1;
    }
    for (int i = 0; i < 3; i++) {
        if (kind == STILL) m->still[i] += word(raw + 2 * i);
        if (kind == PUSHED) m->pushed[i] += word(raw + 2 * i);
    }
    if (++m->count < STEPS[m->step].times) return 0;
    m->count = 0;
    m->step++;
    if (kind == PUSHED) {
        if (heard(m)) m->failures = 0;
        else m->failures++, again(m);
    }
    return 0;
}
