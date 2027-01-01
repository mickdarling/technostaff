// Axial drive wheel: turns the yoke's ring by friction, with two rubber O-rings as its tyre.
//
// It is screwed to the rotor of the pan motor, which stands beside the beam. One turn of the ring takes
// about eight turns of the motor. Turn it from 6061 or POM. z = 0 is the end of the wheel; the disc meets the rotor.
include <lib.scad>

groove = 1.6;           // depth of the seats for O-rings of 2 mm cord
high = ax_wheel_z[1] - ax_wheel_z[0];
disc_t = 3;
total = ax_motor_z - ax_wheel_z[0];

module axial_wheel() {
    difference() {
        rotate_extrude($fn = fn_hole) polygon([
            [0, 0], [ax_wheel_r - 0.8, 0], [ax_wheel_r - 0.8, 0.4], [ax_wheel_r - 0.4 - groove, 0.8], [ax_wheel_r - 0.4 - groove, high - 0.8],
            [ax_wheel_r - 0.8, high - 0.4], [ax_wheel_r - 0.8, high], [4, high], [4, total - disc_t], [15.5, total - disc_t], [15.5, total], [0, total]]);
        translate([0, 0, total - disc_t - 1]) motor_slots(3.2, disc_t + 2, [0, 90, 180, 270]);
        translate([0, 0, -1]) hole(3, total + 2);
    }
}

axial_wheel();
