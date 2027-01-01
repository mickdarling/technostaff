/* Laser interlock: decides, once a millisecond, whether the projector may have power.
 *
 * Plain C99, no hardware access, no floating point, no memory allocation. The same file runs on the controller, in the
 * tests, and inside the simulated staff (runtime/hil.py).
 *
 * What this code cannot do: protect an eye from a beam that has stopped moving. That takes about a microsecond, and
 * only the OD 0.5 filter and the projector's own circuits are in time. See docs/ARCHITECTURE.md, section 3.
 */
#ifndef INTERLOCK_FSM_H
#define INTERLOCK_FSM_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    ILK_START, /* just powered: look at everything, switch nothing */
    ILK_SAFE,  /* laser supply off, waiting for a person to turn the key to arm */
    ILK_PROOF, /* relay open; tries the solid-state switch to prove that the cover or stop contact blocks it */
    ILK_PROVE, /* arming: works each switch in turn and looks for one that is stuck */
    ILK_WARM,  /* supply on, waiting for a steady scan from both photodiodes */
    ILK_LIT,   /* scanning */
    ILK_HOLD,  /* supply on, picture must be black; light returns by itself */
    ILK_FAULT, /* supply off and latched; see the table for what releases it */
    ILK_HALT,  /* key turned off, battery flat or Linux closing down: laser off, supply held up until Linux is done */
    ILK_STATES
} ilk_state_t;

/* X(name, longest time in ms from the event to both outputs off with the usual settings, what releases it, text)
 * Released by: 1 = key back to run once the cause has gone. 2 = power off, then a clean start. */
#define ILK_FAULT_TABLE(X)                                                                                             \
    X(NONE, 0, 0, "none")                                                                                              \
    X(CONFIG, 1, 2, "settings outside their limits")                                                                   \
    X(CORRUPT, 1, 2, "state word damaged")                                                                             \
    X(TICK, 10, 1, "main loop ran late")                                                                                \
    X(SUPPLY_STUCK, 172, 2, "laser supply present with everything switched off")                                       \
    X(SWITCH_STUCK, 172, 2, "solid-state switch does not open")                                                        \
    X(RELAY_STUCK, 152, 2, "relay does not let go")                                                                    \
    X(GATE_STUCK, 41, 2, "open cover or stop button does not block the switch by itself")                              \
    X(STOP, 2, 1, "stop button")                                                                                       \
    X(STOP_PAIR, 23, 1, "the two stop contacts disagree")                                                              \
    X(COVER, 2, 1, "head cover open")                                                                                  \
    X(FILTER, 2, 1, "filter not in place")                                                                             \
    X(BEAM_STUCK, 2, 1, "light on a photodiode without a break: the beam may be standing still")                       \
    X(BEAM_GAP, 7, 1, "scan rhythm lost")                                                                              \
    X(BEAM_RATE, 36, 1, "scan rhythm wrong")                                                                           \
    X(NOT_DARK, 72, 1, "picture still lit after darkness was ordered")                                                 \
    X(NO_BEAM, 0, 1, "projector never started to scan")                                                                \
    X(HEARTBEAT, 17, 1, "computer silent, or answering wrongly")                                                       \
    X(MASK, 1002, 1, "no new face mask for too long")                                                                  \
    X(NODE, 2002, 1, "distance sensors silent")                                                                        \
    X(LEAN, 32, 1, "staff leaning too far")                                                                            \
    X(FALL, 52, 1, "staff falling")                                                                                    \
    X(MOTION, 107, 1, "motion sensor silent, frozen or out of tune")                                                   \
    X(POWER, 102, 1, "power monitor silent")                                                                           \
    X(CURRENT, 32, 1, "projector draws too much")                                                                      \
    X(HOT, 1002, 1, "battery or head too hot")                                                                         \
    X(THERMISTOR, 1002, 1, "temperature sensor open or shorted")                                                       \
    X(BATTERY, 2012, 1, "battery empty")                                                                               \
    X(RELAY_DEAD, 0, 1, "relay does not pull in")                                                                      \
    X(NO_SUPPLY, 0, 1, "laser supply does not come up")                                                                \
    X(MIRROR, 3, 1, "steered mirror outside the angles its face mask was made for")                                    \
    X(MIRROR_SILENT, 8, 1, "the mirror's own angle sensors silent")                                                    \
    X(MIRROR_FROZEN, 502, 1, "the mirror's own angle sensors frozen")                                                  \
    X(SWING, 42, 1, "staff held level, and turning too fast")                                                          \
    X(GRIP, 113, 1, "the two contacts of the grip switch disagree")                                                    \
    X(AIM, 13, 1, "crown mirror not where the computer's face masks expect it")                                        \
    X(AIM_SILENT, 62, 1, "grip switch and the mirror's resting place silent")

