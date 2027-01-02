/* The floor round the staff's foot as the floor watch sees it (#101). Do not edit: it is made by
 *     python3 -m sim.foot_watch > firmware/ring_node/feet.h
 * 7 sensors, 718 mm above the floor with the staff in its dock, 30 mm from its axis,
 * tipped 55 degrees down. For each zone, in ST's order: the distance of the empty floor or dock in mm,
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
    {1139, {12378, 11616, 13591, 10965, 12905}, {4567, 3137, 2961, 6167, 5856}},
    {1081, {12832, 11835, 13818, 11616, 13591}, {1537, 0, 0, 3137, 2961}},
    {1081, {12832, 11616, 13591, 11835, 13818}, {-1537, -3137, -2961, 0, 0}},
    {1139, {12378, 10965, 12905, 11616, 13591}, {-4567, -6167, -5856, -3137, -2961}},
    {950, {10212, 9217, 11616, 8682, 10965}, {4735, 3196, 3137, 6270, 6167}},
    {905, {10617, 9397, 11835, 9217, 11616}, {1598, 0, 0, 3196, 3137}},
    {905, {10617, 9217, 11616, 9397, 11835}, {-1598, -3196, -3137, 0, 0}},
    {950, {10212, 8682, 10965, 9217, 11616}, {-4735, -6270, -6167, -3196, -3137}},
    {834, {7694, 6477, 9217, 6113, 8682}, {4735, 3137, 3196, 6167, 6270}},
    {805, {7998, 6599, 9397, 6477, 9217}, {1598, 0, 0, 3137, 3196}},
    {805, {7998, 6477, 9217, 6599, 9397}, {-1598, -3137, -3196, 0, 0}},
    {834, {7694, 6113, 8682, 6477, 9217}, {-4735, -6167, -6270, -3137, -3196}},
    {774, {4895, 3488, 6477, 3312, 6113}, {4567, 2961, 3137, 5856, 6167}},
    {749, {5074, 3546, 6599, 3488, 6477}, {1537, 0, 0, 2961, 3137}},
    {749, {5074, 3488, 6477, 3546, 6599}, {-1537, -2961, -3137, 0, 0}},
    {774, {4895, 3312, 6113, 3488, 6477}, {-4567, -5856, -6167, -2961, -3137}},
};

#endif
