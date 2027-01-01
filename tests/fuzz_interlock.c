/* Feeds the whole interlock program with mostly healthy, partly random input and checks the rules that must never break.
 * Built and run by tests/test_firmware.py under the address and undefined-behaviour sanitizers. */
#include <stdio.h>
#include <string.h>

#include "motion.h"
#include "program.h"

typedef struct {
    ilk_in_t in;
    int32_t dock_mv;
    uint32_t link_n, node_n, sent_n, fed;
    uint8_t link[256], node[64], sent[128];
    ilk_out_t out;
    uint32_t mirror_axes, only_reset, aim_mode;
} host_t;

uint32_t host_sizeof(uint32_t which);
void host_start(program_t *p, host_t *board);
void host_tick(program_t *p, host_t *board, uint32_t now);

static uint32_t seed = 12345;
static uint32_t rnd(uint32_t n) {
    seed ^= seed << 13, seed ^= seed >> 17, seed ^= seed << 5;
    return seed % n;
}

/* Leans a staff by ``turn`` counts of its gyroscope for ``ms``, and says what its accelerometer feels. */
static void lean(double up[2], int32_t turn, uint32_t ms, ilk_in_t *in) {
    double a = turn * 17.5e-3 / 57.29578 * ms / 1000.0, x = up[0], z = up[1], n;
    up[0] = x - z * a, up[1] = z + x * a;
    n = 1.5 - 0.5 * (up[0] * up[0] + up[1] * up[1]);
    up[0] *= n, up[1] *= n;
    in->ax += (int32_t)(4096 * up[0]), in->az = (int32_t)(4096 * up[1]), in->gy += turn;
}

