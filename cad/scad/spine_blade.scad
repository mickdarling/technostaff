// Spine blade: one cooling fin that passes through a slot in the carbon shaft.
//
// Cut from 2 mm 6061 sheet. The foot goes into a groove of the spine collar and is
// glued there, all electrically insulated from the carbon. Every edge a hand can meet
// is a full half-round. x runs out from the staff's axis, z up it; z = 0 is the lower end.
include <lib.scad>

foot_x = carbon_id / 2 - sp_fit - sp_seat + 0.1;   // clear of the groove's floor
tip_x = sp_od / 2;
edge = sp_t / 2;

module spine_blade() {
    c = sp_corner;
    flat = c - edge;
    translate([0, edge, 0]) rotate([90, 0, 0]) linear_extrude(sp_t) polygon(concat(
        [[foot_x, edge]],
        [for (a = [-90:15:0]) [tip_x - c + flat * cos(a), c + flat * sin(a)]],
        [for (a = [0:15:90]) [tip_x - c + flat * cos(a), sp_len - c + flat * sin(a)]],
        [[foot_x, sp_len - edge]]));
    translate([tip_x - edge, 0, c]) cylinder(h = sp_len - 2 * c, r = edge, $fn = fn_small);
    for (z = [edge, sp_len - edge]) translate([foot_x, 0, z]) rotate([0, 90, 0])
        cylinder(h = tip_x - c - foot_x, r = edge, $fn = fn_small);
    translate([tip_x - c, 0, c]) rotate([90, 0, 0]) rotate(-90) blade_corner(flat);
    translate([tip_x - c, 0, sp_len - c]) rotate([90, 0, 0]) blade_corner(flat);
}

module blade_corner(r) {
    rotate_extrude(angle = 90, $fn = fn_small) translate([r, 0]) circle(r = edge, $fn = fn_small);
}

spine_blade();
