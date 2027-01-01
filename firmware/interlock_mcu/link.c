#include "link.h"

#define START_BYTE 0xa5u
#define DOCKED_MV 12000

uint16_t link_crc(uint16_t crc, uint8_t byte) {
    uint32_t c = crc ^ (uint32_t)byte << 8;
    for (int i = 0; i < 8; i++) c = (c & 0x8000u) ? (c << 1) ^ 0x1021u : c << 1;
    return (uint16_t)(c & 0xffffu);
}

int link_take(link_rx_t *rx, uint8_t byte) {
    uint8_t at = rx->at;
    rx->at = (uint8_t)(at + 1);
    if (at == 0) {
        if (byte != START_BYTE) rx->at = 0;
        rx->crc = 0xffff;
    } else if (at == 1) {
        rx->type = byte;
        rx->crc = link_crc(rx->crc, byte);
    } else if (at == 2) {
        rx->length = byte;
        rx->crc = link_crc(rx->crc, byte);
        if (byte > LINK_MAX) {
            rx->at = 0;
            rx->bad++;
        }
    } else if (at < 3 + rx->length) {
        rx->payload[at - 3] = byte;
        rx->crc = link_crc(rx->crc, byte);
    } else if (at == 3 + rx->length) {
        rx->low = byte;
    } else {
        rx->at = 0;
        if (((uint32_t)rx->low | (uint32_t)byte << 8) == rx->crc) return rx->type;
        rx->bad++;
    }
    return 0;
}

uint32_t link_frame(uint8_t type, const uint8_t *payload, uint32_t length, uint8_t out[LINK_FRAME_MAX]) {
    uint16_t crc = 0xffff;
    if (length > LINK_MAX) return 0;
    out[0] = START_BYTE;
    out[1] = type;
    out[2] = (uint8_t)length;
    for (uint32_t i = 0; i < length; i++) out[3 + i] = payload[i];
    for (uint32_t i = 1; i < 3 + length; i++) crc = link_crc(crc, out[i]);
    out[3 + length] = (uint8_t)(crc & 0xffu);
    out[4 + length] = (uint8_t)(crc >> 8);
    return length + 5;
}

static uint32_t get16(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8; }

/* Payload: number, flags, answer, mask number, mask age. With a steered mirror also the angles for which the face masks
 * now in the light are good: middle and half width of each axis. */
void link_read_beat(const link_rx_t *rx, ilk_in_t *in) {
    if (rx->length != LINK_BEAT_BYTES && rx->length != LINK_AIMED_BEAT_BYTES) return;
    in->beat_new = 1;
    in->beat_window = rx->length == LINK_AIMED_BEAT_BYTES;
    for (uint32_t i = 0; i < ILK_AXES; i++) {
        in->window_at[i] = in->beat_window ? get16(rx->payload + 8 + 4 * i) : 0;
        in->window_half[i] = in->beat_window ? get16(rx->payload + 10 + 4 * i) : 0;
    }
    in->beat_flags = rx->payload[1];
    in->beat_answer = get16(rx->payload + 2);
    in->mask_seq = get16(rx->payload + 4);
    in->mask_age_ms = get16(rx->payload + 6);
}

/* Payload: number, how many of the eight sensors answered, nearest distance in mm. With fewer than eight, part of the
 * circle is unwatched, so the reading does not count. */
void link_read_node(const link_rx_t *rx, ilk_in_t *in) {
    if (rx->length != LINK_NODE_BYTES || rx->payload[1] != 8) return;
    in->node_new = 1;
    in->node_mm = get16(rx->payload + 2);
}

/* Payload: number, a bit for each axis whose sensor gave a good reading, both angles. */
void link_read_mirror(const link_rx_t *rx, ilk_in_t *in) {
    if (rx->length != LINK_MIRROR_BYTES) return;
    in->mirror_new = 1;
    in->mirror_count = rx->payload[0];
    in->mirror_good = rx->payload[1];
    for (uint32_t i = 0; i < ILK_AXES; i++) in->mirror_turn[i] = get16(rx->payload + 2 + 2 * i);
}

