/* The program of the two motor drivers. One B-G431B-ESC1 turns the mirror (pan), another tips it (tilt).
 *
 *   drive_step()   10,000 times a second, from a timer: read the angle, decide, set the three phases
 *   drive_order()  when a frame from the computer has arrived: where to, and whether to be on at all
 *   drive_report() every 5 ms: where the mirror is
 *
 * Its rules:
 *   - It pushes with a set voltage, never with a set current. The board's current sensors are made for 40 A, and one step
 *     of theirs is a tenth of what this motor needs. They only watch.
 *   - Whatever holds the mirror fast is stronger than the motor. After a tenth of a second it lets go.
 *   - An angle that is missing or in doubt is never used, and never reported as good.
 *   - No order for a while: it stops gently and stays. No order for long: it lets go.
 *
 * Nothing here can switch the laser on, and nothing here is relied on to switch it off.
 */
#ifndef DRIVE_H
#define DRIVE_H

#include <stdint.h>

#include "../interlock_mcu/link.h"

#define DRIVE_HZ 10000u
#define DRIVE_FULL 65535u /* duty of a phase that is high all the time */
#define DRIVE_SMOOTH 400u /* steps over which every move is rounded off */

enum { DRIVE_PAN, DRIVE_TILT, DRIVE_AXES };

/* What is the same for both axes. */
#define DRIVE_SETTINGS_TABLE(X)                                                                                        \
    X(QUIET_MS, 200, "no order for this long: stop gently and stay")                                                   \
    X(LET_GO_MS, 10000, "no order for this long: let go")                                                              \
    X(REPORT_MS, 5, "between two reports")                                                                             \
    X(MOST_MV, 3000, "the most it ever pushes with, in millivolts across a winding")                                   \
    X(ALIGN_MV, 2500, "voltage while it finds out how the magnets stand")                                              \
    X(RAMP_MS, 400, "time to bring that up")                                                                           \
    X(WALK_MS, 300, "time to lead the magnets a quarter period on")                                                    \
    X(REST_MS, 200, "time to let them come to rest")                                                                   \
    X(BLOCKED_MS, 100, "held fast for this long: let go")                                                              \
    X(SHAKE_MA, 286, "pushing back and forth by more current than this in a winding is shaking")                      \
    X(SHAKES_MOST, 12, "so many changes of direction like that, one soon after the other, are a fault")              \
    X(SHAKE_MS, 200, "the longest time between two of them")                                                         \
    X(BAD_MOST, 20, "so many bad readings one after the other are a fault")                                            \
    X(JUMP, 80, "a reading farther than this from the last is a bad one, in steps of the pan sensor")                  \
    X(FROZEN_MS, 200, "the pan sensor is noisy: the same number for so long means that it is dead")                    \
    X(BRAKE_MS, 1000, "after some faults the windings are shorted for this long, which slows the mirror")              \
    X(SUPPLY_LEAST_MV, 10000, "less than this is no battery")                                                          \
    X(SUPPLY_MOST_MV, 18000, "more than this is not our battery")                                                      \
    X(HOT_DC, 850, "board temperature that ends it, in tenths of a degree")                                            \
    X(AMPS_MOST_MA, 3000, "more current than this is a short circuit")                                                 \
    X(OHM_LEAST_MOHM, 1500, "less resistance than this in a winding is a short circuit")                               \
    X(OHM_MOST_MOHM, 12000, "more than this is a broken wire")                                                         \
    X(SETTLED_MS, 20, "on its mark for this long: settled, until it is twice as far off")

enum {
#define X(name, value, text) DRIVE_##name = value,
    DRIVE_SETTINGS_TABLE(X)
#undef X
};

/* What belongs to one axis. Angles are the motor shaft's: tipping the mirror by one degree moves the light by two. */
typedef struct {
    float turn;       /* rad; travel to each side of the middle that it uses */
    float speed;      /* rad/s, the fastest it goes */
    float gain;       /* rad/s2, how quickly it gets there */
    float inertia;    /* kg m2 of all that turns */
    float drag;       /* N m of friction that it expects */
    float kt;         /* N m per ampere of the winding's peak current; also V s per rad, over 1.5 */
    float stiff;      /* rad/s, how hard it holds on */
    float creep;      /* how eagerly it works against friction, as a share of what would make it ring */
    float watch;      /* rad/s, how quickly it believes the sensor */
    float settled;    /* rad; nearer than this is on the mark */
    float behind;     /* rad; farther from its mark than this means held fast */
    float search;     /* rad/s, while it looks for the sensor's zero */
    uint32_t bits;    /* of one turn of the sensor */
    uint32_t pairs;   /* of poles */
} drive_axis_t;

extern const drive_axis_t DRIVE_AXIS[DRIVE_AXES];

