/* See interlock_fsm.h. Times are unsigned milliseconds that wrap; they are only ever subtracted. */
#include "interlock_fsm.h"

#include <stddef.h>

/* --- names ---------------------------------------------------------------------------------------------- */

static const char *const STATE_NAMES[ILK_STATES] = {"start", "safe", "proof", "prove", "warm",
                                                    "lit",   "hold", "fault", "halt"};
static const char *const HOLD_NAMES[ILK_HOLDS] = {"none", "mask", "near", "node", "asked", "mirror",
                                                  "grip", "settling"};

typedef struct {
    const char *name, *text;
    uint32_t limit_ms, release;
} fault_row_t;

static const fault_row_t FAULTS[ILK_FAULTS] = {
#define X(name, ms, release, text) {#name, text, ms, release},
    ILK_FAULT_TABLE(X)
#undef X
};

const char *ilk_state_name(uint32_t v) { return v < ILK_STATES ? STATE_NAMES[v] : "?"; }
const char *ilk_hold_name(uint32_t v) { return v < ILK_HOLDS ? HOLD_NAMES[v] : "?"; }
const char *ilk_fault_name(uint32_t v) { return v < ILK_FAULTS ? FAULTS[v].name : "?"; }
const char *ilk_fault_text(uint32_t v) { return v < ILK_FAULTS ? FAULTS[v].text : "?"; }
uint32_t ilk_fault_limit_ms(uint32_t v) { return v < ILK_FAULTS ? FAULTS[v].limit_ms : 0; }
uint32_t ilk_fault_release(uint32_t v) { return v < ILK_FAULTS ? FAULTS[v].release : 2; }

uint32_t ilk_sizeof(uint32_t which) {
    static const size_t sizes[4] = {sizeof(ilk_config_t), sizeof(ilk_in_t), sizeof(ilk_out_t), sizeof(ilk_t)};
    return which < 4 ? (uint32_t)sizes[which] : 0;
}

/* --- settings ------------------------------------------------------------------------------------------- */

typedef struct {
    const char *name, *text;
    uint32_t least, usual, most;
} setting_t;

static const setting_t SETTINGS[] = {
#define X(name, least, usual, most, text) {#name, text, least, usual, most},
    ILK_SETTINGS_TABLE(X)
#undef X
};
#define SETTINGS_N (sizeof SETTINGS / sizeof SETTINGS[0])

const char *ilk_setting_name(uint32_t i) { return i < SETTINGS_N ? SETTINGS[i].name : NULL; }
const char *ilk_setting_text(uint32_t i) { return i < SETTINGS_N ? SETTINGS[i].text : NULL; }
uint32_t ilk_setting_limit(uint32_t i, int most) {
    return i >= SETTINGS_N ? 0 : most ? SETTINGS[i].most : SETTINGS[i].least;
}

void ilk_defaults(ilk_config_t *cfg) {
#define X(name, least, usual, most, text) cfg->name = usual;
    ILK_SETTINGS_TABLE(X)
#undef X
}

static int within(uint32_t value, uint32_t least, uint32_t most) { return value >= least && value <= most; }

int ilk_config_ok(const ilk_config_t *cfg) {
#define X(name, least, usual, most, text) if (!within(cfg->name, least, most)) return 0;
    ILK_SETTINGS_TABLE(X)
#undef X
    return cfg->edges_min < cfg->edges_max && cfg->mask_ms < cfg->mask_lost_ms && cfg->node_ms < cfg->node_lost_ms
           && cfg->flat_mv < cfg->pack_mv;
}

/* --- small tools ---------------------------------------------------------------------------------------- */

enum { RUN, ARM, STOP1, STOP2, COVER, FILTER, SWITCHES };
enum { P_EMPTY, P_SWITCH, P_RELAY, P_RELEASE, P_PULL, P_MAKE };

#define LIVE_MV 2000   /* more than this on a line means it is powered */
#define GOOD_MV 9000   /* less than this is not a working supply */
#define EMPTY_MS 150u  /* the line's own resistor needs about 100 ms to drain it */
#define FLAT_MS 10000u /* a battery sags for a moment when a motor starts; this is no moment */
#define SPLIT_MS 100u  /* two contacts of one switch never close at the same moment, but they do not take this long */
#define KEYED_MS 50u   /* the key's pulse lasts six times as long; a supply that bounces as it dies does not */

uint32_t ilk_answer(uint32_t challenge, uint32_t mask_seq) {
    uint32_t x = (challenge * 40503u + mask_seq * 25173u + 13849u) & 0xffffu;
    return (x ^ (x >> 7) ^ (challenge << 3)) & 0xffffu;
}

static uint32_t age(const ilk_t *s, uint32_t then) { return s->now - then; }

static int powered(uint32_t v) { return v == ILK_PROVE || v == ILK_WARM || v == ILK_LIT || v == ILK_HOLD; }

static void enter(ilk_t *s, uint32_t state) {
    s->state = state;
    s->guard = ~state;
    s->entered = s->stepped = s->now;
    s->step = 0;
}

static void next_step(ilk_t *s, uint32_t step) {
    s->step = step;
    s->stepped = s->now;
}

static void forget_grip(ilk_t *s) { s->grip_open = s->held = 0; }

