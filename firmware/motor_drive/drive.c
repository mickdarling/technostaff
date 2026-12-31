#include "drive.h"

#define DT (1.0f / (float)DRIVE_HZ)
#define MS(ms) ((uint32_t)(ms) * (DRIVE_HZ / 1000u))
#define QUARTER 0x40000000u /* of an electrical turn */
#define PLAN 536870912.0f   /* steps of the plan in one radian: 2^29 */
#define PI 3.14159265f

/* Taken, not measured: inertia is from the CAD, kt from the maker's no-load speed, drag from a guess at the grease. */
const drive_axis_t DRIVE_AXIS[DRIVE_AXES] = {
    [DRIVE_PAN] = {.turn = 3.0194196f /* 173 degrees */, .speed = 1.60f /* 92 degrees of beam a second */, .gain = 26.0f, .inertia = 2.35e-4f,
                   .drag = 0.006f, .kt = 0.058f, .stiff = 90.0f, .creep = 0.4f, .watch = 400.0f, .settled = 6e-4f, .behind = 0.10f,
                   .search = 0.35f, .bits = 14, .pairs = 11},
    [DRIVE_TILT] = {.turn = 0.4799655f /* 27.5 degrees */, .speed = 0.44f /* 50. Both together: 105 */, .gain = 13.0f, .inertia = 1.0e-4f,
                    .drag = 0.004f, .kt = 0.058f, .stiff = 180.0f, .creep = 0.2f, .watch = 2500.0f, .settled = 3e-4f, .behind = 0.06f,
                    .search = 0.35f, .bits = 16, .pairs = 11},
};

/* --- small sums ------------------------------------------------------------------------------------------- */

static float size(float x) { return x < 0.0f ? -x : x; }
static float within(float x, float most) { return x > most ? most : x < -most ? -most : x; }

static float root(float x) { /* right to seven digits */
    union {
        float f;
        uint32_t u;
    } y = {.f = x};
    if (x <= 0.0f) return 0.0f;
    y.u = (y.u >> 1) + 0x1fbd1df5u;
    for (int i = 0; i < 3; i++) y.f = 0.5f * (y.f + x / y.f);
    return y.f;
}

float drive_sin(uint32_t phase) { /* a polynomial, wrong by 1 part in 10,000 at most */
    int32_t p = (int32_t)phase;
    float x;
    if (p > 0x40000000) p = (int32_t)(0x80000000u - (uint32_t)p); /* the second quarter mirrors the first */
    else if (p < -0x40000000) p = (int32_t)(0x80000000u - (uint32_t)p);
    x = (float)p * (0.5f * PI / 1073741824.0f);
    return x * (0.9996949f + x * x * (-0.1656700f + x * x * 0.0075134f));
}

static float cosine(uint32_t phase) { return drive_sin(phase + QUARTER); }

/* --- the angle sensors ------------------------------------------------------------------------------------ */

int drive_as5048(uint16_t word, uint16_t *angle) {
    uint32_t ones = word;
    for (uint32_t k = 8; k; k >>= 1) ones ^= ones >> k;
    *angle = word & 0x3fffu;
    if (ones & 1u) return 0;
    return word & 0x4000u ? 3 : 1;
}

static float scale(const drive_t *d) { return 2.0f * PI / (float)(1u << d->a->bits); }

static void start_over(drive_t *d, uint16_t reading) {
    d->last = reading;
    d->started = d->bad = d->same = d->known = d->at_quarter = 0;
    d->rate = 0.0f;
}

