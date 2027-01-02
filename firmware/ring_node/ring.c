#include "ring.h"

#include "feet.h"
#include "port.h"

static uint32_t age(uint32_t now, uint32_t then) { return now - then; } /* right across the clock's wrap */

/* --- the settings, for the tests and the page ----------------------------------------------------------- */

static const struct {
    const char *name, *text;
    uint32_t value;
} SETTINGS[] = {
#define X(name, value, text) {#name, text, value},
    RING_SETTINGS_TABLE(X)
#undef X
};
#define SETTINGS_N (sizeof SETTINGS / sizeof SETTINGS[0])

const char *ring_setting_name(uint32_t i) { return i < SETTINGS_N ? SETTINGS[i].name : "?"; }
const char *ring_setting_text(uint32_t i) { return i < SETTINGS_N ? SETTINGS[i].text : "?"; }
uint32_t ring_setting(uint32_t i) { return i < SETTINGS_N ? SETTINGS[i].value : 0; }

/* --- the sensor core -------------------------------------------------------------------------------------- */

/* ST's status codes: 5 is a good range, 6 the first one after a start, 9 good with a wide pulse, 255 no target. The
 * rest are measurements the sensor itself does not trust. */
uint32_t ring_nearest(const ring_zone_t zone[RING_ZONES], uint16_t *doubt) {
    uint32_t nearest = RING_FAR_MM, unsure = 0;
    for (uint32_t z = 0; z < RING_ZONES; z++) {
        uint32_t mm = zone[z].mm > 0 ? (uint32_t)zone[z].mm : 0; /* less than nothing: it touches the window */
        uint32_t status = zone[z].status;
        if (!zone[z].targets || status == 255) continue;
        if (status != 5 && status != 6 && status != 9) {
            unsure |= 1u << z;
            if (!((uint32_t)*doubt >> z & 1u)) continue;
        }
        if (mm < nearest) nearest = mm;
    }
    *doubt = (uint16_t)unsure;
    return nearest;
}

static uint32_t root(uint64_t v) {
    uint64_t r = 0, bit = 1ull << 62;
    while (bit > v) bit >>= 2;
    for (; bit; bit >>= 2) {
        if (v >= r + bit) {
            v -= r + bit;
            r = (r >> 1) + bit;
        } else {
            r >>= 1;
        }
    }
    return (uint32_t)r;
}

/* A zone does not say where in it the thing is. So take the one of its middle and corners that is nearest the axis. */
static uint32_t foot_place(const ring_foot_zone_t *f, uint32_t mm) {
    uint32_t best = RING_FAR_MM;
    for (int k = 0; k < 5; k++) {
        int64_t x = (int64_t)RING_FOOT_AT_MM * RING_FOOT_Q + (int64_t)mm * f->out[k];
        int64_t y = (int64_t)mm * f->across[k];
        uint32_t rho = (root((uint64_t)(x * x + y * y)) + RING_FOOT_Q / 2) / RING_FOOT_Q;
        if (rho < best) best = rho;
    }
    return best;
}

uint32_t ring_foot(const ring_zone_t zone[RING_ZONES], uint16_t *doubt) {
    uint32_t nearest = RING_FAR_MM, unsure = 0;
    for (uint32_t z = 0; z < RING_ZONES; z++) {
        const ring_foot_zone_t *f = &RING_FOOT_TABLE[z];
        uint32_t mm = zone[z].mm > 0 ? (uint32_t)zone[z].mm : 0, empty = f->empty_mm;
        uint32_t status = zone[z].status;
        int blind = !zone[z].targets || status == 255;
        if (blind || (status != 5 && status != 6 && status != 9)) {
            unsure |= 1u << z;
            if (!((uint32_t)*doubt >> z & 1u)) continue;
        }
        if (blind) {
            nearest = 0; /* there is always a floor to see. Without it, a cat would not be seen either */
        } else if (mm + RING_FOOT_MARGIN_MM < empty) {
            uint32_t place = foot_place(f, mm);
            place = place > RING_FOOT_AHEAD_MM ? place - RING_FOOT_AHEAD_MM : 0;
            if (place < nearest) nearest = place;
        } else if (mm > empty + RING_FOOT_SLACK_MM) {
            nearest = 0;
        }
    }
    *doubt = (uint16_t)unsure;
    return nearest;
}

void ring_eyes_start(ring_eyes_t *e, ring_shared_t *shared) {
    e->out = shared;
    e->next = 0;
    for (uint32_t i = 0; i < RING_ALL; i++) {
        e->up[i] = e->heard_at[i] = e->tried[i] = e->tried_at[i] = 0;
        e->wait_ms[i] = RING_RETRY_MS;
        e->doubt[i] = e->count[i] = 0;
        shared->said[i] = 0;
    }
    shared->turns = shared->loads = 0;
}

static void load(ring_eyes_t *e, uint32_t i) {
    uint32_t now;
    port_bus_reset(); /* one sensor that holds the bus down must not take the others with it */
    e->up[i] = port_sensor_start(i) ? 1 : 0;
    now = port_ms();
    e->tried[i] = 1;
    e->tried_at[i] = now;
    e->wait_ms[i] = e->wait_ms[i] < RING_RETRY_MOST_MS / 2 ? 2 * e->wait_ms[i] : RING_RETRY_MOST_MS;
    e->doubt[i] = i < RING_SENSORS ? 0u : 0xffffu; /* one that looks down has to show the floor first */
    e->out->loads++;
    /* Nobody was asked while this one was loaded, so none of the others is to blame for its silence. */
    for (uint32_t j = 0; j < RING_ALL; j++) e->heard_at[j] = now;
}

