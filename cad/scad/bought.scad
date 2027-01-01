// Stand-ins for bought components, for the assembly and the clash check.
// Outer sizes follow the makers' drawings; details are left out.
include <lib.scad>

// Ultimems HD309U2. Origin at the scanner, exit end up, label toward +x.
module projector_module() {
    translate([-mod_pivot_base, -mod_pivot_side, mod_pivot_end - mod_len]) cube([mod_thk, mod_wid, mod_len]);
}

// Video board of the HD309D1-H1 kit, on 5 mm spacers behind the cradle.
module video_board() {
    translate([-9, 0, 0]) cube([1.2, 31, 38]);
    translate([-15.1, 23, 3]) cube([6.2, 11, 30]);
}

module mirror_glass() {
    translate([mirror_shift - mirror_size / 2, -mirror_size / 2, -mirror_t]) cube([mirror_size, mirror_size, mirror_t]);
}

// The open crown's mirror, its four corners cut off.
module crown_glass() {
    translate([oc_shift, 0, -mirror_t]) linear_extrude(mirror_t) cut_plate(oc_mirror[0], oc_mirror[1], oc_corner);
}

module filter_glass() {
    translate([0, 0, -filter_t / 2]) cylinder(h = filter_t, d = filter_d, $fn = fn_hole);
}

module window_glass() {
    translate([0, -glass_w / 2, 0]) cube([glass_t, glass_w, head_h - roof_t - base_t - 1]);
}

// iPower GM3506. Rotor face at z = 0, body below.
module gimbal_motor(h) {
    translate([0, 0, -h]) difference() {
        cylinder(h = h, d = motor_d, $fn = fn_hole);
        translate([0, 0, -1]) hole(8.6, h + 2);
    }
}

module ball_bearing(size) {
    difference() {
        cylinder(h = size[2], d = size[1], $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = size[2] + 2, d = size[0], $fn = fn_big);
    }
}

// Board camera with an M12 lens. Front of the board at z = 0, lens along +z.
module board_camera(size, reach) {
    translate([-size / 2, -size / 2, -1.6]) cube([size, size, 1.6]);
    translate([-7, -7, -0.01]) cube([14, 14, reach - 9]);
    translate([0, 0, reach - 9.5]) cylinder(h = 9.5, d = 14, $fn = fn_hole);
}

// Pololu VL53L5CX carrier, lying on its side against the inside of the housing.
module tof_board() {
    translate([-2.5, -9, -6.5]) cube([2.5, 18, 13]);
}

module four_camera_board() {
    translate([-hub_board[2] / 2, -hub_board[0] / 2, 0]) cube([hub_board[2], hub_board[0], hub_board[1]]);
    translate([hub_board[2] / 2 - 0.01, -21, 4]) cube([5, 42, 57]);
}

module cell() {
    cylinder(h = cell_l, d = cell_d, $fn = fn_hole);
}

// Compute module on its carrier; back of the carrier at x = 0.
module processor() {
    translate([0, -20.5, 0]) cube([1.6, 41, 55]);
    translate([1.6, -18, 3]) cube([3.4, 36, 49]);
    translate([5, -20, 0]) cube([1.3, 40, 55]);
    translate([6.3, -7.5, 20]) cube([2.4, 15, 15]);
}

module accelerator() {
    translate([-1.6, -17.75, 0]) cube([1.6, 35.5, 86]);
    translate([-7.5, -11, 20]) cube([6, 22, 42]);
}

module relay() {
    cube(relay_size);
}

// ---- circuit boards of our own. They are not laid out yet: these are the spaces they may fill ----

// Interlock board without its relay. Origin at the board's back, on its centre line, at its lower edge.
module interlock_board() {
    side = relay_y + relay_size[1] + 0.3;     // free strip beside the relay
    above = relay_size[2] + 1.6;              // and free board above it
    translate([0, -ilk_board[0] / 2, 0]) cube([ilk_board[2], ilk_board[0], ilk_board[1]]);
    translate([ilk_board[2] - 0.01, side, 0]) cube([6, ilk_board[0] / 2 - side, ilk_board[1]]);
    translate([ilk_board[2] - 0.01, -ilk_board[0] / 2, above]) cube([6, ilk_board[0], ilk_board[1] - above]);
    // NUCLEO-G431KB on its sockets. It reaches past the top edge.
    translate([ilk_board[2] - 0.01, -9.25, above + 0.6]) cube([15, 18.5, 50.3]);
}

module protection_board() {
    translate([0, -bms_size[1] / 2, 0]) cube(bms_size);
}

module fuse_holder() {
    translate([0, -8, 0]) cube([10, 16, 40]);
}

// A 30 mm fan that blows toward -x. Its back is at x = 0. Sunon's drawing has holes in three of its corners.
module small_fan(size) {
    translate([-size[0], 0, 0]) {
        difference() {
            translate([0, -size[1] / 2, -size[2] / 2]) cube(size);
            translate([-1, 0, 0]) rotate([0, 90, 0]) cylinder(h = size[0] + 2, d = size[1] - 2, $fn = fn_hole);
            for (at = [[-12, 12], [12, 12], [-12, -12]]) translate([-1, at[0], at[1]]) rotate([0, 90, 0])
                hole(3.2, size[0] + 2);
        }
        translate([1, 0, 0]) rotate([0, 90, 0]) cylinder(h = size[0] - 2, d = 15, $fn = fn_hole);
        translate([0.5, -size[1] / 2 + 0.5, -1]) cube([1, size[1] - 1, 2]);
    }
}

