/* The small processor in the camera ring: eight distance sensors, the motion sensor and the infrared lamps.
 *
 * Two loops on two cores. Loading a sensor takes about two seconds, and that must never hold up the motion sensor, the
 * lamps or the line to the interlock.
 *
 *   sensor core   ring_eyes_step()   one sensor at a time: load it, ask it, read it, load it again if it falls silent
 *   main core     ring_main_step()   once a millisecond: report, pass on motion, look after the lamps
 *
 * Its rule: a reading that is old, missing or in doubt is never sent as good news.
 */
#ifndef RING_H
#define RING_H

#include <stdint.h>

#include "../interlock_mcu/link.h"

#define RING_SENSORS 8u
#define RING_ZONES 16u    /* each sensor sees 4 x 4 zones; 8 x 8 at this rate would fill the bus */
#define RING_FAR_MM 4000u /* nothing in sight: as far as the sensor can see */

#define RING_SETTINGS_TABLE(X)                                                                                         \
    X(PERIOD_MS, 67, "between two readings of one sensor")                                                             \
    X(ASK_MS, 55, "after a reading, leave the sensor alone for this long")                                             \
    X(FRESH_MS, 120, "an older reading counts as no answer")                                                           \
    X(SILENT_MS, 400, "after this long without a reading, load the sensor again")                                      \
    X(RETRY_MS, 1000, "first wait between two loads of the same sensor; doubles each time")                            \
    X(RETRY_MOST_MS, 32000, "longest wait between two loads")                                                          \
    X(SEND_MS, 20, "between two frames to the interlock")                                                              \
    X(REPORT_MS, 50, "between two full reports to the computer")                                                       \
    X(LAMP_MS, 500, "lamps go out this long after the computer last asked for them")                                   \
    X(LAMP_MOST, 60, "brightest the lamps may be set, in percent")                                                     \
    X(STALL_MS, 5000, "a sensor core that hangs this long restarts the processor")

enum {
#define X(name, value, text) RING_##name = value,
    RING_SETTINGS_TABLE(X)
#undef X
};

typedef struct {
    uint8_t targets, status; /* as ST's driver gives them */
    int16_t mm;
} ring_zone_t;

typedef struct {
    uint32_t at_us;
    int16_t gyro[3], accel[3];
} ring_motion_t;

/* Written by the sensor core and read by the other. Each word is written whole, so no lock is needed. */
typedef struct {
    volatile uint32_t said[RING_SENSORS]; /* number of readings so far, times 65536, plus the nearest distance in mm */
    volatile uint32_t turns;              /* grows while the sensor core runs */
    volatile uint32_t loads;              /* how often any sensor has been loaded */
} ring_shared_t;

typedef struct {
    ring_shared_t *out;
    uint32_t next;
    uint32_t up[RING_SENSORS], heard_at[RING_SENSORS];    /* running; time of its last reading */
    uint32_t tried[RING_SENSORS], tried_at[RING_SENSORS]; /* loaded at least once; when */
    uint32_t wait_ms[RING_SENSORS];
    uint16_t doubt[RING_SENSORS], count[RING_SENSORS];
} ring_eyes_t;

typedef struct {
    const ring_shared_t *eyes;
    link_rx_t computer;
    uint32_t count[RING_SENSORS], mm[RING_SENSORS], at[RING_SENSORS], heard[RING_SENSORS];
    uint32_t sent_at, report_at, turns, turned_at;
    uint32_t lamp, lamp_at;
    uint8_t frames, reports, motions;
} ring_main_t;

void ring_eyes_start(ring_eyes_t *e, ring_shared_t *shared);
void ring_eyes_step(ring_eyes_t *e);
void ring_main_start(ring_main_t *m, const ring_shared_t *shared, uint32_t now);
void ring_main_step(ring_main_t *m, uint32_t now);

/* Nearest target of one reading in mm. A zone whose measurement is in doubt counts only if the reading before was in
 * doubt there too; ``doubt`` remembers which were. */
uint32_t ring_nearest(const ring_zone_t zone[RING_ZONES], uint16_t *doubt);

const char *ring_setting_name(uint32_t i);
const char *ring_setting_text(uint32_t i);
uint32_t ring_setting(uint32_t i);

#endif
