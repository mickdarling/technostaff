#include "heartbeat.h"

#include <stddef.h>
#include <string.h>

uint32_t hb_crc(const uint8_t *bytes, uint32_t n) { /* CRC-32, as in zlib */
    uint32_t c = 0xffffffffu;
    for (uint32_t i = 0; i < n; i++) {
        c ^= bytes[i];
        for (int k = 0; k < 8; k++) c = c & 1u ? c >> 1 ^ 0xedb88320u : c >> 1;
    }
    return ~c;
}

int hb_engine_read(const uint8_t *page, hb_engine_t *out) {
    int found = 0;
    for (uint32_t i = 0; i < 2; i++) {
        hb_engine_t one;
        memcpy(&one, page + HB_ENGINE_AT + i * HB_SLOT, sizeof one);
        if (!one.count || hb_crc((const uint8_t *)&one, offsetof(hb_engine_t, crc)) != one.crc) continue;
        if (found && (int32_t)(one.count - out->count) <= 0) continue;
        *out = one;
        found = 1;
    }
    return found;
}

static uint8_t *put16(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xffu);
    p[1] = (uint8_t)(v >> 8 & 0xffu);
    return p + 2;
}

uint32_t hb_answer(const hb_engine_t *e, const uint8_t status[LINK_STATUS_BYTES], uint8_t number, uint64_t now_us,
                   uint8_t frame[LINK_FRAME_MAX]) {
    uint32_t challenge = (uint32_t)status[0] | (uint32_t)status[1] << 8, mask = e->mask & 0xffffu, age = 65535u;
    uint32_t flags = e->flags & (ILK_BEAT_DARK | ILK_BEAT_HALTED);
    uint8_t body[LINK_AIMED_BEAT_BYTES], *p = body;
    if (!e->count) return 0;
    /* A time from the future is a fault, and counts as the oldest there is. */
    if (e->captured_us && e->captured_us <= now_us && (now_us - e->captured_us) / 1000u < 65535u)
        age = (uint32_t)((now_us - e->captured_us) / 1000u);
    if (e->written_us > now_us || now_us - e->written_us >= HB_ENGINE_SILENT_US) flags |= ILK_BEAT_DARK;
    *p++ = number;
    *p++ = (uint8_t)flags;
    p = put16(p, ilk_answer(challenge, mask));
    p = put16(p, mask);
    p = put16(p, age);
    if (!e->windowed) return link_frame(LINK_BEAT, body, LINK_BEAT_BYTES, frame);
    for (uint32_t i = 0; i < 2 * ILK_AXES; i++) p = put16(p, e->window[i]);
    return link_frame(LINK_BEAT, body, LINK_AIMED_BEAT_BYTES, frame);
}

void hb_board_write(uint8_t *page, const hb_news_t *news) {
    hb_board_t slot;
    memset(&slot, 0, sizeof slot);
    slot.news = *news;
    slot.crc = hb_crc((const uint8_t *)&slot, offsetof(hb_board_t, crc));
    memcpy(page + HB_BOARD_AT + (news->count & 1u) * HB_SLOT, &slot, sizeof slot);
}
