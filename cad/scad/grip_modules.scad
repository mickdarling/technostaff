// The modules that go into the two bays of the modular grip, and their buttons, in a module's own axes: x out of the bay,
// z from the tongue to the screw. docs/MODULAR_GRIP.md
include <grip_lib.scad>

// ---- for the thumb ----
module grip_stick() {
    gr_sides() gr_shelf_arm();
    difference() {
        gr_shell(gr_thumb_skin);
        gr_radial(gr_stick_z, gr_board[0], gr_stick[2] + 3.4, 20);        // the cap leans as far as its stop
        translate([gr_board[0], -gr_stick[0] / 2 - 0.3, gr_stick_z - gr_stick[0] / 2 - 0.3]) cube([gr_stick[1] + 1.1, gr_stick[0] + 0.6, gr_stick[0] + 0.6]);
        for (s = [-1, 1]) rotate(s * gr_key[0]) gr_seg(gr_board[0], 40, gr_key[1], gr_stick_z - gr_key[2], gr_stick_z + gr_key[2]);
    }
}
// It carries a button's switch, and grows from the module's long side.
module gr_shelf_arm() { translate([0, 0, gr_stick_z - 5]) sector(gr_shelf[0], gr_shelf[1], 10, gr_key[0] - 5, gr_bay_a - 2); }
module grip_key() {
    d = 0.35 / gr_thumb_skin * 57.3;
    difference() {
        union() {
            gr_seg(gr_thumb_skin - 2.2, gr_thumb_skin + gr_proud, gr_key[1] - d, gr_stick_z - gr_key[2] + 0.3, gr_stick_z + gr_key[2] - 0.3);
            gr_seg(gr_thumb_skin - gr_wall - 1, gr_thumb_skin - gr_wall - 0.1, gr_key[1] + 1.2, gr_stick_z - gr_key[2] - 0.8, gr_stick_z + gr_key[2] + 0.8);
        }
        gr_radial(gr_stick_z, gr_thumb_skin + 0.1, 5, 5);                 // a hollow, so that it is not the stick's rim
    }
}

// ---- for the fingers ----
module grip_mouse() {
    difference() {
        union() {
            gr_shell(gr_skin);
            // The hump over the wheel's axle, with slopes to both sides.
            intersection() {
                translate([0, 0, gr_wheel_z - gr_hump[2]]) linear_extrude(2 * gr_hump[2]) hull() {
                    circle(r = gr_skin - 0.5, $fn = fn_big);
                    for (s = [-1, 1]) translate([gr_hump[0] - 3, s * 4.5]) circle(r = 3, $fn = fn_hole);
                }
                difference() {
                    gr_seg(gr_board[0], 60, 24, 0, gr_bay);
                    translate([0, -20, 0]) cube([gr_board[0] + gr_board[1] + 0.3, 40, gr_bay]);   // over the board
                }
            }
        }
        for (z = gr_bar_z) gr_seg(gr_board[0], 60, gr_bar[1], z, z + gr_bar[0]);
        // Wheel well, open to the floor, and the axle's two holes.
        translate([gr_board[0] - 2, -gr_wheel[0] / 2 - 0.6, gr_wheel_z - gr_wheel[1] / 2 - 0.4]) cube([20, gr_wheel[0] + 1.2, gr_wheel[1] + 0.8]);
        // The axle goes in from the lower button's window, before that button.
        translate([gr_wheel[2], 0, gr_wheel_z - gr_hump[2] + 0.8]) hole(2.1, 2 * gr_hump[2]);
    }
}
// A curved bar that works wherever along it the finger lies: two switches, side by side. Two alike.
module grip_bar() {
    d = 0.35 / gr_skin * 57.3;
    difference() {
        union() {
            gr_seg(gr_skin - 2.4, gr_skin + gr_proud, gr_bar[1] - d, 0.35, gr_bar[0] - 0.35);
            gr_seg(gr_skin - gr_wall - 1, gr_skin - gr_wall - 0.1, gr_bar[1] + 1.4, -0.7, gr_bar[0] + 0.7);
        }
        translate([gr_board[0] - 5, -gr_bar_switch - 2.6, -5]) cube([gr_board[1] + gr_switch[2] + 5.1, 2 * gr_bar_switch + 5.2, 40]);   // flat where the switches are
        // A shallow groove all along, in which the finger finds its place.
        rotate(-gr_bar[1]) rotate_extrude(angle = 2 * gr_bar[1], $fn = fn_big)
            translate([gr_skin + gr_proud + 15.6, gr_bar[0] / 2]) circle(r = 16, $fn = fn_big);
    }
}
module grip_wheel() {
    difference() {
        cylinder(h = gr_wheel[1] - 0.4, d = gr_wheel[0], $fn = fn_hole);
        translate([0, 0, -1]) hole(2, 20);
        translate([0, 0, gr_wheel[1] - 3.4]) hole(6.1, 10);                                  // ring magnet, 6 x 2.5
        for (a = [0 : 30 : 330]) rotate(a) translate([gr_wheel[0] / 2 + 0.5, 0, -1]) hole(1.7, 20);   // twelve clicks
    }
}
// Touch surface for either bay. Its film lies in a shallow recess.
module grip_pad() {
    difference() {
        gr_shell(gr_skin);
        gr_seg(gr_skin - 0.65, 60, gr_pad[0], gr_pad[1], gr_pad[2]);
        translate([gr_board[0], -6, gr_pad[1] + 4]) cube([20, 12, 1.2]);         // the flexible circuit's tail goes in here
    }
}
module grip_cover() { gr_shell(gr_skin); }

