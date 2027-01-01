// Axial yoke: a ring with an open middle that carries the mirror between two arms.
//
// The turning head of the flashlight crown. The picture passes through the ring when the mirror is
// parked. The ring's edge runs in four V-grooved rollers under the hub, and a rubber-tyred wheel
// turns it. Under the edge lies a flat cable, on a rim: it rolls from the ring's wall to the hub's
// skirt as the ring turns. The arms are as in the crown yoke. The free one leans outward, to
// stay out of the picture. z = 0 is the tilt axis, ax_drop under tilt_z. Mill the ring's edge or print the
// whole in one, ring down, with support under the rim.
include <lib.scad>

inner = oc_cheek_y1 + motor_h;          // motor side
arm_t = 3.3;
arm_r = 15.6;
free = oc_cheek_y1 + 2.5;               // bearing side
free_t = 6;
half = 12;                              // half the width of an arm
low = ax_ring_z + ax_drop;              // underside of the ring
top = low + ax_ring_h;
edge = ax_v_z + ax_drop;
lean_from = 14;                         // the free arm leans from here
lean = (50.2 - free) / (low - lean_from);
lug_half = 6;                           // of the lug on the tray
stop_a = (90 - ax_stop_up) / 2 - lug_half;
stop_b = (90 - tilt_stop_down) / 2 + lug_half;
park = (ax_park - 90) / 2;              // the mirror's normal, above level
spot_r = 15.0;                          // magnet in the tray's cheek, as in axial_tray
spot_a = 60;

module leaning() {
    multmatrix([[1, 0, 0, 0], [0, 1, -lean, lean * lean_from], [0, 0, 1, 0]]) children();
}

module axial_yoke() {
    assert(norm([inner + arm_t, arm_r]) < oc_fin_in - 2, "the arm would touch the fins");
    difference() {
        union() {
            // The ring: rim, wall and V edge.
            rotate_extrude($fn = fn_big) polygon([
                [ax_ring_in[0], low], [ax_shelf_r, low], [ax_shelf_r, low + 1.2], [ax_wall_r, low + 1.2],
                [ax_wall_r, edge - ax_v_half - 0.6], [ax_v_r + ax_v_flat / 2 - ax_v_half, edge - ax_v_half],
                [ax_v_r, edge - ax_v_flat / 2], [ax_v_r, edge + ax_v_flat / 2],
                [ax_v_r + ax_v_flat / 2 - ax_v_half, edge + ax_v_half], [ax_ring_in[2], top],
                [ax_ring_in[1], low + 8]]);
            // Motor's arm, thicker above the motor.
            translate([0, inner + arm_t, 0]) rotate([90, 0, 0]) linear_extrude(arm_t) {
                hull() {
                    circle(r = arm_r, $fn = fn_big);
                    translate([-half, low]) square([2 * half, 1]);
                }
            }
            translate([-half, inner - 1, motor_d / 2 + 1.5]) rotate([90, 0, 90]) linear_extrude(2 * half)
                polygon([[0, 0], [1.5, 0], [1.5, low - motor_d / 2 - 0.5], [-1.5, low - motor_d / 2 - 0.5], [-1.5, 12]]);
            // Free arm: upright past the axis, then leaning outward.
            translate([0, -free, 0]) rotate([90, 0, 0]) linear_extrude(free_t) hull() {
                circle(r = 17, $fn = fn_big);
                translate([-half, lean_from]) square([2 * half, 3.5]);
            }
            leaning() translate([-half, -free - free_t, lean_from]) cube([2 * half, free_t, low - lean_from + 0.8]);
            // Pan stop, over the motor's arm.
            translate([0, 0, top - 1]) sector(ax_lug[0], ax_lug[1], ax_lug_top + ax_drop - top + 1,
                                              90 - oc_stop[1] / 2, 90 + oc_stop[1] / 2);
        }
        translate([0, inner - 3, 0]) rotate([-90, 0, 0]) {
            hole(motor_shaft_d + 1, arm_t + 4);
            motor_slots(3.2, arm_t + 4, [45, 135, 225, 315]);
        }
        // The motor's wires go up beside its arm, and through the wall into the channel.
        rotate(72) translate([ax_ring_in[0] - 3, -1.2, low + 2.2]) cube([6, 2.4, 5.6]);
        translate([0, -free + 1, 0]) rotate([90, 0, 0]) {
            hole(13, free_t + 2);
            hole(16, 1 + 5.2);                     // 688ZZ
            // Hard stops: the lug runs in this groove and no further.
            sector(9.6, 13.4, 1 + 2.4, 90 - stop_b, 90 - stop_a);
        }
        // Encoder board, M2 self-tapping.
        for (s = [-1, 1]) translate([s * 11, -free - free_t - 1, -9]) rotate([-90, 0, 0]) hole(1.7, 5);
        // Pocket for the Hall switch that feels the magnet of a parked tray.
        translate([-spot_r * cos(spot_a + 90 - park), 0, spot_r * sin(spot_a + 90 - park)])
            translate([0, -free + 1, 0]) rotate([90, 0, 0]) hole(3.4, 1 + 2.2);
        leaning() translate([0, -free + 1, 52]) rotate([90, 0, 0]) rotate(90) slot(-16, 16, 12, free_t + 2);
    }
}

axial_yoke();
