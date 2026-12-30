/* What a processor has to offer ring.c. port_rp2040/ is the one for the staff; port_host/ is for the tests. */
#ifndef PORT_H
#define PORT_H

#include "ring.h"

uint32_t port_ms(void);

/* Used by the sensor core only. */
void port_bus_reset(void);
int port_sensor_start(uint32_t i); /* loads its firmware and starts it: 4 x 4 zones, 15 Hz, nearest target. 1 is good */
int port_sensor_ready(uint32_t i); /* 1: a new reading; 0: not yet; -1: no answer */
int port_sensor_read(uint32_t i, ring_zone_t zone[RING_ZONES]); /* 1 is good */

/* Used by the main core only. None of these may wait. */
int port_motion(ring_motion_t *m); /* the next sample, if there is one */
int port_command_byte(uint8_t *byte);
void port_send_interlock(const uint8_t *frame, uint32_t length);
void port_send_computer(const uint8_t *frame, uint32_t length);
void port_lamps(uint32_t percent);
void port_feed_watchdog(void);

#endif