typedef enum {
#define X(name, ms, release, text) ILK_F_##name,
    ILK_FAULT_TABLE(X)
#undef X
        ILK_FAULTS
} ilk_fault_t;

/* Why the picture has to be black for the moment. */
typedef enum {
    ILK_H_NONE,
    ILK_H_MASK,     /* face mask older than mask_ms */
    ILK_H_NEAR,     /* someone nearer than near_mm */
    ILK_H_NODE,     /* no distance for node_ms */
    ILK_H_ASKED,    /* the computer asks: turning fast, no picture, tracking lost */
    ILK_H_MIRROR,   /* the mirror has not been seen to turn yet, or may turn too far for any face mask */
    ILK_H_GRIP,     /* the staff leans, and nobody holds the grip switch */
    ILK_H_SETTLING, /* all clear, but not yet for clear_ms */
    ILK_HOLDS
} ilk_hold_t;

/* X(name, least, usual, most, text). Settings outside the limits stop the board at power-up. The limits are part of the
 * safety case: widening one is a design change, not a setting. */
#define ILK_SETTINGS_TABLE(X)                                                                                          \
    X(heartbeat_ms, 8, 15, 19, "silence allowed from the computer")                                                    \
    X(mask_ms, 50, 150, 150, "oldest face mask that may be shown")                                                     \
    X(mask_lost_ms, 200, 1000, 1000, "after this long without a new mask, latch off")                                  \
    X(dark_ms, 40, 70, 100, "time for the picture to go black when ordered")                                           \
    X(clear_ms, 500, 500, 60000, "good data needed before light returns")                                              \
    X(hold_max_ms, 1000, 60000, 300000, "longest wait in the dark before the supply is cut")                           \
    X(arm_wait_ms, 0, 15000, 30000, "time for whoever turned the key to step back")                                    \
    X(near_mm, 600, 600, 5000, "nearest anyone may be")                                                                \
    X(node_ms, 40, 200, 200, "oldest distance reading that counts")                                                    \
    X(node_lost_ms, 200, 2000, 2000, "after this long without a distance, latch off")                                  \
    X(gap_us, 3300, 4500, 6000, "longest gap in the scan rhythm; the gap between frames is about 3100")                \
    X(stuck_us, 50, 200, 500, "longest unbroken light on a photodiode")                                                \
    X(edges_min, 250, 300, 2000, "fewest photodiode pulses in 17 ms")                                                  \
    X(edges_max, 400, 1600, 4000, "most photodiode pulses in 17 ms")                                                   \
    X(rate_percent, 5, 15, 25, "change allowed from the rate learned at the start")                                    \
    X(boot_ms, 1000, 15000, 30000, "time for the projector to start scanning")                                         \
    X(wake_ms, 50, 300, 500, "time for light to return after a hold")                                                  \
    X(steady_ms, 100, 200, 2000, "steady rhythm needed before the scan is trusted")                                    \
    X(lean_cos2_ppm, 956773, 956773, 999000, "cosine squared of the greatest lean, 12 degrees, in millionths")         \
    X(lean_ms, 10, 20, 100, "how long a lean has to last")                                                             \
    X(felt_cos2_ppm, 821394, 821394, 956773, "the same for the accelerometer alone, 25 degrees")                       \
    X(felt_ms, 50, 100, 200, "how long that has to last")                                                              \
    X(fall_counts, 1000, 1640, 2500, "acceleration below this is a fall; 4096 is 1 g")                                 \
    X(fall_ms, 20, 40, 80, "how long a fall has to last")                                                              \
    X(motion_ms, 20, 100, 100, "silence allowed from the motion sensor")                                               \
    X(power_ms, 20, 100, 200, "silence allowed from the power monitor")                                                \
    X(laser_ma, 300, 1000, 1500, "greatest supply current, at battery voltage")                                        \
    X(hot_dc, 300, 600, 600, "greatest temperature, in tenths of a degree Celsius")                                    \
    X(pack_mv, 11000, 11600, 13000, "battery counts as empty below this")                                              \
    X(flat_mv, 10400, 11200, 11600, "below this the staff turns itself off, whatever the key says")                    \
    X(halt_ms, 2000, 25000, 60000, "longest time the supply is held up for Linux")                                     \
    X(mirror_axes, 0, 0, 2, "axes of a steered mirror to watch; 0 without one")                                        \
    X(mirror_ms, 2, 5, 10, "silence allowed from the mirror's own sensors")                                            \
    X(mirror_lead_ms, 0, 4, 5, "how far ahead the glass's turning is followed")                                        \
    X(mirror_wide, 182, 4551, 6372, "the most the computer may allow the glass to either side; 182 is one degree")      \
    X(mirror_swing, 546, 1092, 3640, "how far each axis has to turn in the dark before the laser starts")              \
    X(aim_mode, 0, 0, 1, "1 for a staff that may be held level and shine straight ahead")                              \
    X(aim_ms, 20, 60, 100, "silence allowed from the grip switch and the mirror's resting place")                      \
    X(grip_ms, 200, 300, 2000, "how long the grip switch has to be held before the staff may lean")                    \
    X(regrip_ms, 0, 10000, 30000, "how long a level staff may wait in the dark for the grip switch")                   \
    X(dip_sin2_ppm, 0, 250000, 500000, "sine squared of how far below level it may point, 30 degrees, in millionths")  \
    X(swing_counts, 2857, 5143, 6857, "fastest turn while it leans, 90 degrees a second")                              \
    X(swing_ms, 10, 30, 100, "how long that has to last")                                                              \
    X(weight_counts, 2048, 2867, 3482, "acceleration below this, while it leans, is a fall; 4096 is 1 g")              \
    X(weight_ms, 20, 40, 80, "how long that fall has to last")

