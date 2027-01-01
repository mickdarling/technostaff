// Cam hub: the flashlight crown's hub with its pan motor turned toward the cable's fin, and drilled for the ring's sleeve.
// Seven M2.5 screws, with nuts inside the drum. z = 0 is the underside of the floor, oc_floor above tilt_z.
include <lib.scad>
use <axial_hub.scad>

module cam_hub() {
    difference() {
        axial_hub(cc_motor_a);
        for (a = cc_collar_screws) rotate(a) translate([oc_across / 2 - 5, 0, 10]) rotate([0, 90, 0]) hole(2.7, 8);
    }
}

cam_hub();
