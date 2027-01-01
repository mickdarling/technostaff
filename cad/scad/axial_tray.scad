// Axial tray: the mirror's carrier with its glass set back from the tilt axis.
//
// As the crown tray, with the same motor and pin. Because the glass lies ax_back behind the axis, the whole
// tray can swing out of the beam and stand beside it. A tray that has its glass on the axis cannot: even
// edge-on it stands in the middle of the light. The glass is 10 mm shorter at its near end, so that the
// parked tray clears the projector's lid. z = 0 is the plane through the tilt axis, parallel to the glass;
// x runs from the near edge to the far edge. Print it standing on the near edge.
include <lib.scad>

rim = 1.3;
out = 0.25 + rim;
plate_top = -ax_back - mirror_t - 0.4;   // 0.4 mm of soft adhesive
plate_t = 3.2;
cheek_r = 16.5;
cheek_t = oc_cheek_y1 - oc_cheek_y0;
near = ax_shift - ax_glass / 2 - out;    // the tray's near end
spot_r = 15.0;                           // magnet for the parked tray's switch, as in axial_yoke
spot_a = 60;

module cheek(y) {
    translate([0, y + cheek_t, 0]) rotate([90, 0, 0]) linear_extrude(cheek_t) hull() {
        circle(r = cheek_r, $fn = fn_hole);
        translate([near, plate_top - plate_t]) square([30 - near, 6]);
    }
}

module axial_tray() {
    mirror([0, 1, 0]) difference() {
        union() {
            translate([ax_shift, 0, plate_top - plate_t]) linear_extrude(plate_t + mirror_t + 0.4 - 0.8)
                cut_plate(ax_glass + 2 * out, oc_mirror[1] + 2 * out, oc_corner + 0.586 * out);
            cheek(oc_cheek_y0);
            cheek(-oc_cheek_y1);
            // Lug that meets the hard stops in the yoke.
            translate([0, -oc_cheek_y1 + 0.5, 0]) rotate([90, 0, 0]) sector(10, 13, 4.3, -6, 6);
        }
        translate([ax_shift, 0, plate_top]) linear_extrude(mirror_t + 0.4 + 0.6)
            cut_plate(ax_glass + 0.5, oc_mirror[1] + 0.5, oc_corner + 0.146);
        // Nothing of the cheeks may stand in front of the glass.
        translate([ax_shift - ax_glass / 2, -oc_cheek_y0, plate_top + 1]) cube([ax_glass, 2 * oc_cheek_y0, 60]);
        // Lighten the tray, leaving a cross of ribs.
        for (x = [-9, 23], s = [-1, 1]) translate([x, s > 0 ? 4 : -22, plate_top - plate_t - 1]) cube([24, 18, 10]);
        // Motor side: screws from inside.
        translate([0, oc_cheek_y0 - 1, 0]) rotate([-90, 0, 0]) {
            hole(motor_shaft_d + 0.6, 10);
            motor_slots(2.9, 10, [0, 90, 180, 270]);
            motor_slots(5.6, 2.6, [0, 90, 180, 270]);
        }
        // Bearing side: seat and screw for the trunnion pin, and a magnet, 3 across and 2 deep.
        translate([0, -oc_cheek_y0 + 1, 0]) rotate([90, 0, 0]) {
            hole(3.2, 10);
            translate([0, 0, 1 + cheek_t - 3.05]) hole(8, 10);
        }
        translate([spot_r * cos(spot_a), -oc_cheek_y1 + 2.1, spot_r * sin(spot_a)]) rotate([90, 0, 0]) hole(2.0, 4);
    }
}

axial_tray();
