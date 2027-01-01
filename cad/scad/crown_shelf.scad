// Crown camera shelf: holds the beam camera beside the projector, trimmed to the round neck.
//
// The lens sits beam_cam_offset from the scanner, level with it, and looks up through the lid's
// second window into the same mirror. z = 0 is the top of the cradle's flange. Print it on its side.
// It stands beside the fan and goes in after it, so the camera can come out while the fan stays.
include <lib.scad>

tray_t = 4;
tray_z = beam_cam_pcb - 1.6 - tray_t + 1.2;     // the board sits 1.2 mm deep
half = beam_cam_board / 2 + 0.2;
y0 = -beam_cam_offset - half - 2.3;
y1 = -beam_cam_offset + half;
column_x = 15.4;
column_y = [-29, -15.6];                        // the fan begins at y = -15

module crown_shelf() {
    difference() {
        intersection() {
            union() {
                translate([-half - 2.3, y0, tray_z]) cube([column_x + 4 + half + 2.3, y1 - y0, tray_t]);
                translate([column_x, column_y[0], 0]) cube([4, column_y[1] - column_y[0], tray_z + tray_t]);
                translate([column_x, column_y[0], 0]) cube([13, column_y[1] - column_y[0], 5]);
            }
            translate([0, 0, -1]) cylinder(h = 60, r = oc_neck_od / 2 - oc_neck_wall - 0.6, $fn = fn_big);
        }
        translate([-half, -beam_cam_offset - half, tray_z + tray_t - 1.2]) cube([2 * half, 2 * half + 5, 5]);
        translate([-10.5, -beam_cam_offset - 10.5, tray_z - 1]) cube([21, 21, tray_t + 2]);
        // M2 screws with washers grip the edges of the board, so its hole pattern does not matter.
        for (x = [-half - 0.9, half + 1.2], y = [-7, 5])
            translate([x, -beam_cam_offset + y, tray_z - 1]) hole(1.6, tray_t + 2);
        for (k = [1, 2]) translate([oc_shelf_screw[0], oc_shelf_screw[k], -1]) slot(-0.6, 0.6, 3.4, 8);
    }
}

crown_shelf();
