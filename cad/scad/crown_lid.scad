// Crown lid: closes the laser in. Its window is the filter, the first layer of eye safety.
//
// Everything above it is open to the room, so nothing but filtered light may pass. The glass
// drops in from above, is bonded all round, and is trapped by two pins. Two photodiodes under
// it watch the glow for the scan's rhythm, an optical switch looks for the edge of the glass, and
// a magnet tells two reed switches that the lid is on. A second small window is the beam camera's.
// The cone lets the steepest beams pass. z = 0 is the top of the neck. Print in black, upside down
// on its flat top, with support under the cone.
include <lib.scad>

outer = oc_neck_od / 2;
plug = outer - oc_neck_wall - 0.3;
skirt = oc_skirt;               // how deep the lid goes into the neck
skirt_t = 3.4;
glass_y = filter_y;             // off centre, away from the camera beside it
glass_h = 10;                   // middle of the glass
top = 15;
module_z = 3.4;                 // clear of the projector's end
eye_x = -filter_d / 2 - 0.3 - eye_size[0];

module tilted_glass(d, below, above) {
    translate([0, glass_y, glass_h]) rotate([0, filter_tilt, 0])
        translate([0, 0, -below]) cylinder(h = below + above, d = d, $fn = fn_hole);
}

module crown_lid() {
    difference() {
        rotate_extrude($fn = fn_big) polygon([
            [0, module_z], [31.9, module_z], [plug - skirt_t, 0], [plug - skirt_t, -skirt], [plug, -skirt], [plug, 0],
            [outer, 0], [outer, 0.8], [33, 5.5], [15.5, top], [0, top]]);
        // Light's way: bore, glass, and room for the picture's corners above it.
        translate([0, glass_y, module_z - 1]) cylinder(h = 10, d = 21, $fn = fn_hole);
        tilted_glass(filter_d + 0.4, filter_t / 2, 12);
        // Retaining pins over the glass, pushed in from the front.
        for (s = [-1, 1]) translate([-6, glass_y + s * (filter_d / 2 - 1.6), top - 1.4])
            rotate([0, 90, 0]) hole(1.6, 40);
        // Photodiodes beside the bore and the switch at the glass's edge, all put in from below.
        translate([-diode_size[0] - 0.4, glass_y + 5, module_z - 1])
            cube([2 * diode_size[0] + 0.8, 4.6 + diode_size[1] + 0.3, diode_size[2] + 1.3]);
        translate([eye_x - 0.1, glass_y - eye_size[1] / 2 - 0.1, module_z - 1])
            cube([eye_size[0] + 0.6, eye_size[1] + 0.2, glass_h + eye_size[2] / 2 - module_z + 1.1]);
        // The camera's window, 18 x 1 mm cover glass bonded from below.
        translate([0, -beam_cam_offset, module_z - 1]) hole(16, 20);
        translate([0, -beam_cam_offset, module_z - 1]) hole(18.4, 2.1);
        // Screws from the side of the neck.
        for (a = [0:90:270]) rotate(a) translate([plug - skirt_t - 1, 0, -4]) rotate([0, 90, 0]) hole(2.1, skirt_t + 2);
        // Room for the end of the projector's upper clamp bar.
        rotate(70.6) translate([plug - skirt_t - 1, -6, -skirt - 1]) cube([2.6, 12, 4]);
        // Magnet for the reed switches. It lies on its side, pointing along them: see hardware/electrical/cover_switch.py.
        rotate(155) translate([oc_magnet_r - oc_magnet[0] / 2 - 0.05, -oc_magnet[1] / 2 - 0.1, -skirt - 1])
            cube([oc_magnet[0] + 0.1, oc_magnet[1] + 0.2, oc_magnet[0] + 1.05]);
    }
}

crown_lid();
