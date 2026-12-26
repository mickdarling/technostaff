// Pan spindle: hangs the head in two thin bearings and carries the cables inside.
//
// Turned from 6061. The motor bolts to the lower end from inside the bore, and
// the head base clamps the upper bearing against the shoulder.
// z = 0 is the lower face, on the motor's rotor.
include <lib.scad>

spindle_z = pan_z + pan_floor + motor_h_enc;
spindle_len = top_brg_z + top_brg[2] - 0.2 - spindle_z;   // 0.2 lets the base clamp the bearing
shoulder = top_brg_z - spindle_z;

module spindle() {
    r0 = low_brg[0] / 2;
    r1 = top_brg[0] / 2;
    difference() {
        rotate_extrude($fn = fn_big) polygon([
            [6.6, 0], [r0 - 0.5, 0], [r0, 0.5], [r0, shoulder - 8], [r1 + 1.5, shoulder - 4],
            [r1 + 1.5, shoulder], [r1, shoulder], [r1, spindle_len - 0.5], [r1 - 0.5, spindle_len],
            [spindle_bore / 2, spindle_len], [spindle_bore / 2, 5], [6.6, 5]]);
        translate([0, 0, -1]) motor_slots(2.9, 8, [45, 135, 225, 315]);
        // Cables pass from the spiral chamber into the bore.
        translate([-20, 0, 32]) rotate([0, 90, 0]) translate([0, 0, -10]) slot(-10, 10, 14, 20);
        for (a = hub_bolt_a) rotate(a) translate([hub_bolt_r, 0, spindle_len - 9]) hole(2.5, 10);
    }
}

spindle();