// ---- the screen: a seat in the thumb's bay, and a round housing that leans ----
module grip_screen() {
    b = gr_bayonet;
    difference() {
        union() {
            gr_shell(gr_skin);
            translate([gr_seat[0] - b[3], 0, gr_seat_z]) rotate([0, 90, 0]) cylinder(h = b[3], r = gr_seat[1] - 2, $fn = fn_big);
        }
        gr_radial(gr_seat_z, gr_seat[0], 2 * gr_seat[1] + 0.8, 20);
        gr_radial(gr_seat_z, gr_floor - 1, 2 * b[0] + 0.5, 20);
        // The lugs come out in the one click in which the screen would look down and away: nobody needs that one.
        for (a = [45, 165, 285]) translate([gr_floor - 1, 0, gr_seat_z]) rotate([0, 90, 0]) sector(b[0] - 1, b[1] + 0.3, 20, a - 12, a + 12);
        // The housing clicks into one of eight small hollows.
        for (a = [0 : 45 : 315]) translate([gr_seat[0] - 0.5, 0, gr_seat_z]) rotate([a, 0, 0]) translate([0, 0, 17.3]) rotate([0, 90, 0]) hole(2, 5);
    }
}
// In the seat's axes: z = 0 on the seat, leaning toward +x. Turning it on the seat turns the way the screen looks.
module grip_dial() {
    b = gr_bayonet;
    lift = gr_seat[1] * sin(gr_wedge);
    module lean() { translate([0, 0, lift]) rotate([0, gr_wedge, 0]) children(); }
    difference() {
        union() {
            // The wedge: the same disc, drawn down to the seat.
            intersection() {
                translate([0, 0, 0]) cylinder(h = 60, r = gr_seat[1], $fn = fn_big);
                lean() translate([-50, -50, -60]) cube([100, 100, 60.01]);
            }
            lean() cylinder(h = gr_dial, r = gr_seat[1], $fn = fn_big);
            translate([0, 0, -b[3] - 0.2 - b[2]]) cylinder(h = b[3] + b[2] + 1, r = b[0], $fn = fn_big);
            for (a = [0, 120, 240]) translate([0, 0, -b[3] - 0.2 - b[2]]) sector(b[0] - 1, b[1], b[2], a - 11, a + 11);
            rotate(180) translate([17.3, 0, -0.35]) hole(1.7, 2);
        }
        lean() translate([0, 0, gr_dial - gr_disc[1]]) hole(gr_disc[0] + 0.3, 30);
        lean() translate([0, 0, -2]) hole(20, 30);
        translate([0, 0, -10]) hole(2 * b[0] - 5, 16);
    }
}

grip_mouse();
