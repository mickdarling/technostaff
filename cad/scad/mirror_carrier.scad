// Tilt mirror carrier.
//
// The mirror is bonded into a shallow tray with its silvered face at z = 0,
// exactly on the tilt axis. x runs from the near edge to the far edge, y along
// the axis. The part is left slightly out of balance: the motor holds that with a
// few per cent of its torque, and a counterweight would only add mass behind the axis.
// Print it standing on the near edge. In the head, z faces the room and +y here
// is the staff's -y, so the motor flange is on this part's -y side.
include <lib.scad>

rim = 1.3;
x0 = mirror_shift - mirror_size / 2;
x1 = mirror_shift + mirror_size / 2;
plate_top = -mirror_t - 0.4;     // 0.4 mm of soft adhesive
plate_t = 3.2;
cheek_r = 16.5;

module cheek(y) {
    translate([0, y + cheek_y1 - cheek_y0, 0]) rotate([90, 0, 0]) linear_extrude(cheek_y1 - cheek_y0) hull() {
        circle(r = cheek_r, $fn = fn_hole);
        translate([-cheek_r * 1.4142, 0]) square(0.2, center = true);
    }
}

module mirror_carrier() {
    out = 0.25 + rim;
    mirror([0, 1, 0]) difference() {
        union() {
            translate([x0 - out, -mirror_size / 2 - out, plate_top - plate_t])
                cube([mirror_size + 2 * out, mirror_size + 2 * out, plate_t + mirror_t + 0.4 - 0.8]);
            cheek(cheek_y0);
            cheek(-cheek_y1);
            // Lug that meets the hard stops in the bearing arm.
            translate([0, -cheek_y1 + 0.5, 0]) rotate([90, 0, 0]) sector(10, 13, 4.3, -6, 6);
        }
        translate([x0 - 0.25, -mirror_size / 2 - 0.25, plate_top])
            cube([mirror_size + 0.5, mirror_size + 0.5, 20]);
        // Lighten the tray, leaving a cross of ribs.
        for (s = [-1, 1]) translate([16, s > 0 ? 4 : -30, plate_top - plate_t - 1]) cube([26, 26, 10]);
        // Motor side: screws from inside, before the mirror goes in.
        translate([0, cheek_y0 - 1, 0]) rotate([-90, 0, 0]) {
            hole(motor_shaft_d + 0.6, 10);
            motor_slots(2.9, 10, [0, 90, 180, 270]);
            motor_slots(5.6, 2.6, [0, 90, 180, 270]);
        }
        // Bearing side: seat and screw for the trunnion pin.
        translate([0, -cheek_y0 + 1, 0]) rotate([90, 0, 0]) {
            hole(3.2, 10);
            translate([0, 0, 2.5]) hole(8, 10);
        }
    }
}

mirror_carrier();
