// Projector cradle: stands the HD309 upright on the turning head base.
//
// Two 2 mm pins enter the module's own locating hole and slot, so the scanner
// lands on the pan axis. The module's base plate sits on a thermal pad against
// the back wall. Machine it from 6061. z = 0 is the top of the head base.
include <lib.scad>

back = 5;
side = 3.5;
near = -mod_pivot_side - 0.1;             // y of the module's near side
far = mod_wid - mod_pivot_side + 0.1;
face = -mod_pivot_base;                   // x of the back wall's front
pin_y = mod_pin_side - mod_pivot_side;
pin_z = mod_top - mod_pin_end;
wall_h = mod_top - 0.52;
back_y = -14;                             // the back wall reaches under the filter holder
depth = mod_thk - 0.3;                    // the clamp bars grip before they bottom out

module projector_cradle() {
    difference() {
        union() {
            translate([face - back, back_y, 0]) cube([back, far + side - back_y, wall_h]);
            translate([face - 1, near - side, 0]) cube([depth + 1, side, wall_h]);
            translate([face - 1, far, 0]) cube([depth + 1, side, wall_h]);
            translate([face - back - 19, -20, 0]) cube([19 + 1, far + side + 20, 5]);
        }
        // Room for the beam camera's board beside the module.
        translate([face - back - 1, back_y - 1, 17]) cube([back + depth + 2, near - back_y + 1, 22]);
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
            translate([face - back - 1, y, z]) rotate([0, 90, 0]) hole(1.25, 5);
        // Filter holder, M2.5. Its thread keeps 1 mm of metal to the video board's nearest one.
        for (y = filter_screw_y) translate([face - back / 2, y, wall_h - 8]) hole(2.05, 9);
        // Slotted 0.6 mm each way: calibration removes what is left.
        for (y = [-15.5, 15.5, 27]) translate([-22, y, -1]) hole(4.2, 8);
    }
}

projector_cradle();
