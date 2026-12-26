// Lower shaft for the staff with the finned radiator: stock carbon tube, cut to
// length and drilled for the two switches. A drawing only; nothing here to print.
// Both ends are bonded, so there are no screw holes to crush. z = 0 is the lower
// end, at tube_z.
include <lib.scad>

lower_len = rad_z + rad_lap - tube_z;

module lower_tube() {
    difference() {
        cylinder(h = lower_len, d = tube_od, $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = lower_len + 2, d = carbon_id, $fn = fn_big);
        // Emergency stop and arming key, at the back.
        for (z = [rad_stop_z, key_z]) translate([-30, 0, z - tube_z]) rotate([0, 90, 0]) hole(switch_d, 10);
    }
}

lower_tube();
