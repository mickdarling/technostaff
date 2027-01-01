/* Frames on the staff's serial lines: interlock and computer, camera ring to interlock, camera ring and computer.
 *
 *   0xA5, type, length, payload, CRC-16 (low byte first; CCITT, start 0xFFFF, over type, length and payload)
 *
 * Numbers are little-endian. The lines run at 230,400 baud, 8N1. The computer's side is runtime/link.py, and tests
 * hold the two together. The camera ring's program, firmware/ring_node/, is built with this file too.
 */
#ifndef LINK_H
#define LINK_H

#include <stdint.h>

#include "interlock_fsm.h"

#define LINK_BAUD 230400u
#define LINK_MAX 32u /* longest payload */
#define LINK_FRAME_MAX (LINK_MAX + 5u)

enum { LINK_BEAT = 0x10, LINK_STATUS = 0x20, LINK_NODE = 0x30, LINK_RING = 0x31, LINK_MOTION = 0x40, LINK_LAMP = 0x50,
       LINK_MIRROR = 0x60, LINK_HAND = 0x61, LINK_FELT = 0x70 };
enum { LINK_BEAT_BYTES = 8, LINK_STATUS_BYTES = 32, LINK_NODE_BYTES = 4, LINK_RING_BYTES = 20, LINK_MOTION_BYTES = 17,
       LINK_LAMP_BYTES = 2, LINK_AIMED_BEAT_BYTES = 16, LINK_MIRROR_BYTES = 6, LINK_FELT_BYTES = 20,
       LINK_HAND_BYTES = 4 };

/* Bits in the status frame's ``pins``. */
enum { LINK_KEY_RUN = 1, LINK_KEY_ARM = 2, LINK_STOP1 = 4, LINK_STOP2 = 8, LINK_COVER = 16, LINK_FILTER = 32,
       LINK_RELAY_OPEN = 64, LINK_DOCKED = 128 };
/* Bits in ``outs``. */
enum { LINK_SOLID = 1, LINK_PUMP = 2, LINK_LIGHT_OK = 4, LINK_SYS_HOLD = 8, LINK_WAITING = 16, LINK_STOWED = 32,
       LINK_GRIPPED = 64 };

typedef struct {
    uint8_t type, length, payload[LINK_MAX];
    uint8_t at;   /* bytes of the frame taken so far */
    uint16_t crc; /* running */
    uint8_t low;
    uint32_t bad; /* frames thrown away */
} link_rx_t;

uint16_t link_crc(uint16_t crc, uint8_t byte);
/* Returns the frame type when ``byte`` completes a good frame, otherwise 0. */
int link_take(link_rx_t *rx, uint8_t byte);
/* Writes a frame and returns its length, or 0 if the payload is too long. */
uint32_t link_frame(uint8_t type, const uint8_t *payload, uint32_t length, uint8_t out[LINK_FRAME_MAX]);

void link_read_beat(const link_rx_t *rx, ilk_in_t *in);
void link_read_node(const link_rx_t *rx, ilk_in_t *in);
void link_read_mirror(const link_rx_t *rx, ilk_in_t *in);
void link_read_hand(const link_rx_t *rx, ilk_in_t *in);
uint32_t link_write_status(const ilk_in_t *in, const ilk_out_t *out, const ilk_t *s, int32_t dock_mv,
                           uint8_t frame[LINK_FRAME_MAX]);
/* What the motion sensor said, and which way the board thinks is up. Nobody needs it to run the staff: it is there to
 * be recorded, and played back by ``python3 -m runtime lean-watch --log``. */
uint32_t link_write_felt(const ilk_in_t *in, const ilk_t *s, uint8_t frame[LINK_FRAME_MAX]);

#endif