static void fail(ilk_t *s, uint32_t fault) {
    s->fault = fault;
    forget_grip(s);
    s->wanted = 0;
    s->arm_seen_low = 0;
    s->low_since = s->now;
    enter(s, ILK_FAULT);
}

/* Remembers since when ``bad`` has been true, and says whether that is ``ms`` or longer. */
static int lasting(const ilk_t *s, uint32_t *since, int bad, uint32_t ms) {
    if (!bad) *since = s->now;
    return bad && age(s, *since) >= ms;
}

static uint32_t axes(const ilk_t *s) { return s->cfg.mirror_axes < ILK_AXES ? s->cfg.mirror_axes : ILK_AXES; }

/* From one angle to another by the shorter way round. */
static int32_t apart(uint32_t from, uint32_t to) {
    uint32_t d = (to - from) & 0xffffu;
    return d < 0x8000u ? (int32_t)d : (int32_t)d - 0x10000;
}

static void forget_swing(ilk_t *s) {
    s->swung = 0;
    for (uint32_t i = 0; i < ILK_AXES; i++) s->swing_from[i] = s->turn[i][0], s->swing_low[i] = s->swing_high[i] = 0;
}

void ilk_init(ilk_t *s, const ilk_config_t *cfg, uint32_t seed, uint32_t cut) {
    uint8_t *bytes = (uint8_t *)s;
    for (size_t i = 0; i < sizeof *s; i++) bytes[i] = 0;
    s->cfg = *cfg;
    s->lfsr = (seed & 0xffffu) ? (seed & 0xffffu) : 0xace1u;
    s->challenge = s->last_challenge = s->lfsr;
    s->state = ILK_START;
    s->guard = ~s->state;
    s->unheld = cut;
}

/* --- reading the inputs --------------------------------------------------------------------------------- */

static void read_switches(ilk_t *s, const ilk_in_t *in) {
    const uint32_t raw[SWITCHES] = {in->key_run, in->key_arm, in->stop1_ok, in->stop2_ok, in->cover_ok, in->filter_ok};
    for (int i = 0; i < SWITCHES; i++) {
        uint32_t v = raw[i] != 0;
        if (v != s->raw[i]) {
            s->raw[i] = v;
            s->since[i] = s->now;
        }
        /* Off counts at the second reading. On has to hold for 20 ms. */
        if (age(s, s->since[i]) >= (v ? 20u : 1u)) s->level[i] = v;
    }
    /* The key on run for 200 ms is what a person has to do before arming, every time. */
    if (!s->level[RUN] || s->level[ARM] || s->raw[ARM]) s->low_since = s->now;
    if (age(s, s->low_since) >= 200) s->arm_seen_low = 1;
}

static void read_light(ilk_t *s, const ilk_in_t *in, uint32_t dt) {
    for (uint32_t k = 0; k < dt && k < 17; k++) {
        s->slot = (s->slot + 1) % 17;
        for (int i = 0; i < 2; i++) {
            s->total[i] -= s->window[i][s->slot];
            s->window[i][s->slot] = 0;
        }
    }
    for (int i = 0; i < 2; i++) {
        uint32_t n = in->light[i].edges > 10000 ? 10000 : in->light[i].edges;
        s->window[i][s->slot] += n;
        s->total[i] += n;
    }
}

static int32_t clip(int32_t v) { return v > 32767 ? 32767 : v < -32768 ? -32768 : v; }

/* --- which way is up -------------------------------------------------------------------------------------
 *
 * An accelerometer feels a push as a lean, and a fall as almost none. A gyroscope feels neither, but its zero is off by
 * a degree a second or so, and that adds up. So the gyroscope turns ``up`` from reading to reading, and the
 * accelerometer pulls it straight over two seconds. If the pull always goes the same way, that is the gyroscope's zero.
 * In the first six seconds it pulls four times as fast, so that the zero is known before anybody can want light.
 * sim/knocks.py has the falls and the knocks, and firmware/interlock_mcu/README.md what becomes of them. */

#define UP_ONE (1 << 24)
#define PULL_MS 2000
#define START_MS 6000
#define ZERO_MOST (286 << 16) /* 5 degrees a second. A good sensor stays under 1 or 2 */

static int64_t square(const int32_t v[3]) {
    int64_t x = v[0], y = v[1], z = v[2];
    return x * x + y * y + z * z;
}

static int64_t cross(const int32_t a[3], const int32_t b[3], int i) {
    int j = (i + 1) % 3, k = (i + 2) % 3;
    return (int64_t)a[j] * b[k] - (int64_t)a[k] * b[j];
}

/* How far a direction moves in ``ms`` while the staff turns by ``w``, in 16ths of a count: 3.0543e-7 / 16 rad for each
 * and every millisecond, or 20,989 / 2^40. */
static int32_t carried(const int32_t v[3], const int32_t w[3], int32_t ms, int i) {
    return (int32_t)(cross(v, w, i) / 256 * ms * 20989 / ((int64_t)1 << 32));
}

