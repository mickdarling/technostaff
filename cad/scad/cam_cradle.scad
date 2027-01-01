// Cam cradle: what the tilt motor turns. Two cheeks with a rail each, joined behind the mirror.
//
// The mirror's tray slides in it, along the way that the glass faces. Mill it from one piece of 6061, so that both rails lie
// in one plane. Axes as in the trays: z = 0 is the plane through the tilt axis, parallel to the glass, and z points
// at the light; x runs up the slope. The motor is at +y before the whole is mirrored, as in axial_tray.
include <lib.scad>

y1 = oc_cheek_y1;
y0 = y1 - cc_cheek_t;
bridge = cc_rail_z - cc_rail[2];        // the face of the bridge, where the rail ends
bridge_t = 3.4;
back_end = bridge - 1;
beam_x = [cc_rail_x - 5.5, cc_rail_x + 5.5];
spot_r = 13.5;                          // magnet for the parked tray's switch, as in cam_yoke
spot_a = 60;

module rail_arm() {
    polygon([[beam_x[0], cc_rail_z + 1], [beam_x[1], cc_rail_z + 1], [beam_x[1], back_end + 3], [beam_x[1] - 3, back_end],
             [beam_x[0], back_end]]);
}

module cheek(y, r) {
    translate([0, y + cc_cheek_t, 0]) rotate([90, 0, 0]) linear_extrude(cc_cheek_t) {
        circle(r = r, $fn = fn_hole);
        rail_arm();
    }
}

module cam_cradle() {
    mirror([0, 1, 0]) difference() {
        union() {
            cheek(y0, 16);
            cheek(-y1, 15.5);
            // Seat of the trunnion pin, thicker on the inside.
            translate([0, -y0 - 0.5, 0]) rotate([-90, 0, 0]) cylinder(h = 2.8, r = 7, $fn = fn_hole);
            // The bridge behind the mirror.
            translate([beam_x[0], 0, 0]) rotate([90, 0, 90]) linear_extrude(beam_x[1] - beam_x[0] - 3) polygon([
                [0.5 - y1, bridge], [0.5 - y1, bridge + 3 - bridge_t], [3.5 - y1, bridge - bridge_t],
                [y1 - 3.5, bridge - bridge_t], [y1 - 0.5, bridge + 3 - bridge_t], [y1 - 0.5, bridge]]);
        }
        // Motor side: countersunk screws from inside.
        translate([0, y0 - 1, 0]) rotate([-90, 0, 0]) {
            hole(motor_shaft_d + 0.6, 10);
            motor_slots(2.9, 10, [0, 90, 180, 270]);
            motor_slots(5.0, 2.3, [0, 90, 180, 270]);
        }
        // Bearing side: seat and screw for the trunnion pin, and a magnet, 3 across and 2 deep.
        translate([0, -y0 + 4, 0]) rotate([90, 0, 0]) hole(3.2, 10);
        translate([0, -y1 + 3.05, 0]) rotate([90, 0, 0]) hole(8, 10);
        translate([-spot_r * cos(spot_a), -y1 + 2.0, spot_r * sin(spot_a)]) rotate([90, 0, 0]) hole(3.05, 4);
        // The rails' screws, M2, every 10 mm.
        for (k = [0:3], s = [-1, 1]) translate([cc_rail_x, s * y1 + 1, cc_rail_z - 7 - 10 * k]) rotate([90, 0, 0])
            translate([0, 0, s > 0 ? 0 : -cc_cheek_t]) hole(1.6, cc_cheek_t + 2);
    }
}

cam_cradle();
