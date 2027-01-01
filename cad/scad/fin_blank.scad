// What both kinds of crown fin have in common: foot, tab, screws and outer edge.
//
// Laser cut from 2 mm stainless sheet, or 1.88 as some shops sell it. The foot goes between two ears on the neck; the tab comes
// up through the hub's floor and is screwed to an ear there. Long straight edges are full half-rounds.
// x runs out from the staff's axis; z = 0 is the lowest corner of the foot, at oc_foot_z.
include <lib.scad>

edge = oc_fin_t / 2;
in_x = oc_fin_in;
out_x = oc_across / 2;
seat_x = oc_neck_od / 2 + 1.5;          // clear of the neck's wall
shoulder = tilt_z + oc_floor - oc_foot_z;   // meets the underside of the hub
tab_top = shoulder + 15.5;
tab_x = [in_x + 2.5, out_x - 2.5];
foot_top = 60;                          // stays under the lowest light
foot_out = 53;
foot_holes = [12, 28, 47];              // height of the screws through the ears
foot_hole_x = seat_x + 4;
tab_hole = shoulder + 11;
low_edge = 30;                          // the ring cameras look up past the foot
held = 56;                              // top of the neck's tall ear
slim_z = tilt_z - oc_foot_z;            // the mirror's height

module sheet(points) {
    translate([0, edge, 0]) rotate([90, 0, 0]) linear_extrude(oc_fin_t) polygon(points);
}

// One arc of the hollow edge: upright at the waist, and back at the inner edge after ``h``. ``k`` runs from -1 to 1.
function hollow(waist, h, k) = let (s = out_x - waist - in_x, r = (h * h + s * s) / (2 * s))
    [in_x + s - r + sqrt(r * r - k * k * h * h), slim_z + k * h];

// ``waist`` is what is left of the fin at the mirror's height. 0: it is as deep all the way.
module fin_blank(waist) {
    difference() {
        union() {
            sheet([[seat_x, 0], [in_x, 8], [out_x - edge, low_edge], [out_x - edge, foot_out],
                   [in_x + edge, foot_out], [seat_x, foot_top]]);
            if (waist > 0)
                sheet(concat([[in_x, foot_out - 4], [out_x - edge, foot_out - 4], [out_x - edge, shoulder]],
                             [for (i = [12:-1:0]) hollow(waist, shoulder - slim_z, i / 12)],
                             [for (i = [1:12]) hollow(waist, slim_z - held, -i / 12)]));
            else {
                translate([in_x + edge, -edge, foot_out - 10])
                    cube([out_x - in_x - 2 * edge, oc_fin_t, shoulder - foot_out + 10]);
                translate([in_x + edge, 0, foot_out - 4]) cylinder(h = shoulder - foot_out + 4, r = edge, $fn = fn_small);
            }
            translate([tab_x[0], -edge, shoulder - 1]) cube([tab_x[1] - tab_x[0], oc_fin_t, tab_top - shoulder + 1]);
            translate([out_x - edge, 0, low_edge]) cylinder(h = shoulder - low_edge, r = edge, $fn = fn_small);
        }
        for (z = [foot_holes[0], foot_holes[1]]) translate([foot_hole_x, 5, z]) rotate([90, 0, 0]) hole(3.2, 10);
        // Flat cables pass over these two, so their heads are sunk.
        translate([foot_hole_x, edge, foot_holes[2]]) rotate([-90, 0, 0]) countersunk(3.2, 6.2, 5);
        translate([(tab_x[0] + tab_x[1]) / 2, edge, tab_hole]) rotate([-90, 0, 0]) countersunk(3.2, 6.2, 5);
    }
}
