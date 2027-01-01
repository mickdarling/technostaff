// Upper sleeve of the modular grip: the half under the thumb, with its bay, and the half in front, with the pod for the
// controller. Two hooks hang between them, and bear on the sleeve's lower rim. docs/MODULAR_GRIP.md
include <grip_lib.scad>

module gr_upper_body() {
    difference() {
        union() {
            gr_tube(0, gr_top);
            gr_sides() { gr_cheek(gr_hook[0], gr_cheek[2], gr_cheek[1]); gr_cheek(gr_top - 12, gr_top, 10); }
        }
        // Room for the hooks, and for their necks between the blocks.
        gr_sides() rotate(90) gr_seg(gr_in - 1, 60, gr_hook[2] + 0.6, -1, gr_hook[0]);
        gr_sides() translate([-gr_hook_neck[0] / 2 - 0.3, gr_floor, 0])
            cube([gr_hook_neck[0] + 0.6, 20, gr_hook[0] + gr_hook_neck[1] + 0.5]);
        // The lower sleeve's lip turns in here.
        translate([0, 0, -1]) cylinder(h = 2.4, r = gr_floor + 0.1, $fn = fn_big);
        for (z = gr_clamp_z) gr_sides() gr_clamp(gr_clamp_y, z, 8);
    }
}

module grip_thumb_half() {
    difference() {
        union() {
            difference() {
                intersection() { gr_upper_body(); gr_half(false); }
                gr_in_thumb_bay() gr_seg(gr_floor, 60, gr_bay_a + 0.4, -gr_fit, gr_bay + gr_fit);
            }
            gr_in_thumb_bay() gr_bay_rim();
            gr_in_thumb_bay() gr_radial(gr_screw_z, gr_in + 0.2, gr_pillar[0], gr_pillar[1] - gr_in - 0.2);
        }
        gr_in_thumb_bay() gr_bay_room();
        // The flat cables' duct goes on behind the hooks, and one climbs beside the bay and crosses to its pads.
        gr_sides() translate([0, 0, 2]) sector(gr_in - 1, gr_floor, 7.4, 91, 137);
        rotate(180 + gr_duct_a) gr_seg(gr_in - 1, gr_floor, 4, 2, gr_bay_z + 47.5);
        rotate(180 + gr_duct_a / 2) gr_seg(gr_in - 1, gr_in + 0.5, gr_duct_a / 2, gr_bay_z + 40.5, gr_bay_z + 47.5);
        translate([0, 0, -1]) cylinder(h = 2.4, r = gr_floor + 0.1, $fn = fn_big);
    }
}

// The pod is a smooth bulge: round behind, flat in front.
module gr_pod_outline(grow) {
    hull() {
        circle(r = gr_out + grow, $fn = fn_big);
        for (s = [-1, 1]) translate([gr_pod - 4 + grow, s * 9]) circle(r = 4, $fn = fn_hole);
    }
}
module grip_pod_half() {
    difference() {
        union() {
            intersection() { gr_upper_body(); gr_half(true); }
            intersection() {
                difference() {
                    translate([0, 0, 0]) linear_extrude(gr_top) gr_pod_outline(0);
                    translate([0, 0, -1]) cylinder(h = gr_top + 2, r = gr_in, $fn = fn_big);
                }
                translate([14, -40, -1]) cube([40, 80, gr_top + 2]);
            }
        }
        // Controller and plug, and the one hole in the shaft behind them.
        translate([gr_in - 3, -12, 12]) cube([gr_pod - 2 - gr_in + 3, 24, 50]);
        // The duct for the flat cable runs round to both sides, and the cable comes down into it from the pod.
        gr_seg(gr_in - 1, gr_floor, 100, 2, 9.4);
        gr_seg(gr_in - 1, gr_floor, 20, 2, 13);
        translate([0, 0, -1]) cylinder(h = 2.4, r = gr_floor + 0.1, $fn = fn_big);
    }
}

// A half-round shelf for the side of the hand. Two alike, one on each side.
module grip_hook() {
    difference() {
        union() {
            intersection() {
                rotate_extrude($fn = fn_big)
                    polygon([[gr_floor + 0.1, 0.1], [gr_out + 0.6, 0.1], [gr_out + 1.8, 0], [gr_hook[1] - 4, 0], [gr_hook[1] - 1.2, 1.2],
                             [gr_hook[1], 4], [gr_hook[1], 6], [gr_hook[1] - 1.5, 8.5], [gr_hook[1] - 5, gr_hook[0] - 0.1], [gr_floor + 0.1, gr_hook[0] - 0.1]]);
                linear_extrude(gr_hook[0]) hull() {
                    for (s = [-1, 1]) {
                        rotate(90 + s * (gr_hook[2] - 8)) translate([gr_hook[1] - 7, 0]) circle(r = 7, $fn = fn_hole);
                        rotate(90 + s * (gr_hook[2] - 2)) translate([gr_floor + 2.2, 0]) circle(r = 0.9, $fn = fn_small);
                        translate([s * 8, gr_floor - 4]) circle(r = 1, $fn = fn_small);
                    }
                }
            }
            intersection() {
                translate([-gr_hook_neck[0] / 2, gr_floor + 0.2, gr_hook[0] - 2]) cube([gr_hook_neck[0], 20, gr_hook_neck[1] + 2]);
                cylinder(h = 60, r = gr_cheek[0], $fn = fn_big);
            }
        }
        translate([-10, gr_clamp_y, gr_clamp_z[0]]) rotate([0, 90, 0]) hole(3.4, 20);
        translate([-gr_slot[0] / 2, gr_slot[2] - gr_slot[1] / 2, -1]) cube([gr_slot[0], gr_slot[1], 20]);
    }
}

grip_thumb_half();
grip_pod_half();
gr_sides() grip_hook();
