// Shaft: stock 2 x 0.065 in tube, cut to length and drilled. A drawing only;
// there is nothing here to print. z = 0 is the lower end, at tube_z.
include <lib.scad>

module shaft_tube() {
    length = tube_top_z - tube_z;
    difference() {
        cylinder(h = length, d = tube_od, $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = length + 2, d = tube_id, $fn = fn_big);
        // M4 rivet nuts: three at the foot, three at the collar.
        for (a = [60, 180, 300], z = [hub_z + column_h - 14 - tube_z, collar_z + 14 - tube_z])
            rotate(a) translate([20, 0, z]) rotate([0, 90, 0]) hole(6, 10);
        // Ferrule screws of the legless staff, M3 countersunk. The foot hub covers them if it is fitted instead.
        for (a = [60, 180, 300]) rotate(a) translate([20, 0, ferrule_screw_z - tube_z]) rotate([0, 90, 0]) hole(3.4, 10);
        // Heat shoe screws, countersunk.
        for (z = [12, shoe_len - 12]) translate([20, 0, compute_z + 13 + z - tube_z]) rotate([0, 90, 0]) hole(4.3, 10);
        // Emergency stop and arming key, at the back.
        for (z = [stop_z, key_z]) translate([-30, 0, z - tube_z]) rotate([0, 90, 0]) hole(switch_d, 10);
    }
}

shaft_tube();
