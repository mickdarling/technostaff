// Beam camera bracket: holds the camera beside the projector, looking up into
// the same tilting mirror.
//
// The lens sits beam_cam_offset from the scanner along the tilt axis, level with
// it, so the camera never stands in the beam. There are no fine adjusters:
// calibration measures the remaining error. z = 0 is the top of the head base.
// Print it on its side.
include <lib.scad>

tray_t = 4;
tray_z = beam_cam_pcb - 1.6 - tray_t + 1.2;     // the board sits 1.2 mm deep
y0 = -beam_cam_offset - beam_cam_board / 2 - 2.5;
y1 = -beam_cam_offset + beam_cam_board / 2 + 0.2;
column_x = 15.4;

module camera_bracket() {
    half = beam_cam_board / 2 + 0.2;
    difference() {
        union() {
            translate([-half - 2.5, y0, tray_z]) cube([column_x + 4 + half + 2.5, y1 - y0, tray_t]);
            translate([column_x, y0, 0]) cube([4, y1 - y0, tray_z + tray_t]);
            translate([column_x, y0, 0]) cube([18.5, y1 - y0, 5]);
        }
        translate([-half, -beam_cam_offset - half, tray_z + tray_t - 1.2]) cube([2 * half, 2 * half + 5, 5]);
        translate([-10.5, -beam_cam_offset - 10.5, tray_z - 1]) cube([21, 21, tray_t + 2]);
        // M2 screws with washers grip the edges of the board, so its hole pattern does not matter.
        for (x = [-half - 1.0, half + 1.2], y = [-7, 7])
            translate([x, -beam_cam_offset + y, tray_z - 1]) hole(1.7, tray_t + 2);
        for (y = [-31, -17]) translate([27, y, -1]) slot(-1.5, 1.5, 3.4, 8);
    }
}

camera_bracket();
