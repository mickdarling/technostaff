/* What to say to the motion sensor next, and what its answers mean: an LSM6DSOX at address 0x6a. The port carries the
 * messages, one every 5 ms. Nothing here touches hardware, so the simulated staff runs the same lines.
 *
 * Every time the power comes, the sensor proves that its gyroscope can hear: a deaf one, whose numbers still tremble,
 * would look healthy and let the staff fall. It pushes its own moving parts, and the answer has to be right on all three
 * axes. Until then it reports nothing, and the board does not arm. Limits and times are those of ST's own example,
 * lsm6dsox_self_test.c. */
#ifndef MOTION_H
#define MOTION_H

#include <stdint.h>

#include "interlock_fsm.h"

#define MOTION_ADDRESS 0x6au
#define MOTION_FROM 0x22u /* the first of its twelve numbers: turning about X, Y, Z, then acceleration */
#define MOTION_BYTES 12u

typedef struct {
    uint32_t step, count;
    int32_t still[3], pushed[3]; /* sums of raw readings, without and with the push */
    uint32_t failures;           /* self-tests without the right answer, one after the other */
} motion_t;

/* 1: write these two bytes, a register and its value. 0: read MOTION_BYTES from MOTION_FROM. */
int motion_ask(const motion_t *m, uint8_t set[2]);
/* After every message. ``ok``: the sensor took it. 1: ``in`` holds a new reading. */
int motion_told(motion_t *m, int ok, const uint8_t raw[MOTION_BYTES], ilk_in_t *in);

#endif
