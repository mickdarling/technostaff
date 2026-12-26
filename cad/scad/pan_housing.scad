// Pan housing: fixed body with the motor, both bearings, the cable spiral and
// the eight time-of-flight sensors.
//
// Everything loads from the top: motor, lower bearing, spindle, upper bearing,
// cap. Four channels down the inside let a driver past both bearing ledges to the
// screws in the floor. Prints upright without support. z = 0 is the floor, at pan_z.
include <lib.scad>

low = low_brg_z - pan_z;
top = top_brg_z - pan_z;
low_r = low_brg[1] / 2;
top_r = top_brg[1] / 2;
cap_seat = top + top_brg[2];
tof_h = tof_z - pan_z;

module pan_housing() {
    difference() {
        rotate_extrude($fn = fn_big) polygon([
            [8, 0], [body_r - 0.6, 0], [body_r, 0.6], [body_r, pan_h - 0.6], [body_r - 0.6, pan_h],
            [33.8, pan_h], [33.8, cap_seat],
            [top_r, cap_seat], [top_r, top], [top_r - 2, top], [top_r - 2, top - 2.5],
            [body_ir, top - 2.5 - (body_ir - top_r + 2)],
            [body_ir, low + 7.5], [low_r, low + 7.5], [low_r, low], [low_r - 1.5, low], [low_r - 1.5, low - 2.5],
            [body_ir, low - 2.5 - (body_ir - low_r + 1.5)],
            [body_ir, pan_floor], [8, pan_floor]]);
        // Motor screws, from below.
        translate([0, 0, -1]) motor_slots(3.2, pan_floor + 2, [45, 135, 225, 315]);
        // Screws into the camera collar, and the way down to them.
        for (a = [45:90:315]) rotate(a) {
            translate([collar_bolt_r, 0, pan_floor]) countersunk(3.4, 6.4, 6);
            translate([0, 0, pan_floor]) sector(27.2, 33.8, pan_h, -7, 7);
        }
        // Cable ways past the lower bearing and through the floor.
        for (a = [22.5, 157.5, 202.5, 337.5]) rotate(a) {
            translate([0, 0, low - 14]) sector(27.8, 33, 24, -10.5, 10.5);
            translate([0, 0, -1]) sector(21.5, 28.5, pan_floor + 2, -13, 13);
        }
        // Self-tapping M2.5 for the bearing cap.
        for (a = [0:60:300]) rotate(a) translate([31.3, 0, cap_seat - 8]) hole(2.1, 9);
        // Time-of-flight sensors look out through small cones.
        for (a = [22.5:45:337.5]) rotate(a) translate([body_ir - 1, 0, tof_h]) rotate([0, 90, 0])
            cylinder(h = body_wall + 2, d1 = 6, d2 = 15, $fn = fn_hole);
    }
}

pan_housing();
