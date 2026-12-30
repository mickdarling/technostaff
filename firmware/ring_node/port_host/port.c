/* A processor made of memory, with eight simulated sensors on a bus that takes as long as the real one. */
#include <string.h>

#include "../port.h"

typedef struct {
    uint64_t eyes_us; /* the sensor core's clock */
    uint64_t busy_us; /* how much of that the bus was in use */
    /* The world: the simulation fills this in. */
    uint32_t start_us[RING_SENSORS]; /* time to load this sensor */
    uint32_t absent[RING_SENSORS];   /* answers nothing at all */
    uint32_t mute[RING_SENSORS];     /* loads, but never has a reading */
    uint32_t period_us, bus_hz, read_bytes, first_ms, motion_n, command_n;
    ring_zone_t zone[RING_SENSORS][RING_ZONES];
    ring_motion_t motion[8];
    uint8_t command[64];
    /* What the program did. */
    uint32_t interlock_n, computer_n, lamps, fed, resets;
    uint8_t interlock[64], computer[256];
    /* The sensors' own memory. */
    uint64_t started_at[RING_SENSORS];
    uint32_t running[RING_SENSORS], made[RING_SENSORS], taken[RING_SENSORS];
    ring_zone_t held[RING_SENSORS][RING_ZONES];
} host_t;

typedef struct {
    ring_shared_t shared;
    ring_eyes_t eyes;
    ring_main_t main;
} host_program_t;

static host_t *h;
static uint32_t motion_at, command_at;

static void bus(uint32_t bytes) { /* nine bits for each byte */
    uint64_t us = ((uint64_t)bytes * 9u + 4u) * 1000000u / h->bus_hz;
    h->eyes_us += us;
    h->busy_us += us;
}

uint32_t port_ms(void) { return (uint32_t)(h->eyes_us / 1000u) + h->first_ms; }
void port_bus_reset(void) { h->resets++; }

int port_sensor_start(uint32_t i) {
    bus(2); /* choose the sensor */
    if (h->absent[i]) return 0;
    h->eyes_us += h->start_us[i];
    h->running[i] = 1;
    h->started_at[i] = h->eyes_us;
    h->made[i] = h->taken[i] = 0;
    return 1;
}

int port_sensor_ready(uint32_t i) {
    bus(2);
    if (h->absent[i]) return -1;
    bus(8); /* two addresses, a register number, four bytes */
    return h->made[i] != h->taken[i];
}

int port_sensor_read(uint32_t i, ring_zone_t zone[RING_ZONES]) {
    if (h->absent[i]) return 0;
    bus(h->read_bytes + 4u);
    h->taken[i] = h->made[i];
    memcpy(zone, h->held[i], sizeof h->held[i]);
    return 1;
}

int port_motion(ring_motion_t *m) {
    if (motion_at >= h->motion_n) return 0;
    *m = h->motion[motion_at++];
    return 1;
}

int port_command_byte(uint8_t *byte) {
    if (command_at >= h->command_n) return 0;
    *byte = h->command[command_at++];
    return 1;
}

void port_send_interlock(const uint8_t *frame, uint32_t length) {
    if (h->interlock_n + length > sizeof h->interlock) return;
    memcpy(h->interlock + h->interlock_n, frame, length);
    h->interlock_n += length;
}

void port_send_computer(const uint8_t *frame, uint32_t length) {
    if (h->computer_n + length > sizeof h->computer) return;
    memcpy(h->computer + h->computer_n, frame, length);
    h->computer_n += length;
}

void port_lamps(uint32_t percent) { h->lamps = percent; }
void port_feed_watchdog(void) { h->fed++; }

uint32_t host_sizeof(uint32_t which) { return (uint32_t)(which ? sizeof(host_program_t) : sizeof(host_t)); }

void host_start(host_program_t *p, host_t *board) {
    h = board;
    ring_eyes_start(&p->eyes, &p->shared);
    ring_main_start(&p->main, &p->shared, h->first_ms);
}

/* One millisecond. ``now`` counts from the start; the program's own clock runs ``first_ms`` ahead of it. */
void host_tick(host_program_t *p, host_t *board, uint32_t now, uint32_t stalled) {
    h = board;
    motion_at = command_at = 0;
    h->interlock_n = h->computer_n = 0;
    for (uint32_t i = 0; i < RING_SENSORS; i++) { /* a sensor keeps what it saw when its reading was complete */
        uint64_t at = (uint64_t)now * 1000u;
        uint32_t made;
        if (!h->running[i] || h->mute[i] || at < h->started_at[i]) continue;
        made = (uint32_t)((at - h->started_at[i]) / h->period_us);
        if (made == h->made[i]) continue;
        h->made[i] = made;
        memcpy(h->held[i], h->zone[i], sizeof h->held[i]);
    }
    while (!stalled && h->eyes_us < (uint64_t)now * 1000u) {
        uint64_t before = h->eyes_us;
        ring_eyes_step(&p->eyes);
        if (h->eyes_us < before + 5u) h->eyes_us = before + 5u;
    }
    ring_main_step(&p->main, now + h->first_ms);
    h->motion_n = h->command_n = 0;
}
