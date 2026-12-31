// Crown camera post: stands a 25 mm board camera on the deck, looking out over its edge.
//
// x points out. z = 0 is the top of the deck, and the origin is under the front of the board.
// Print it lying on its back.
include <lib.scad>

wide = 32;
high = 30;
t = 3.2;
back = -1.6;            // back of the board

module crown_post() {
    difference() {
        union() {
            translate([back - t, -wide / 2, 0]) cube([t, wide, high]);
            translate([-13, -wide / 2, 0]) cube([13 + back - 0.5, wide, 3]);
            for (s = [-1, 1]) translate([0, s * (wide / 2 - 1.25) + 1.25, 0]) rotate([90, 0, 0]) linear_extrude(2.5)
                polygon([[-13, 2.5], [back - t + 0.5, 2.5], [back - t + 0.5, 18]]);
        }
        // Room behind the board for its parts and its ribbon.
        translate([back - t - 1, -10.5, 5.5]) cube([t + 2, 21, 21]);
        // M2 screws with washers grip the edges of the board.
        for (s = [-1, 1], z = [9, 23]) translate([back - t - 1, s * 14.2, z]) rotate([0, 90, 0]) hole(1.6, t + 2);
        for (y = [-10, 10]) translate([-8, y, -1]) slot(-0.6, 0.6, 3.4, 5);
    }
}

crown_post();
