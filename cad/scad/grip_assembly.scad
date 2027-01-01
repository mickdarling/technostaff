// What goes into the modular grip and is bought: envelopes for the checks and the pictures of cad/modular_grip.py.
// at_* modules are in a module's own axes, and on_* modules in the sleeves'.
include <grip_lib.scad>
use <grip_modules.scad>

module gr_board_at(z0, z1, w = gr_board[2]) { translate([gr_board[0], -w / 2, z0]) cube([gr_board[1], w, z1 - z0]); }
module gr_switch_at(x, y, z) { translate([x, y - gr_switch[0] / 2, z - gr_switch[1] / 2]) cube([gr_switch[2], gr_switch[0], gr_switch[1]]); }
// Six spring pins under the board, pressed as far as the gold pads let them.
module gr_pins() {
    for (y = [-2.5, 0, 2.5]) for (z = [-1.5, 1.5])
        translate([gr_in + 0.3, y, (gr_contacts[1] + gr_contacts[2]) / 2 + z]) rotate([0, 90, 0]) cylinder(h = gr_board[0] - gr_in - 0.3, d = 1.5, $fn = fn_small);
}

// ---- thumbstick: Adafruit 5628, measure it ----
module at_grip_stick_board() { gr_board_at(3, 51.5); gr_pins(); }
module at_grip_stick_body() {
    x = gr_board[0] + gr_board[1];
    translate([x, -gr_stick[0] / 2, gr_stick_z - gr_stick[0] / 2]) cube([gr_stick[1], gr_stick[0], gr_stick[0]]);
    translate([x, 0, gr_stick_z]) rotate([0, 90, 0]) cylinder(h = gr_stick[3] - x - 1, d = 6, $fn = fn_hole);
    translate([gr_stick[3] - 4, 0, gr_stick_z]) rotate([0, 90, 0]) {
        cylinder(h = 2.5, d = gr_stick[2], $fn = fn_hole);
        translate([0, 0, 2.5]) cylinder(h = 1.5, d1 = gr_stick[2], d2 = gr_stick[2] - 3, $fn = fn_hole);
    }
}
module at_grip_keys() { for (s = [-1, 1]) rotate(s * gr_key[0]) grip_key(); }
module at_grip_key_switches() { for (s = [-1, 1]) rotate(s * gr_key[0]) gr_switch_at(gr_shelf[1] + 0.35, 0, gr_stick_z); }

// ---- mouse ----
module at_grip_mouse_board() {
    difference() {
        gr_board_at(3, 51.5, gr_board[3]);
        translate([0, -gr_wheel[0] / 2 - 0.8, gr_wheel_z - gr_wheel[1] / 2 - 0.6]) cube([40, gr_wheel[0] + 1.6, gr_wheel[1] + 1.2]);
    }
    gr_pins();
}
module at_grip_mouse_switches() {
    for (z = gr_bar_z) for (s = [-1, 1]) gr_switch_at(gr_board[0] + gr_board[1], s * gr_bar_switch, z + gr_bar[0] / 2);
}
module at_grip_bars() { for (z = gr_bar_z) translate([0, 0, z]) grip_bar(); }
module at_grip_wheel() { translate([gr_wheel[2], 0, gr_wheel_z - gr_wheel[1] / 2 + 0.2]) grip_wheel(); }
module at_grip_axle() { translate([gr_wheel[2], 0, gr_wheel_z - gr_hump[2] + 1]) cylinder(h = 2 * gr_hump[2] - 2, d = 1.9, $fn = fn_small); }

// ---- touch surface: a flexible circuit under a skin of 0.3 ----
module at_grip_pad_board() { gr_board_at(3, 51.5); gr_pins(); }
module at_grip_film() { gr_seg(gr_skin - 0.6, gr_skin, gr_pad[0] - 0.3, gr_pad[1] + 0.2, gr_pad[2] - 0.2); }

// ---- screen: Waveshare ESP32-S3-Touch-LCD-1.28, measure it ----
module at_grip_screen_board() { gr_board_at(41, 51.5); gr_pins(); }
module on_seat(roll) { translate([gr_seat[0], 0, gr_seat_z]) rotate([180 + roll, 0, 0]) rotate([0, 90, 0]) children(); }
module at_grip_dial(roll = gr_roll) { on_seat(roll) grip_dial(); }
module at_grip_display(roll = gr_roll) {
    on_seat(roll) translate([0, 0, gr_seat[1] * sin(gr_wedge)]) rotate([0, gr_wedge, 0]) translate([0, 0, gr_dial - gr_disc[1] + 0.1])
        cylinder(h = gr_disc[1] - 0.1, d = gr_disc[0], $fn = fn_big);
}
module at_grip_glass(roll = gr_roll) {
    on_seat(roll) translate([0, 0, gr_seat[1] * sin(gr_wedge)]) rotate([0, gr_wedge, 0]) translate([0, 0, gr_dial - 0.05])
        cylinder(h = 0.15, r = gr_glass, $fn = fn_big);
}

// ---- sleeves ----
module on_grip_controller() {
    translate([gr_in + 0.5, -11, 13]) cube([1, 22, 48]);                    // its board, with the switch for the 5 V
    translate([gr_in + 1.5, -9, 36]) cube([4.5, 18, 23.5]);                 // Waveshare RP2350-Zero
}
module on_grip_liner_upper() { translate([0, 0, 0]) gr_lining(0, gr_top); }
module on_grip_liner_lower() { gr_lining(gr_low, -0.4); }
module gr_lining(z0, z1) { translate([0, 0, z0]) difference() { cylinder(h = z1 - z0, d = tube_od + 0.9, $fn = fn_big); translate([0, 0, -1]) cylinder(h = z1 - z0 + 2, d = tube_od, $fn = fn_big); } }
