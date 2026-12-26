// Folding leg, laser or waterjet cut from 8 mm steel. Five needed.
// x runs outward from the pivot, y is up when deployed, z through the plate.
include <lib.scad>

tip = leg_reach - leg_pivot_r;                       // pivot to floor contact
floor_y = pad_h - hub_z - leg_pivot_h;               // underside of the tip above its bumper
nose_top = hub_h + lid_t - leg_pivot_h;              // flush with the top of the lid

module foot_leg() {
    difference() {
        linear_extrude(leg_t) polygon([
            [-8, nose_top], [-8, 11], [-12, 6], [-12, -6], [-6, -12], [8, -13], [tip - 12, floor_y], [tip + 5, floor_y],
            [tip + 6, floor_y + 1], [tip + 6, floor_y + 10], [tip + 4, floor_y + 12], [tip - 10, floor_y + 12.5],
            [18, 9], [4, nose_top]]);
        translate([0, 0, -1]) hole(6.1, leg_t + 2);
        // M5 tapped for a screw-in rubber bumper.
        translate([tip, floor_y - 1, leg_t / 2]) rotate([-90, 0, 0]) hole(4.2, 11);
    }
}

foot_leg();