void ring_eyes_step(ring_eyes_t *e) {
    uint32_t i = e->next, now = port_ms();
    e->next = (i + 1) % RING_ALL;
    e->out->turns++;
    if (!e->up[i]) {
        if (!e->tried[i] || age(now, e->tried_at[i]) >= e->wait_ms[i]) load(e, i);
        return;
    }
    if (age(now, e->heard_at[i]) < RING_ASK_MS) return;
    if (port_sensor_ready(i) > 0) {
        ring_zone_t zone[RING_ZONES];
        if (port_sensor_read(i, zone)) {
            uint32_t mm = i < RING_SENSORS ? ring_nearest(zone, &e->doubt[i]) : ring_foot(zone, &e->doubt[i]);
            e->heard_at[i] = now;
            e->wait_ms[i] = RING_RETRY_MS;
            e->count[i]++;
            e->out->said[i] = (uint32_t)e->count[i] << 16 | mm;
            return;
        }
    }
    if (age(now, e->heard_at[i]) >= RING_SILENT_MS) e->up[i] = 0;
}

/* --- the main core ---------------------------------------------------------------------------------------- */

void ring_main_start(ring_main_t *m, const ring_shared_t *shared, uint32_t now) {
    static const ring_main_t EMPTY;
    *m = EMPTY;
    m->eyes = shared;
    m->sent_at = m->report_at = m->turned_at = now;
}

static uint8_t *put16(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xffu);
    p[1] = (uint8_t)(v >> 8 & 0xffu);
    return p + 2;
}

static int fresh(const ring_main_t *m, uint32_t i, uint32_t now) {
    return m->heard[i] && age(now, m->at[i]) < RING_FRESH_MS;
}

/* Number, how many of the eight answered lately, nearest distance: what link_read_node() on the other side expects.
 * A sensor of the floor watch that has nothing fresh to say counts as somebody at the staff's foot. */
static void tell_interlock(ring_main_t *m, uint32_t now) {
    uint8_t body[LINK_NODE_BYTES], frame[LINK_FRAME_MAX];
    uint32_t answered = 0, nearest = RING_FAR_MM;
    for (uint32_t i = 0; i < RING_ALL; i++) {
        uint32_t mm = fresh(m, i, now) ? m->mm[i] : 0;
        if (i < RING_SENSORS) {
            if (!fresh(m, i, now)) continue;
            answered++;
        }
        if (mm < nearest) nearest = mm;
    }
    body[0] = m->frames++;
    body[1] = (uint8_t)answered;
    put16(body + 2, nearest);
    port_send_interlock(frame, link_frame(LINK_NODE, body, LINK_NODE_BYTES, frame));
}

/* Number, a bit for each sensor that answered, lamps in percent, loads so far, and eight distances (65535: silent). */
static void tell_computer(ring_main_t *m, uint32_t now) {
    uint8_t body[LINK_RING_BYTES], frame[LINK_FRAME_MAX], *p = body + 4;
    uint32_t bits = 0;
    for (uint32_t i = 0; i < RING_SENSORS; i++) {
        int good = fresh(m, i, now);
        if (good) bits |= 1u << i;
        p = put16(p, good ? m->mm[i] : 65535u);
    }
    body[0] = m->reports++;
    body[1] = (uint8_t)bits;
    body[2] = (uint8_t)m->lamp;
    body[3] = (uint8_t)(m->eyes->loads > 255u ? 255u : m->eyes->loads);
    port_send_computer(frame, link_frame(LINK_RING, body, LINK_RING_BYTES, frame));
}

static void tell_motion(ring_main_t *m, const ring_motion_t *s) {
    uint8_t body[LINK_MOTION_BYTES], frame[LINK_FRAME_MAX], *p = body;
    *p++ = m->motions++;
    p = put16(p, s->at_us & 0xffffu);
    p = put16(p, s->at_us >> 16);
    for (int k = 0; k < 3; k++) p = put16(p, (uint32_t)s->gyro[k]);
    for (int k = 0; k < 3; k++) p = put16(p, (uint32_t)s->accel[k]);
    port_send_computer(frame, link_frame(LINK_MOTION, body, LINK_MOTION_BYTES, frame));
}

void ring_main_step(ring_main_t *m, uint32_t now) {
    ring_motion_t motion;
    uint8_t byte;

    for (int i = 0; i < 64 && port_command_byte(&byte); i++)
        if (link_take(&m->computer, byte) == LINK_LAMP && m->computer.length == LINK_LAMP_BYTES) {
            uint32_t asked = m->computer.payload[1];
            m->lamp = asked > RING_LAMP_MOST ? RING_LAMP_MOST : asked;
            m->lamp_at = now;
        }
    if (age(now, m->lamp_at) >= RING_LAMP_MS) m->lamp = 0;
    port_lamps(m->lamp);

    for (uint32_t i = 0; i < RING_ALL; i++) {
        uint32_t said = m->eyes->said[i];
        if (said >> 16 == m->count[i]) continue;
        m->count[i] = said >> 16;
        m->mm[i] = said & 0xffffu;
        m->at[i] = now;
        m->heard[i] = 1;
    }
    if (age(now, m->sent_at) >= RING_SEND_MS) {
        m->sent_at = now;
        tell_interlock(m, now);
    }
    if (age(now, m->report_at) >= RING_REPORT_MS) {
        m->report_at = now;
        tell_computer(m, now);
    }
    for (int i = 0; i < 4 && port_motion(&motion); i++) tell_motion(m, &motion);

    if (m->eyes->turns != m->turns) {
        m->turns = m->eyes->turns;
        m->turned_at = now;
    }
    if (age(now, m->turned_at) < RING_STALL_MS) port_feed_watchdog();
}
