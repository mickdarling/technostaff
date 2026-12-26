// Ballast ring, laser cut from 3/8 in mild steel plate. Stack none to three.
include <lib.scad>

module ballast_ring() {
    difference() {
        cylinder(h = ballast_t, d = ballast_od, $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = ballast_t + 2, d = ballast_id, $fn = fn_big);
    }
}

ballast_ring();
