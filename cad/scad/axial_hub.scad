// Axial hub: the crown's drum with a window in its floor, so that the picture can go straight up.
//
// It stands on the same four fins as the crown hub. Four V-grooved rollers hang from its floor on
// posts, each hidden beside a fin, and hold the yoke's ring. The pan motor stands behind the window, in a
// bulge of the wall, and hangs from the deck; its friction wheel presses the ring against the front rollers.
// The skirt inside the fins is the outer wall of the flat cable's channel. A finger beside one fin stops
// the ring after most of a turn. The one board with both motor drivers lies in front. z = 0 is the underside of
// the floor, oc_floor above tilt_z. Print it upside down on its rim, with support inside the drum.
include <lib.scad>

out_r = oc_across / 2;
wall = 3;
tab_x = (oc_fin_in + out_r) / 2;
tab_hole = 11;                          // as in crown_hub
screw_r = 68.5;
function screws(turn) = turn == 0 ? [0, 90, 155, 205, 270] : [0, 90, v13 ? 158 : 158 + turn, 220 + turn, 270];
motor_r = motor_d / 2 + 0.4;
cup_low = ax_motor_z - 1 - oc_floor;
post_low = ax_v_z + ax_roller[2] / 2 + 0.4 - oc_floor;
finger = ax_v_z + ax_v_half + 0.6 - oc_floor;
board_screws = [[ax_board_x + 3, -ax_board[1] / 2 + 3], [ax_board_x + 3, ax_board[1] / 2 - 3], [ax_board_x + ax_board[0] - 3, 0]];

// ``turn``: degrees that the motor stands away from straight behind. Only the cam crown uses it.
module skirt(turn) {
    difference() {
        translate([0, 0, ax_skirt_z - oc_floor]) cylinder(h = oc_floor - ax_skirt_z + 0.5, r = ax_skirt[1], $fn = fn_big);
        translate([0, 0, ax_skirt_z - oc_floor - 1]) cylinder(h = oc_floor - ax_skirt_z + 3, r = ax_skirt[0], $fn = fn_big);
        // The rollers and the wheel reach through it.
        for (a = ax_roller_a) rotate(a) translate([50, -ax_roller[1] / 2 - 0.8, ax_v_z - ax_roller[2] / 2 - 0.8 - oc_floor])
            cube([15, ax_roller[1] + 1.6, post_low - (ax_v_z - ax_roller[2] / 2 - 0.8 - oc_floor)]);
        rotate(turn) translate([-66, -ax_wheel_r - 1, ax_wheel_z[0] - 0.8 - oc_floor]) cube([15, 2 * ax_wheel_r + 2, 14]);
        rotate(turn) translate([-66, -20, ax_motor_z - 4 - oc_floor]) cube([15, 40, 14]);
        // The cable's still end leaves here.
        rotate(335) translate([55, -4, ax_ring_z + 1.4 - oc_floor]) cube([8, 0.8, 6.4]);
    }
}

module axial_hub(turn = 0) {
    difference() {
        union() {
            rotate_extrude($fn = fn_big) polygon([
                [0, 0], [out_r - 0.5, 0], [out_r, 0.5], [out_r, oc_hub_h], [out_r - wall, oc_hub_h],
                [out_r - wall, oc_floor_t], [0, oc_floor_t]]);
            rotate(turn) translate([ax_motor_x, 0, cup_low]) cylinder(h = oc_hub_h - cup_low, r = motor_r + ax_bulge, $fn = fn_big);
            for (a = screws(turn)) rotate(a) translate([out_r - wall - 6.5, -4.5, oc_floor_t - 0.5])
                cube([8, 9, oc_hub_h - oc_floor_t + 0.5]);
            for (a = [oc_fin_a:oc_pitch:oc_fin_a + 360 - oc_pitch]) rotate(a) translate([tab_x - 5, -8, oc_floor_t - 0.5])
                cube([11, 6.95, 13]);
            skirt(turn);
            for (a = ax_roller_a) rotate(a) translate([ax_roller_r, 0, post_low]) cylinder(h = 0.5 - post_low, d = 9, $fn = fn_hole);
            // Pan stop. The ring's lug is over the motor's arm, a quarter turn ahead of where the mirror faces.
            translate([0, 0, finger]) sector(54.2, ax_skirt[0] + 0.6, 4, oc_stop[0] + 90 - oc_stop[1] / 2,
                                             oc_stop[0] + 90 + oc_stop[1] / 2);
            for (p = board_screws) translate([p[0], p[1], oc_floor_t - 0.5]) cylinder(h = oc_boss + 0.5, d = 6, $fn = fn_hole);
        }
        // The picture's way out.
        intersection() {
            translate([0, 0, -oc_floor]) raster_beam(oc_floor + oc_hub_h + 1, ax_gap);
            translate([0, 0, -40]) cylinder(h = 80, r = out_r - 3.6, $fn = fn_big);
        }
        rotate(turn) translate([ax_motor_x, 0, cup_low - 1]) cylinder(h = 60, r = motor_r, $fn = fn_big);
        // Axles of the rollers, M3 into inserts.
        for (a = ax_roller_a) rotate(a) translate([ax_roller_r, 0, post_low - 1]) hole(4.0, 9);
        for (a = ax_roller_a) rotate(a) translate([ax_roller_r, 0, post_low - 20]) hole(5.7, 14);
        for (p = board_screws) translate([p[0], p[1], 0.8]) hole(1.6, 10);
        for (a = [oc_fin_a:oc_pitch:oc_fin_a + 360 - oc_pitch]) rotate(a) {
            translate([tab_x - 6, -1.05, -1]) cube([12, 2.75, oc_hub_h]);
            translate([tab_x, 0, tab_hole]) rotate([90, 0, 0]) hole(4.0, 9);
            translate([tab_x, 1, tab_hole]) rotate([-90, 0, 0]) hole(6.6, 50);
        }
        for (a = screws(turn)) rotate(a) translate([screw_r, 0, oc_hub_h - 8]) hole(4.0, 9);
        // The turning part's cable comes up here.
        rotate(335) translate([ax_skirt[1] + 0.3, -8, -1]) cube([2.2, 8, oc_floor_t + 2]);
    }
}

axial_hub();
