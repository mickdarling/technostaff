/* Runs the camera ring's program with sensors that come and go and rubbish on its line, under the sanitizers.
 * Built and run by tests/test_ring_node.py. */
#include <stdio.h>
#include <string.h>

#include "port_host/port.c"

static uint32_t seed = 2463534242u;
static uint32_t rnd(uint32_t n) {
    seed ^= seed << 13, seed ^= seed >> 17, seed ^= seed << 5;
    return seed % n;
}

int main(void) {
    static host_program_t p;
    static host_t b;
    unsigned long all = 0, frames = 0, broken = 0;
    link_rx_t rx = {0};
    b.period_us = 66667, b.bus_hz = 400000, b.read_bytes = 124;
    b.first_ms = 0xffffffffu - 40000u; /* the clock wraps on the way */
    for (uint32_t i = 0; i < RING_SENSORS; i++) b.start_us[i] = 200000;
    host_start(&p, &b);
    for (uint32_t now = 1; now <= 200000; now++) {
        if (!rnd(3000)) b.absent[rnd(RING_SENSORS)] ^= 1;
        if (!rnd(3000)) b.mute[rnd(RING_SENSORS)] ^= 1;
        if (now % 20000 < 10000) memset(b.absent, 0, sizeof b.absent), memset(b.mute, 0, sizeof b.mute);
        for (int k = 0; k < 4; k++) {
            ring_zone_t *z = &b.zone[rnd(RING_SENSORS)][rnd(RING_ZONES)];
            z->targets = (uint8_t)rnd(3), z->status = (uint8_t)rnd(256), z->mm = (int16_t)(rnd(65536) - 32768);
        }
        for (b.command_n = 0; b.command_n < rnd(64); b.command_n++) b.command[b.command_n] = (uint8_t)rnd(256);
        for (b.motion_n = 0; b.motion_n < rnd(8); b.motion_n++)
            for (int k = 0; k < 3; k++) b.motion[b.motion_n].gyro[k] = b.motion[b.motion_n].accel[k] = INT16_MIN;
        host_tick(&p, &b, now, !rnd(50));
        broken += b.lamps > RING_LAMP_MOST;
        for (uint32_t k = 0; k < b.interlock_n; k++)
            if (link_take(&rx, b.interlock[k]) == LINK_NODE) {
                uint32_t mm = (uint32_t)rx.payload[2] | (uint32_t)rx.payload[3] << 8;
                frames++;
                all += rx.payload[1] == 8;
                broken += rx.payload[1] > 8 || mm > RING_FAR_MM;
            }
    }
    printf("{\"frames\": %lu, \"all\": %lu, \"broken\": %lu, \"bad\": %u}\n", frames, all, broken, rx.bad);
    return broken || rx.bad;
}
