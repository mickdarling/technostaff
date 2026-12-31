/* A motor made of sums: windings, magnets, friction, a mirror that hangs beside its axis, the deck that holds the motor and
 * gives a little, two hard stops, and a sensor with its faults. The program under test is drive.c, unchanged.
 *
 * Doubles and libm are fine here. The values come from runtime/drives.py, which says where each is from. */
#include <math.h>
#include <string.h>

#include "../drive.h"

#define SUB 5 /* sums for each step of the program */
#define TURN 6.283185307179586

typedef struct {
    /* the machine */
    double ohm, henry, kt, pairs, inertia, drag, sticky, cogging, unbalance, lean, stop_low, stop_high;
    double deck_inertia, deck_stiff, deck_loss, dead_volts;
    double sensor_offset, sensor_noise, magnet_offset; /* rad, rad rms, electrical rad */
    double zero_at, zero_wide;                         /* rad: where the tilt sensor's zero pulse is */
    double steps;                                      /* the tilt sensor counts in one turn, as it was set */
    double phase_order;                                /* -1: two motor wires swapped */
    double supply_mv, board_dc;
    /* what goes wrong: the simulation fills this in */
    double finger;       /* N m against the shaft, at most: a hand that holds it where it is */
    double shove;        /* N m on the shaft */
    uint32_t word_and, word_or, flag, glitch, counts_lost, open_phase, shorted;
    /* state */
    double at, rate, deck, deck_rate, id, iq, finger_at;
    uint32_t finger_on, seed, count, power_count;
    /* what it did */
    drive_in_t in;
    drive_out_t out;
    uint32_t sent_n, turned_on;
    uint8_t sent[256];
} host_t;

static uint32_t dice(host_t *h) { /* xorshift: the same every time */
    uint32_t x = h->seed ? h->seed : 1u;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    return h->seed = x;
}

static double noise(host_t *h) { /* near enough to a bell curve, one wide */
    double sum = 0.0;
    for (int i = 0; i < 12; i++) sum += (double)dice(h) / 4294967296.0;
    return sum - 6.0;
}

static double steady(double x, double knee) { return x / (fabs(x) + knee); }

static void turn(host_t *h, double dt) {
    double shaft = h->at - h->deck, speed = h->rate - h->deck_rate, el = h->pairs * shaft + h->magnet_offset;
    double pulls = h->kt * h->iq, against, stop = 0.0, v[3], bus = 1e-3 * h->supply_mv, a, b, vd, vq, share;
    const drive_out_t *o = &h->out;
    /* windings */
    if (o->on && !h->open_phase) {
        double middle = 0.0, ca = cos(el), sa = sin(el);
        for (int i = 0; i < 3; i++) v[i] = bus * o->duty[i] / (double)DRIVE_FULL;
        if (h->phase_order < 0) {
            double swap = v[1];
            v[1] = v[2];
            v[2] = swap;
        }
        for (int i = 0; i < 3; i++) middle += v[i] / 3.0;
        a = v[0] - middle;
        b = (v[1] - v[2]) / sqrt(3.0);
        vd = a * ca + b * sa;
        vq = b * ca - a * sa;
        share = hypot(h->id, h->iq); /* the transistors' dead time eats a little, against the current */
        vd -= h->dead_volts * h->id / (share + 0.05);
        vq -= h->dead_volts * h->iq / (share + 0.05);
        h->id += dt * (vd - h->ohm * h->id + h->pairs * speed * h->henry * h->iq) / h->henry;
        h->iq += dt * (vq - h->ohm * h->iq - h->pairs * speed * h->henry * h->id - h->kt / 1.5 * speed) / h->henry;
    } else {
        h->id = h->iq = 0.0;
    }
    /* what pushes on the shaft, against the deck */
    pulls += h->cogging * sin(264.0 * shaft);
    against = h->drag + h->sticky * exp(-fabs(speed) / 0.02);
    pulls -= against * steady(speed, 0.002);
    if (shaft < h->stop_low) stop = 60.0 * (h->stop_low - shaft) - 0.05 * speed;
    if (shaft > h->stop_high) stop = 60.0 * (h->stop_high - shaft) - 0.05 * speed;
    pulls += stop;
    /* and against the room */
    {
        double outside = h->shove + h->unbalance * sin(h->lean) * cos(h->at);
        if (h->finger > 0.0) {
            double hold;
            if (!h->finger_on) h->finger_at = h->at;
            h->finger_on = 1;
            hold = 20.0 * (h->finger_at - h->at) - 0.02 * h->rate;
            outside += hold > h->finger ? h->finger : hold < -h->finger ? -h->finger : hold;
        } else {
            h->finger_on = 0;
        }
        h->rate += dt * (pulls + outside) / h->inertia;
        h->deck_rate += dt * (-pulls - h->deck_stiff * h->deck - h->deck_loss * h->deck_rate) / h->deck_inertia;
    }
    h->at += dt * h->rate;
    h->deck += dt * h->deck_rate;
}