/* Returns 1 while the reading can be used. */
static int listen(drive_t *d, const drive_in_t *in) {
    uint16_t reading = in->word;
    int32_t step;
    int good = 1;
    if (d->axis == DRIVE_PAN) {
        int says = drive_as5048(in->word, &reading);
        good = says & 1;
        if (says & 2) d->warned = 1; /* it cannot be cleared: see the README */
        step = (int16_t)(uint16_t)((uint32_t)(reading - d->last) << 2) / 4;
        if (d->started && (step > DRIVE_JUMP || step < -DRIVE_JUMP)) good = 0;
        d->same = reading == d->last ? d->same + 1 : 0;
    } else {
        step = (int16_t)(uint16_t)(reading - d->last);
        if (d->started && (step > DRIVE_JUMP || step < -DRIVE_JUMP)) good = 0;
        if (!good) d->bad = DRIVE_BAD_MOST; /* a counter that jumps has lost its place for good */
        if (in->zero_new) {
            d->zero_pos = d->pos + step + (int16_t)(uint16_t)(in->zero_at - reading);
            d->zero_seen = 1;
        }
    }
    if (!good) {
        if (d->bad_total < 65535u) d->bad_total++;
        if (++d->bad >= DRIVE_BAD_MOST) start_over(d, reading);
        return d->started != 0;
    }
    if (!d->started) step = 0;
    d->bad = 0;
    d->last = reading;
    d->pos += step;
    if (d->started < MS(100)) d->started++;
    if (d->same >= MS(DRIVE_FROZEN_MS)) start_over(d, reading);
    return d->started != 0;
}

/* The best guess of angle and speed. ``gain`` is the acceleration that it was just asked for. */
static void watch(drive_t *d, float gain) {
    float w = d->a->watch, off;
    d->at += d->rate * DT;
    d->rate += gain * DT;
    off = (float)(d->pos - d->origin) * scale(d) - d->at;
    if (d->started < 2 || off > 0.5f || off < -0.5f) { /* start, or a new middle */
        d->at += off;
        d->rate = 0.0f;
        return;
    }
    d->at += 1.6f * w * DT * off;
    d->rate += w * w * DT * off;
}

/* --- the plan: how it gets from here to there ------------------------------------------------------------- */

static void begin(drive_t *d) {
    d->target = d->at;
    d->left = d->speed = d->sum = 0.0f;
    d->want = d->at;
    d->want_rate = d->want_gain = 0.0f;
    d->ring_sum = 0;
    d->ring_n = 0;
    for (uint32_t i = 0; i < DRIVE_SMOOTH; i++) {
        d->ring_at[i] = (int32_t)(d->at * PLAN);
        d->ring_sum += d->ring_at[i];
        d->ring_speed[i] = 0.0f;
    }
    d->held = d->on_mark = d->over = d->quick = 0;
    d->steady = 0.0f;
    d->shakes = 0;
}

static void aim(drive_t *d, float target) {
    target = within(target, d->a->turn);
    d->left += target - d->target;
    d->target = target;
}

static void plan(drive_t *d) {
    const drive_axis_t *a = d->a;
    float half = 0.5f * a->gain * DT;
    float fast = root(half * half + 2.0f * a->gain * size(d->left)) - half; /* it can just stop from this */
    float step, most = a->gain * DT;
    int32_t at;
    if (fast > a->speed) fast = a->speed;
    if (d->left < 0.0f) fast = -fast;
    d->speed += within(fast - d->speed, most);
    step = d->speed * DT;
    if (size(d->left) <= 1e-6f && size(d->speed) <= 2.0f * most) {
        step = d->left;
        d->speed = 0.0f;
    }
    d->left -= step;
    if (d->speed == 0.0f && size(d->left) <= 1e-6f) d->left = 0.0f;
    at = (int32_t)((d->target - d->left) * PLAN);
    d->ring_sum += at - d->ring_at[d->ring_n];
    d->want_gain = (d->speed - d->ring_speed[d->ring_n]) * ((float)DRIVE_HZ / (float)DRIVE_SMOOTH);
    d->want_rate = (float)(at - d->ring_at[d->ring_n]) * ((float)DRIVE_HZ / (float)DRIVE_SMOOTH / PLAN);
    d->ring_at[d->ring_n] = at;
    d->ring_speed[d->ring_n] = d->speed;
    d->ring_n = (d->ring_n + 1) % DRIVE_SMOOTH;
    d->want = (float)(d->ring_sum / (int64_t)DRIVE_SMOOTH) / PLAN;
}

