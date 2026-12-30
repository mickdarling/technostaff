#ifndef PROGRAM_H
#define PROGRAM_H

#include "board.h"
#include "interlock_fsm.h"
#include "link.h"

typedef struct {
    ilk_t fsm;
    ilk_in_t in;
    ilk_out_t out;
    link_rx_t computer, ring;
} program_t;

void program_start(program_t *p);
void program_tick(program_t *p, uint32_t now); /* one turn of the loop */

#endif
