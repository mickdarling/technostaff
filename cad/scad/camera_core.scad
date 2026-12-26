// Camera core: a square post that holds the four ring cameras back to back.
//
// The cameras are fitted and aligned on the bench, then the core drops into the
// ring and is clamped by the pan housing's screws. Lenses go in last, from
// outside. Print it with the wings on the bed. z = 0 is the underside of the
// post; the wings are flush with the top of the collar.
include <lib.scad>

core_h = 32;
core_half = cam_pcb_r - 1.6 - 3.4;   // board thickness, then posts for the parts behind it
wing_t = 3;
board_h = core_h - (pan_z - ring_z);   // camera axis above the underside

module camera_core() {
    difference() {
        union() {
            translate([-core_half, -core_half, 0]) cube([2 * core_half, 2 * core_half, core_h]);
            for (a = [45:90:315]) rotate(a) translate([0, -4, core_h - wing_t])
                cube([body_ir - fit_slide, 8, wing_t]);
            for (a = [0:90:270]) rotate(a) for (y = [-1, 1], z = [-1, 1])
                translate([core_half - 1, y * cam_holes[0] / 2, board_h + z * cam_holes[1] / 2])
                    rotate([0, 90, 0]) hole(4.4, 4.4);
        }
        translate([-core_half + 2.6, -core_half + 2.6, -1])
            cube([2 * core_half - 5.2, 2 * core_half - 5.2, core_h + 2]);
        for (a = [45:90:315]) rotate(a) translate([collar_bolt_r, 0, core_h - wing_t - 1]) hole(3.4, wing_t + 2);
        // M2 self-tapping.
        for (a = [0:90:270]) rotate(a) for (y = [-1, 1], z = [-1, 1])
            translate([core_half - 4, y * cam_holes[0] / 2, board_h + z * cam_holes[1] / 2])
                rotate([0, 90, 0]) hole(1.7, 9);
    }
}

camera_core();
