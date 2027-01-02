/* The floor round the staff's foot as the floor watch sees it (#101). Do not edit: it is made by
 *     python3 -m sim.foot_watch > firmware/ring_node/feet.h
 * 7 sensors, 718 mm above the floor with the staff in its dock, 35 mm from its axis,
 * tipped 56 degrees down. For each zone, in ST's order: the distance of the empty floor or dock in mm,
 * then the directions of the zone's middle and four corners, outward and across, in parts of 16384. */
#ifndef RING_FEET_H
#define RING_FEET_H

#include <stdint.h>

#define RING_FOOT_AT_MM 35u
#define RING_FOOT_Q 16384

typedef struct {
    uint16_t empty_mm;
    int16_t out[5], across[5];
} ring_foot_zone_t;

static const ring_foot_zone_t RING_FOOT_TABLE[16] = {
    {1118, {12206, 11420, 13437, 10780, 12760}, {4567, 3137, 2961, 6167, 5856}},
    {1061, {12654, 11636, 13662, 11420, 13437}, {1537, 0, 0, 3137, 2961}},
    {1061, {12654, 11420, 13437, 11636, 13662}, {-1537, -3137, -2961, 0, 0}},
    {1118, {12206, 10780, 12760, 11420, 13437}, {-4567, -6167, -5856, -3137, -2961}},
    {937, {10003, 8986, 11420, 8464, 10780}, {4735, 3196, 3137, 6270, 6167}},
    {894, {10399, 9162, 11636, 8986, 11420}, {1598, 0, 0, 3196, 3137}},
    {894, {10399, 8986, 11420, 9162, 11636}, {-1598, -3196, -3137, 0, 0}},
    {937, {10003, 8464, 10780, 8986, 11420}, {-4735, -6270, -6167, -3196, -3137}},
    {828, {7454, 6219, 8986, 5870, 8464}, {4735, 3137, 3196, 6167, 6270}},
    {798, {7749, 6336, 9162, 6219, 8986}, {1598, 0, 0, 3137, 3196}},
    {798, {7749, 6219, 8986, 6336, 9162}, {-1598, -3137, -3196, 0, 0}},
    {828, {7454, 5870, 8464, 6219, 8986}, {-4735, -6167, -6270, -3137, -3196}},
    {771, {4633, 3213, 6219, 3051, 5870}, {4567, 2961, 3137, 5856, 6167}},
    {746, {4803, 3266, 6336, 3213, 6219}, {1537, 0, 0, 2961, 3137}},
    {746, {4803, 3213, 6219, 3266, 6336}, {-1537, -2961, -3137, 0, 0}},
    {771, {4633, 3051, 5870, 3213, 6219}, {-4567, -5856, -6167, -2961, -3137}},
};

#endif
