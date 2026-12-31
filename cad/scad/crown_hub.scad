// Crown hub: a shallow drum on top of the fins. The pan motor hangs from its floor.
//
// The motor's still end is screwed to the floor from above. The cup round it holds a thin
// bearing, so a knock on the mirror does not go through the motor. Each fin's tab comes up through
// a slot, its flat cable beside it, and is screwed to an ear; the driver goes in through a hole in
// the drum's wall. The two motor drivers and the crown board lie in the drum. The lug underneath
// stops the mirror after most of a turn, to either side. Print it upside down on its
// rim, with support inside the drum. z = 0 is the underside of the floor, oc_floor above the tilt axis.
include <lib.scad>

out_r = oc_across / 2;
wall = 3;
cup_r = top_brg[1] / 2 + 2;
seat = oc_brg_z - oc_floor;             // underside of the bearing
tab_x = (oc_fin_in + out_r) / 2;
tab_hole = 11;                          // screw through a fin's tab, as in crown_fin
screw_r = 68.5;                         // the deck's four screws
stop_low = oc_stop_z - oc_floor;
stop_w = 2 * oc_stop_r[0] * sin(oc_stop[1] / 2) - 0.1;  // no wider than the lug's tip
board_screws = [[oc_board_at[0] - 15.5, oc_board_at[1] - 9.5], [oc_board_at[0] + 15.5, oc_board_at[1] + 9.5]];

module crown_hub() {
    difference() {
        union() {
            rotate_extrude($fn = fn_big) polygon([
                [4.5, 0], [top_brg[1] / 2 - 1.5, 0], [top_brg[1] / 2 - 1.5, seat + top_brg[2]],
                [top_brg[1] / 2, seat + top_brg[2]], [top_brg[1] / 2, seat - 0.5], [cup_r, seat - 0.5], [cup_r, 0],
                [out_r - 0.5, 0], [out_r, 0.5], [out_r, oc_hub_h], [out_r - wall, oc_hub_h], [out_r - wall, oc_floor_t],
                [4.5, oc_floor_t]]);
            for (a = [0:90:270]) rotate(a) translate([out_r - wall - 6.5, -5, oc_floor_t - 0.5])
                cube([8, 10, oc_hub_h - oc_floor_t + 0.5]);
            for (a = [oc_fin_a:90:oc_fin_a + 270]) rotate(a) translate([tab_x - 5, -8, oc_floor_t - 0.5])
                cube([11, 6.95, 13]);
            // Pan stop: a tip with radial faces, on a foot that widens upward. The yoke's lug is over the
            // motor's arm, a quarter turn ahead of where the mirror faces.
            rotate(oc_stop[0] + 90) {
                translate([0, 0, stop_low]) sector(oc_stop_r[0], oc_stop_r[1], 8, -oc_stop[1] / 2, oc_stop[1] / 2);
                translate([oc_stop_r[0] + 0.2, 0, 0]) rotate([90, 0, 90]) linear_extrude(oc_stop_r[1] - oc_stop_r[0] - 0.4)
                    polygon([[-stop_w / 2, stop_low + 7], [stop_w / 2, stop_low + 7], [7, 0.5], [-7, 0.5]]);
            }
            // Posts for the crown board.
            for (p = board_screws) translate([p[0], p[1], oc_floor_t - 0.5]) cylinder(h = oc_boss + 0.5, d = 6, $fn = fn_hole);
        }
        for (p = board_screws) translate([p[0], p[1], 0.8]) hole(1.6, 10);
        for (a = [oc_fin_a:90:oc_fin_a + 270]) rotate(a) {
            translate([tab_x - 6, -1.05, -1]) cube([12, 2.75, oc_hub_h]);
            translate([tab_x, 0, tab_hole]) rotate([90, 0, 0]) hole(4.0, 9);
            translate([tab_x, 1, tab_hole]) rotate([-90, 0, 0]) hole(6.6, 50);
        }
        for (a = [0:90:270]) rotate(a) translate([screw_r, 0, oc_hub_h - 8]) hole(4.0, 9);
        translate([0, 0, -1]) motor_slots(3.2, 12, [45, 135, 225, 315]);
        // Straps for the motor drivers.
        for (x = [-33, 33], y = [-24, 24]) translate([x - 3, y - 1, -1]) cube([6, 2, oc_floor_t + 2]);
    }
}

crown_hub();