typedef struct {
#define X(name, least, usual, most, text) uint32_t name;
    ILK_SETTINGS_TABLE(X)
#undef X
} ilk_config_t;

typedef struct {
    uint32_t edges;   /* pulses since the last step */
    uint32_t gap_us;  /* longest time without a pulse, counting one still running */
    uint32_t high_us; /* longest unbroken light, counting light still on */
} ilk_light_t;

#define ILK_TEMP_BAD INT32_MIN
#define ILK_AXES 2u
#define ILK_ANYWHERE 32767u /* a window that allows every angle: only for a picture that is black all over */

/* Flags in a heartbeat. */
#define ILK_BEAT_DARK 1u   /* the computer wants black */
#define ILK_BEAT_HALTED 2u /* Linux is closing down: once it has gone silent, the supply may go */
#define ILK_BEAT_STRAIGHT 4u /* the face masks are for light that goes straight out of the top, past the mirror */

/* What a staff with a grip switch reports. Two contacts, and two sensors that find the mirror in its resting place. */
#define ILK_GRIP 3u
#define ILK_STOW 12u
#define ILK_AHEAD 16u /* the distance straight ahead is good */

/* One reading of every pin. For the switches, 1 is the state that allows light. */
typedef struct {
    uint32_t now_ms;
    uint32_t key_run, key_arm, stop1_ok, stop2_ok, cover_ok, filter_ok;
    uint32_t relay_nc; /* mirror contact closed: the relay has let go */
    ilk_light_t light[2];
    uint32_t motion_new;
    int32_t ax, ay, az; /* 4,096 is 1 g; z points up the staff */
    int32_t gx, gy, gz; /* turning about the same axes, right-handed; one count is 17.5 thousandths of a degree a second */
    uint32_t power_new;
    int32_t pack_mv, switch_mv, laser_mv, laser_ma;
    int32_t pack_ma; /* out of the battery, or below zero while it is charged; only passed on */
    int32_t battery_dc, head_dc; /* tenths of a degree, or ILK_TEMP_BAD */
    uint32_t beat_new;
    uint32_t beat_answer; /* ilk_answer() of the last challenge */
    uint32_t mask_seq;    /* counts face masks */
    uint32_t mask_age_ms; /* age of the camera frame behind that mask when the heartbeat was sent */
    uint32_t beat_flags;
    uint32_t node_new;
    uint32_t node_mm;
    /* A steered mirror. All its angles are 65,536ths of a turn of the glass, so that differences wrap by themselves. */
    uint32_t beat_window;                         /* the heartbeat says where the glass may be ... */
    uint32_t window_at[ILK_AXES], window_half[ILK_AXES]; /* ... for the face masks now in the light: middle, half width */
    uint32_t mirror_new, mirror_good, mirror_count; /* from sensors on the glass that the drive does not use */
    uint32_t mirror_turn[ILK_AXES];
    uint32_t aim_new, aim_count, aim_bits, aim_mm; /* grip switch, mirror at rest, nearest thing straight ahead */
} ilk_in_t;

