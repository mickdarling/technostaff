// Ring that holds the upper bearing down, hidden under the head.
include <lib.scad>

ring_od = 66;
cap_t = 3;
cap_bolt_r = 31.3;

module bearing_cap() {
    difference() {
        bar(cap_t, ring_od / 2, top = 0.5);
        translate([0, 0, -1]) cylinder(h = cap_t + 2, r = 27.2, $fn = fn_big);
        for (a = [0:60:300]) rotate(a) translate([cap_bolt_r, 0, -1]) hole(2.8, cap_t + 2);
    }
}

bearing_cap();