// 5 V regulator, the camera cable's lower adapter and the fan, on the compute sled's beam side.
module supply_and_fan() {
    translate([0, -15.7, 103]) cube([11.5, 25.4, 25.4]);
    translate([0, -16, 136]) cube([8, 26, 26]);
    translate([0, -19, 165]) cube([10, 30, 30]);
}

// Upright board with its plugs on one side and a motor driver strapped to the other.
module interface_board(size, plugs, driver) {
    translate([0, -size[1] / 2, 0]) cube(size);
    translate([plugs > 0 ? size[0] - 0.01 : plugs + 0.01, -size[1] / 2 + 2.4, 1])
        cube([abs(plugs), size[1] - 4.8, size[2] - 2]);
    if (driver != 0) translate([driver > 0 ? size[0] - 0.01 : 0.01 - driver - esc_size[0] - 2, -esc_size[1] / 2, 1])
        cube([esc_size[0] + 1, esc_size[1], esc_size[2]]);
}

// The two plug-in ends where round cables become ribbons, in the camera ring.
module ribbon_couplers() {
    translate([12, -16, 0]) cube([12, 32, 40]);
}

module photodiodes() {
    for (x = [-diode_size[0] - 0.2, 0.2]) translate([x, 0, 0]) cube(diode_size);
}

module filter_eye() {
    translate([0, -eye_size[1] / 2, -eye_size[2] / 2]) cube(eye_size);
}

// The crown board, plugs upward.
module crown_board() {
    translate([-oc_board[0] / 2, -oc_board[1] / 2, 0]) cube(oc_board);
    translate([-oc_board[0] / 2 + 1, -oc_board[1] / 2 + 1, oc_board[2] - 0.01]) cube([oc_board[0] - 2, oc_board[1] - 2, 4.6]);
}

// Two motor drivers lying in the open crown's hub.
module crown_drives() {
    for (s = [-1, 1]) translate([s * 33 - esc_size[1] / 2, -esc_size[2] / 2, 0]) cube([esc_size[1], esc_size[2], esc_size[0] + 1]);
}

// Two reed switches side by side along x, ``pitch`` apart.
module reed_switches(pitch = 3.2) {
    for (s = [-1, 1]) translate([-reed_size[0] / 2, s * pitch / 2, 0]) rotate([0, 90, 0]) hole(reed_size[1], reed_size[0]);
}

// ---- wiring ----

// Tied bundle through a list of [x, y, z] points, round where a level plane cuts it.
module loom(way, d) {
    for (k = [0:len(way) - 2]) {
        a = way[k];
        b = way[k + 1];
        h = b[2] - a[2];
        multmatrix([[1, 0, (b[0] - a[0]) / h, a[0]], [0, 1, (b[1] - a[1]) / h, a[1]], [0, 0, 1, a[2]]])
            hole(d, h);
    }
}

// Charging and battery wires, laid flat behind the battery sleds.
module battery_wires(h) {
    translate([-20.5, -4, 0]) cube([3.4, 8, h]);
}

// 16 mm panel switches. Seat at z = 0, body below. The thread is drawn at its root.
module stop_button() {
    translate([0, 0, -30]) cylinder(h = 30.01, d = 14.9, $fn = fn_hole);
    cylinder(h = 5, d = 18, $fn = fn_hole);
    translate([0, 0, 4.99]) cylinder(h = 9, d1 = 26, d2 = 24, $fn = fn_hole);
}

module key_switch() {
    translate([0, 0, -30]) cylinder(h = 30.01, d = 14.9, $fn = fn_hole);
    cylinder(h = 3, d = 18, $fn = fn_hole);
}

// ---- ferrule and dock ----

// Rubber ring, 60 Shore A, glued under the ferrule.
// Copper heat pipe, closed ends rounded.
module heat_pipe() {
    translate([0, 0, 2]) cylinder(h = sp_pipe_len - 4, d = sp_pipe_d, $fn = fn_hole);
    for (z = [0, sp_pipe_len - 2]) translate([0, 0, z])
        cylinder(h = 2, d1 = z ? sp_pipe_d : 3, d2 = z ? 3 : sp_pipe_d, $fn = fn_hole);
}

module tip_ring() {
    difference() {
        cylinder(h = tip_t, d = tip_od, $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = tip_t + 2, d = tip_id, $fn = fn_big);
    }
}

module contact_board() {
    cylinder(h = contact_t, d = contact_d, $fn = fn_hole);
}

// Printed block with spring pins on a small board. It fills the base's hole; the pins stand up to the contacts,
// drawn as a docked staff presses them.
module dock_contacts() {
    cylinder(h = dock_t + dock_block, d = dock_hole - 1, $fn = fn_hole);
    for (x = [0, 5, 10]) translate([x, 0, dock_t]) cylinder(h = tip_t, d = 1.5, $fn = fn_small);
}

module dock_mat_ring() {
    difference() {
        cylinder(h = dock_mat, d = dock_od - 8, $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = dock_mat + 2, d = dock_od - 40, $fn = fn_big);
        translate([-dock_od, -4, -1]) cube([dock_od, 8, dock_mat + 2]);
    }
}
