/* What a controller has to offer main.c. port_stm32g431/ is the one for the staff; the tests supply another. */
#ifndef BOARD_H
#define BOARD_H

#include <stdint.h>

#include "interlock_fsm.h"

void board_init(void);
uint32_t board_seed(void);        /* a number that differs from one start to the next */
uint32_t board_was_cut(void);     /* 1: the chip's power had gone. 0: only a reset, by the watchdog for one */
uint32_t board_mirror_axes(void); /* axes of a steered mirror in front of this projector: 0 on the Gen 1 staff */
uint32_t board_aim_mode(void);    /* 1: a staff with a grip switch, that may be held level. 0 on the Gen 1 staff */
uint32_t board_wait_tick(void);   /* sleeps until the next millisecond and returns the count */
void board_read(ilk_in_t *in);    /* switches, photodiodes, sensors; clears nothing it does not own */
int32_t board_dock_mv(void);
int board_link_byte(uint8_t *byte); /* from the computer; 0 when there is none */
int board_node_byte(uint8_t *byte); /* from the camera ring */
void board_link_send(const uint8_t *frame, uint32_t length);
/* Sets the outputs. ``pump`` starts one millisecond of pulses made by a timer that then stops by itself, so a
 * program that hangs cannot keep the relay closed. */
void board_write(const ilk_out_t *out);
void board_feed_watchdog(void);

#endif