static void orient(ilk_t *s, int32_t ms) {
    int64_t g2 = square(s->force), long2;
    int32_t was[3] = {s->up[0], s->up[1], s->up[2]}, half[3], w[3];
    int32_t hurry = s->oriented < START_MS ? 4 : 1;
    int calm = g2 > 2048 * 2048 && g2 < 6144 * 6144; /* half a g to one and a half: there is a down to be felt */
    if (!s->oriented) {
        if (!calm) return;
        for (int i = 0; i < 3; i++) s->up[i] = s->force[i] * 4096, s->zero[i] = 0;
        s->oriented = 1;
        return;
    }
    for (int i = 0; i < 3; i++) w[i] = s->turning[i] * 16 - s->zero[i] / 4096;
    /* From where it is halfway: straight from the old place, a staff that spins would seem to lean more and more. */
    for (int i = 0; i < 3; i++) half[i] = was[i] + carried(was, w, ms, i) / 2;
    for (int i = 0; i < 3; i++) s->up[i] += carried(half, w, ms, i);
    if (calm) {
        for (int i = 0; i < 3; i++) {
            /* The zero follows a sixteenth of the pull for each second: as fast as it can without swinging. In the units
             * here that is 13,410 / 2^36, and more by the square of the hurry. */
            int64_t zero = s->zero[i] + cross(was, s->force, i) / (1 << 20) * ms * (13410 * hurry * hurry) / (1 << 16);
            s->zero[i] = (int32_t)(zero > ZERO_MOST ? ZERO_MOST : zero < -ZERO_MOST ? -ZERO_MOST : zero);
            s->up[i] += (int32_t)(((int64_t)s->force[i] * 4096 - was[i]) * ms * hurry / PULL_MS);
        }
    }
    if (s->oriented < START_MS) s->oriented += (uint32_t)ms;
    long2 = square(s->up) / UP_ONE - UP_ONE; /* back to a length of 1 */
    if (long2 > UP_ONE) long2 = UP_ONE;
    for (int i = 0; i < 3; i++) s->up[i] -= (int32_t)(s->up[i] * long2 / (2 * (int64_t)UP_ONE));
}

/* Does this point further from the staff's own axis than the angle with that cosine squared? */
static int beyond(const int32_t v[3], uint32_t cos2_ppm) {
    int32_t near[3] = {v[0] / 256, v[1] / 256, v[2] / 256};
    return near[2] <= 0 || (int64_t)near[2] * near[2] * 1000000 < square(near) * (int64_t)cos2_ppm;
}

static void read_motion(ilk_t *s, const ilk_in_t *in) {
    int32_t force[3] = {clip(in->ax), clip(in->ay), clip(in->az)};
    int32_t turning[3] = {clip(in->gx), clip(in->gy), clip(in->gz)};
    uint32_t since = age(s, s->motion_at);
    int moved = !s->motions, turned = !s->motions;
    if (since > s->cfg.motion_ms) s->oriented = 0; /* it was silent for so long that the staff may be anywhere */
    for (int i = 0; i < 3; i++) {
        moved |= force[i] != s->force[i], turned |= turning[i] != s->turning[i];
        s->force[i] = force[i], s->turning[i] = turning[i];
        if (!s->motions) s->felt[i] = force[i] * 4096;
        /* About 80 ms of smoothing at 200 readings a second, so that a knock is not taken for a lean. */
        s->felt[i] += (force[i] * 4096 - s->felt[i]) / 16;
    }
    orient(s, (int32_t)since);
    if (moved) s->moved_at = s->now;
    if (turned) s->turned_last = s->now;
    s->motion_at = s->now;
    s->motions++;
}

/* Silent, or always the same number: a live sensor trembles in its last digits. Or a gyroscope whose zero is so far off
 * that something in it must have broken. */
static int motion_lost(const ilk_t *s) {
    if (!s->motions || age(s, s->motion_at) >= s->cfg.motion_ms || !s->oriented) return 1;
    for (int i = 0; i < 3; i++)
        if (s->zero[i] == ZERO_MOST || s->zero[i] == -ZERO_MOST) return 1;
    return age(s, s->moved_at) >= s->cfg.motion_ms || age(s, s->turned_last) >= s->cfg.motion_ms;
}

static void read_sensors(ilk_t *s, const ilk_in_t *in) {
    if (in->motion_new) read_motion(s, in);
    if (in->power_new) {
        s->pack_mv = in->pack_mv, s->switch_mv = in->switch_mv;
        s->laser_mv = in->laser_mv, s->laser_ma = in->laser_ma;
        s->power_at = s->now;
        s->powers++;
    }
    if (in->node_new) {
        s->node_mm = in->node_mm;
        s->node_at = s->now;
        s->nodes++;
    }
}

static uint32_t mask_age(const ilk_t *s) {
    uint32_t waited = age(s, s->mask_at);
    return waited > 0xffffffu ? waited : waited + (s->mask_age > 0xffffu ? 0xffffu : s->mask_age);
}

static void read_heartbeat(ilk_t *s, const ilk_in_t *in) {
    if (age(s, s->challenge_at) >= 20) {
        s->last_challenge = s->challenge;
        s->lfsr = (s->lfsr >> 1) ^ ((s->lfsr & 1u) ? 0xb400u : 0u);
        s->challenge = s->lfsr;
        s->challenge_at = s->now;
    }
    if (!in->beat_new) return;
    if (in->beat_answer != ilk_answer(s->challenge, in->mask_seq)
        && in->beat_answer != ilk_answer(s->last_challenge, in->mask_seq))
        return; /* a wrong answer counts as silence */
    /* Both sides have to agree whether there is a mirror. If only one of them knows of it, nobody watches it. */
    if (!in->beat_window != !axes(s)) return;
    if ((in->beat_flags & ILK_BEAT_STRAIGHT) && !s->cfg.aim_mode) return;
    for (uint32_t i = 0; i < ILK_AXES; i++) {
        s->window_at[i] = in->window_at[i] & 0xffffu;
        s->window_half[i] = in->window_half[i] > ILK_ANYWHERE ? ILK_ANYWHERE : in->window_half[i];
    }
    /* A mask seen before keeps the older of two ages: the one it has here, and the one the computer reports now. */
    if (!s->beats || in->mask_seq != s->mask_seq || in->mask_age_ms > mask_age(s)) {
        s->mask_at = s->now;
        s->mask_age = in->mask_age_ms;
    }
    s->mask_seq = in->mask_seq;
    s->beat_flags = in->beat_flags;
    s->beat_at = s->now;
    s->beats++;
}

