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
    cube([16, 25, 53.3]);
}

// 16 mm panel switches. Seat at z = 0, body below.
module stop_button() {
    translate([0, 0, -28]) cylinder(h = 28.01, d = 15.8, $fn = fn_hole);
    cylinder(h = 5, d = 18, $fn = fn_hole);
    translate([0, 0, 4.99]) cylinder(h = 9, d1 = 26, d2 = 24, $fn = fn_hole);
}

module key_switch() {
    translate([0, 0, -28]) cylinder(h = 28.01, d = 15.8, $fn = fn_hole);
    cylinder(h = 3, d = 18, $fn = fn_hole);
}