/* --- the windings ------------------------------------------------------------------------------------------- */

/* Sets ``volts`` across the windings in the direction ``phase``, whatever the battery has. */
static void field(uint32_t phase, float volts, const drive_in_t *in, drive_out_t *out) {
    const uint32_t THIRD = 0x55555555u;
    float bus = 1e-3f * (float)in->supply_mv, v[3], lo, hi, middle;
    if (bus < 8.0f) bus = 8.0f;
    v[0] = volts * cosine(phase);
    v[1] = volts * cosine(phase - THIRD);
    v[2] = -v[0] - v[1];
    lo = hi = v[0];
    for (int i = 1; i < 3; i++) {
        if (v[i] < lo) lo = v[i];
        if (v[i] > hi) hi = v[i];
    }
    middle = 0.5f * (lo + hi);
    for (int i = 0; i < 3; i++) {
        float share = 0.5f + within((v[i] - middle) / bus, 0.45f);
        out->duty[i] = (uint16_t)(share * (float)DRIVE_FULL + 0.5f);
    }
    out->on = 1;
}

static float amps_along(uint32_t phase, const drive_in_t *in) {
    const uint32_t THIRD = 0x55555555u;
    float a = (float)in->amps_ma[0], b = (float)in->amps_ma[1], c = (float)in->amps_ma[2];
    return 2e-3f / 3.0f * (a * cosine(phase) + b * cosine(phase - THIRD) + c * cosine(phase + THIRD));
}

/* Where the magnets stand, by the sensor. */
static uint32_t magnets(const drive_t *d) {
    uint32_t turned = (uint32_t)d->pos * d->a->pairs << (32u - d->a->bits);
    return d->phase + (d->sign > 0 ? turned : 0u - turned);
}

/* Pushes the shaft toward its plan. */
static void push(drive_t *d, const drive_in_t *in, drive_out_t *out) {
    const drive_axis_t *a = d->a;
    float w = a->stiff, off = d->want - d->at, gain, most = 1e-3f * (float)DRIVE_MOST_MV, volts;
    float way = d->want_rate / (size(d->want_rate) + 0.02f);
    float shake = 1e-3f * (float)DRIVE_SHAKE_MA * d->ohm; /* a current: the sensor's noise takes more volts too */
    int resting = d->want_rate == 0.0f && size(off) < 0.25f * a->settled;
    if (!resting) d->sum += a->creep * w * w * w * off * DT;
    gain = d->want_gain + w * w * off + 2.0f * w * (d->want_rate - d->rate) + d->sum;
    volts = d->ohm * (a->inertia * gain + a->drag * way) / a->kt + a->kt / 1.5f * d->want_rate;
    if (size(volts) > most) {
        if (volts * off > 0.0f && !resting) d->sum -= a->creep * w * w * w * off * DT; /* no use in asking for more */
        volts = within(volts, most);
        d->over++;
    } else {
        d->over = 0;
    }
    d->push = volts;
    d->steady += 5.0f * DT * (volts - d->steady);
    if (shake > 0.6f * most) shake = 0.6f * most; /* or it could never be seen */
    if (size(volts - d->steady) > shake && (volts > d->steady) != (d->side > 0)) {
        d->shakes = d->now - d->shook_at < MS(DRIVE_SHAKE_MS) ? d->shakes + 1 : 1;
        d->shook_at = d->now;
        d->side = volts > d->steady ? 1 : -1;
    }
    field(magnets(d) + QUARTER, d->sign > 0 ? volts : -volts, in, out);
}

/* --- what it does -------------------------------------------------------------------------------------------- */