/* Where the glass really is, whatever its drive believes. */
static void read_mirror(ilk_t *s, const ilk_in_t *in) {
    uint32_t n = axes(s), need = (1u << n) - 1u;
    if (!n || !in->mirror_new || (in->mirror_good & need) != need) return;
    if (s->turns && in->mirror_count == s->mirror_count) return; /* the same message again counts as silence */
    s->mirror_count = in->mirror_count;
    for (uint32_t k = 2; k; k--) {
        s->turn_at[k] = s->turn_at[k - 1];
        for (uint32_t i = 0; i < ILK_AXES; i++) s->turn[i][k] = s->turn[i][k - 1];
    }
    s->turn_at[0] = s->now;
    for (uint32_t i = 0; i < n; i++) {
        int32_t off, tight = (int32_t)(s->cfg.mirror_swing / 3);
        s->turn[i][0] = in->mirror_turn[i] & 0xffffu;
        if (!s->turns || s->turn[i][0] != s->turn[i][1]) s->turned_at[i] = s->now;
        /* Before arming the glass is led to and fro in a narrow window. Only a sensor that sits on this axis, runs the
         * right way and moves with the glass can stay inside. */
        off = apart(s->window_at[i], s->turn[i][0]);
        if ((int32_t)s->window_half[i] > tight || off > (int32_t)s->window_half[i] || off < -(int32_t)s->window_half[i]) {
            s->swing_from[i] = s->turn[i][0];
            s->swing_low[i] = s->swing_high[i] = 0;
        }
        off = apart(s->swing_from[i], s->turn[i][0]);
        if (off < s->swing_low[i]) s->swing_low[i] = off;
        if (off > s->swing_high[i]) s->swing_high[i] = off;
        if (s->swing_high[i] - s->swing_low[i] >= (int32_t)s->cfg.mirror_swing) s->swung |= 1u << i;
    }
    if (s->turns < 3) s->turns++;
}

/* Outside its window, or turning so fast that it will be before the light is off? */
static int astray(const ilk_t *s, uint32_t i) {
    int32_t half = (int32_t)s->window_half[i], off = apart(s->window_at[i], s->turn[i][0]), then = off;
    uint32_t took = s->turn_at[0] - s->turn_at[2];
    if (half >= (int32_t)ILK_ANYWHERE) return 0;
    if (s->turns == 3 && took && took <= 2 * s->cfg.mirror_ms)
        then += apart(s->turn[i][2], s->turn[i][0]) * (int32_t)s->cfg.mirror_lead_ms / (int32_t)took;
    return off > half || off < -half || then > half || then < -half;
}

static uint32_t mirror_trouble(const ilk_t *s) {
    uint32_t n = axes(s);
    if (!n) return ILK_F_NONE;
    if (!s->turns || age(s, s->turn_at[0]) >= s->cfg.mirror_ms) return ILK_F_MIRROR_SILENT;
    for (uint32_t i = 0; i < n; i++)
        if (astray(s, i)) return ILK_F_MIRROR;
    for (uint32_t i = 0; i < n; i++) /* a live sensor always trembles in its last digits */
        if (age(s, s->turned_at[i]) >= 500) return ILK_F_MIRROR_FROZEN;
    return ILK_F_NONE;
}

/* May there be light at all? The board cannot see where the eyes are. But it does not let a computer allow every angle:
 * that would be the same as no watch. */
static int mirror_led(const ilk_t *s) {
    for (uint32_t i = 0; i < axes(s); i++)
        if (!(s->swung >> i & 1u) || s->window_half[i] > s->cfg.mirror_wide) return 0;
    return 1;
}

/* --- held in the hands -----------------------------------------------------------------------------------
 *
 * A staff in its dock may not lean. One that shines straight ahead has to. What tells a hand from a fall:
 *  - somebody holds the grip switch. It has three positions: let go, held, clenched. Only the middle one closes it.
 *  - the staff has its weight. In a fall it has little or none.
 *  - it turns slowly, and the way up that the gyroscope remembers is the way that the weight shows.
 *  - the mirror stands in its resting place, so the light goes where the staff points.
 * All four have to be true, or the 12 degrees hold as ever. sim/flashlight_grip.py has the motions. */

static void read_aim(ilk_t *s, const ilk_in_t *in) {
    if (!s->cfg.aim_mode || !in->aim_new) return;
    if (s->aims && in->aim_count == s->aim_count) return; /* the same message again counts as silence */
    s->aim_count = in->aim_count;
    s->aim_bits = in->aim_bits;
    s->aim_at = s->now;
    s->aims++;
    if (!(s->aim_bits & ILK_GRIP)) s->grip_open = 1;
    if (s->aim_bits & ILK_AHEAD) {
        s->ahead_mm = in->aim_mm;
        s->ahead_at = s->now;
        s->aheads++;
    }
}

