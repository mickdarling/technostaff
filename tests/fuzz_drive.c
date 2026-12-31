/* Runs the motor drive's program with sensors that lie, orders that make no sense and rubbish on its line, under the
 * sanitizers, and checks after each step what must never happen. Built and run by tests/test_motor_drive.py.
 *
 * The shaft follows the windings while the program looks for the magnets, and follows its plan afterwards. That is no
 * motor, but it takes the program through all of its states. */
#include <stdio.h>

#include "drive.h"

static uint32_t seed = 2463534242u;
static uint32_t rnd(uint32_t n) {
    seed ^= seed << 13, seed ^= seed >> 17, seed ^= seed << 5;
    return seed % n;
}

static float field_of(const drive_out_t *o) { /* electrical angle of what the phases push, in turns, by looking for it */
    float best = -1e9f, at = 0.0f, v[3];
    for (int i = 0; i < 3; i++) v[i] = (float)o->duty[i] / 65535.0f - 0.5f;
    for (uint32_t k = 0; k < 64; k++) {
        uint32_t p = k << 26;
        float along = v[0] * drive_sin(p + 0x40000000u) + v[1] * drive_sin(p + 0x40000000u - 0x55555555u)
                      + v[2] * drive_sin(p + 0x40000000u + 0x55555555u);
        if (along > best) best = along, at = (float)k / 64.0f;
    }
    return at;
}

static uint16_t parity(uint32_t word) {
    uint32_t ones = word;
    for (uint32_t k = 8; k; k >>= 1) ones ^= ones >> k;
    return (uint16_t)(word | (ones & 1u) << 15);
}

