/* What ST's driver for the VL53L5CX asks of the board it runs on. It includes this file by name. */
#ifndef _PLATFORM_H_
#define _PLATFORM_H_

#include <stdint.h>
#include <string.h>

#define VL53L5CX_NB_TARGET_PER_ZONE 1U

/* Everything except number of targets, distance and status is switched off, or the bus could not keep up. */
#define VL53L5CX_DISABLE_AMBIENT_PER_SPAD
#define VL53L5CX_DISABLE_NB_SPADS_ENABLED
#define VL53L5CX_DISABLE_SIGNAL_PER_SPAD
#define VL53L5CX_DISABLE_RANGE_SIGMA_MM
#define VL53L5CX_DISABLE_REFLECTANCE_PERCENT
#define VL53L5CX_DISABLE_MOTION_INDICATOR

typedef struct {
    uint16_t address; /* eight bits, as ST writes it */
} VL53L5CX_Platform;

uint8_t RdByte(VL53L5CX_Platform *p, uint16_t reg, uint8_t *value);
uint8_t WrByte(VL53L5CX_Platform *p, uint16_t reg, uint8_t value);
uint8_t RdMulti(VL53L5CX_Platform *p, uint16_t reg, uint8_t *values, uint32_t size);
uint8_t WrMulti(VL53L5CX_Platform *p, uint16_t reg, uint8_t *values, uint32_t size);
uint8_t Reset_Sensor(VL53L5CX_Platform *p);
void SwapBuffer(uint8_t *buffer, uint16_t size);
uint8_t WaitMs(VL53L5CX_Platform *p, uint32_t ms);

#endif