static int aim_known(const ilk_t *s) { return s->aims && age(s, s->aim_at) < s->cfg.aim_ms; }

static int stowed(const ilk_t *s) { return aim_known(s) && (s->aim_bits & ILK_STOW) == ILK_STOW; }

/* May the staff lean? Has to run every time. */
static int in_hand(ilk_t *s, int leaning) {
    int both = aim_known(s) && (s->aim_bits & ILK_GRIP) == ILK_GRIP;
    int holding = lasting(s, &s->grip_at, both && s->grip_open, s->cfg.grip_ms);
    s->loose = 0;
    if (!s->cfg.aim_mode) return 0;
    if (!leaning) {
        s->held = 0; /* a switch let go while the staff stands gives no leave to lean */
        return 0;
    }
    if (holding) s->held = 1, s->held_at = s->now;
    s->loose = !holding;
    /* Let go by a staff that leans: the picture is black at once, and for a while the hand may come back. */
    return stowed(s) && s->held && age(s, s->held_at) <= s->cfg.regrip_ms;
}

/* Does it point further below level than it may? */
static int dips(const ilk_t *s) {
    int32_t near[3] = {s->up[0] / 256, s->up[1] / 256, s->up[2] / 256};
    return near[2] < 0 && (int64_t)near[2] * near[2] * 1000000 > square(near) * (int64_t)s->cfg.dip_sin2_ppm;
}

/* Turning about its own axis does not count: the light stays where it is. */
static int swings(const ilk_t *s) {
    int64_t most = s->cfg.swing_counts, x = s->turning[0] - s->zero[0] / 65536, y = s->turning[1] - s->zero[1] / 65536;
    return x * x + y * y > most * most;
}

/* Do the gyroscope's up and the felt weight point different ways? In 1,024ths, so that the squares fit. */
static int torn(const ilk_t *s) {
    int32_t up[3], felt[3];
    int64_t dot = 0;
    for (int i = 0; i < 3; i++) {
        up[i] = s->up[i] / 16384, felt[i] = s->felt[i] / 16384;
        dot += (int64_t)up[i] * felt[i];
    }
    return dot <= 0 || dot * dot * 1000 < square(up) * square(felt) * (int64_t)(s->cfg.felt_cos2_ppm / 1000);
}

static uint32_t aim_trouble(const ilk_t *s) {
    if (!s->cfg.aim_mode) return ILK_F_NONE;
    if (!aim_known(s)) return ILK_F_AIM_SILENT;
    if (!(s->beat_flags & ILK_BEAT_DARK) && !(s->beat_flags & ILK_BEAT_STRAIGHT) != !stowed(s)) return ILK_F_AIM;
    if (stowed(s) && (!s->aheads || age(s, s->ahead_at) >= s->cfg.node_lost_ms)) return ILK_F_NODE;
    return ILK_F_NONE;
}

/* --- judging them --------------------------------------------------------------------------------------- */

/* Tests with a memory have to run every time, so all of them run before the first finding is returned. */
static uint32_t trouble(ilk_t *s, const ilk_in_t *in) {
    const ilk_config_t *c = &s->cfg;
    int64_t least = c->fall_counts, light = c->weight_counts;
    int leaning = s->oriented && beyond(s->up, c->lean_cos2_ppm);
    int feeling = s->motions && beyond(s->felt, c->felt_cos2_ppm); /* in case the gyroscope lies */
    int falling = s->motions && square(s->force) < least * least;
    int hot = in->battery_dc != ILK_TEMP_BAD && in->head_dc != ILK_TEMP_BAD
              && (in->battery_dc > (int32_t)c->hot_dc || in->head_dc > (int32_t)c->hot_dc);
    int aimed = in_hand(s, leaning);
    int lean_long = lasting(s, &s->lean_at, aimed ? dips(s) : leaning, c->lean_ms);
    int felt_long = lasting(s, &s->felt_at, aimed ? torn(s) : feeling, c->felt_ms);
    int fall_long = lasting(s, &s->fall_at, falling, c->fall_ms);
    int light_long = lasting(s, &s->weight_at, aimed && square(s->force) < light * light, c->weight_ms);
    int swing_long = lasting(s, &s->swing_at, aimed && swings(s), c->swing_ms);
    int split = aim_known(s) && (s->aim_bits & ILK_GRIP) && (s->aim_bits & ILK_GRIP) != ILK_GRIP;
    int split_long = lasting(s, &s->split_at, split, SPLIT_MS);
    int hot_long = lasting(s, &s->hot_at, hot, 1000);
    int bad_long = lasting(s, &s->bad_temp_at, in->battery_dc == ILK_TEMP_BAD || in->head_dc == ILK_TEMP_BAD, 1000);
    int flat_long = lasting(s, &s->battery_at, s->powers && s->pack_mv < (int32_t)c->pack_mv, 2000);
    int amps_long = lasting(s, &s->current_at, s->powers && s->laser_ma > (int32_t)c->laser_ma, 20);
    int pair_long = lasting(s, &s->pair_at, s->level[ARM] && s->level[STOP1] != s->level[STOP2], 20);
    uint32_t mirror = mirror_trouble(s), aim = aim_trouble(s);

    if (s->level[ARM]) { /* both stop contacts are fed through the arming key */
        if (!s->level[STOP1] && !s->level[STOP2]) return ILK_F_STOP;
        if (pair_long) return ILK_F_STOP_PAIR;
    }
    if (!s->level[COVER]) return ILK_F_COVER;
    if (!s->level[FILTER]) return ILK_F_FILTER;
    if (fall_long || light_long) return ILK_F_FALL;
    if (swing_long) return ILK_F_SWING;
    if (lean_long || (felt_long && !aimed)) return ILK_F_LEAN;
    if (felt_long || motion_lost(s)) return ILK_F_MOTION;
    if (!s->powers || age(s, s->power_at) >= c->power_ms) return ILK_F_POWER;
    if (amps_long) return ILK_F_CURRENT;
    if (flat_long) return ILK_F_BATTERY;
    if (bad_long) return ILK_F_THERMISTOR;
    if (hot_long) return ILK_F_HOT;
    if (!s->beats || age(s, s->beat_at) >= c->heartbeat_ms) return ILK_F_HEARTBEAT;
    if (!s->nodes || age(s, s->node_at) >= c->node_lost_ms) return ILK_F_NODE;
    if (mask_age(s) >= c->mask_lost_ms) return ILK_F_MASK;
    if (mirror) return mirror;
    if (aim) return aim;
    if (split_long) return ILK_F_GRIP;
    if (in->light[0].high_us > c->stuck_us || in->light[1].high_us > c->stuck_us) return ILK_F_BEAM_STUCK;
    return ILK_F_NONE;
}

