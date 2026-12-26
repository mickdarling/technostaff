// Spine collar: an optional ring of 6061 bonded inside the slotted carbon shaft.
//
// It does three jobs. It carries heat from two heat pipes round to eight blades; it
// holds the feet of those blades, which push in from outside through the carbon; and it
// runs past the ends of the slots, so it stiffens the tube where the slots weaken it.
// One section all the way along, so a wire cutter or an extrusion can make it.
// z = 0 is the lower rim, at sp_z[0] or sp_z[1].
include <lib.scad>

ring_out = carbon_id / 2 - sp_fit;        // the gap is filled with glue and glass beads
seat_r = ring_out - sp_seat;              // floor of the groove for a blade's foot
rib_r = seat_r - sp_rib;                // inner face of the rib under it
collar_l = sp_len + 2 * sp_over;
groove = sp_t + 2 * sp_glue;

module thermal_spine_collar() {
    difference() {
        union() {
            difference() {
                cylinder(h = collar_l, r = ring_out, $fn = fn_big);
                translate([0, 0, -1]) cylinder(h = collar_l + 2, r = ring_out - sp_wall, $fn = fn_big);
            }
            intersection() {
                cylinder(h = collar_l, r = ring_out - 0.4 * sp_wall, $fn = fn_big);
                union() {
                    for (k = [0:sp_n - 1]) rotate(k * 360 / sp_n)
                        translate([rib_r, -sp_rib_w / 2, 0]) cube([10, sp_rib_w, collar_l]);
                    for (s = [-1, 1]) rotate(s * sp_pipe_a) translate([sp_pipe_r, 0, 0]) union() {
                        cylinder(h = collar_l, d = sp_pipe_d + 2 * sp_pipe_wall, $fn = fn_hole);
                        translate([0, -sp_pipe_d / 2 - sp_pipe_wall, 0])
                            cube([10, sp_pipe_d + 2 * sp_pipe_wall, collar_l]);
                    }
                }
            }
        }
        for (k = [0:sp_n - 1]) rotate(k * 360 / sp_n)
            translate([seat_r, -groove / 2, -1]) cube([10, groove, collar_l + 2]);
        for (s = [-1, 1]) rotate(s * sp_pipe_a) translate([sp_pipe_r, 0, -1])
            cylinder(h = collar_l + 2, d = sp_pipe_d + sp_pipe_fit, $fn = fn_hole);
    }
}

thermal_spine_collar();
