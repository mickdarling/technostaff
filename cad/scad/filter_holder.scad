// Filter holder: the first layer of eye safety.
//
// The glass drops in from above, is bonded all round, and is trapped by two
// 2 mm pins. A skirt overlaps the module so no light can leave around the
// filter. Two photodiodes in the side watch the glow under the glass for the scan
// rhythm, and an optical switch looks for the edge of the glass.
// z = 0 sits on the projector cradle. Print in black, standing on the side that
// faces the beam camera.
include <lib.scad>

glass_y = filter_y;    // off centre, away from the camera beside it
glass_h = filter_h;    // centre of the glass; low, so steep beams clear the holder
body_h = 13.4;
diode_y = glass_y + 9.6;    // front of the photodiodes, just outside the ⌀21 bore
diode_z = 1.0;
eye_x = -filter_d / 2 - 0.3 - eye_size[0];   // the sensor's back

module tilted_glass(d, below, above) {
    translate([0, glass_y, glass_h]) rotate([0, filter_tilt, 0])
        translate([0, 0, -below]) cylinder(h = below + above, d = d, $fn = fn_hole);
}

module filter_holder() {
    difference() {
        union() {
            translate([-14.8, -13.2, 0]) cube([29.6, 43.7, body_h]);
            translate([mod_thk - mod_pivot_base + 0.4, -13.2, -3]) cube([5.9, 43.7, 4]);   // skirt
            // Thicker where the filter sensor sits.
            translate([eye_x - 1.2, glass_y - 5.5, 0]) cube([4, 11, body_h]);
        }
        translate([-mod_pivot_base - 0.2, -50, -4]) cube([mod_thk + 0.6, 100, 4.9]);   // the module's end
        translate([0, glass_y, -1]) cylinder(h = 9, d = 21, $fn = fn_hole);
        tilted_glass(filter_d + 0.4, filter_t / 2, 20);
        // The raster's corners need a little more room above the glass.
        translate([0, glass_y, glass_h + 3]) cylinder(h = 10, d = 26.6, $fn = fn_hole);
        // Bevel under the path of the steepest beams.
        translate([15.6, 0, body_h]) rotate([0, 45, 0]) cube([4, 100, 4], center = true);
        // Retaining pins over the glass, pushed in from the beam side, short of the screw.
        for (s = [-1, 1]) translate([-7, glass_y + s * (filter_d / 2 - 1.6), body_h - 2.3])
            rotate([0, 90, 0]) hole(2.0, 40);
        // Two photodiodes side by side. They go in from the bore; their leads leave along the groove.
        translate([-diode_size[0] - 0.4, glass_y + 5, diode_z - 0.1])
            cube([2 * diode_size[0] + 0.8, 4.6 + diode_size[1] + 0.9, diode_size[2] + 0.2]);
        translate([-3, diode_y, -1]) cube([6, 40, diode_z + 3]);
        // The filter-present sensor looks at the edge of the glass. Pushed in from behind, then potted black.
        translate([eye_x - 2, glass_y - eye_size[1] / 2 - 0.1, glass_h - eye_size[2] / 2 - 0.1])
            cube([14, eye_size[1] + 0.2, eye_size[2] + 0.2]);
        // Screws into the cradle. The heads stay on top, clear of the ledge that seals the glass.
        for (y = filter_screw_y) translate([-mod_pivot_base - 2.5, y, -1]) hole(2.7, body_h + 2);
    }
}

filter_holder();