static uint32_t hold_reason(ilk_t *s) {
    const ilk_config_t *c = &s->cfg;
    uint32_t why = ILK_H_NONE;
    int ahead = stowed(s); /* the light goes straight out, and the eight sensors round the crown see only the holder */
    int measured = ahead ? s->aheads && age(s, s->ahead_at) < c->node_ms : s->nodes && age(s, s->node_at) < c->node_ms;
    s->nearest_mm = ahead ? s->ahead_mm : s->node_mm;
    if (mask_age(s) >= c->mask_ms) why = ILK_H_MASK;
    else if (!measured) why = ILK_H_NODE;
    else if (s->nearest_mm < c->near_mm) why = ILK_H_NEAR;
    else if (s->beat_flags & ILK_BEAT_DARK) why = ILK_H_ASKED;
    else if (!mirror_led(s)) why = ILK_H_MIRROR;
    else if (s->loose) why = ILK_H_GRIP;
    if (why) {
        s->clear_at = s->now;
        return why;
    }
    return age(s, s->clear_at) < c->clear_ms ? ILK_H_SETTLING : ILK_H_NONE;
}

/* With both switches told to open, is anything still live? */
static uint32_t stuck(const ilk_t *s, const ilk_in_t *in) {
    if (age(s, s->off_since) < EMPTY_MS) return ILK_F_NONE;
    if (!in->relay_nc) return ILK_F_RELAY_STUCK;
    if (!s->powers || age(s, s->power_at) > 20) return ILK_F_NONE; /* no fresh reading: POWER will say so */
    if (s->switch_mv > LIVE_MV) return ILK_F_SWITCH_STUCK;
    return s->laser_mv > LIVE_MV ? ILK_F_SUPPLY_STUCK : ILK_F_NONE;
}

/* The main supply feeds everything, this program too. The key only starts it, so this program is able to end it. */
static void main_supply(ilk_t *s) {
    int live = s->powers && age(s, s->power_at) <= 20 && s->laser_mv > LIVE_MV;
    int flat = lasting(s, &s->flat_at, s->powers && s->pack_mv < (int32_t)s->cfg.flat_mv, FLAT_MS);
    int closing = s->beats && s->beat_at == s->now && (s->beat_flags & ILK_BEAT_HALTED);
    /* Both switches have long been told to open, and the laser's line is live all the same. */
    int defied = lasting(s, &s->live_at, live && age(s, s->off_since) >= EMPTY_MS, 20);
    /* After a power cut a person has to turn the key, and nothing else will do: not the last bounce of a supply that
     * was let go on purpose, and not a USB cable on the bench. */
    if (s->unheld) {
        if (!s->level[RUN] || age(s, s->since[RUN]) < KEYED_MS) return;
        s->unheld = 0;
    }
    if (s->state != ILK_HALT && s->settled && (!s->level[RUN] || flat || closing)) {
        enter(s, ILK_HALT);
        if (flat) s->fault = ILK_F_BATTERY;
    }
    /* Both have failed, and this is the last thing left to open. Linux is not asked: a damaged file is the lesser
     * evil. */
    if (defied && !s->gone) {
        enter(s, ILK_HALT);
        s->fault = ILK_F_SUPPLY_STUCK;
        s->gone = 1;
    }
    if (s->state != ILK_HALT) return;
    if (!s->gone) {
        int silent = s->beats && (s->beat_flags & ILK_BEAT_HALTED) && age(s, s->beat_at) >= 2000;
        if (silent || age(s, s->entered) >= s->cfg.halt_ms) s->gone = 1;
    } else if (!s->level[RUN]) {
        s->gone = 2;
    } else if (s->gone == 2) { /* a new turn of the key, and something else has kept this chip alive: a USB cable */
        s->gone = 0;
        enter(s, ILK_START);
    }
}

