// Crown cradle: stands the projector in the neck, its scanner on the staff's axis.
//
// As the projector cradle of the turning head, but on a round flange that screws down on the
// neck's ledge. The flange can take any angle, so a motor can turn it one day. Machine it from
// 6061: it carries the projector's heat to the neck. z = 0 is the top of the flange, at deck_z.
include <lib.scad>

back = 5;
side = 3.5;
near = -mod_pivot_side - 0.1;             // y of the module's near side
far = mod_wid - mod_pivot_side + 0.1;
face = -mod_pivot_base;                   // x of the back wall's front
pin_y = mod_pin_side - mod_pivot_side;
pin_z = mod_top - mod_pin_end;
wall_h = mod_top - 0.52;
depth = mod_thk - 0.3;                    // the clamp bars grip before they bottom out
flange_r = oc_neck_od / 2 - oc_neck_wall - 0.3;

module crown_cradle() {
    difference() {
        union() {
            translate([0, 0, -base_t]) cylinder(h = base_t, r = flange_r, $fn = fn_big);
            intersection() {
                union() {
                    translate([face - back, near - side, -1]) cube([back, far + 2 * side - near, wall_h + 1]);
                    translate([face - 1, near - side, -1]) cube([depth + 1, side, wall_h + 1]);
                    translate([face - 1, far, -1]) cube([depth + 1, side, wall_h + 1]);
                }
                // Follows the round neck, and the lid's cone at the top.
                rotate_extrude($fn = fn_big) polygon([[0, -2], [34, -2], [34, 51.5], [31.5, 55], [0, 55]]);
            }
        }
        // Room for the beam camera's board beside the module.
        translate([face - back - 1, near - side - 1, 17]) cube([back + depth + 2, side + 1, 22]);
        // Ribbon connector on the module's back.
        translate([face - back - 1, 3, 6]) cube([back + 2, 21, 10]);
        // Locating pins.
        for (z = [pin_z, pin_z - mod_pin_pitch])
            translate([face - back - 1, pin_y, z]) rotate([0, 90, 0]) hole(mod_pin_d, back + 2);
        // Clamp bars, M2.5.
        for (y = [near - side / 2, far + side / 2], z = [12.5, 43.5])
            translate([face + depth - 8, y, z]) rotate([0, 90, 0]) hole(2.05, 9);
        // Video board on nylon spacers, M1.6.
        for (y = [-3.5, 23.5], z = [18, 52])
            translate([face - back - 1, y + oc_video[0], z + oc_video[1]]) rotate([0, 90, 0]) hole(1.25, 5);
        // The ways down for the cables: video and power behind, the camera's in front.
        translate([-30, -9, -base_t - 1]) cube([15, 18, base_t + 2]);
        translate([11.5, 2, -base_t - 1]) cube([9, 16, base_t + 2]);
        // Screws down into the ledge.
        for (a = [20, 160, 200, 340]) rotate(a) translate([34, 0, 0]) countersunk(3.4, 6.4, 8);
        // Two brackets under the flange carry the head board, M3 tapped.
        for (y = [-13.5, 13.5]) translate([-17, y, -base_t - 1]) hole(2.5, base_t + 2);
        // The camera's shelf, M3 tapped.
        for (k = [1, 2]) translate([oc_shelf_screw[0], oc_shelf_screw[k], -base_t - 1]) hole(2.5, base_t + 2);
    }
}

crown_cradle();
