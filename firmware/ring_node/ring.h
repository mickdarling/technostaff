/* The small processor in the camera ring: eight distance sensors, the motion sensor and the infrared lamps. With a
 * floor mirror (#88, #97) also five distance sensors below the grip, which watch the floor at the staff's foot (#101).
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
#ifndef RING_FEET
#define RING_FEET 0u /* sensors below the grip: none for the crown that gets built first, 5 with a floor mirror */
#endif
#define RING_ALL (RING_SENSORS + RING_FEET)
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
    X(STALL_MS, 5000, "a sensor core that hangs this long restarts the processor")                                   \
    X(FOOT_MARGIN_MM, 100, "below the grip: this much nearer than the empty floor is somebody")                        \
    X(FOOT_AHEAD_MM, 150, "below the grip: report them this much nearer, for a head in front of the body")            \
    X(FOOT_SLACK_MM, 250, "below the grip: this much farther than the floor means the staff is not in its dock")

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
    volatile uint32_t said[RING_ALL]; /* number of readings so far, times 65536, plus the nearest distance in mm */
    volatile uint32_t turns;              /* grows while the sensor core runs */
    volatile uint32_t loads;              /* how often any sensor has been loaded */
} ring_shared_t;

typedef struct {
    ring_shared_t *out;
    uint32_t next;
    uint32_t up[RING_ALL], heard_at[RING_ALL];    /* running; time of its last reading */
    uint32_t tried[RING_ALL], tried_at[RING_ALL]; /* loaded at least once; when */
    uint32_t wait_ms[RING_ALL];
    uint16_t doubt[RING_ALL], count[RING_ALL];
} ring_eyes_t;

typedef struct {
    const ring_shared_t *eyes;
    link_rx_t computer;
    uint32_t count[RING_ALL], mm[RING_ALL], at[RING_ALL], heard[RING_ALL];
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

/* The same for a sensor below the grip, which looks down at the floor: how far from the staff's axis the nearest
 * somebody is, in mm, less FOOT_AHEAD_MM. Somebody is whatever comes FOOT_MARGIN_MM nearer than the empty floor. 0 if
 * the floor is farther than it should be: then the staff is not standing in its dock. 0 also if a zone sees nothing in
 * two readings running: a covered window, or a floor too dark to see, hides whoever is there as well. */
uint32_t ring_foot(const ring_zone_t zone[RING_ZONES], uint16_t *doubt);

const char *ring_setting_name(uint32_t i);
const char *ring_setting_text(uint32_t i);
uint32_t ring_setting(uint32_t i);

#endif
