// Crown neck: the fixed housing under the open crown, in place of the pan stage and its bearings.
//
// The projector stands inside on its cradle, whose round flange rests on the ledge. Boards go
// in from above, below that ledge. Four pairs of ears hold the fins; beside each pair a slit lets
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

module fin_ear(y, high) {
    translate([0, y + ear_t, 0]) rotate([90, 0, 0]) linear_extrude(ear_t)
        polygon([[outer - 1, foot - 8], [outer + ear, foot + 2], [outer + ear, foot + high - 1],
                 [outer + ear - 1, foot + high], [outer - 1, foot + high]]);
}

module crown_neck() {
    difference() {
        union() {
            rotate_extrude($fn = fn_big) polygon([
                [20, 0], [body_r - 0.6, 0], [body_r, 0.6], [body_r, 26], [outer, 26 + outer - body_r], [outer, top],
                [bore, top], [bore, ledge], [ledge_r, ledge], [ledge_r, ledge - 3], [bore, ledge - 3 - (bore - ledge_r)],
                [bore, 34], [body_ir, 34 - (bore - body_ir)], [body_ir, pan_floor], [20, pan_floor]]);
            for (a = [oc_fin_a:90:oc_fin_a + 270]) rotate(a) {
                fin_ear(gap, low_ear);
                fin_ear(-gap - ear_t, tall_ear);
            }
        }
        for (a = [oc_fin_a:90:oc_fin_a + 270]) rotate(a) {
            for (z = fin_screws) translate([outer + 5.5, -gap + 0.5, foot + z]) rotate([90, 0, 0]) hole(4.0, 5.5);
            for (z = [fin_screws[0], fin_screws[1]]) translate([outer + 5.5, 10, foot + z]) rotate([90, 0, 0]) hole(3.4, 10);
            // The slit for the cable, which then lies on the fin's face.
            translate([bore - 1, -gap, foot + 37]) cube([oc_neck_wall + 2, gap + 1.7, 14]);
            // Screws into the camera collar, and a way past the ledge for the screwdriver.
            translate([collar_bolt_r, 0, pan_floor]) countersunk(3.4, 6.4, 6);
            translate([collar_bolt_r, 0, ledge - 12]) hole(7.4, 14);
        }
        // Screws through the cradle's flange into inserts in the ledge.
        for (a = flange_bolt_a) rotate(a) translate([flange_bolt_r, 0, ledge - 8]) hole(4.0, 9);
        // The lid's four screws, from the side.
        for (a = [0:90:270]) rotate(a) translate([outer, 0, lid_screw]) rotate([0, 90, 0]) countersunk(2.7, 5, 8);
        for (a = [22.5:45:337.5]) rotate(a) translate([body_ir - 1, 0, tof_z - pan_z]) rotate([0, 90, 0])
            cylinder(h = body_wall + 2, d1 = 6, d2 = 15, $fn = fn_hole);
    }
}

crown_neck();