int main(void) {
    static drive_t d;
    unsigned long states[5] = {0}, faults[16] = {0}, broken = 0, steps = 0, reports = 0;
    for (uint32_t life = 0; life < 50; life++) {
        uint32_t axis = life & 1, bits = axis == DRIVE_PAN ? 14 : 16, was = DRIVE_OFF, fault = 0, braked = 0, cleared = 0;
        float place = 0.3f, pulled = 0.3f, last = 0.0f; /* rad, rad, electrical turns */
        link_rx_t line = {0}, back = {0};
        drive_in_t in = {0};
        drive_out_t out = {{0}, 0};
        int ordered = 0, wild = rnd(3) == 0, quiet = 0;
        int16_t middle = (int16_t)(axis == DRIVE_PAN ? 3000 : (int)rnd(400) - 200);
        drive_init(&d, axis);
        d.now = rnd(4) ? 0 : 0xffffffffu - rnd(20000); /* the clock wraps on the way */
        d.ordered_at = d.now;
        in.supply_mv = 14800, in.board_dc = 300;
        for (uint32_t s = 0; s < 40000; s++) {
            if (s % 100 == 0 && !quiet) {
                uint8_t body[LINK_AIM_BYTES], frame[LINK_FRAME_MAX];
                int32_t goal = rnd(20) ? (int32_t)rnd(800000) - 400000 : (int32_t)(rnd(0xffffffffu));
                uint32_t n, u;
                body[0] = (uint8_t)s;
                body[1] = (uint8_t)(rnd(100) ? DRIVE_ON : rnd(256));
                if (d.state == DRIVE_FAULT && rnd(4) == 0) body[1] = DRIVE_CLEAR;
                if (rnd(4)) goal = (int32_t)(1e6f * d.goal * (float)ordered);
                if (goal > 0x7fff0000 || goal < -0x7fff0000) goal = 0;
                u = (uint32_t)goal;
                for (int i = 0; i < 4; i++) body[2 + i] = (uint8_t)(u >> 8 * i);
                body[6] = (uint8_t)((uint16_t)middle & 255u), body[7] = (uint8_t)((uint16_t)middle >> 8);
                n = link_frame(LINK_AIM, body, LINK_AIM_BYTES, frame);
                if (wild && !rnd(5)) frame[rnd(n)] ^= (uint8_t)(1u << rnd(8));
                for (uint32_t i = 0; i < n; i++)
                    if (link_take(&line, frame[i])) {
                        ordered |= drive_order(&d, &line);
                        cleared |= (line.payload[1] & DRIVE_CLEAR) && !(line.payload[1] & DRIVE_ON);
                    }
            }
            if (wild) {
                if (!rnd(3000)) quiet = !quiet;
                if (link_take(&line, (uint8_t)rnd(256))) ordered |= drive_order(&d, &line);
                if (!rnd(4000)) in.supply_mv = (int32_t)rnd(0xffffffffu) / 2;
                if (!rnd(1000)) in.supply_mv = 14800;
                if (!rnd(9000)) in.board_dc = (int32_t)rnd(0xffffffffu) / 2;
                if (!rnd(1000)) in.board_dc = 300;
            }
            /* the shaft */
            if (d.state == DRIVE_ALIGN && out.on) {
                float now = field_of(&out), by = now - last;
                by -= by > 0.5f ? 1.0f : by < -0.5f ? -1.0f : 0.0f;
                if (was == DRIVE_ALIGN) pulled += by * 6.2831853f / 11.0f;
                place += 0.02f * (pulled - place);
                last = now;
            } else if (d.state == DRIVE_RUN || d.state == DRIVE_HOME) {
                place = pulled = d.want;
            }
            in.zero_new = 0;
            {
                /* ``want`` counts from the middle, so the shaft's own place is found by adding where that is */
                int32_t steps_at = (int32_t)(place / 6.2831853f * (float)(1u << bits)) + d.origin * (axis == DRIVE_TILT && d.known)
                                   + (axis == DRIVE_PAN ? middle : 0) + (int32_t)rnd(3);
                in.word = (uint16_t)steps_at;
                if (axis == DRIVE_PAN) in.word = parity((uint32_t)steps_at & 0x3fffu);
                else if (d.state == DRIVE_HOME && !rnd(2000)) in.zero_new = 1, in.zero_at = in.word;
            }
            /* one wrong count ends the tilt axis's day: its sensor has no parity, and a counter cannot jump */
            if (!rnd(axis == DRIVE_TILT ? wild ? 9000 : 50000 : wild ? 40 : 4000)) in.word = (uint16_t)rnd(65536);
            for (int i = 0; i < 3; i++) {
                in.amps_ma[i] = (int16_t)(out.on ? ((float)out.duty[i] / 65535.0f - 0.5f) * 14.8e3f / 2.8f : 0.0f);
                if (wild && !rnd(5000)) in.amps_ma[i] = (int16_t)(rnd(65536) - 32768);
            }
            was = d.state;
            fault = d.fault;
            drive_step(&d, &in, &out);
            steps++;
            states[d.state > 4 ? 0 : d.state]++;
            faults[d.fault & 15]++;
            /* never: */
            broken += d.state > DRIVE_FAULT || (d.state == DRIVE_FAULT) != (d.fault != DRIVE_FAULT_NONE);
            broken += was == DRIVE_FAULT && d.state != DRIVE_FAULT && !cleared; /* go on after a fault by itself */
            broken += was == DRIVE_FAULT && d.state == DRIVE_FAULT && fault != d.fault; /* forget the first one */
            broken += out.on && (!ordered || d.state == DRIVE_OFF);
            broken += out.on && d.state != DRIVE_FAULT && (in.supply_mv < DRIVE_SUPPLY_LEAST_MV || in.supply_mv > DRIVE_SUPPLY_MOST_MV);
            braked = d.state == DRIVE_FAULT && out.on ? braked + 1 : 0;
            broken += braked > DRIVE_BRAKE_MS * (DRIVE_HZ / 1000u);
            for (int i = 0; i < 3; i++) {
                float volts = ((float)out.duty[i] / 65535.0f - 0.5f) * 1e-3f * (float)in.supply_mv;
                if (d.state == DRIVE_FAULT || !out.on) broken += out.duty[i] != 0;
                else broken += volts > 3.01f || volts < -3.01f; /* half of the way from wire to wire is less still */
            }
            cleared = 0;
            if (s % 50 == 0) {
                uint8_t frame[LINK_FRAME_MAX];
                uint32_t n = drive_report(&d, &in, frame), whole = 0;
                for (uint32_t i = 0; i < n; i++) whole |= link_take(&back, frame[i]) == LINK_TURNED;
                broken += !whole || (back.payload[1] >> 4) != axis;
                reports++;
            }
        }
    }
    printf("{\"steps\": %lu, \"reports\": %lu, \"broken_rules\": %lu, \"states\": [", steps, reports, broken);
    for (int i = 0; i < 5; i++) printf("%s%lu", i ? ", " : "", states[i]);
    printf("], \"faults\": [");
    for (int i = 0; i < 11; i++) printf("%s%lu", i ? ", " : "", faults[i]);
    printf("]}\n");
    return broken != 0;
}