static void pan_sensor(host_t *h) {
    double shaft = h->at - h->deck + h->sensor_offset + h->sensor_noise * noise(h);
    int32_t step = (int32_t)floor(shaft / TURN * 16384.0);
    uint32_t word = (uint32_t)step & 0x3fffu, ones;
    if (h->flag) word |= 0x4000u;
    ones = word;
    for (uint32_t k = 8; k; k >>= 1) ones ^= ones >> k;
    if (ones & 1u) word |= 0x8000u;
    if (h->glitch && dice(h) % 10000u < h->glitch) word ^= 1u << (dice(h) & 15u); /* so many in ten thousand */
    h->in.word = (uint16_t)((word & h->word_and) | h->word_or);
}

static void tilt_sensor(host_t *h) {
    double shaft = h->at - h->deck + h->sensor_noise * noise(h), before, now;
    int32_t step = (int32_t)floor(shaft / TURN * h->steps);
    int32_t last = (int32_t)h->count;
    if (step < last - 2) h->count = (uint32_t)(step + 2); /* its own backlash, against flutter */
    else if (step > last) h->count = (uint32_t)step;
    before = fabs(remainder((double)last / h->steps * TURN - h->zero_at, TURN));
    now = fabs(remainder((double)(int32_t)h->count / h->steps * TURN - h->zero_at, TURN));
    h->in.zero_new = now <= 0.5 * h->zero_wide && before > 0.5 * h->zero_wide && !h->word_or;
    if (h->word_and == 0xffffu) h->in.word = (uint16_t)(h->count - h->power_count - h->counts_lost);
    h->in.zero_at = h->in.word;
}

uint32_t host_sizeof(uint32_t which) { return (uint32_t)(which ? sizeof(drive_t) : sizeof(host_t)); }

void host_start(drive_t *d, host_t *h, uint32_t axis) {
    drive_init(d, axis);
    h->count = h->power_count = (uint32_t)(int32_t)floor(h->at / TURN * h->steps);
}

/* ``steps`` steps of the program. ``frames`` is what the computer has sent before the first of them. */
void host_run(drive_t *d, host_t *h, link_rx_t *line, const uint8_t *frames, uint32_t frames_n, uint32_t steps) {
    h->sent_n = 0;
    for (uint32_t i = 0; i < frames_n; i++)
        if (link_take(line, frames[i])) drive_order(d, line);
    for (uint32_t s = 0; s < steps; s++) {
        double ca, sa, el, ia, ib, ic;
        if (d->axis == DRIVE_PAN) pan_sensor(h);
        else tilt_sensor(h);
        el = h->pairs * (h->at - h->deck) + h->magnet_offset;
        ca = cos(el);
        sa = sin(el);
        ia = h->id * ca - h->iq * sa;
        ib = -0.5 * ia + 0.8660254 * (h->id * sa + h->iq * ca);
        ic = -ia - ib;
        if (h->phase_order < 0) {
            double swap = ib;
            ib = ic;
            ic = swap;
        }
        /* one step of the converter is 29 mA */
        h->in.amps_ma[0] = (int16_t)(29.0 * floor(1e3 * ia / 29.0 + 0.5 + 0.8 * noise(h)) + (h->shorted ? 9000.0 : 0.0));
        h->in.amps_ma[1] = (int16_t)(29.0 * floor(1e3 * ib / 29.0 + 0.5 + 0.8 * noise(h)));
        h->in.amps_ma[2] = (int16_t)(29.0 * floor(1e3 * ic / 29.0 + 0.5 + 0.8 * noise(h)));
        h->in.supply_mv = (int32_t)h->supply_mv;
        h->in.board_dc = (int32_t)h->board_dc;
        drive_step(d, &h->in, &h->out); /* the phases change at once: the real ones lag by half a step */
        h->turned_on += h->out.on;
        for (int k = 0; k < SUB; k++) turn(h, 1.0 / (double)DRIVE_HZ / SUB);
        if (d->now % (DRIVE_REPORT_MS * (DRIVE_HZ / 1000u)) == 0 && h->sent_n + LINK_FRAME_MAX < sizeof h->sent)
            h->sent_n += drive_report(d, &h->in, h->sent + h->sent_n);
    }
}

const drive_axis_t *host_axis(uint32_t axis) { return &DRIVE_AXIS[axis]; }
