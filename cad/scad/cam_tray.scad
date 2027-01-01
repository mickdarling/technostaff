// Cam tray: the glass in a shallow tray that slides in the cradle.
//
// Two side walls are screwed to the blocks of the two ball slides. A post on the bearing side carries the roller that runs
// in the cam plate. z = 0 is the silvered face and z points at the light; x runs from the near edge to the far
// edge and is 0 over the tilt axis. Print it standing on the near edge.
include <lib.scad>

rim = 1.3;
out = 0.25 + rim;
plate_top = -mirror_t - 0.4;             // 0.4 mm of soft adhesive
plate_t = 3.2;
wall_x = [cc_rail_x - 7, cc_rail_x + 7];
post_y = [cc_wall[0], oc_cheek_y1 - cc_cheek_t - 0.5];   // the arm that holds the post, inside the cradle's cheek

module wall(s) {
    translate([wall_x[0], s > 0 ? cc_wall[0] : -cc_wall[1], cc_block_z - cc_slide[1] - 0.5])
        cube([wall_x[1] - wall_x[0], cc_wall[1] - cc_wall[0], cc_slide[1] + 0.5 - cc_block_z]);
    translate([wall_x[0], s > 0 ? cc_wall[0] - 2 : -cc_wall[0] - 0.5, plate_top - plate_t]) cube([wall_x[1] - wall_x[0], 2.5, plate_t]);
}

module cam_tray() {
    mirror([0, 1, 0]) difference() {
        union() {
            translate([ax_shift, 0, plate_top - plate_t]) linear_extrude(plate_t + mirror_t + 0.4 - 0.8)
                cut_plate(ax_glass + 2 * out, cc_wide + 2 * out, oc_corner + 0.586 * out);
            wall(1);
            wall(-1);
            // The post's arm, behind the plate and beside the cradle's rail.
            translate([0, -post_y[0] + 3, 0]) rotate([90, 0, 0]) linear_extrude(post_y[1] - post_y[0] + 3) hull() {
                translate([0, -cc_follow]) circle(r = 3.6, $fn = fn_hole);
                translate([-3.6, plate_top - plate_t]) square([10.6, 1]);
            }
        }
        translate([ax_shift, 0, plate_top]) linear_extrude(mirror_t + 0.4 + 0.6)
            cut_plate(ax_glass + 0.5, cc_wide + 0.5, oc_corner + 0.146);
        // Lighten the tray, leaving a cross of ribs.
        for (x = [-9, 23], s = [-1, 1]) translate([x, s > 0 ? 3 : -20, plate_top - plate_t - 1]) cube([24, 17, 10]);
        // The post: a 3 mm pin, pressed in from outside.
        translate([0, -post_y[0] + 4, -cc_follow]) rotate([90, 0, 0]) hole(2.95, 20);
        // The blocks' screws, M1.6, from inside.
        for (s = [-1, 1], x = [-3, 3], z = [-5.5, 2.5]) translate([cc_rail_x + x, s * cc_wall[0] + 4, cc_block_z - cc_slide[1] / 2 + z])
            rotate([90, 0, 0]) hole(1.8, 8);
    }
}

cam_tray();
