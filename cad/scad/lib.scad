// Small shapes used by more than one part.
include <params.scad>

// Cylinder with 45 degree edge breaks.
module bar(h, r, low = 0, top = 0) {
    rotate_extrude($fn = fn_big)
        polygon([[0, 0], [r - low, 0], [r, low], [r, h - top], [r - top, h], [0, h]]);
}

// Hole along z.
module hole(d, h, center = false) {
    cylinder(h = h, d = d, center = center, $fn = d > 7 ? fn_hole : fn_small);
}

// Countersunk screw hole. The head is flush at z = 0 and the screw points down.
module countersunk(d, head, depth) {
    translate([0, 0, -depth]) hole(d, depth + 1);
    translate([0, 0, -(head - d) / 2]) cylinder(h = (head - d) / 2, d1 = d, d2 = head, $fn = fn_small);
    hole(head, 10);
}

// Round-ended slot running along x, cut through h.
module slot(from, to, w, h) {
    linear_extrude(h) hull() {
        translate([from, 0]) circle(d = w, $fn = fn_small);
        translate([to, 0]) circle(d = w, $fn = fn_small);
    }
}

// Plate outline with its four corners cut at 45 degrees, centred.
module cut_plate(l, w, c) {
    polygon([[l / 2, c - w / 2], [l / 2, w / 2 - c], [l / 2 - c, w / 2], [c - l / 2, w / 2],
             [-l / 2, w / 2 - c], [-l / 2, c - w / 2], [c - l / 2, -w / 2], [l / 2 - c, -w / 2]]);
}

// Ring sector.
module sector(r0, r1, h, a0, a1) {
    rotate(a0) rotate_extrude(angle = a1 - a0, $fn = fn_big) translate([r0, 0]) square([r1 - r0, h]);
}

// Block on the inside of a round wall, sloped at 45 degrees so it prints without
// support when the slope faces the bed. Flat face at z = 0, slope upward.
module wall_block(r0, r1, w, h) {
    translate([0, w / 2, 0]) rotate([90, 0, 0])
        linear_extrude(w) polygon([[r0, 0], [r1, 0], [r1, h + r1 - r0], [r0, h]]);
}

// Bolt slots for a motor face whose bolt circle has to be measured first.
module motor_slots(w, h, angles) {
    for (a = angles) rotate(a) slot(motor_bolt_r0, motor_bolt_r1, w, h);
}

// Outline of everything that slides in the tube.
module bore_section(r = sled_r) {
    circle(r = r, $fn = fn_big);
}

// Cable notch with a pair of zip-tie holes beside it: the strain relief on every sled.
module cable_anchor(h) {
    hole(9, h);
    for (s = [-1, 1]) translate([0, s * 7.5, 0]) translate([0, 0, h / 2]) cube([4.2, 1.8, h], center = true);
}

// The light of a mirror that is out of the way: the raster's pyramid from the scanner up to ``top``, a gap wider on
// every side. z = 0 is tilt_z.
module raster_beam(top, gap) {
    rise = top + pivot_drop;
    a = tan(ax_high / 2) * rise;
    b = tan(ax_wide / 2) * rise;
    intersection() {
        rotate([90, 0, 0]) linear_extrude(400, center = true)
            polygon([[-gap, -pivot_drop], [gap, -pivot_drop], [a + gap, top], [-a - gap, top]]);
        rotate([90, 0, 90]) linear_extrude(400, center = true)
            polygon([[-gap, -pivot_drop], [gap, -pivot_drop], [b + gap, top], [-b - gap, top]]);
    }
}

// How far the cam crown's mirror is behind its axis when it faces ``n`` degrees above level, from the slopes in cc_cam. As in
// sim/cam_crown.py.
function cam_part(n, i) = let (a = cc_cam[i], b = cc_cam[i + 1], from = min(max(n, a[0]), b[0]))
    0.5 * (a[1] + (b[1] - a[1]) * (from - a[0]) / (b[0] - a[0]) + b[1]) * (b[0] - from);
function cam_sum(n, i) = i < 0 ? 0 : cam_part(n, i) + cam_sum(n, i - 1);
function cam_back(n) = cc_parked - cam_sum(n, len(cc_cam) - 2);