static int rhythm(const ilk_t *s, const ilk_in_t *in, int i) {
    uint32_t low = s->cfg.edges_min, high = s->cfg.edges_max;
    if (in->light[i].gap_us > s->cfg.gap_us) return 0;
    if (s->booted) {
        low = s->learned[i] * (100 - s->cfg.rate_percent) / 100;
        high = s->learned[i] * (100 + s->cfg.rate_percent) / 100;
    }
    return s->total[i] >= low && s->total[i] <= high;
}

/* --- what to do in each state --------------------------------------------------------------------------- */

static void safe(ilk_t *s, const ilk_in_t *in, uint32_t found) {
    s->fault = found; /* only a remark here: the reason why arming would be refused */
    if (!s->level[ARM]) s->wanted = 0;
    if (s->wanted) { /* whoever turned the key stands within its reach, so within near_mm. Wait until they step back */
        if (found || age(s, s->wanted_at) >= s->cfg.arm_wait_ms) {
            s->wanted = 0;
        } else if (s->hold == ILK_H_NONE) {
            s->wanted = 0;
            enter(s, ILK_PROVE);
        }
        return;
    }
    if (!s->level[ARM] || !s->arm_seen_low) return;
    if (age(s, s->since[ARM]) < 60) return; /* let the stop contacts' readings settle: the key has just fed them */
    s->arm_seen_low = 0; /* one try for each turn of the key */
    s->low_since = s->now;
    if (found == ILK_F_COVER || (found == ILK_F_STOP && s->level[COVER])) {
        /* A chance to test the wired gate: the relay stays open and is seen to be open. */
        if (in->relay_nc && s->laser_mv < LIVE_MV && !(found == ILK_F_COVER && !s->level[STOP2])) enter(s, ILK_PROOF);
        return;
    }
    if (found == ILK_F_NONE) {
        s->wanted = 1;
        s->wanted_at = s->now;
        forget_swing(s); /* the mirror has to be seen to turn, every time */
        forget_grip(s);  /* and the grip switch to be open */
    }
}

static void proof(ilk_t *s, const ilk_in_t *in, uint32_t found) {
    uint32_t bit = found == ILK_F_COVER ? 1u : found == ILK_F_STOP ? 2u : 0u;
    if (s->powers && age(s, s->power_at) <= 20 && age(s, s->entered) >= 15 && s->switch_mv > LIVE_MV) {
        fail(s, ILK_F_GATE_STUCK);
    } else if (!bit || !in->relay_nc || !s->level[ARM]) {
        enter(s, ILK_SAFE); /* something moved: no result */
    } else if (age(s, s->entered) >= 40) {
        if (s->powers && age(s, s->power_at) <= 20) s->proved |= bit;
        enter(s, ILK_SAFE);
    }
}

/* Works each switch by itself. No step before P_MAKE can put a voltage on the projector's line. */
static void prove(ilk_t *s, const ilk_in_t *in) {
    uint32_t t = age(s, s->stepped);
    int fresh = age(s, s->power_at) + 10 < t; /* the reading was taken in this step */
    int switch_live = s->switch_mv > LIVE_MV, laser_live = s->laser_mv > LIVE_MV;
    switch (s->step) {
    case P_EMPTY:
        if (in->relay_nc && fresh && !switch_live && !laser_live) next_step(s, P_SWITCH);
        else if (t >= 2 * EMPTY_MS) fail(s, !in->relay_nc ? ILK_F_RELAY_STUCK : switch_live ? ILK_F_SWITCH_STUCK
                                         : laser_live ? ILK_F_SUPPLY_STUCK : ILK_F_POWER);
        break;
    case P_SWITCH:
        if (fresh && laser_live) fail(s, ILK_F_RELAY_STUCK);
        else if (t >= 40) {
            if (!fresh || s->switch_mv < GOOD_MV) fail(s, ILK_F_NO_SUPPLY);
            else next_step(s, P_RELAY);
        }
        break;
    case P_RELAY:
        if (t >= 60) {
            if (in->relay_nc) fail(s, ILK_F_RELAY_DEAD);
            else if (fresh && switch_live) fail(s, ILK_F_SWITCH_STUCK);
            else next_step(s, P_RELEASE);
        }
        break;
    case P_RELEASE:
        if (in->relay_nc) {
            s->release_ms = t;
            next_step(s, P_PULL);
        } else if (t >= 40) fail(s, ILK_F_RELAY_STUCK);
        break;
    case P_PULL: /* the relay closes first and opens last, so its contacts never break a current */
        if (t >= 40) {
            if (in->relay_nc) fail(s, ILK_F_RELAY_DEAD);
            else next_step(s, P_MAKE);
        }
        break;
    default:
        if (fresh && s->laser_mv > GOOD_MV) {
            s->booted = 0;
            s->steady_at = s->now;
            enter(s, ILK_WARM);
        } else if (t >= 60) fail(s, ILK_F_NO_SUPPLY);
    }
}

