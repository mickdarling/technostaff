/* A controller made of memory, so that main.c runs inside the simulated staff (runtime/board.py) and the tests. */
#include <string.h>

#include "../program.h"

typedef struct {
    ilk_in_t in; /* what the pins read; the simulation fills it in before each tick */
    int32_t dock_mv;
    uint32_t link_n, node_n, sent_n, fed;
    uint8_t link[256], node[64], sent[128];
    ilk_out_t out;
    uint32_t mirror_axes;
    uint32_t only_reset; /* the staff was running, and the watchdog has restarted this program */
    uint32_t aim_mode;
} host_t;

static host_t *h; /* the board of the current call */
static uint32_t link_at, node_at;

void board_init(void) {}
uint32_t board_seed(void) { return h->fed; } /* the simulation chooses it before the start */
uint32_t board_mirror_axes(void) { return h->mirror_axes; }
uint32_t board_aim_mode(void) { return h->aim_mode; }
uint32_t board_was_cut(void) { return !h->only_reset; }
uint32_t board_wait_tick(void) { return 0; }
int32_t board_dock_mv(void) { return h->dock_mv; }

void board_read(ilk_in_t *in) { *in = h->in; }

int board_link_byte(uint8_t *byte) {
    if (link_at >= h->link_n) return 0;
    *byte = h->link[link_at++];
    return 1;
}

int board_node_byte(uint8_t *byte) {
    if (node_at >= h->node_n) return 0;
    *byte = h->node[node_at++];
    return 1;
}

void board_link_send(const uint8_t *frame, uint32_t length) {
    if (h->sent_n + length > sizeof h->sent) return;
    memcpy(h->sent + h->sent_n, frame, length);
    h->sent_n += length;
}

void board_write(const ilk_out_t *out) { h->out = *out; }
void board_feed_watchdog(void) { h->fed++; }

uint32_t host_sizeof(uint32_t which) { return (uint32_t)(which ? sizeof(program_t) : sizeof(host_t)); }

void host_start(program_t *p, host_t *board) {
    h = board;
    memset(p, 0, sizeof *p);
    program_start(p);
}

void host_tick(program_t *p, host_t *board, uint32_t now) {
    h = board;
    link_at = node_at = 0;
    h->sent_n = 0;
    program_tick(p, now);
    h->link_n = h->node_n = 0;
}
