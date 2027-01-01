// Cam plate: the slot that moves the mirror.
//
// Cut from 3 mm aluminium sheet with a laser or a water jet, then the slot is milled to width. It is screwed to the inside
// of the yoke's free arm. A small ball bearing on the sliding tray runs in the slot, and the slot's distance from
// the tilt axis is the mirror's setback and cc_follow more. The slot's two ends are the hard stops. An error
// in the slot only shifts the light beside itself and does not turn it, so 0.1 mm is good enough.
// z = 0 is the tilt axis, as in the yoke. The plate lies in x and z; y = 0 is the face toward the tray.
include <lib.scad>

steps = [for (k = [0:48]) cc_ends[0] + (cc_ends[1] - cc_ends[0]) * k / 48];
function roller_at(n) = -(cam_back(n) + cc_follow) * [cos(n), sin(n)];
function along(n) = let (d = roller_at(n + 0.5) - roller_at(n - 0.5)) d / norm(d);
function beside(n, off) = roller_at(n) + off * [along(n)[1], -along(n)[0]];
web = 4;                                // outside the slot

function around(middle, r, from, to, n) = [for (k = [1:n - 1]) let (a = from + (to - from) * k / n) middle + r * [cos(a), sin(a)]];
first = cc_ends[0] + 180;               // where the roller is at either end, seen from the axis
last = cc_ends[1] + 180;
function outside(half) = concat([for (n = steps) beside(n, half)], around(roller_at(cc_ends[1]), half, last, last + 180, 16));

module slot_shape() {
    h = cc_slot / 2;
    polygon(concat(outside(h), [for (k = [48:-1:0]) beside(steps[k], -h)],
                   around(roller_at(cc_ends[0]), h, first - 180, first, 16)));
}

// The whole sheet: the slot with its web, and everything between it and the axis.
module cam_sheet() {
    h = cc_slot / 2 + web;
    polygon(concat(outside(h), around([0, 0], 12, last + 90, first + 270, 12),
                   around(roller_at(cc_ends[0]), h, first + 180, first + 360, 16)));
}

module cam_plate() {
    difference() {
        rotate([90, 0, 0]) linear_extrude(cc_plate_t) cam_sheet();
        translate([0, 1, 0]) rotate([90, 0, 0]) linear_extrude(cc_plate_t + 2) slot_shape();
        translate([0, 1, 0]) rotate([90, 0, 0]) hole(16, cc_plate_t + 2);
        for (s = cc_screws) translate([-s[1] * cos(s[0]), 0, -s[1] * sin(s[0])]) rotate([-90, 0, 0]) countersunk(2.2, 4.2, 6);
    }
}

cam_plate();