static void enter(drive_t *d, uint32_t state) {
    d->state = state;
    d->leg = d->leg_at = 0;
    d->held = d->over = 0;
}

static void fail(drive_t *d, uint32_t fault) {
    if (d->state == DRIVE_FAULT) return;
    enter(d, DRIVE_FAULT);
    d->fault = fault;
    d->push = 0.0f;
    if (fault == DRIVE_FAULT_ALIGNMENT || fault == DRIVE_FAULT_WINDING) d->at_quarter = 0;
}

/* Leads the magnets a quarter period on and back again. The two readings lag by the same friction in opposite
 * directions, so their mean has none. If something is in the way, it tries the other side, then farther off. */
static void align(drive_t *d, const drive_in_t *in, drive_out_t *out) {
    static const int8_t BASE[] = {0, 0, -1, 1, -2, 2}, WAY[] = {1, -1, -1, 1, -1, 1};
    const uint32_t WALK = MS(DRIVE_WALK_MS), REST = MS(DRIVE_REST_MS);
    int32_t base = BASE[d->trial], way = WAY[d->trial], quarter = (int32_t)((1u << d->a->bits) / (4u * d->a->pairs));
    const float ALIGN_MV = (float)DRIVE_ALIGN_MV;
    float share, volts = 1e-3f * ALIGN_MV;
    uint32_t time = d->leg_at++, phase = (uint32_t)base * QUARTER;
    if (d->leg == 0) { /* bring it up, and measure the winding */
        uint32_t ramp = MS(DRIVE_RAMP_MS);
        if (time < ramp) volts *= (float)time / (float)ramp;
        else if (time == ramp) d->amp_sum = d->amp_n = 0.0f;
        else if (time >= ramp + REST / 2) {
            d->amp_sum += amps_along(phase, in);
            d->amp_n += 1.0f;
        }
        if (time >= ramp + 2 * REST) {
            float amps = d->amp_sum / d->amp_n, least = (float)DRIVE_OHM_LEAST_MOHM, most = (float)DRIVE_OHM_MOST_MOHM;
            if (d->trial == 0) {
                if (amps * most < ALIGN_MV || amps * least > ALIGN_MV) {
                    fail(d, DRIVE_FAULT_WINDING);
                    return;
                }
                d->ohm = volts / amps;
            }
            d->leg = 1;
            d->leg_at = 0;
        }
    } else { /* 1: there, 2: back */
        uint32_t walk = time < WALK ? time : WALK;
        share = (float)walk / (float)WALK;
        if (d->leg == 2) share = 1.0f - share;
        phase += (uint32_t)(int32_t)((float)way * share * (float)QUARTER);
        if (time == WALK + REST) {
            if (d->leg == 1) {
                d->there = d->pos;
                d->leg = 2;
            } else {
                int32_t moved = d->there - d->pos;
                int32_t far = moved < 0 ? -moved : moved;
                if (2 * far > quarter && 4 * far < 5 * quarter) {
                    uint32_t middle = (uint32_t)base * QUARTER + (uint32_t)(way * (int32_t)(QUARTER / 2));
                    uint32_t turned;
                    d->sign = (moved > 0) == (way > 0) ? 1 : -1;
                    turned = (uint32_t)(d->there + d->pos) * d->a->pairs << (31u - d->a->bits);
                    d->phase = middle - (d->sign > 0 ? turned : 0u - turned);
                    d->at_quarter = 1;
                    d->zero_seen = 0;
                    begin(d);
                    enter(d, d->known ? DRIVE_RUN : DRIVE_HOME);
                    return;
                }
                d->leg = 0;
                if (++d->trial == sizeof BASE) {
                    d->trial = 0;
                    fail(d, DRIVE_FAULT_ALIGNMENT);
                    return;
                }
            }
            d->leg_at = 0;
        }
    }
    field(phase, volts, in, out);
}

