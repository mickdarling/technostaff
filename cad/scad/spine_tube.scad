// Shaft for the staff with the thermal spine: stock carbon tube with sixteen slots along
// it for the blades. A drawing only; nothing here to print. The slots run the way the
// main fibres do and end in full rounds. z = 0 is the lower end, at tube_z.
include <lib.scad>

module blade_slots() {
    for (z = sp_z, k = [0:sp_n - 1]) rotate(k * 360 / sp_n) translate([20, 0, z + sp_over - tube_z]) {
        translate([0, -sp_slot / 2, 1]) cube([10, sp_slot, sp_len - 2]);
        for (e = [1, sp_len - 1]) translate([0, 0, e]) rotate([0, 90, 0]) hole(sp_slot, 10);
    }
}

module spine_tube() {
    length = tube_top_z - tube_z;
    difference() {
        cylinder(h = length, d = tube_od, $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = length + 2, d = carbon_id, $fn = fn_big);
        blade_slots();
        // Ferrule screws, M3 countersunk.
        for (a = [60, 180, 300]) rotate(a) translate([20, 0, ferrule_screw_z - tube_z]) rotate([0, 90, 0]) hole(3.4, 10);
        // Camera ring screws, into M4 nut plates bonded inside.
        for (a = [60, 180, 300]) rotate(a) translate([20, 0, collar_z + 14 - tube_z]) rotate([0, 90, 0]) hole(4.3, 10);
        // Heat shoe screws.
        for (z = [12, shoe_len - 12]) translate([20, 0, sp_compute_z + 13 + z - tube_z]) rotate([0, 90, 0]) hole(4.3, 10);
        // Emergency stop and arming key, at the back.
        for (z = [stop_z, sp_key_z]) translate([-30, 0, z - tube_z]) rotate([0, 90, 0]) hole(switch_d, 10);
    }
}

spine_tube();
