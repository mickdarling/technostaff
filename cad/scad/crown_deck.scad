// Crown deck: the flat top that carries cameras and sensors. It never turns.
//
// Four screws lift it off. Eight pairs of M3 holes take camera posts or anything else, the thread
// in the middle is 1/4-20 as on a tripod, and cables come up through four slots.
// z = 0 is its underside. Turn it from 6061.
include <lib.scad>

out_r = oc_across / 2;
boss_h = 5;             // more thread for the 1/4-20 screw

module crown_deck() {
    difference() {
        union() {
            bar(oc_deck_t, out_r, top = 0.8);
            translate([0, 0, -boss_h]) cylinder(h = boss_h + 1, r = 9, $fn = fn_hole);
        }
        translate([0, 0, -boss_h - 1]) hole(5.1, boss_h + oc_deck_t + 2);
        for (a = [0:90:270]) rotate(a) translate([68.5, 0, oc_deck_t]) countersunk(3.4, 6.4, 6);
        for (a = [0:45:315], y = [-10, 10]) rotate(a) translate([oc_post_x - 8, y, -1]) hole(2.5, oc_deck_t + 2);
        for (a = [22.5:90:292.5]) rotate(a) translate([26, 0, -1]) rotate(90) slot(-6, 6, 4, oc_deck_t + 2);
    }
}

crown_deck();
