// Motor side of the tilt yoke. The motor sits between this arm and the mirror.
// Coordinates are those of the head: z = 0 on the head base, tilt axis at axis_h.
// Print it lying on its outer face.
include <lib.scad>

inner = cheek_y1 + motor_h;
arm_t = 3.6;
arm_r = 15.6;          // the outer corners clear the shell by 1 mm

module yoke_motor_arm() {
    assert(norm([inner + arm_t, arm_r]) < head_ir - 1, "the arm would touch the shell");
    difference() {
        union() {
            translate([0, inner + arm_t, 0]) rotate([90, 0, 0]) linear_extrude(arm_t) hull() {
                translate([0, axis_h]) circle(r = arm_r, $fn = fn_big);
                translate([-14, 0]) square([28, 1]);
            }
            translate([-14, inner - 15, 0]) cube([28, 16, 8]);
            translate([-2, 0, 0]) rotate([90, 0, 90]) linear_extrude(4)
                polygon([[inner - 13, 7], [inner + 1, 7], [inner + 1, 38], [inner, 38]]);
        }
        for (x = [-9, 9]) translate([x, 51, -1]) hole(4.0, 8);
        translate([0, inner - 1, axis_h]) rotate([-90, 0, 0]) {
            hole(motor_shaft_d + 1, arm_t + 2);
            motor_slots(3.2, arm_t + 2, [45, 135, 225, 315]);
        }
        translate([0, inner - 1, 58]) rotate([-90, 0, 0]) rotate(90) slot(-16, 16, 12, arm_t + 2);
    }
}

yoke_motor_arm();