/* State, in words for the reports and the tests. */
#define DRIVE_STATES(X)                                                                                                \
    X(OFF, "let go: the mirror can be turned by hand")                                                                 \
    X(ALIGN, "finding out how the motor's magnets stand")                                                              \
    X(HOME, "looking for the sensor's zero")                                                                           \
    X(RUN, "going where it is told")                                                                                   \
    X(FAULT, "stopped by a fault")

/* Fault, whether it shorts the windings to slow the mirror (1) or lets go at once (0), and what it means. */
#define DRIVE_FAULTS(X)                                                                                                \
    X(NONE, 0, "")                                                                                                     \
    X(SENSOR, 1, "the angle sensor is silent, frozen or talks nonsense")                                               \
    X(BLOCKED, 0, "something holds the mirror")                                                                        \
    X(RUNAWAY, 1, "the mirror is faster than it should ever be")                                                       \
    X(SHAKES, 1, "it shakes: this motor and mirror are not what the program takes them for")                          \
    X(ALIGNMENT, 0, "the shaft does not follow the windings")                                                          \
    X(WINDING, 0, "a motor wire is broken or shorted")                                                                 \
    X(CURRENT, 0, "too much current")                                                                                  \
    X(SUPPLY, 0, "the supply is too low or too high")                                                                  \
    X(HOT, 0, "the board is too hot")                                                                                  \
    X(ZERO, 0, "no zero pulse on the whole way, or a reading where the mirror cannot be")

enum {
#define X(name, text) DRIVE_##name,
    DRIVE_STATES(X)
#undef X
};
enum {
#define X(name, brake, text) DRIVE_FAULT_##name,
    DRIVE_FAULTS(X)
#undef X
};

/* Frames. The interlock's program knows nothing about these two. */
enum { LINK_AIM = 0x70, LINK_TURNED = 0x71 };
enum { LINK_AIM_BYTES = 8, LINK_TURNED_BYTES = 20 };
enum { DRIVE_ON = 1, DRIVE_CLEAR = 2 };                                                          /* in an order */
enum { DRIVE_IS_SETTLED = 1, DRIVE_IS_KNOWN = 2, DRIVE_IS_ALONE = 4, DRIVE_IS_WARNED = 8 };      /* in a report */

typedef struct {
    uint16_t word;    /* pan: the sensor's answer as it came. Tilt: the pulse counter */
    uint16_t zero_at; /* tilt: the counter at the last zero pulse */
    uint8_t zero_new;
    int16_t amps_ma[3]; /* into each phase */
    int32_t supply_mv, board_dc;
} drive_in_t;

typedef struct {
    uint16_t duty[3];
    uint8_t on; /* 0: all six transistors off */
} drive_out_t;

typedef struct {
    const drive_axis_t *a;
    uint32_t axis, state, fault, now; /* ``now`` counts steps */
    /* order */
    uint32_t ordered_at, on, heard;
    int32_t middle;
    float goal;
    uint8_t number;
    /* sensor */
    int32_t pos, origin, last_bad, zero_pos; /* counts, without a jump after a turn */
    uint32_t started, bad, bad_total, same, warned, known, zero_seen;
    uint16_t last;
    float at, rate; /* rad from the middle, rad/s: the best guess */
    /* magnets */
    uint32_t phase, at_quarter, trial, leg, leg_at; /* ``phase``: 2^32 is one electrical turn */
    int32_t sign, there, side;
    float ohm, amp_sum, amp_n;
    /* way */
    float left, speed;             /* still to go, and how fast: the plan before it is rounded off */
    float ring_speed[DRIVE_SMOOTH];
    int32_t ring_at[DRIVE_SMOOTH]; /* in units of 2^-29 rad */
    int64_t ring_sum;
    uint32_t ring_n;
    float want, want_rate, want_gain, sum; /* the plan rounded off; what the motor's friction needs */
    float target, push, steady;            /* rad; volts: now, and on average */
    uint32_t held, quick, on_mark, alone, over, much, shakes, shook_at; /* how many steps something has been so */
} drive_t;

void drive_init(drive_t *d, uint32_t axis);
/* One frame from the computer. Returns 1 if it was an order. */
int drive_order(drive_t *d, const link_rx_t *rx);
void drive_step(drive_t *d, const drive_in_t *in, drive_out_t *out);
uint32_t drive_report(const drive_t *d, const drive_in_t *in, uint8_t frame[LINK_FRAME_MAX]);

/* One answer of the AS5048A. Returns 1 if its parity is right, and 2 more if the sensor raises its flag. */
int drive_as5048(uint16_t word, uint16_t *angle);
float drive_sin(uint32_t phase); /* 2^32 is one turn */

const char *drive_state_name(uint32_t i);
const char *drive_state_text(uint32_t i);
const char *drive_fault_name(uint32_t i);
const char *drive_fault_text(uint32_t i);
uint32_t drive_fault_brakes(uint32_t i);
const char *drive_setting_name(uint32_t i);
const char *drive_setting_text(uint32_t i);
uint32_t drive_setting(uint32_t i);

#endif