static void warm(ilk_t *s, const ilk_in_t *in) {
    int steady = lasting(s, &s->steady_at, rhythm(s, in, 0) && rhythm(s, in, 1), s->booted ? 20 : s->cfg.steady_ms);
    if (s->hold != ILK_H_NONE) {
        enter(s, ILK_HOLD);
    } else if (steady) {
        if (!s->booted) s->learned[0] = s->total[0], s->learned[1] = s->total[1];
        s->booted = 1;
        enter(s, ILK_LIT);
    } else if (age(s, s->entered) >= (s->booted ? s->cfg.wake_ms : s->cfg.boot_ms)) {
        fail(s, s->booted ? ILK_F_BEAM_GAP : ILK_F_NO_BEAM);
    }
}

static void lit(ilk_t *s, const ilk_in_t *in) {
    if (s->blocked) return; /* the supply is off already, and the switch will be named in a moment, not the beam */
    if (s->hold != ILK_H_NONE) {
        enter(s, ILK_HOLD);
        return;
    }
    for (int i = 0; i < 2; i++) {
        if (in->light[i].gap_us > s->cfg.gap_us) {
            fail(s, ILK_F_BEAM_GAP);
            return;
        }
        /* In a pause the count sinks too: wait and see whether it is the gap between frames or the end. */
        if (in->light[i].gap_us < 1000 && !rhythm(s, in, i)) {
            fail(s, ILK_F_BEAM_RATE);
            return;
        }
    }
}

static void held(ilk_t *s) {
    if (age(s, s->entered) >= s->cfg.dark_ms && (s->total[0] > 10 || s->total[1] > 10)) {
        fail(s, ILK_F_NOT_DARK);
    } else if (s->hold == ILK_H_NONE) {
        s->steady_at = s->now;
        enter(s, ILK_WARM);
    } else if (age(s, s->entered) >= s->cfg.hold_max_ms) {
        s->arm_seen_low = 0;
        enter(s, ILK_SAFE);
    }
}

void ilk_step(ilk_t *s, const ilk_in_t *in, ilk_out_t *out) {
    uint32_t dt = s->started ? in->now_ms - s->now : 1;
    uint32_t found, live, was;
    s->now = in->now_ms;
    if (!s->started) {
        s->started = 1;
        s->born = s->entered = s->stepped = s->off_since = s->low_since = s->clear_at = s->challenge_at = s->now;
        for (int i = 0; i < SWITCHES; i++) s->since[i] = s->now;
        if (!ilk_config_ok(&s->cfg)) fail(s, ILK_F_CONFIG);
    }
    if (s->state >= ILK_STATES || s->guard != ~s->state) fail(s, ILK_F_CORRUPT);
    was = s->state;

    s->blocked = !in->key_run || !in->key_arm || !in->stop1_ok || !in->stop2_ok || !in->cover_ok || !in->filter_ok;
    read_switches(s, in);
    read_light(s, in, dt);
    read_sensors(s, in);
    read_heartbeat(s, in);
    read_mirror(s, in);
    read_aim(s, in);
    found = trouble(s, in);
    s->hold = hold_reason(s);
    if (age(s, s->born) >= 100) s->settled = 1; /* the switches' first readings are in */

    main_supply(s);
    if (powered(s->state) && (dt == 0 || dt > 5)) {
        fail(s, ILK_F_TICK);
    } else if (powered(s->state) && !s->level[ARM]) {
        enter(s, ILK_SAFE); /* the key was turned back: not a fault */
    } else if (powered(s->state) && found) {
        fail(s, found);
    }

    if (s->state == was) switch (s->state) {
        case ILK_START:
            if (age(s, s->entered) >= 200) enter(s, ILK_SAFE);
            break;
        case ILK_SAFE:
            live = stuck(s, in);
            if (live) fail(s, live);
            else safe(s, in, found);
            break;
        case ILK_PROOF: proof(s, in, found); break;
        case ILK_PROVE: prove(s, in); break;
        case ILK_WARM: warm(s, in); break;
        case ILK_LIT: lit(s, in); break;
        case ILK_HOLD: held(s); break;
        case ILK_FAULT:
            live = FAULTS[s->fault].release == 2 ? ILK_F_NONE : stuck(s, in);
            if (live) fail(s, live);
            else if (FAULTS[s->fault].release == 1 && s->arm_seen_low && !found) enter(s, ILK_SAFE);
            break;
        default: break; /* HALT: see main_supply() */
        }

    /* Outputs follow from the state alone. */
    out->solid = s->state == ILK_WARM || s->state == ILK_LIT || s->state == ILK_HOLD || s->state == ILK_PROOF
                 || (s->state == ILK_PROVE && (s->step == P_SWITCH || s->step == P_MAKE));
    out->pump = s->state == ILK_WARM || s->state == ILK_LIT || s->state == ILK_HOLD
                || (s->state == ILK_PROVE && (s->step == P_RELAY || s->step == P_PULL || s->step == P_MAKE));
    /* A single bad reading of a switch already opens both, a millisecond before it is believed and latched. */
    if (s->blocked) {
        out->pump = 0;
        if (s->state != ILK_PROOF) out->solid = 0;
    }
    if (out->solid || out->pump) s->off_since = s->now;
    out->light_ok = out->solid && out->pump && (s->state == ILK_WARM || s->state == ILK_LIT);
    out->sys_hold = !s->gone && !s->unheld;
    out->waiting = s->state == ILK_SAFE && s->wanted;
    out->state = s->state;
    out->fault = s->fault;
    out->hold = s->hold;
    out->challenge = s->challenge;
    out->proved = s->proved;
    out->release_ms = s->release_ms;
}