/* Tilt only: moves slowly up until the zero pulse comes, or a stop; then down to the other stop, and up again. */
static void search(drive_t *d, const drive_in_t *in, drive_out_t *out) {
    float up = d->leg == 1 ? -1.0f : 1.0f, near = 0.5f * d->a->behind;
    if (d->zero_seen && up > 0.0f) { /* always met from below, so always at the same place */
        d->origin = d->zero_pos + d->middle;
        d->known = 1;
        d->zero_seen = 0;
        d->at = (float)(d->pos - d->origin) * scale(d);
        begin(d);
        enter(d, DRIVE_RUN);
        push(d, in, out);
        return;
    }
    d->want += up * d->a->search * DT;
    d->want_rate = up * d->a->search;
    d->held = size(d->want - d->at) > near ? d->held + 1 : 0;
    if (d->held > MS(DRIVE_BLOCKED_MS) / 2) {
        d->want = d->at;
        d->sum = 0.0f;
        d->held = d->zero_seen = 0;
        if (++d->leg == 3) {
            fail(d, DRIVE_FAULT_ZERO);
            return;
        }
    }
    push(d, in, out);
}

static void run(drive_t *d, const drive_in_t *in, drive_out_t *out) {
    float off;
    if (d->now - d->ordered_at > MS(DRIVE_QUIET_MS)) {
        if (!d->alone) aim(d, d->target - d->left + d->speed * size(d->speed) / (2.0f * d->a->gain));
        d->alone = 1;
    } else {
        d->alone = 0;
        aim(d, d->goal);
    }
    plan(d);
    push(d, in, out);
    off = size(d->want - d->at);
    d->held = off > d->a->behind ? d->held + 1 : 0;
    if (d->held > MS(DRIVE_BLOCKED_MS) || d->over > MS(3 * DRIVE_BLOCKED_MS)) {
        fail(d, DRIVE_FAULT_BLOCKED);
        return;
    }
    if (d->zero_seen) { /* it passes here often: has the counter lost its place? */
        int32_t lost = d->zero_pos + d->middle - d->origin;
        d->zero_seen = 0;
        if (lost > 64 || lost < -64) fail(d, DRIVE_FAULT_SENSOR);
        else if (d->rate > 0.0f && (lost > 8 || lost < -8)) d->warned = 1; /* from above it comes a pulse's width early */
    }
    if (d->left != 0.0f || d->want_rate != 0.0f || d->alone) d->on_mark = 0;
    else if (off < d->a->settled) d->on_mark++;
    else if (off > 2.0f * d->a->settled || d->on_mark < MS(DRIVE_SETTLED_MS)) d->on_mark = 0;
}

void drive_init(drive_t *d, uint32_t axis) {
    static const drive_t EMPTY;
    *d = EMPTY;
    d->axis = axis;
    d->a = &DRIVE_AXIS[axis];
    d->ohm = 1.0f;
    d->sign = 1;
}

int drive_order(drive_t *d, const link_rx_t *rx) {
    const uint8_t *p = rx->payload;
    int32_t goal, middle;
    if (rx->type != LINK_AIM || rx->length != LINK_AIM_BYTES) return 0;
    goal = (int32_t)((uint32_t)p[2] | (uint32_t)p[3] << 8 | (uint32_t)p[4] << 16 | (uint32_t)p[5] << 24);
    middle = (int16_t)(uint16_t)((uint32_t)p[6] | (uint32_t)p[7] << 8);
    d->number = p[0];
    d->on = p[1] & DRIVE_ON;
    if (d->state == DRIVE_FAULT && (p[1] & DRIVE_CLEAR) && !d->on) {
        enter(d, DRIVE_OFF);
        d->fault = DRIVE_FAULT_NONE;
    }
    if (d->state == DRIVE_OFF || !d->heard) {
        if (d->axis == DRIVE_TILT) d->origin += d->known ? middle - d->middle : 0;
        else if (middle != d->middle) d->known = 0;
        d->middle = middle;
    }
    d->goal = 1e-6f * (float)goal;
    d->heard = 1;
    d->ordered_at = d->now;
    return 1;
}