int main(void) {
    static program_t p;
    static host_t h;
    unsigned long states[ILK_STATES] = {0}, broken = 0, ticks = 0;
    uint32_t relay = 0, scanning = 0;
    unsigned long mirrored = 0, level = 0;
    if (host_sizeof(0) != sizeof h || host_sizeof(1) != sizeof p) return 2;
    for (int run = 0; run < 20; run++) {
        uint32_t now = rnd(0xffffffffu), wild = (uint32_t)run % 4; /* a quarter of the runs is fully random */
        memset(&h, 0, sizeof h);
        h.fed = rnd(65536);
        uint32_t steered = run % 5 > 2, astray = 0, away = 0; /* two runs of five have a steered mirror */
        uint32_t held = 0;
        uint32_t aimed = run % 3 == 1, slack = 0, slipped = 0, mute = 0, bare = 0, asked = 0; /* may be held level */
        double up[2] = {0, 1};
        h.mirror_axes = 2 * steered;
        h.aim_mode = aimed;
        h.only_reset = (uint32_t)run & 1u;
        host_start(&p, &h);
        ilk_in_t *in = &h.in;
        in->key_run = in->cover_ok = in->filter_ok = 1;
        in->battery_dc = in->head_dc = 250;
        for (int t = 0; t < 20000; t++, ticks++) {
            uint8_t body[16], frame[LINK_FRAME_MAX];
            uint32_t mask = now / 16 & 0xffff, answer = ilk_answer(h.out.challenge, mask);
            uint32_t act = rnd(wild == 3 ? 40 : aimed ? 60000 : 6000), before = now, day = (uint32_t)t % 7000;
            now += 1;
            relay = h.out.pump ? (relay < 30 ? relay + 1 : 30) : relay ? relay - 1 : 0;
            in->motion_new = in->power_new = 1;
            in->ax = (int32_t)rnd(9), in->ay = 0, in->az = 4096;
            in->gx = 7 - in->ax, in->gy = 60, in->gz = -40;
            in->pack_mv = 15000;
            in->switch_mv = h.out.solid && in->cover_ok && in->stop2_ok ? 15000 : 0;
            in->laser_mv = in->switch_mv && relay > 10 ? 15000 : 0;
            in->laser_ma = 400;
            in->relay_nc = relay <= 10;
            if (t % 700 == 300) in->key_arm = 1;
            if (t % 7000 == 6900) in->key_arm = 0;
            in->stop1_ok = in->stop2_ok = in->key_arm;
            scanning = in->laser_mv && h.out.light_ok ? scanning + 1 : 0;
            for (int i = 0; i < 2; i++) {
                in->light[i].edges = scanning > 40 ? 45 : 0;
                in->light[i].gap_us = scanning > 40 ? 3200 : 100000;
                in->light[i].high_us = 0;
            }
            if (act < 20) { /* a moment of anything at all */
                uint32_t *words = (uint32_t *)in;
                words[1 + rnd(sizeof *in / 4 - 1)] = rnd(3) ? rnd(2) : rnd(0xffffffffu);
            }
            if (act == 21) in->cover_ok ^= 1;
            if (act == 22) in->filter_ok ^= 1;
            if (act == 23) in->key_run = 0;
            if (act == 24) in->key_run = in->cover_ok = in->filter_ok = 1;
            if (act == 25) now += rnd(20);
            /* Somebody takes the staff out of its dock, holds it level for half a second and puts it back. */
            int32_t turn = !aimed ? 0 : day >= 2200 && day < 4200 ? 2286 : day >= 4700 && day < 6700 ? -2286 : 0;
            if (day == 100) up[0] = 0, up[1] = 1;
            if (aimed && act >= 20) lean(up, turn, now - before, in);
            uint32_t slip = aimed ? rnd(9000) : 3;
            if (slip == 0) slack = 400; /* the hand opens */
            if (slip == 1) slipped = 40; /* the mirror leaves its place */
            if (slip == 2) mute = 90; /* and nobody says anything */
            uint32_t straight = aimed && day >= 50 && day < 6750, grip = day >= 1800 && day < 6500 && !slack;
            uint32_t rests = straight && !slipped, moving = aimed && (day < 100 || day >= 6700);
            body[0] = (uint8_t)now, body[1] = (uint8_t)(act == 26 || t % 5000 > 4800 || moving);
            body[1] |= (uint8_t)(straight ? ILK_BEAT_STRAIGHT : 0);
            body[2] = (uint8_t)answer, body[3] = (uint8_t)(answer >> 8);
            body[4] = (uint8_t)mask, body[5] = (uint8_t)(mask >> 8), body[6] = 30, body[7] = 0;
            uint32_t swing = (uint32_t)(t % 1200 < 600 ? t % 1200 : 1200 - t % 1200) * 3, half = 300;
            for (int i = 0; i < 2; i++) {
                body[8 + 4 * i] = (uint8_t)swing, body[9 + 4 * i] = (uint8_t)(swing >> 8);
                body[10 + 4 * i] = (uint8_t)half, body[11 + 4 * i] = (uint8_t)(half >> 8);
            }
            h.link_n = link_frame(LINK_BEAT, body, steered ? LINK_AIMED_BEAT_BYTES : LINK_BEAT_BYTES, frame);
            memcpy(h.link, frame, h.link_n);
            body[0] = 1, body[1] = 8, body[2] = 0, body[3] = 9;
            h.node_n = link_frame(LINK_NODE, body, LINK_NODE_BYTES, frame);
            memcpy(h.node, frame, h.node_n);
            if (act == 27) astray = 30;
            uint32_t glass = swing + (astray ? 5000 : 0) + now * 7 % 20;
            away = astray ? away + 1 : 0;
            astray -= astray > 0;
            body[0] = (uint8_t)now, body[1] = 3;
            body[2] = body[4] = (uint8_t)glass, body[3] = body[5] = (uint8_t)(glass >> 8);
            if (steered) {
                uint32_t n = link_frame(LINK_MIRROR, body, LINK_MIRROR_BYTES, frame);
                memcpy(h.node + h.node_n, frame, n);
                h.node_n += n;
            }
            if (aimed && t % 10 == 0 && !mute) {
                body[0] = (uint8_t)++asked, body[1] = (uint8_t)((grip ? ILK_GRIP : 0) | (rests ? ILK_STOW : 0) | ILK_AHEAD);
                body[2] = 0, body[3] = 9;
                uint32_t n = link_frame(LINK_HAND, body, LINK_HAND_BYTES, frame);
                memcpy(h.node + h.node_n, frame, n);
                h.node_n += n;
            }
            bare = up[1] < 0.94 && !(aimed && grip && rests && !mute) ? bare + 1 : 0; /* leans by 20 degrees or more */
            slack -= slack > 0, slipped -= slipped > 0, mute -= mute > 0;
            if (act >= 30 && act < 40) h.link[rnd(h.link_n)] ^= (uint8_t)rnd(256), h.node[rnd(h.node_n)] = (uint8_t)rnd(256);
            host_tick(&p, &h, now);
            states[h.out.state]++;
            uint32_t allowed = in->key_run && in->key_arm && in->stop1_ok && in->stop2_ok && in->cover_ok && in->filter_ok;
            uint32_t state = h.out.state;
            broken += h.out.pump && !allowed;
            broken += h.out.solid && !allowed && state != ILK_PROOF;
            broken += h.out.light_ok && !(h.out.solid && h.out.pump);
            broken += (state == ILK_SAFE || state == ILK_FAULT || state == ILK_HALT || state == ILK_START)
                      && (h.out.solid || h.out.pump);
            broken += state == ILK_PROOF && h.out.pump;
            broken += h.out.waiting && state != ILK_SAFE;
            /* Nobody loses the main supply by surprise. */
            broken += (held || h.only_reset) && !h.out.sys_hold && state != ILK_HALT;
            held = h.out.sys_hold;
            /* A glass that has been out of its window for longer than its sensors may be silent has no light. */
            broken += steered && away > 8 && (h.out.light_ok || (h.out.solid && h.out.pump));
            mirrored += steered && state == ILK_LIT;
            /* A staff that leans has no light, unless a hand holds it and the mirror is out of the way. */
            broken += wild != 3 && bare > 90 && h.out.light_ok;
            level += aimed && up[1] < 0.5 && state == ILK_LIT;
        }
    }
    motion_t talk = {0};
    unsigned long readings = 0;
    for (int k = 0; k < 400000; k++) { /* a motion sensor that says anything at all, now and then the right thing */
        uint8_t set[2], raw[MOTION_BYTES];
        uint32_t was = talk.step, ask = (uint32_t)motion_ask(&talk, set), rubbish = rnd(8) == 0;
        for (uint32_t i = 0; i < MOTION_BYTES; i++) raw[i] = (uint8_t)(rubbish ? rnd(256) : talk.step == 8 ? 0x10 : 1);
        if (rnd(3000) == 0) memset(raw, 0, sizeof raw);
        int told = motion_told(&talk, rnd(900) != 0, raw, &h.in);
        readings += (unsigned long)told;
        broken += told && (ask || was < 12);
    }
    broken += !readings;
    printf("{\"ticks\": %lu, \"broken_rules\": %lu, \"lit_with_mirror\": %lu, \"lit_when_level\": %lu, \"states\": [", ticks,
           broken, mirrored, level);
    for (int i = 0; i < ILK_STATES; i++) printf("%s%lu", i ? ", " : "", states[i]);
    printf("]}\n");
    return 0;
}
