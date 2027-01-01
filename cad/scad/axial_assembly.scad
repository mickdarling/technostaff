// The flashlight crown's own items, each in its place on the staff. Everything it shares with the open crown is in
// assembly.scad. cad/axial_crown.py uses these modules for its checks and pictures.
//
// el is the beam's elevation; ax_park stands the mirror beside the beam. pan turns the ring and the mirror.
include <lib.scad>
use <bought.scad>
use <axial_yoke.scad>
use <axial_tray.scad>
use <axial_hub.scad>
use <axial_deck.scad>
use <axial_wheel.scad>
use <index_base.scad>
use <index_ring.scad>
use <index_cap.scad>
use <switch_saddle.scad>

el = 0;
pan = 0;
axis_z = tilt_z - ax_drop;

module on_axial(el) {
    beta = (el - 90) / 2;
    translate([0, 0, axis_z]) rotate([0, 90 - beta, 0]) rotate(180) children();
}

// ---- turns ----
module at_axial_yoke() { translate([0, 0, axis_z]) axial_yoke(); }
module at_axial_tray(el = el) { on_axial(el) axial_tray(); }
module at_axial_mirror(el = el) {
    on_axial(el) translate([ax_shift, 0, -ax_back - mirror_t]) linear_extrude(mirror_t)
        cut_plate(ax_glass, oc_mirror[1], oc_corner);
}
module at_axial_pin() { translate([0, -oc_cheek_y1, axis_z]) rotate([90, 0, 0]) pin_blank(); }
module at_axial_bearing() { translate([0, -oc_cheek_y1 - 2.7, axis_z]) rotate([90, 0, 0]) ball_bearing([8, 16, 5]); }
module at_axial_tilt_motor() { translate([0, oc_cheek_y1, axis_z]) rotate([90, 0, 0]) gimbal_motor(motor_h); }

// The crown's trunnion pin, without its bores.
module pin_blank() {
    rotate_extrude($fn = fn_hole) polygon([
        [0, -3], [3.7, -3], [4, -2.7], [4, 0], [6, 0], [6, 2.7], [4, 2.7], [4, 8.9], [3.7, 9.2], [0, 9.2]]);
}

// ---- stands still ----
module at_axial_hub() { translate([0, 0, tilt_z + oc_floor]) axial_hub(); }
module at_axial_deck() { translate([0, 0, oc_deck_z]) axial_deck(); }
module at_axial_pan_motor() {
    translate([ax_motor_x, 0, tilt_z + ax_motor_z]) rotate([180, 0, 0]) gimbal_motor(motor_h_enc);
}
module at_axial_wheel() { translate([ax_motor_x, 0, tilt_z + ax_wheel_z[0]]) axial_wheel(); }
module at_axial_rollers() {
    for (a = ax_roller_a) rotate(a) translate([ax_roller_r, 0, tilt_z + ax_v_z - ax_roller[2] / 2]) v_roller();
}
module v_roller() {
    deep = (ax_roller[1] - ax_roller_d) / 2;
    rotate_extrude($fn = fn_hole) polygon([
        [ax_roller[0] / 2, 0], [ax_roller[1] / 2, 0], [ax_roller[1] / 2, ax_roller[2] / 2 - deep],
        [ax_roller_d / 2, ax_roller[2] / 2], [ax_roller[1] / 2, ax_roller[2] / 2 + deep],
        [ax_roller[1] / 2, ax_roller[2]], [ax_roller[0] / 2, ax_roller[2]]]);
}
module at_axial_board() {
    translate([ax_board_x, -ax_board[1] / 2, tilt_z + oc_floor + oc_floor_t + oc_boss]) cube(ax_board);
}
module at_axial_camera() {
    translate([ax_cam[0], ax_cam[1], oc_deck_z + oc_deck_t + 6]) board_camera(25, 19);
}
module at_axial_tof() { translate([ax_tof[0] - 6.5, ax_tof[1] - 9, oc_deck_z + oc_deck_t + 2]) cube([13, 18, 2.5]); }
// The flat cable where it takes most room: along the whole of the skirt.
module at_axial_cable() {
    translate([0, 0, tilt_z + ax_ring_z + 1.5]) sector(ax_skirt[0] - 0.5, ax_skirt[0] - 0.05, 5.5, -20, 325);
}

// ---- the puck. The crown then stands ix_h higher ----
module at_index_base() { translate([0, 0, pan_z]) index_base(); }
module at_index_ring() { translate([0, 0, pan_z]) index_ring(); }
module at_index_cap() { translate([0, 0, pan_z + ix_h - ix_lip_t]) index_cap(); }

// ---- the grip switch, on the beam's side of the shaft, under a finger of the front hand ----
module on_front(z, r) { translate([r, 0, z]) rotate([0, 90, 0]) children(); }
module at_aim_saddle() { on_front(ax_trigger_z, sqrt(pow(tube_od / 2, 2) - pow(saddle_od / 2, 2))) switch_saddle(); }
module at_aim_trigger() {
    on_front(ax_trigger_z, tube_od / 2 + saddle_min) {
        translate([0, 0, -30]) cylinder(h = 30.01, d = 14.9, $fn = fn_hole);
        cylinder(h = 4, d = 18, $fn = fn_hole);
        translate([0, 0, 3.99]) cylinder(h = 5, d = 12, $fn = fn_hole);
    }
}

rotate(pan) {
    color("#3a3d42") { at_axial_yoke(); at_axial_tray(); }
    color("#dfe9f2") at_axial_mirror();
    color("#7a7d82") { at_axial_pin(); at_axial_bearing(); at_axial_tilt_motor(); }
}
color("#c9ccd0") { at_axial_hub(); at_axial_deck(); }
color("#7a7d82") { at_axial_pan_motor(); at_axial_wheel(); at_axial_rollers(); }
color("#2f6b45") { at_axial_board(); at_axial_camera(); at_axial_tof(); }
