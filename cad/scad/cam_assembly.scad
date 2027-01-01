// The cam crown's own items, each in its place on the staff. What it shares with the flashlight crown is in
// axial_assembly.scad and with the open crown in assembly.scad. cad/cam_crown.py uses these modules for its checks and
// drawings. ``el`` is where the steered mirror sends the beam: below level at a wall or the floor, 40 to 64 up at
// the ring, and ax_park to stand beside the beam.
include <lib.scad>
use <bought.scad>
use <axial_assembly.scad>
use <cam_deck.scad>
use <cam_plate.scad>
use <cam_yoke.scad>
use <cam_cradle.scad>
use <cam_tray.scad>
use <cam_hub.scad>
use <cam_ring.scad>

el = 0;
pan = 0;
axis_z = tilt_z - ax_drop;

function back(el) = cam_back((el - 90) / 2);

// ---- turns with the tilt motor ----
module at_cam_cradle(el = el) { on_axial(el) cam_cradle(); }
module at_cam_rails(el = el) {
    on_axial(el) for (s = [-1, 1]) translate([cc_rail_x - cc_rail[0] / 2, s > 0 ? oc_cheek_y1 - cc_cheek_t - cc_rail[1] : cc_cheek_t - oc_cheek_y1,
                                              cc_rail_z - cc_rail[2]]) cube([cc_rail[0], cc_rail[1], cc_rail[2]]);
}

// ---- and slides as well ----
module sliding(el) { on_axial(el) translate([0, 0, -back(el)]) children(); }
module at_cam_tray(el = el) { sliding(el) cam_tray(); }
module at_cam_mirror(el = el) {
    sliding(el) translate([ax_shift, 0, -mirror_t]) linear_extrude(mirror_t) cut_plate(ax_glass, cc_wide, oc_corner);
}
module at_cam_blocks(el = el) { sliding(el) for (s = [-1, 1]) block(s); }
module block(s) {
    low = cc_wall[1];
    high = oc_cheek_y1 - cc_cheek_t - 0.5;
    groove = oc_cheek_y1 - cc_cheek_t - cc_rail[1] - 0.1;
    translate([cc_rail_x, 0, cc_block_z - cc_slide[1]]) linear_extrude(cc_slide[1]) difference() {
        translate([-cc_slide[0] / 2, s > 0 ? low : -high]) square([cc_slide[0], high - low]);
        translate([-cc_rail[0] / 2 - 0.1, s > 0 ? groove : -groove - 9]) square([cc_rail[0] + 0.2, 9]);
    }
}
// The post with its roller, on the bearing side.
module at_cam_roller(el = el) {
    sliding(el) translate([0, 0, -cc_follow]) rotate([-90, 0, 0]) {
        translate([0, 0, cc_wall[0] - 2]) cylinder(h = oc_cheek_y1 + 2.6 - cc_wall[0] + 2, d = 2.95, $fn = fn_hole);
        translate([0, 0, oc_cheek_y1 + 2.7]) cylinder(h = cc_roller[2], d = cc_roller[1], $fn = fn_hole);
    }
}

// ---- turns with the yoke ----
module at_cam_yoke() { translate([0, 0, axis_z]) cam_yoke(); }
module at_cam_plate() { translate([0, -oc_cheek_y1 - 2.5, axis_z]) cam_plate(); }

// ---- stands still ----
module at_cam_pan_motor() { rotate(cc_motor_a) at_axial_pan_motor(); }
module at_cam_wheel() { rotate(cc_motor_a) at_axial_wheel(); }
module at_cam_deck() { translate([0, 0, oc_deck_z]) cam_deck(); }
module at_cam_hub() { translate([0, 0, tilt_z + oc_floor]) cam_hub(); }
module at_cam_ring() { translate([0, 0, tilt_z + oc_floor]) cam_ring(); }
module at_cam_panes() { translate([0, 0, tilt_z + oc_floor]) cam_panes(); }

rotate(pan) {
    color("#3a3d42") { at_cam_yoke(); at_cam_tray(); }
    color("#c9ccd0") { at_cam_plate(); at_cam_cradle(); }
    color("#dfe9f2") at_cam_mirror();
    color("#7a7d82") { at_cam_rails(); at_cam_blocks(); at_cam_roller(); at_axial_pin(); at_axial_bearing(); at_axial_tilt_motor(); }
}
color("#c9ccd0") { at_cam_hub(); at_cam_deck(); }
color("#3a3d42") at_cam_ring();
color("#dfe9f2") at_cam_panes();
color("#7a7d82") { at_cam_pan_motor(); at_cam_wheel(); at_axial_rollers(); }
color("#2f6b45") { at_axial_board(); at_axial_camera(); at_axial_tof(); }
