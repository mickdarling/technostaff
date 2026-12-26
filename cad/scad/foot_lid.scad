// Foot lid. Five shallow notches lock the legs down, five deep ones let them
// fold: lift the lid, turn it 36 degrees, drop it back. Print or cut from 4 mm plate.
include <lib.scad>

nose_r = leg_pivot_r - 8;          // inner face of a deployed leg's nose
notch_w = leg_t + 1.2;

module foot_lid() {
    difference() {
        bar(lid_t, hub_od / 2, top = 0.8);
        translate([0, 0, -1]) cylinder(h = lid_t + 2, r = column_od / 2 + 0.3, $fn = fn_big);
        for (k = [0:legs - 1]) {
            rotate(k * 360 / legs) translate([nose_r - 0.3, -notch_w / 2, -1]) cube([40, notch_w, lid_t + 2]);
            rotate((k + 0.5) * 360 / legs) translate([leg_pivot_r - leg_nose - 0.6, -notch_w / 2, -1])
                cube([40, notch_w, lid_t + 2]);
        }
        for (k = [0:2 * legs - 1]) rotate((k + 0.5) * 180 / legs) translate([70, 0, lid_t]) countersunk(3.4, 6.4, 6);
    }
}

foot_lid();
