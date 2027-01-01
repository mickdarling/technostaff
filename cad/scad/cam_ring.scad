// Cam ring: the crown's top ring, with four mirrors on its underside.
//
// Light that the steered mirror sends up steeply comes down again from here, outside the fins, onto the floor at the staff's
// foot. The mirrors stand in front, behind and on both sides, and lean: their outer edge is lower. Two of
// them meet over each fin. A sleeve fits round the hub and is screwed to it. z = 0 is the hub's underside,
// oc_floor above tilt_z. Print it upside down, or mill it from a plate of aluminium.
include <lib.scad>

inner_z = cc_ring_z - oc_floor;         // the glass's inner edge, underside
fall = tan(cc_ring_lean);

// From above: one mirror with ``more`` all round, out along x.
module pane(more) {
    r0 = cc_ring_in - more;
    r1 = cc_ring_out + more;
    g = cc_ring_gap / 2 - more;
    intersection() {
        polygon([[r0, g - r0], [r1, g - r1], [r1, r1 - g], [r0, r0 - g]]);
        circle(r = cc_ring_cut + more, $fn = 4 * fn_big);
    }
}

// Room for the pan motor's bulge in the hub.
module notch() {
    rotate(cc_motor_a) translate([ax_motor_x, 0, -20]) cylinder(h = 60, r = motor_d / 2 + 0.4 + ax_bulge + 1, $fn = fn_big);
}

// What lies between two planes along the mirrors' slope: ``from`` and ``to`` mm above the silvered face.
module layer(from, to) {
    multmatrix([[1, 0, 0, 0], [0, 1, 0, 0], [-fall, 0, 1, inner_z + cc_ring_in * fall + from / cos(cc_ring_lean)], [0, 0, 0, 1]])
        linear_extrude((to - from) / cos(cc_ring_lean)) children();
}

module quarter() {
    difference() {
        layer(0, cc_ring_glass + 0.2 + cc_ring_back) intersection() {
            difference() {
                circle(r = cc_ring_cut + cc_ring_rim, $fn = 4 * fn_big);
                circle(r = cc_collar[0], $fn = 4 * fn_big);
            }
            polygon([[0, 0], [cc_ring_out + cc_ring_rim, -cc_ring_out - cc_ring_rim], [cc_ring_out + cc_ring_rim, cc_ring_out + cc_ring_rim]]);
        }
        layer(-1, cc_ring_glass + 0.2) pane(0.2);
        // Lighten it behind the glass.
        for (s = [-1, 1]) layer(1, 9) translate([cc_ring_in + 10, s * 26]) hull() for (t = [-12, 12]) translate([0, t]) circle(d = 12, $fn = fn_hole);
    }
}

module cam_ring() {
    difference() {
        union() {
            for (k = [0:3]) rotate(90 * k) quarter();
            difference() {
                translate([0, 0, 1.6]) cylinder(h = 13.4, r = cc_collar[1], $fn = 4 * fn_big);
                cylinder(h = 20, r = cc_collar[0], $fn = 4 * fn_big);
            }
        }
        for (a = cc_collar_screws) rotate(a) translate([cc_collar[0] - 2, 0, 10]) rotate([0, 90, 0]) hole(2.7, 8);
        notch();
    }
}

// The four pieces of glass, 2 mm thick, silvered on the face that looks down.
module cam_panes() {
    difference() {
        for (k = [0:3]) rotate(90 * k) layer(0, cc_ring_glass) pane(0);
        notch();
    }
}

cam_ring();
