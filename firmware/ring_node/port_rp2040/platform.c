/* The bus as ST's driver wants it. The multiplexer has already been set, in port.c. */
#include "platform.h"

#include "hardware/i2c.h"
#include "pico/stdlib.h"

#define BUS i2c1
#define PIECE 256u /* bytes written at once; a longer block goes out in pieces with their own register numbers */

static uint32_t patience_us(uint32_t bytes) { return 2000u + 60u * bytes; } /* over twice what 400 kHz needs */

uint8_t RdMulti(VL53L5CX_Platform *p, uint16_t reg, uint8_t *values, uint32_t size) {
    uint8_t where[2] = {(uint8_t)(reg >> 8), (uint8_t)(reg & 0xffu)};
    uint8_t to = (uint8_t)(p->address >> 1);
    if (i2c_write_timeout_us(BUS, to, where, 2, true, 2000) != 2) return 255;
    return i2c_read_timeout_us(BUS, to, values, size, false, patience_us(size)) == (int)size ? 0 : 255;
}

uint8_t WrMulti(VL53L5CX_Platform *p, uint16_t reg, uint8_t *values, uint32_t size) {
    static uint8_t block[PIECE + 2u];
    for (uint32_t at = 0; at < size; at += PIECE) {
        uint32_t n = size - at < PIECE ? size - at : PIECE, where = reg + at;
        block[0] = (uint8_t)(where >> 8 & 0xffu);
        block[1] = (uint8_t)(where & 0xffu);
        memcpy(block + 2, values + at, n);
        if (i2c_write_timeout_us(BUS, (uint8_t)(p->address >> 1), block, n + 2u, false, patience_us(n)) != (int)(n + 2u))
            return 255;
    }
    return 0;
}

uint8_t RdByte(VL53L5CX_Platform *p, uint16_t reg, uint8_t *value) { return RdMulti(p, reg, value, 1); }
uint8_t WrByte(VL53L5CX_Platform *p, uint16_t reg, uint8_t value) { return WrMulti(p, reg, &value, 1); }
uint8_t Reset_Sensor(VL53L5CX_Platform *p) { (void)p; return 0; } /* no wire for it on this board */

void SwapBuffer(uint8_t *buffer, uint16_t size) { /* most significant byte first, in words of four */
    for (uint32_t i = 0; i + 3u < size; i += 4u) {
        uint8_t a = buffer[i], b = buffer[i + 1u];
        buffer[i] = buffer[i + 3u];
        buffer[i + 1u] = buffer[i + 2u];
        buffer[i + 2u] = b;
        buffer[i + 3u] = a;
    }
}

uint8_t WaitMs(VL53L5CX_Platform *p, uint32_t ms) {
    (void)p;
    sleep_ms(ms);
    return 0;
}