typedef struct {
    uint32_t solid;     /* solid-state switch on */
    uint32_t pump;      /* give the relay's charge pump one more millisecond of pulses */
    uint32_t light_ok;  /* the computer may show a picture; also pulls LASER_ON_N low */
    uint32_t sys_hold;  /* keep the main supply on: the key only starts it */
    uint32_t waiting;   /* the key was turned to arm, and the laser starts as soon as nothing holds it */
    uint32_t state, fault, hold;
    uint32_t challenge; /* to be answered in the next heartbeats */
    uint32_t proved;    /* bit 0: cover contact, bit 1: stop contact, proved to block the switch since power-up */
    uint32_t release_ms; /* measured at the last arming: how long the relay took to let go */
} ilk_out_t;

typedef struct {
    ilk_config_t cfg;
    uint32_t state, guard; /* guard is always ~state */
    uint32_t fault, hold, step;
    uint32_t started, settled, blocked; /* a switch is open in this reading: both outputs are off */
    uint32_t now, born, entered, stepped, off_since;
    uint32_t raw[7], since[7], level[7]; /* debounced switches */
    uint32_t arm_seen_low;               /* the key has been away from arm since the last use */
    uint32_t low_since;
    uint32_t wanted, wanted_at;          /* armed, but someone is still too near, or the computer is not ready */
    uint32_t beat_at, beat_flags, mask_seq, mask_at, mask_age, beats;
    uint32_t challenge, last_challenge, challenge_at, lfsr;
    uint32_t node_at, node_mm, nodes;
    uint32_t clear_at;
    int32_t up[3];      /* where up is, along the staff's own axes. 2^24 is 1 */
    int32_t zero[3];    /* what the gyroscope says when nothing turns, in 65,536ths of a count */
    int32_t felt[3];    /* the accelerometer alone, smoothed. 2^24 is 1 g */
    int32_t force[3], turning[3]; /* the last reading */
    uint32_t oriented;  /* 0: does not know up yet. Then the ms since, up to a limit */
    uint32_t motion_at, moved_at, turned_last, motions, lean_at, felt_at, fall_at;
    uint32_t power_at, powers;
    int32_t pack_mv, switch_mv, laser_mv, laser_ma;
    uint32_t current_at, battery_at, flat_at, live_at, hot_at, bad_temp_at, pair_at;
    uint32_t gone; /* 1: the main supply has been let go, for good. 2: and the key has been seen on off since */
    uint32_t unheld; /* power has only just come, and the key has not yet been on for long enough to hold it */
    uint32_t window[2][17], total[2], slot;
    uint32_t learned[2], steady_at, booted;
    uint32_t proved, release_ms;
    uint32_t window_at[ILK_AXES], window_half[ILK_AXES];
    uint32_t turn[ILK_AXES][3], turn_at[3], turned_at[ILK_AXES], turns, mirror_count; /* newest first */
    int32_t swing_low[ILK_AXES], swing_high[ILK_AXES];
    uint32_t swing_from[ILK_AXES], swung; /* a bit for each axis that was seen to turn since the key was turned */
    uint32_t aim_at, aims, aim_count, aim_bits, ahead_at, aheads, ahead_mm;
    uint32_t grip_open; /* the grip switch was seen open since the key was turned: it is not taped down */
    uint32_t grip_at, held, held_at, loose, split_at, swing_at, weight_at;
    uint32_t nearest_mm; /* the distance that counts: round the crown, or straight ahead */
} ilk_t;

void ilk_defaults(ilk_config_t *cfg);
int ilk_config_ok(const ilk_config_t *cfg);
/* ``cut``: the chip starts because its power had gone. 0: it was only reset, and the staff is running. */
void ilk_init(ilk_t *s, const ilk_config_t *cfg, uint32_t seed, uint32_t cut);
void ilk_step(ilk_t *s, const ilk_in_t *in, ilk_out_t *out);

/* What the computer has to send back for a challenge. The answer depends on the number of the newest face mask, so the
 * program that makes the masks has to compute it. */
uint32_t ilk_answer(uint32_t challenge, uint32_t mask_seq);

const char *ilk_state_name(uint32_t state);
const char *ilk_fault_name(uint32_t fault);
const char *ilk_fault_text(uint32_t fault);
uint32_t ilk_fault_limit_ms(uint32_t fault); /* 0: only looked for while arming, with no light yet */
uint32_t ilk_fault_release(uint32_t fault);
const char *ilk_hold_name(uint32_t hold);
const char *ilk_setting_name(uint32_t i); /* NULL after the last */
const char *ilk_setting_text(uint32_t i);
uint32_t ilk_setting_limit(uint32_t i, int most);
uint32_t ilk_sizeof(uint32_t which); /* 0 config, 1 in, 2 out, 3 state: checked by the Python wrapper */

#ifdef __cplusplus
}
#endif
#endif
