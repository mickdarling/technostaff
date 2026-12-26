// Free side of the tilt yoke: a small bearing, the hard stops and the encoder.
// Coordinates are those of the head: z = 0 on the head base, tilt axis at axis_h.
// Print it lying on its inner face.
include <lib.scad>

inner = cheek_y1 + 2.5;
arm_t = 6;
lug_half = 6;                                  // of the lug on the mirror carrier
// Mirror tilt is half the beam's. Angles here are from straight up toward the window.
stop_a = (90 - tilt_stop_up) / 2 - lug_half;
stop_b = (90 - tilt_stop_down) / 2 + lug_half;

module yoke_bearing_arm() {
    difference() {
        union() {
            translate([0, -inner, 0]) rotate([90, 0, 0]) linear_extrude(arm_t) hull() {
                translate([0, axis_h]) circle(r = 17, $fn = fn_big);
                translate([-14, 0]) square([28, 1]);
            }
            translate([-14, -inner - 18.5, 0]) cube([28, 18.5, 8]);
            translate([-2, 0, 0]) rotate([90, 0, 90]) linear_extrude(4)
                polygon([[-inner - 17, 7], [-inner - 1, 7], [-inner - 1, 30], [-inner - arm_t, 30]]);
        }
        for (x = [-9, 9]) translate([x, -55.5, -1]) hole(4.0, 8);
        translate([0, -inner + 1, axis_h]) rotate([90, 0, 0]) {
            hole(13, arm_t + 2);
            hole(16, 1 + 5.2);                     // 688-2RS
            // Hard stops: the lug runs in this groove and no further.
            sector(9.6, 13.4, 1 + 2.4, 90 - stop_b, 90 - stop_a);
        }
        // Encoder board, M2 self-tapping.
        for (s = [-1, 1]) translate([s * 11, -inner - arm_t - 1, axis_h - 9]) rotate([-90, 0, 0]) hole(1.7, 5);
        translate([0, -inner + 1, 58]) rotate([90, 0, 0]) rotate(90) slot(-16, 16, 12, arm_t + 2);
    }
}

yoke_bearing_arm();