void drive_step(drive_t *d, const drive_in_t *in, drive_out_t *out) {
    const int32_t most = DRIVE_AMPS_MOST_MA;
    int hears = listen(d, in);
    uint32_t quiet;
    d->now++;
    quiet = d->now - d->ordered_at;
    out->on = 0;
    out->duty[0] = out->duty[1] = out->duty[2] = 0;
    if (d->axis == DRIVE_PAN && !d->known && d->heard && d->started >= MS(100)) {
        /* One turn of the sensor is more than the mirror's travel, so there is only one place that this can be. */
        int32_t half = 1 << (d->a->bits - 1u), from = ((d->last - d->middle + half) & (2 * half - 1)) - half;
        d->origin = d->pos - from;
        d->at = (float)from * scale(d);
        d->known = 1;
    }
    watch(d, d->state == DRIVE_RUN ? d->want_gain : 0.0f);
    if (d->state == DRIVE_FAULT) {
        out->on = drive_fault_brakes(d->fault) && d->leg_at < MS(DRIVE_BRAKE_MS); /* phases low: windings shorted */
        d->leg_at++;
        return;
    }
    if (!d->on || quiet > MS(DRIVE_LET_GO_MS)) {
        d->on = 0;
        d->push = 0.0f;
        if (d->state != DRIVE_OFF) enter(d, DRIVE_OFF);
        return;
    }
    if (!hears) {
        if (d->state != DRIVE_OFF || d->now > MS(1000)) fail(d, DRIVE_FAULT_SENSOR);
        return;
    }
    if (in->supply_mv < DRIVE_SUPPLY_LEAST_MV || in->supply_mv > DRIVE_SUPPLY_MOST_MV) {
        fail(d, DRIVE_FAULT_SUPPLY);
        return;
    }
    if (in->board_dc > DRIVE_HOT_DC) {
        fail(d, DRIVE_FAULT_HOT);
        return;
    }
    d->much = in->amps_ma[0] > most || in->amps_ma[1] > most || in->amps_ma[2] > most || in->amps_ma[0] < -most
                      || in->amps_ma[1] < -most || in->amps_ma[2] < -most
                  ? d->much + 1
                  : 0;
    if (d->much > 3) {
        fail(d, DRIVE_FAULT_CURRENT);
        return;
    }
    if (d->state != DRIVE_ALIGN) {
        d->quick = size(d->rate) > 1.5f * d->a->speed + 0.3f ? d->quick + 1 : 0;
        if (d->state != DRIVE_OFF && d->quick > MS(5)) {
            d->quick = 0;
            fail(d, DRIVE_FAULT_RUNAWAY);
            return;
        }
    }
    if (d->state == DRIVE_OFF) {
        if (d->started < MS(100) || size(d->rate) > 0.2f) return; /* the sensor wakes up, or somebody turns it */
        if (d->known && size(d->at) > d->a->turn + 0.07f) {
            fail(d, DRIVE_FAULT_ZERO);
            return;
        }
        d->trial = 0;
        d->zero_seen = 0;
        begin(d);
        enter(d, !d->at_quarter ? DRIVE_ALIGN : d->known ? DRIVE_RUN : DRIVE_HOME);
    }
    if (d->state == DRIVE_ALIGN) align(d, in, out);
    else if (d->state == DRIVE_HOME) search(d, in, out);
    else run(d, in, out);
    if (d->shakes >= DRIVE_SHAKES_MOST) fail(d, DRIVE_FAULT_SHAKES);
    if (d->state == DRIVE_FAULT) { /* failed just now */
        out->on = 0;
        out->duty[0] = out->duty[1] = out->duty[2] = 0;
    }
}

/* --- the report ---------------------------------------------------------------------------------------------- */