/* Payload: number, bits (see ILK_GRIP, ILK_STOW, ILK_AHEAD), nearest thing straight ahead in mm. About every 10 ms. */
void link_read_hand(const link_rx_t *rx, ilk_in_t *in) {
    if (rx->length != LINK_HAND_BYTES) return;
    in->aim_new = 1;
    in->aim_count = rx->payload[0];
    in->aim_bits = rx->payload[1];
    in->aim_mm = get16(rx->payload + 2);
}

static uint8_t *put16(uint8_t *p, int32_t v) {
    uint32_t u = (uint32_t)(v > 65535 ? 65535 : v < -32768 ? -32768 : v);
    p[0] = (uint8_t)(u & 0xffu);
    p[1] = (uint8_t)((u >> 8) & 0xffu);
    return p + 2;
}

static uint8_t bits(uint32_t a, uint32_t b, uint32_t c, uint32_t d) {
    return (uint8_t)((a ? 1 : 0) | (b ? 2 : 0) | (c ? 4 : 0) | (d ? 8 : 0));
}

uint32_t link_write_status(const ilk_in_t *in, const ilk_out_t *out, const ilk_t *s, int32_t dock_mv,
                           uint8_t frame[LINK_FRAME_MAX]) {
    uint8_t body[LINK_STATUS_BYTES], *p = body;
    p = put16(p, (int32_t)out->challenge);
    *p++ = (uint8_t)out->state;
    *p++ = (uint8_t)out->fault;
    *p++ = (uint8_t)out->hold;
    *p++ = (uint8_t)(bits(in->key_run, in->key_arm, in->stop1_ok, in->stop2_ok)
                     | bits(in->cover_ok, in->filter_ok, in->relay_nc, dock_mv > DOCKED_MV) << 4);
    *p++ = (uint8_t)(bits(out->solid, out->pump, out->light_ok, out->sys_hold) | (out->waiting ? LINK_WAITING : 0)
                     | ((s->aim_bits & ILK_STOW) == ILK_STOW ? LINK_STOWED : 0)
                     | ((s->aim_bits & ILK_GRIP) == ILK_GRIP ? LINK_GRIPPED : 0));
    *p++ = (uint8_t)out->proved;
    *p++ = (uint8_t)(out->release_ms > 255 ? 255 : out->release_ms);
    *p++ = (uint8_t)s->step;
    p = put16(p, s->pack_mv);
    p = put16(p, in->pack_ma);
    p = put16(p, s->switch_mv);
    p = put16(p, s->laser_mv);
    p = put16(p, s->laser_ma);
    p = put16(p, in->battery_dc == ILK_TEMP_BAD ? -32768 : in->battery_dc);
    p = put16(p, in->head_dc == ILK_TEMP_BAD ? -32768 : in->head_dc);
    p = put16(p, dock_mv);
    p = put16(p, s->nearest_mm > 65535 ? 65535 : (int32_t)s->nearest_mm);
    p = put16(p, (int32_t)s->total[0]);
    put16(p, (int32_t)s->total[1]);
    return link_frame(LINK_STATUS, body, LINK_STATUS_BYTES, frame);
}

uint32_t link_write_felt(const ilk_in_t *in, const ilk_t *s, uint8_t frame[LINK_FRAME_MAX]) {
    uint8_t body[LINK_FELT_BYTES], *p = body;
    p = put16(p, (int32_t)(in->now_ms & 0xffffu));
    for (int i = 0; i < 3; i++) p = put16(p, s->force[i]);
    for (int i = 0; i < 3; i++) p = put16(p, s->turning[i]);
    for (int i = 0; i < 3; i++) p = put16(p, s->oriented ? s->up[i] / 1024 : 0); /* 16,384 is 1 */
    return link_frame(LINK_FELT, body, LINK_FELT_BYTES, frame);
}
