// Axial deck: the crown's deck with a window for the picture. It never turns.
//
// Turned and milled from 6061. It ties the drum's rim together, which has lost its floor, and the pan motor hangs from
// it. The camera that looks along the staff and its distance sensor stand in front; a wall camera's
// post fits in front and behind, as on the crown deck. The tripod thread has gone: that is where the light is.
// z = 0 is its underside.
include <lib.scad>

out_r = oc_across / 2;

// ``turn``: as in axial_hub.
module axial_deck(turn = 0) {
    difference() {
        union() {
            bar(oc_deck_t, out_r, top = 0.8);
            rotate(turn) translate([ax_motor_x, 0, 0]) cylinder(h = oc_deck_t, r = motor_d / 2 + 0.4 + ax_bulge, $fn = fn_big);
        }
        intersection() {
            translate([0, 0, -oc_floor - oc_hub_h]) raster_beam(oc_floor + oc_hub_h + oc_deck_t + 1, ax_gap);
            translate([0, 0, -1]) cylinder(h = 9, r = out_r - 2.8, $fn = fn_big);
        }
        for (a = turn == 0 ? [0, 90, 155, 205, 270] : [0, 90, v13 ? 158 : 158 + turn, 220 + turn, 270]) rotate(a) translate([68.5, 0, oc_deck_t]) countersunk(3.4, 6.4, 6);
        for (a = [0, 180], y = [-10, 10]) rotate(a) translate([oc_post_x - 8, y, -1]) hole(2.5, oc_deck_t + 2);
        // The motor's still end. Slots let the wheel be pressed against the ring.
        rotate(turn) translate([ax_motor_x, 0, -1]) motor_slots(3.2, oc_deck_t + 2, [45, 135, 225, 315]);
        rotate(turn) translate([ax_motor_x, 0, -1]) hole(9, oc_deck_t + 2);
        // Cables: the three in front, and the one behind.
        translate([59, 0, -1]) rotate(90) slot(-5, 5, 5, oc_deck_t + 2);
        translate([-44, 19.5, -1]) rotate(90) slot(-3, 3, 3.5, oc_deck_t + 2);
        // Camera along the staff, on four spacers, and the distance sensor. M2 tapped.
        for (x = [-1, 1], y = [-1, 1])
            translate([ax_cam[0] + x * cam_holes[1] / 2, ax_cam[1] + y * cam_holes[0] / 2, -1]) hole(1.6, oc_deck_t + 2);
        for (y = [-6.5, 6.5]) translate([ax_tof[0], ax_tof[1] + y, -1]) hole(1.6, oc_deck_t + 2);
    }
}

axial_deck();
