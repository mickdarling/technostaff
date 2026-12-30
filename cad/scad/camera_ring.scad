// 360 degree camera ring and lens mount: the fixed collar under the pan stage.
//
// Four fisheye lenses screw in from outside, through ports with a shallow flat
// face so nothing enters their view. The four-camera board and the interface
// board slide down two pairs of grooves inside. The lower end is a socket for the shaft tube.
// z = 0 is the lower rim, at collar_z. Prints upright; the ledge over the tube
// is only 2 mm wide.
include <lib.scad>

socket = tube_top_z - collar_z;
bay = socket + 3;
port_h = ring_z - collar_z;
wing_t = 3;
rail_top = bay + hub_board[1];

module camera_ring() {
    difference() {
        union() {
            difference() {
                bar(collar_h, body_r, low = 1.2, top = 0.6);
                translate([0, 0, bay]) cylinder(h = collar_h, r = body_ir, $fn = fn_big);
                translate([0, 0, -1]) cylinder(h = socket + 1, r = tube_od / 2 + 0.15, $fn = fn_big);
                translate([0, 0, socket - 1]) cylinder(h = 10, r = 23.5, $fn = fn_big);
            }
            // Blocks that take the pan housing's screws, with the camera core between.
            for (a = [45:90:315]) rotate(a) translate([0, 0, collar_h - wing_t]) mirror([0, 0, 1])
                wall_block(collar_bolt_r - 4, body_ir + 1, 9, 8);
            // Grooved rails for the two boards.
            for (s = [-1, 1]) intersection() {
                translate([ring_board_x - 2.8, s > 0 ? 24.2 : -35, bay - 1])
                    cube([4 - ring_board_x + 2.8, 10.8, rail_top - bay + 1]);
                cylinder(h = collar_h, r = body_ir + 1, $fn = fn_big);
            }
        }
        translate([-(hub_board[2] + 0.4) / 2, -(hub_board[0] + 0.6) / 2, bay + 2])
            cube([hub_board[2] + 0.4, hub_board[0] + 0.6, collar_h]);
        translate([ring_board_x - 0.2, -(ring_board[1] + 0.6) / 2, bay + 2])
            cube([ring_board[0] + 0.4, ring_board[1] + 0.6, collar_h]);
        for (a = [45:90:315]) rotate(a) translate([collar_bolt_r, 0, collar_h - wing_t - 8]) hole(4.0, 9);
        // Lens ports with a flat land.
        for (a = [0:90:270]) rotate(a) translate([0, 0, port_h]) rotate([0, 90, 0]) {
            hole(lens_head_d, body_r + 5);
            translate([0, 0, body_r - 1.8]) hole(22, 10);
        }
        // 850 nm floods between the lenses.
        for (a = [45:90:315]) rotate(a) translate([body_ir - 1, 0, port_h - 9]) rotate([0, 90, 0])
            cylinder(h = body_wall + 2, d1 = 5, d2 = 15, $fn = fn_hole);
        // Screws into the tube.
        for (a = [60, 180, 300]) rotate(a) translate([body_r, 0, 14]) rotate([0, 90, 0])
            countersunk(tube_screw_d, 8.4, 20);
    }
}

camera_ring();
