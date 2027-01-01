/* The whole program: once a millisecond, read, decide, act, report. */
#include "program.h"

void program_start(program_t *p) {
    ilk_config_t cfg;
    board_init();
    ilk_defaults(&cfg);
    cfg.mirror_axes = board_mirror_axes();
    cfg.aim_mode = board_aim_mode();
    ilk_init(&p->fsm, &cfg, board_seed(), board_was_cut());
}

void program_tick(program_t *p, uint32_t now) {
    uint8_t byte, frame[LINK_FRAME_MAX];

    board_read(&p->in);
    p->in.now_ms = now;
    p->in.beat_new = p->in.node_new = p->in.mirror_new = p->in.aim_new = 0;
    /* No more bytes than can arrive in the time, so that a noisy line cannot hold up the loop. */
    for (int i = 0; i < 64 && board_link_byte(&byte); i++)
        if (link_take(&p->computer, byte) == LINK_BEAT) link_read_beat(&p->computer, &p->in);
    for (int i = 0; i < 64 && board_node_byte(&byte); i++) {
        int kind = link_take(&p->ring, byte);
        if (kind == LINK_NODE) link_read_node(&p->ring, &p->in);
        if (kind == LINK_MIRROR) link_read_mirror(&p->ring, &p->in);
        if (kind == LINK_HAND) link_read_hand(&p->ring, &p->in);
    }

    ilk_step(&p->fsm, &p->in, &p->out);
    board_write(&p->out);
    if (now % 5 == 0)
        board_link_send(frame, link_write_status(&p->in, &p->out, &p->fsm, board_dock_mv(), frame));
    if (p->in.motion_new) board_link_send(frame, link_write_felt(&p->in, &p->fsm, frame));
    board_feed_watchdog();
}

#ifdef INTERLOCK_TARGET
int main(void) {
    static program_t program;
    program_start(&program);
    for (;;) program_tick(&program, board_wait_tick());
}
#endif
