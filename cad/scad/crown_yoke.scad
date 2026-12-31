// Crown yoke: hangs from the pan motor and carries the mirror between its two arms.
//
// One piece, so nothing has to be lined up. The disc is screwed to the motor's rotor from below;
// the rim above it sits in the thin bearing. The tilt motor bolts to the arm on +y; the other arm
// has the small bearing, the hard stops and the encoder, as in the turning head. The lug on the bar
// meets one under the hub, so nobody can wind the tilt motor's wires round and round. Those
// wires go up through the middle. z = 0 is the tilt axis. Print it disc down, with support under
// the ends of the bar.
include <lib.scad>

inner = oc_cheek_y1 + motor_h;          // motor side
arm_t = 3.3;
arm_r = 15.6;
free = oc_cheek_y1 + 2.5;               // bearing side
free_t = 6;
half = 12;                              // of the bar
bar_t = 4;
disc = oc_rotor - 4;                    // underside of the disc
low = disc - bar_t;
rim = oc_brg_z + top_brg[2] + 1;
lug_half = 6;                           // of the lug on the mirror's tray
stop_a = (90 - tilt_stop_up) / 2 - lug_half;
stop_b = (90 - tilt_stop_down) / 2 + lug_half;

module arm(y, t, r) {
    translate([0, y + t, 0]) rotate([90, 0, 0]) linear_extrude(t) hull() {
        circle(r = r, $fn = fn_big);
        translate([-half, disc - 1]) square([2 * half, 1]);
    }
}

module crown_yoke() {
    assert(norm([inner + arm_t, arm_r]) < oc_fin_in - 2, "the arm would touch the fins");
    difference() {
        union() {
            translate([0, 0, 0]) rotate_extrude($fn = fn_big) polygon([
                [0, disc - 0.5], [24, disc - 0.5], [24, oc_brg_z], [top_brg[0] / 2, oc_brg_z],
                [top_brg[0] / 2, rim], [motor_d / 2 + 0.7, rim],
                [motor_d / 2 + 0.7, oc_rotor], [0, oc_rotor]]);
            translate([-half, -free - free_t, low]) cube([2 * half, free + free_t + inner + arm_t, bar_t]);
            arm(inner, arm_t, arm_r);
            arm(-free - free_t, free_t, 17);
            // Pan stop, over the motor's arm.
            translate([0, 0, disc - 0.5])
                sector(oc_stop_r[0], oc_stop_r[1], rim - disc + 0.5, 90 - oc_stop[1] / 2, 90 + oc_stop[1] / 2);
            // Corners between the bar and the arms.
            translate([-half, 0, 0]) rotate([90, 0, 90]) linear_extrude(2 * half) {
                polygon([[inner - 9, low + 0.5], [inner + 0.5, low + 0.5], [inner + 0.5, low - 9]]);
                polygon([[-free + 4, low + 0.5], [-free - 0.5, low + 0.5], [-free - 0.5, low - 4]]);
            }
        }
        translate([0, 0, low - 1]) hole(9, 20);
        translate([0, 0, low - 1]) motor_slots(3.2, 20, [0, 90, 180, 270]);
        translate([0, 0, low - 1]) motor_slots(6, 1 + bar_t, [0, 90, 180, 270]);
        translate([0, inner - 1, 0]) rotate([-90, 0, 0]) {
            hole(motor_shaft_d + 1, arm_t + 2);
            motor_slots(3.2, arm_t + 2, [45, 135, 225, 315]);
        }
        translate([0, inner - 1, 33]) rotate([-90, 0, 0]) rotate(90) slot(-7, 7, 10, arm_t + 2);
        translate([0, -free + 1, 0]) rotate([90, 0, 0]) {
            hole(13, free_t + 2);
            hole(16, 1 + 5.2);                     // 688ZZ
            // Hard stops: the lug runs in this groove and no further.
            sector(9.6, 13.4, 1 + 2.4, 90 - stop_b, 90 - stop_a);
        }
        // Encoder board, M2 self-tapping.
        for (s = [-1, 1]) translate([s * 11, -free - free_t - 1, -9]) rotate([-90, 0, 0]) hole(1.7, 5);
        translate([0, -free + 1, 34]) rotate([90, 0, 0]) rotate(90) slot(-10, 10, 10, free_t + 2);
    }
}

crown_yoke();
