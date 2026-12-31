/* Answers the interlock board, so that the program that makes the pictures does not have to.
 *
 * The board asks a new question every 5 ms and cuts the laser after 15 ms without the right answer. Linux may pause a
 * large program for longer than that. This one is small, does nothing else, and may be given a processor core of its own.
 *
 * It must not hide a picture program that hangs. So it knows no masks and makes none up: it passes on the number and the
 * age of the last one that the engine wrote into shared memory, and orders black when the engine falls silent.
 *
 * Shared memory, one page. Each side writes its two slots in turn and never the one it wrote last. A slot that is being
 * written fails its check sum, and the reader takes the other.
 *
 *     0  magic, version            64, 128  engine, two slots            192, 256  board, two slots
 */
#ifndef HEARTBEAT_H
#define HEARTBEAT_H

#include <stdint.h>

#include "../../firmware/interlock_mcu/link.h"

#define HB_MAGIC 0x42485354u /* "TSHB" */
#define HB_VERSION 2u
#define HB_PAGE 4096u
#define HB_ENGINE_AT 64u
#define HB_BOARD_AT 192u
#define HB_SLOT 64u
#define HB_ENGINE_SILENT_US 50000u /* three pictures: after this the board is told to order black */

typedef struct {
    uint32_t count; /* 0: never written */
    uint32_t mask, flags, windowed; /* windowed: this projector looks into a steered mirror, and the window counts */
    uint64_t captured_us, written_us; /* CLOCK_MONOTONIC; captured 0: there is no mask yet */
    uint16_t window[2 * ILK_AXES]; /* where the glass may be, as in link.h. It stays good for as long as the picture does */
    uint32_t spare, crc;
} hb_engine_t;

typedef struct {
    uint32_t count, answers;
    uint32_t slowest_us; /* longest time between a question arriving and its answer leaving */
    uint32_t gap_us;     /* longest time between two answers: this is what the board measures */
    uint64_t at_us;
    uint8_t status[LINK_STATUS_BYTES]; /* the board's last message, as it came */
} hb_news_t;

typedef struct {
    hb_news_t news;
    uint32_t spare, crc;
} hb_board_t;

uint32_t hb_crc(const uint8_t *bytes, uint32_t n);
/* The newest good engine slot. Returns 0 if there is none. */
int hb_engine_read(const uint8_t *page, hb_engine_t *out);
/* Writes the answer to the board's message, or returns 0 if the engine has never written: then silence is the truth. */
uint32_t hb_answer(const hb_engine_t *engine, const uint8_t status[LINK_STATUS_BYTES], uint8_t number, uint64_t now_us,
                   uint8_t frame[LINK_FRAME_MAX]);
void hb_board_write(uint8_t *page, const hb_news_t *news);

#endif
