/* The floor round the staff's foot as the sensors below the grip see it (#101). Do not edit: it is made by
 *     python3 -m sim.foot_watch > firmware/ring_node/feet.h
 * 5 sensors, 1106 mm above the floor with the staff in its dock, 30 mm from its axis,
 * tipped 60 degrees down. For each zone, in ST's order: the distance of the empty floor or dock in mm,
 * then the directions of the zone's middle and four corners, outward and across, in parts of 16384. */
#ifndef RING_FEET_H
#define RING_FEET_H

#include <stdint.h>

#define RING_FOOT_AT_MM 30u
#define RING_FOOT_Q 16384

typedef struct {
    uint16_t empty_mm;
    int16_t out[5], across[5];
} ring_foot_zone_t;

static const ring_foot_zone_t RING_FOOT_TABLE[16] = {
    {1607, {11484, 10603, 12784, 10008, 12140}, {4567, 3137, 2961, 6167, 5856}},
    {1525, {11905, 10803, 12998, 10603, 12784}, {1537, 0, 0, 3137, 2961}},
    {1525, {11905, 10603, 12784, 10803, 12998}, {-1537, -3137, -2961, 0, 0}},
    {1607, {11484, 10008, 12140, 10603, 12784}, {-4567, -6167, -5856, -3137, -2961}},
    {1371, {9136, 8035, 10603, 7568, 10008}, {4735, 3196, 3137, 6270, 6167}},
    {1315, {9498, 8192, 10803, 8035, 10603}, {1598, 0, 0, 3196, 3137}},
    {1315, {9498, 8035, 10603, 8192, 10803}, {-1598, -3196, -3137, 0, 0}},
    {1371, {9136, 7568, 10008, 8035, 10603}, {-4735, -6270, -6167, -3196, -3137}},
    {1239, {6473, 5169, 8035, 4879, 7568}, {4735, 3137, 3196, 6167, 6270}},
    {1195, {6730, 5266, 8192, 5169, 8035}, {1598, 0, 0, 3137, 3196}},
    {1195, {6730, 5169, 8035, 5266, 8192}, {-1598, -3137, -3196, 0, 0}},
    {1239, {6473, 4879, 7568, 5169, 8035}, {-4735, -6167, -6270, -3137, -3196}},
    {1168, {3573, 2103, 5169, 1997, 4879}, {4567, 2961, 3137, 5856, 6167}},
    {1130, {3704, 2139, 5266, 2103, 5169}, {1537, 0, 0, 2961, 3137}},
    {1130, {3704, 2103, 5169, 2139, 5266}, {-1537, -2961, -3137, 0, 0}},
    {1168, {3573, 1997, 4879, 2103, 5169}, {-4567, -5856, -6167, -2961, -3137}},
};

#endif
