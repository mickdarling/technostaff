// Crown neck: the fixed housing under the open crown, in place of the pan stage and its bearings.
//
// Aluminium, printed in metal: the projector heats it from inside, and nothing but the wall takes the heat away. Ribs
// sweep up from the collar in 16 positions (18 on v1.3), including the post locations. They end under the
// light. Plastic of this shape would bake the projector: docs/UNIFIED_FIN_CROWN_THERMAL.md.
// The projector stands inside on its cradle, whose round flange rests on the ledge. Boards go
// in from above, below that ledge. Paired ears hold the fins; beside each pair a slit lets
// the flat cable out. The ear away from the cable is tall: it reaches as high as the light allows,
// so that less of the fin can bend. The eight distance sensors look out near the bottom, as before.
// Print it upright. z = 0 is at pan_z.
include <lib.scad>

outer = oc_neck_od / 2;
bore = outer - oc_neck_wall;
top = tilt_z + oc_rim - pan_z;
ledge = head_z - pan_z;                 // the cradle's flange rests here
ledge_r = 31;
flange_bolt_r = 34;
flange_bolt_a = [20, 160, 200, 340];
foot = oc_foot_z - pan_z;
ear = 9;                                // how far an ear stands out
ear_t = 6;
gap = oc_fin_t / 2 + 0.05;
low_ear = 34;                           // heights above the fin's lowest corner
tall_ear = 56;
fin_screws = [12, 28, 47];              // as in crown_fin; the third has only the tall ear
lid_screw = top - 4;
tap = 2.5;                              // M3, cut into the metal
thin = 2.2;                             // the wall between the ears. It stays thicker at the ears and round the rim
ribs = v13 ? 18 : 16;                 // align ribs with vents and posts
rib_t = 1.6;                            // about the least that the shop prints in aluminium
rib_out = oc_across / 2;                // flush with the posts
rib_low = 32;                           // above the distance sensors' view
rib_knee = top - (rib_out - outer);     // deepest here. Above, they slope down from the rim at 45 degrees
rib_swell = 1.5;
vent_head = sqrt(pow(outer - thin, 2) - pow(oc_vent_screw[0], 2));  // where the heads of the vents' screws lie

function rib_edge(z) = z > rib_knee ? outer + top - z
    : outer + (rib_out - outer) * pow((z - rib_low) / (rib_knee - rib_low), rib_swell);

// One rib, rooted in the wall.
module rib() {
    translate([0, rib_t / 2, 0]) rotate([90, 0, 0]) linear_extrude(rib_t)
        polygon(concat([[outer - thin - 1, rib_low]],
                       [for (k = [0:12]) let (z = rib_low + k / 12 * (rib_knee - rib_low)) [rib_edge(z), z]],
                       [[outer, top], [outer - thin - 1, top]]));
}

// Those at the posts end where the posts begin. Ways for a screwdriver: to the posts' screws across the ribs, and to the
// lid's from outside.
module all_ribs() {
    difference() {
        for (k = [0:ribs - 1]) rotate(oc_fin_a + k * 360 / ribs)
            if (k % (ribs / oc_count) > 0) rib();
            else intersection() {
                rib();
                translate([0, -ear_t, 0]) cube([2 * rib_out, 2 * ear_t, foot - 1]);
            }
        for (a = [oc_fin_a:oc_pitch:oc_fin_a + 360 - oc_pitch], z = fin_screws) rotate(a)
            translate([outer + 5.5, ear_t, foot + z]) rotate([-90, 0, 0]) hole(7.4, 60);
        for (a = [0:90:270]) rotate(a) translate([outer - 0.5, 0, lid_screw]) rotate([0, 90, 0]) hole(6, 12);
    }
}

// The outer half of the wall, where no ear needs it.
module spare() {
    difference() {
        rotate_extrude($fn = fn_big) translate([outer - thin, 36]) square([thin + 1, top - 9 - 36]);
        for (a = v13 ? [0, 120, 240] : [0, 90]) rotate(oc_fin_a + a)
            translate([-outer - 2, -ear_t - 3, 30]) cube([2 * outer + 4, 2 * ear_t + 6, top]);
    }
}

module fin_ear(y, high) {
    translate([0, y + ear_t, 0]) rotate([90, 0, 0]) linear_extrude(ear_t)
        polygon([[outer - 1, foot - 8], [outer + ear, foot + 2], [outer + ear, foot + high - 1],
                 [outer + ear - 1, foot + high], [outer - 1, foot + high]]);
}

module crown_neck() {
    difference() {
        union() {
            all_ribs();
            difference() {
              rotate_extrude($fn = fn_big) polygon([
                [20, 0], [body_r - 0.6, 0], [body_r, 0.6], [body_r, 26], [outer, 26 + outer - body_r], [outer, top],
                [bore, top], [bore, ledge], [ledge_r, ledge], [ledge_r, ledge - 3], [bore, ledge - 3 - (bore - ledge_r)],
                [bore, 34], [body_ir, 34 - (bore - body_ir)], [body_ir, pan_floor], [20, pan_floor]]);
              spare();
            }
            for (a = [oc_fin_a:oc_pitch:oc_fin_a + 360 - oc_pitch]) rotate(a) {
                fin_ear(gap, low_ear);
                fin_ear(-gap - ear_t, tall_ear);
            }
        }
        for (a = [oc_fin_a:oc_pitch:oc_fin_a + 360 - oc_pitch]) rotate(a) {
            for (z = fin_screws) translate([outer + 5.5, -gap + 0.5, foot + z]) rotate([90, 0, 0]) hole(tap, 5.5);
            for (z = [fin_screws[0], fin_screws[1]]) translate([outer + 5.5, 10, foot + z]) rotate([90, 0, 0]) hole(3.4, 10);
            // The slit for the cable, which then lies on the fin's face.
            translate([bore - 1, -gap, foot + 37]) cube([oc_neck_wall + 2, gap + 1.7, 14]);
        }
        for (a = [45:90:315]) rotate(a) {
            // Screws into the camera collar, and a way past the ledge for the screwdriver.
            translate([collar_bolt_r, 0, pan_floor]) countersunk(3.4, 6.4, 6);
            translate([collar_bolt_r, 0, ledge - 12]) hole(7.4, 14);
        }
        // Screws through the cradle's flange into threads in the ledge.
        for (a = flange_bolt_a) rotate(a) translate([flange_bolt_r, 0, ledge - 8]) hole(tap, 9);
        // The lid's four screws, from the side.
        for (a = [0:90:270]) rotate(a) translate([outer, 0, lid_screw]) rotate([0, 90, 0]) countersunk(2.7, 5, 8);
        // Two windows for the air, each in two halves beside a rib, and a screw above and below for the vent behind it.
        for (k = [0, 1]) rotate(180 * k) translate([0, 0, oc_vent_z[k]]) {
            for (y = [oc_vent_y[0], -oc_vent_y[1]]) translate([bore - 8, y, -oc_vent_h / 2])
                cube([outer - bore + 9, oc_vent_y[1] - oc_vent_y[0], oc_vent_h]);
            for (s = [-1, 1]) translate([vent_head, s * oc_vent_screw[0], s * oc_vent_screw[1]]) rotate([0, 90, 0])
                countersunk(2.7, 5, 8);
        }
        for (a = [22.5:45:337.5]) rotate(a) translate([body_ir - 1, 0, tof_z - pan_z]) rotate([0, 90, 0])
            cylinder(h = body_wall + 2, d1 = 6, d2 = 15, $fn = fn_hole);
    }
}

crown_neck();
