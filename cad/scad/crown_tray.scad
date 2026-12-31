// Crown tray: the open crown's tilt mirror carrier.
//
// As the mirror carrier of the turning head, for a longer and narrower glass with its corners
// cut off, so that it turns inside the fins at every tilt. The silvered face is at z = 0, on the
// tilt axis; x runs from the near edge to the far edge. Print it standing on the near edge.
include <lib.scad>

rim = 1.3;
out = 0.25 + rim;
plate_top = -mirror_t - 0.4;     // 0.4 mm of soft adhesive
plate_t = 3.2;
cheek_r = 16.5;
cheek_t = oc_cheek_y1 - oc_cheek_y0;

module cheek(y) {
    translate([0, y + cheek_t, 0]) rotate([90, 0, 0]) linear_extrude(cheek_t) hull() {
        circle(r = cheek_r, $fn = fn_hole);
        translate([-cheek_r * 1.4142, 0]) square(0.2, center = true);
    }
}

module crown_tray() {
    mirror([0, 1, 0]) difference() {
        union() {
            translate([oc_shift, 0, plate_top - plate_t]) linear_extrude(plate_t + mirror_t + 0.4 - 0.8)
                cut_plate(oc_mirror[0] + 2 * out, oc_mirror[1] + 2 * out, oc_corner + 0.586 * out);
            cheek(oc_cheek_y0);
            cheek(-oc_cheek_y1);
            // Lug that meets the hard stops in the yoke.
            translate([0, -oc_cheek_y1 + 0.5, 0]) rotate([90, 0, 0]) sector(10, 13, 4.3, -6, 6);
        }
        translate([oc_shift, 0, plate_top]) linear_extrude(20)
            cut_plate(oc_mirror[0] + 0.5, oc_mirror[1] + 0.5, oc_corner + 0.146);
        // Lighten the tray, leaving a cross of ribs.
        for (s = [-1, 1]) translate([16, s > 0 ? 4 : -22, plate_top - plate_t - 1]) cube([22, 18, 10]);
        // Motor side: screws from inside, before the mirror goes in.
        translate([0, oc_cheek_y0 - 1, 0]) rotate([-90, 0, 0]) {
            hole(motor_shaft_d + 0.6, 10);
            motor_slots(2.9, 10, [0, 90, 180, 270]);
            motor_slots(5.6, 2.6, [0, 90, 180, 270]);
        }
        // Bearing side: seat and screw for the trunnion pin.
        translate([0, -oc_cheek_y0 + 1, 0]) rotate([90, 0, 0]) {
            hole(3.2, 10);
            translate([0, 0, 1 + cheek_t - 3.05]) hole(8, 10);
        }
    }
}

crown_tray();
