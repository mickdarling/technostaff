// Crown fin: one of four thin posts that carry the deck, seen edge-on by the light.
//
// Laser cut from 2 mm stainless sheet, or 1.88 as some shops sell it. The foot goes between two ears on the neck; the tab comes
// up through the hub's floor and is screwed to an ear there. A flat cable lies on one face of the
// upright part, under a matt black film. The two long edges are full half-rounds.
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

module sheet(points) {
    translate([0, edge, 0]) rotate([90, 0, 0]) linear_extrude(oc_fin_t) polygon(points);
}

module crown_fin() {
    difference() {
        union() {
            sheet([[seat_x, 0], [in_x, 8], [out_x - edge, low_edge], [out_x - edge, foot_out],
                   [in_x + edge, foot_out], [seat_x, foot_top]]);
            translate([in_x + edge, -edge, foot_out - 10]) cube([out_x - in_x - 2 * edge, oc_fin_t, shoulder - foot_out + 10]);
            translate([tab_x[0], -edge, shoulder - 1]) cube([tab_x[1] - tab_x[0], oc_fin_t, tab_top - shoulder + 1]);
            translate([in_x + edge, 0, foot_out - 4]) cylinder(h = shoulder - foot_out + 4, r = edge, $fn = fn_small);
            translate([out_x - edge, 0, low_edge]) cylinder(h = shoulder - low_edge, r = edge, $fn = fn_small);
        }
        for (z = [foot_holes[0], foot_holes[1]]) translate([foot_hole_x, 5, z]) rotate([90, 0, 0]) hole(3.2, 10);
        // The flat cable passes over these two, so their heads are sunk.
        translate([foot_hole_x, edge, foot_holes[2]]) rotate([-90, 0, 0]) countersunk(3.2, 6.2, 5);
        translate([(tab_x[0] + tab_x[1]) / 2, edge, tab_hole]) rotate([-90, 0, 0]) countersunk(3.2, 6.2, 5);
    }
}

crown_fin();
