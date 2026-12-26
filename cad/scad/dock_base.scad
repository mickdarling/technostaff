// Home dock, base: one disc of steel plate. Its weight is what keeps the staff up.
//
// Waterjet or flame cut, then the edges broken and the four screw holes
// countersunk from below. z = 0 is the underside; the staff's rubber tip rests on
// the top face.
include <lib.scad>

module dock_base() {
    difference() {
        rotate_extrude($fn = fn_big) polygon([
            [0, 0], [dock_od / 2 - 1.5, 0], [dock_od / 2, 1.5], [dock_od / 2, dock_t - 1.5],
            [dock_od / 2 - 1.5, dock_t], [0, dock_t]]);
        translate([0, 0, -1]) hole(dock_hole, dock_t + 2);                     // contact block and cable
        for (a = [45:90:315]) rotate(a) translate([dock_bolt_r, 0, 0]) mirror([0, 0, 1]) countersunk(5.5, 10.4, dock_t + 1);
    }
}

dock_base();
