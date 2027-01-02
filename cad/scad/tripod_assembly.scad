// The tripod on the shaft, folded (tp_t = 0), open (tp_t = tp_open) or between. Heights from the staff's tip.
include <tripod_lib.scad>
use <tripod_parts.scad>

tp_t = tp_open;
tp_press = 0;           // degrees that a toe has turned the hooks

module leg_way(a, t) { rotate(a) translate([tp_hinge[0], 0, tp_hinge[1]]) rotate([0, t, 0]) children(); }
module rod(d, half) { rotate([90, 0, 0]) hole(d, 2 * half, center = true); }

module at_tripod_collar() { translate([0, 0, tp_low]) tripod_collar(); }
module at_tripod_sleeve(tp_t = tp_t) { translate([0, 0, tp_sleeve_at(tp_t)]) tripod_sleeve(); }
module at_tripod_forks(tp_t = tp_t) { for (a = tp_a) leg_way(a, tp_t) tripod_fork(); }
module at_tripod_legs(tp_t = tp_t) { for (a = tp_a) leg_way(a, tp_t) translate([tp_off, 0, tp_tube_at]) tripod_leg(); }
// The rubber stretches over the tube: its own bore is a little smaller.
module at_tripod_feet(tp_t = tp_t) { for (a = tp_a) leg_way(a, tp_t) translate([tp_off, 0, tp_len]) rotate([180, 0, 0]) tripod_foot(); }
module at_tripod_struts(tp_t = tp_t) {
    p = tp_on_leg(tp_t, tp_arm);
    for (a = tp_a) rotate(a) translate([p[0], 0, p[1]]) rotate([0, tp_strut_a(tp_t), 0])
        for (y = [tp_strut_y, -tp_strut_y - tp_strut_t]) translate([0, y, 0]) tripod_strut();
}
module on_hooks(tp_press) { rotate(tp_catch_a) translate([tp_pawl[0], 0, tp_pawl[1]]) rotate([0, tp_press, 0]) children(); }
module at_tripod_hooks(tp_press = tp_press) {
    on_hooks(tp_press) for (y = [tp_pawl_y, -tp_pawl_y - tp_pawl_t]) translate([0, y, 0]) tripod_hook();
}
module at_tripod_toe(tp_press = tp_press) { on_hooks(tp_press) tripod_toe(); }

// ---- bought ----
module at_tripod_pins(tp_t = tp_t) {
    p = tp_on_leg(tp_t, tp_arm);
    for (a = tp_a) rotate(a) {
        translate([tp_hinge[0], 0, tp_hinge[1]]) rod(tp_pin, tp_fork[1] / 2);
        translate([tp_hinge[0] + tp_post[0], 0, tp_hinge[1] + tp_post[1]]) rod(tp_post_d, tp_lug / 2);
        translate([p[0], 0, p[1]]) rod(tp_pin, tp_strut_y + tp_strut_t + 1.5);
        translate([tp_hinge[0], 0, tp_hinge[1]]) rotate([0, tp_t, 0]) {
            translate([tp_guide[0], 0, tp_guide[1]]) rod(tp_post_d, tp_fork[1] / 2);
            translate([tp_off, 0, tp_anchor]) rod(tp_post_d, tp_tube[0] / 2);
        }
        for (s = [-1, 1]) translate([tp_sleeve_r, s * (tp_strut_y + tp_lugs[1]) / 2, tp_sleeve_at(tp_t)]) rod(tp_pin, (tp_lugs[1] - tp_strut_y) / 2);
    }
    rotate(tp_catch_a) {
        translate([tp_pawl[0], 0, tp_pawl[1]]) rod(tp_pin, 12.5);
        translate([tp_catch_pin[0], 0, tp_sleeve_at(tp_t) + tp_catch_pin[1]]) rod(tp_pin, 14);
    }
}
// An extension spring inside each leg, as a full cylinder, without the hook that goes round the anchor.
function tp_near(t) = tp_anchor - tp_spring[2] - tp_spring[3] - (tp_cord(t) - tp_cord(0));       // its near hook, along the leg
module at_tripod_springs(tp_t = tp_t) {
    for (a = tp_a) leg_way(a, tp_t) translate([tp_off, 0, tp_near(tp_t) + 2]) cylinder(h = tp_anchor - tp_near(tp_t) - 6, d = tp_spring[1] + tp_spring[0], $fn = fn_hole);
}
// Its cord: along the leg past the strut's pin, over the guide, and straight to the collar.
module thread(p, q) { translate([p[0], 0, p[1]]) rotate([0, atan2(q[0] - p[0], q[1] - p[1]), 0]) hole(tp_cord_d, norm(q - p)); }
module at_tripod_cords(tp_t = tp_t) {
    w = tp_leaves(tp_t);
    p = tp_post_in(tp_t);
    n = (p - w) / norm(p - w);
    for (a = tp_a) leg_way(a, tp_t) {
        thread(w + 0.05 * [cos(tp_bend(tp_t)), -sin(tp_bend(tp_t))], p - (tp_post_d / 2 + 0.1) * n);
        thread([tp_guide[0] + tp_post_d / 2 + tp_cord_d / 2 + 0.05, tp_guide[1]], [tp_cord_at, tp_arm]);
        thread([tp_cord_at, tp_arm], [tp_off, tp_near(tp_t) + 2]);
    }
}
module at_tripod_rest() { translate([0, 0, tp_rest_z]) rotate_extrude($fn = fn_big) translate([tube_od / 2 + tp_rest / 2, 0]) circle(d = tp_rest, $fn = fn_small); }