static uint8_t *put16(uint8_t *p, float value) {
    int32_t v = (int32_t)(value + (value < 0.0f ? -0.5f : 0.5f));
    uint32_t u = (uint32_t)(v > 65535 ? 65535 : v < -32768 ? -32768 : v);
    p[0] = (uint8_t)(u & 0xffu);
    p[1] = (uint8_t)(u >> 8 & 0xffu);
    return p + 2;
}

/* Payload: number of the last order, state and axis, fault, flags, angle in millionths of a radian, speed in thousandths
 * of a radian a second, distance from the plan in hundred-thousandths of a radian, push in millivolts, supply in
 * millivolts, board temperature in tenths of a degree, bad readings so far. */
uint32_t drive_report(const drive_t *d, const drive_in_t *in, uint8_t frame[LINK_FRAME_MAX]) {
    uint8_t body[LINK_TURNED_BYTES], *p = body;
    int32_t at = (int32_t)(d->at * 1e6f);
    uint32_t u = (uint32_t)at;
    int settled = d->state == DRIVE_RUN && d->on_mark >= MS(DRIVE_SETTLED_MS);
    int known = d->known && d->started >= MS(100);
    *p++ = d->number;
    *p++ = (uint8_t)(d->state | d->axis << 4);
    *p++ = (uint8_t)d->fault;
    *p++ = (uint8_t)((settled ? DRIVE_IS_SETTLED : 0) | (known ? DRIVE_IS_KNOWN : 0) | (d->alone ? DRIVE_IS_ALONE : 0)
                     | (d->warned ? DRIVE_IS_WARNED : 0));
    for (int i = 0; i < 4; i++) *p++ = (uint8_t)(u >> 8 * i & 0xffu);
    p = put16(p, within(1e3f * d->rate, 32767.0f));
    p = put16(p, d->state == DRIVE_RUN ? within(1e5f * (d->want - d->at), 32767.0f) : 0.0f);
    p = put16(p, 1e3f * d->push);
    p = put16(p, (float)in->supply_mv);
    p = put16(p, (float)in->board_dc);
    put16(p, (float)d->bad_total);
    return link_frame(LINK_TURNED, body, LINK_TURNED_BYTES, frame);
}

/* --- words, for the tests and the page ------------------------------------------------------------------------ */

typedef struct {
    const char *name, *text;
    uint32_t value;
} word_t;

static const word_t STATES[] = {
#define X(name, text) {#name, text, 0},
    DRIVE_STATES(X)
#undef X
};
static const word_t FAULTS[] = {
#define X(name, brake, text) {#name, text, brake},
    DRIVE_FAULTS(X)
#undef X
};
static const word_t SETTINGS[] = {
#define X(name, value, text) {#name, text, value},
    DRIVE_SETTINGS_TABLE(X)
#undef X
};
#define COUNT(t) (sizeof t / sizeof t[0])

const char *drive_state_name(uint32_t i) { return i < COUNT(STATES) ? STATES[i].name : "?"; }
const char *drive_state_text(uint32_t i) { return i < COUNT(STATES) ? STATES[i].text : "?"; }
const char *drive_fault_name(uint32_t i) { return i < COUNT(FAULTS) ? FAULTS[i].name : "?"; }
const char *drive_fault_text(uint32_t i) { return i < COUNT(FAULTS) ? FAULTS[i].text : "?"; }
const char *drive_setting_name(uint32_t i) { return i < COUNT(SETTINGS) ? SETTINGS[i].name : "?"; }
const char *drive_setting_text(uint32_t i) { return i < COUNT(SETTINGS) ? SETTINGS[i].text : "?"; }
uint32_t drive_fault_brakes(uint32_t i) { return i < COUNT(FAULTS) ? FAULTS[i].value : 0; }
uint32_t drive_setting(uint32_t i) { return i < COUNT(SETTINGS) ? SETTINGS[i].value : 0; }
