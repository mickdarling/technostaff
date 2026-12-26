// Foot hub: a low disc that holds the shaft, the ballast and five folding legs.
//
// Steel rings drop over the column. The lid on top does two jobs: it covers the
// ballast and, turned one notch, it blocks the noses of the legs so none of them
// can fold. z = 0 is the underside, at hub_z. Prints upright without support.
include <lib.scad>

seat = tube_z - hub_z;             // the tube stands on this ledge
well_r = ballast_od / 2 + 0.6;
slot_w = leg_t + 0.6;

module foot_hub() {
    difference() {
        union() {
            difference() {
                bar(hub_h, hub_od / 2, low = 2, top = 0.8);
                translate([0, 0, hub_floor]) cylinder(h = hub_h, r = well_r, $fn = fn_big);
            }
            bar(column_h, column_od / 2, top = 1.2);
        }
        translate([0, 0, seat]) cylinder(h = column_h, r = tube_od / 2 + 0.15, $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = seat + 2, r = 23.9, $fn = fn_big);
        // The service cap sits flush in a cone.
        translate([0, 0, -1]) cylinder(h = 1 + cap_lip, r = cap_r + 0.2, $fn = fn_big);
        translate([0, 0, cap_lip]) cylinder(h = cap_cone, r1 = cap_r + 0.2, r2 = cap_r + 0.2 - cap_cone, $fn = fn_big);
        for (a = [30, 150, 270]) rotate(a) translate([28.2, 0, 3]) hole(2.6, 8);
        for (k = [0:legs - 1]) rotate(k * 360 / legs) {
            translate([well_r - 1, -slot_w / 2, 11]) cube([60, slot_w, hub_h]);
            // Pivot pin, 6 mm, driven from one side and held by an M5 grub screw.
            translate([leg_pivot_r, -18, leg_pivot_h]) rotate([-90, 0, 0]) hole(6.05, 60);
        }
        // Lid screws, M3 inserts.
        for (k = [0:legs - 1]) rotate((k + 0.25) * 360 / legs) translate([70, 0, hub_h - 8]) hole(4.0, 9);
        // Screws into the tube, above the lid.
        for (a = [60, 180, 300]) rotate(a) translate([column_od / 2, 0, column_h - 14]) rotate([0, 90, 0])
            countersunk(tube_screw_d, 8.2, 10);
    }
}

foot_hub();
