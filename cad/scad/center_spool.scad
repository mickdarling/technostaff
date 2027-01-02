// G1 v1.5-H · CENTRE SPOOL, A COLD FIT STUDY. docs/CENTER_SPOOL.md
//
// The heavy staff comes apart below the grip. Its USB-C lead lives in long loops inside the base's shaft, comes out
// through the middle of the joint, and goes back the same way. Millimetres, z = 0 at the staff's tip, as everywhere.
// at_* modules put one item in its place: ``go`` is how far the carriage has risen, ``lift`` how far the handheld
// unit is above its seat, and ``turn`` how far the lock ring has turned. cad/center_spool.py draws the cable itself.
//
// Not drawn: glue gaps, screws, the ramp that tightens the lock ring, and its balls and springs.
include <lib.scad>
use <bought.scad>
use <spine_blade.scad>
use <thermal_spine_collar.scad>
use <switch_saddle.scad>

// ---- the two halves ----
cs_split = 1072;        // where they part
cs_low_end = 1062;      // upper end of the base's carbon
cs_high_start = 1082;   // lower end of the handheld unit's
cs_rows = [715, 880];   // lower rims of the two spine collars. The lower one has moved up: the key is under it now
cs_key_z = 698.5;       // the arming key, between the computer and the lower collar
cs_key_a = 90;          // and round at the side, off the back, where the stop is

// ---- joint ----
cs_flange = 27;         // both shoulders, radius
cs_tenon = 21.6;        // tenon that stays on the base, radius
cs_bore = 19.6;         // and its bore: the whole cartridge comes out through it
cs_socket = [21.75, 23.66];     // sleeve in the handheld unit: bore and outside, radii
cs_socket_top = 1140;
cs_lug = [30.1, 1064, 1070, 40];        // three lugs on the base: outer radius, from, to, degrees wide
cs_rib = [30.1, 1075.5, 1080];  // rib that the lock ring hangs on
cs_lock = [1057, 1085, 32];     // lock ring: from, to, radius
cs_lock_turn = 60;      // degrees from locked to open
cs_run = 0.3;           // play of the lock ring
cs_dog = [6, 4];        // the one tab that sets the crown's direction: width, height
cs_throat = [3.2, 1121];        // narrowest place of the bell: radius, height
cs_bell_r = 15;         // its upper flare: no cable bends tighter over it
cs_bell_low = [13, 35]; // lower flare, and how many degrees of it. The cable comes from below at 20 degrees
cs_bell_top = cs_throat[1] + cs_bell_r;
cs_head_top = cs_throat[1] - cs_bell_low[0] * sin(cs_bell_low[1]) - 0.3;     // the cartridge ends under it

// ---- cartridge ----
cs_cable = 4.0;         // the lead, across. Nobody has been found who sells one this thin that may bend this often
cs_r = 15;              // from a wheel's axle to the middle of the cable
cs_rim = 16.4;          // and to its rim
cs_wheel_w = 5.0;
cs_low_x = [-5.4, 0, 5.4];      // the three wheels on the carriage
cs_high_x = [-2.7, 2.7];        // the two that stand still, between them
cs_turn_x = -8.1;       // the saddle where the cable, coming up from the computer, turns down for the first time
cs_high_z = 1066;       // axle of the two
cs_low_z = [757, 1030]; // axle of the carriage: cable stowed, and all of it out
cs_axle = 5;
cs_shoe = [8.0, 12.5, 1078];    // the cable passes here, round the upper wheels, on its way to the bell
cs_rod = [3, 11.4];     // two guide rods: across, and from the axis, in front and behind
cs_up = [-13, 10];      // where the cable comes up from the computer
cs_foot_z = 712;
cs_coil = [16.6, 8, 8.7, 728]; // two constant-force springs: across, width, from the axis, height
cs_tape = 0.15;
cs_plug_z = 1146;       // lower end of the lead's plug, in the handheld unit

go = 0;
lift = 0;
turn = 0;

module tube(r1, r0, z0, z1) {
    translate([0, 0, z0]) difference() {
        cylinder(h = z1 - z0, r = r1, $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = z1 - z0 + 2, r = r0, $fn = fn_big);
    }
}

// ---- shaft, in two lengths ----
module spool_base_tube() {
    difference() {
        tube(tube_od / 2, carbon_id / 2, tube_z, cs_low_end);
        for (z = cs_rows, k = [0:sp_n - 1]) rotate(k * 360 / sp_n) translate([20, 0, z + sp_over]) {
            translate([0, -sp_slot / 2, 1]) cube([10, sp_slot, sp_len - 2]);
            for (e = [1, sp_len - 1]) translate([0, 0, e]) rotate([0, 90, 0]) hole(sp_slot, 10);
        }
        rotate(cs_key_a) translate([-30, 0, cs_key_z]) rotate([0, 90, 0]) hole(switch_d, 10);
    }
}
module spool_head_tube() {
    difference() {
        tube(tube_od / 2, carbon_id / 2, cs_high_start, tube_top_z);
        translate([-30, 0, stop_z]) rotate([0, 90, 0]) hole(switch_d, 10);
    }
}

// ---- joint, on the base ----
module spool_tenon() {
    difference() {
        union() {
            tube(carbon_id / 2 - 0.15, cs_bore, cs_low_end - 19, cs_low_end + 1);
            tube(cs_flange, cs_bore, cs_low_end, cs_split);
            tube(cs_tenon, cs_bore, cs_split - 1, cs_throat[1]);
            for (k = [0:2]) rotate(120 * k) translate([0, 0, cs_lug[1]])
                sector(cs_flange - 2, cs_lug[0], cs_lug[2] - cs_lug[1], -cs_lug[3] / 2, cs_lug[3] / 2);
            translate([22.6, -cs_dog[0] / 2, cs_split - 1]) cube([3.8, cs_dog[0], cs_dog[1] + 1]);
        }
        // Three M2.5 screws hold the cartridge, with its bell, in the tenon.
        for (a = [50, 170, 290]) rotate(a) translate([15, 0, cs_throat[1] - 4]) rotate([0, 90, 0]) hole(2.5, 10);
    }
}
module spool_bell() {
    t = cs_throat;
    low = cs_bell_low;
    out = t[0] + cs_bell_r;     // middle of the upper flare
    difference() {
    rotate_extrude($fn = fn_big) polygon(concat(
        [for (k = [0:8]) let (a = low[1] * (1 - k / 8)) [t[0] + low[0] - low[0] * cos(a), t[1] - low[0] * sin(a)]],
        [for (k = [1:16]) let (a = 90 * k / 16) [t[0] + cs_bell_r - cs_bell_r * cos(a), t[1] + cs_bell_r * sin(a)]],
        [for (k = [1:6]) let (a = 15 * k) [18.4 + 3 * sin(a), cs_bell_top - 3 + 3 * cos(a)]],
        [[21.4, t[1]], [cs_bore - 0.15, t[1]], [cs_bore - 0.15, t[1] - low[0] * sin(low[1])]]));
    // Hollow from below: a skin of 2.5 mm, and a wall round it.
    rotate_extrude($fn = fn_big) polygon(concat(
        [[17.6, t[1] - 20], [8, t[1] - 20], [8, t[1] - 6]],
        [for (k = [0:7]) let (a = 11 * k + 4) [out - (cs_bell_r - 2.5) * cos(a), t[1] + (cs_bell_r - 2.5) * sin(a)]]));
    }
}

// ---- joint, on the handheld unit ----
module spool_socket() {
    difference() {
        union() {
            tube(cs_socket[1], cs_socket[0], cs_split, cs_socket_top);
            tube(cs_flange, cs_socket[0], cs_split, cs_high_start);
            tube(cs_rib[0], cs_flange - 1, cs_rib[1], cs_rib[2]);
        }
        translate([22.3, -cs_dog[0] / 2 - 0.15, cs_split - 1]) cube([4.4, cs_dog[0] + 0.3, cs_dog[1] + 1.4]);
    }
}
// In one piece here. To go on, it has to be two, screwed together along the staff.
module spool_lock() {
    z = cs_lock;
    difference() {
        union() {
            rotate_extrude($fn = fn_big) polygon([
                [cs_flange + cs_run, z[0]], [z[2] - 1.5, z[0]], [z[2], z[0] + 1.5], [z[2], z[1] - 1.5], [z[2] - 1.5, z[1]],
                [cs_flange + cs_run, z[1]], [cs_flange + cs_run, cs_rib[2] + cs_run], [cs_rib[0] + cs_run, cs_rib[2] + cs_run],
                [cs_rib[0] + cs_run, cs_rib[1] - cs_run], [cs_flange + cs_run, cs_rib[1] - cs_run],
                [cs_flange + cs_run, cs_lug[2] + cs_run], [cs_lug[0] + cs_run, cs_lug[2] + cs_run],
                [cs_lug[0] + cs_run, cs_lug[1] - cs_run], [cs_flange + cs_run, cs_lug[1] - cs_run]]);
        }
        // The lugs go in and out through these, once the ring has turned.
        for (k = [0:2]) rotate(120 * k + cs_lock_turn) translate([0, 0, z[0] - 1])
            sector(cs_flange - 1, cs_lug[0] + cs_run, cs_lug[1] - z[0] + 1, -cs_lug[3] / 2 - 3, cs_lug[3] / 2 + 3);
        // Flutes for the fingers.
        for (k = [0:23]) rotate(15 * k + 7.5) translate([z[2] + 2.2, 0, z[0] + 5]) cylinder(h = z[1] - z[0] - 10, r = 3.2, $fn = fn_small);
        // Notch for the catch.
        translate([cs_flange - 1, -2.2, z[1] - 3]) cube([10, 4.4, 5]);
    }
}
// Press it in, and the ring may turn. Its tooth sits in the ring's notch.
module spool_catch() {
    translate([cs_flange + 0.5, -2, cs_lock[1] - 2.6]) cube([3.5, 4, 8]);
    translate([tube_od / 2 + 0.2, 0, cs_lock[1] + 5.2]) rotate([0, 90, 0]) cylinder(h = 7, d = 8, $fn = fn_hole);
}

// ---- cartridge ----
module spool_wheel() {
    deep = cs_cable / 2;
    w = cs_wheel_w / 2;
    rotate([0, 90, 0]) rotate_extrude($fn = fn_big) polygon(concat(
        [[cs_axle, -w], [cs_rim, -w]],
        [for (k = [0:8]) let (a = -90 + 22.5 * k) [cs_r - (deep + 0.05) * cos(a), (deep + 0.05) * sin(a)]],
        [[cs_rim, w], [cs_axle, w]]));
}
module wheel_bearing() {
    rotate([0, 90, 0]) translate([0, 0, -2]) difference() {
        cylinder(h = 4, r = cs_axle - 0.02, $fn = fn_hole);
        translate([0, 0, -1]) cylinder(h = 6, r = cs_axle / 2 + 0.02, $fn = fn_hole);
    }
}
module along_x(x0, x1, d) { translate([x0, 0, 0]) rotate([0, 90, 0]) hole(d, x1 - x0); }

module spool_carriage() {
    difference() {
        union() {
            for (s = [-1, 1]) {
                translate([s > 0 ? 8.2 : -9.6, -9, -20.5]) cube([1.4, 18, 29.5]);
                translate([s * cs_rod[1], 0, -20.5]) cylinder(h = 29.5, d = cs_rod[0] + 2.8, $fn = fn_hole);
            }
            translate([-9.6, -9, -20.5]) cube([19.2, 18, 2.7]);
            along_x(-9.6, 9.6, cs_axle - 0.02);
        }
        for (s = [-1, 1]) translate([s * cs_rod[1], 0, -21]) hole(cs_rod[0] + 0.3, 31);
    }
}
module spool_head() {
    top = cs_head_top;
    z = cs_high_z;
    difference() {
        union() {
            // Saddle for the first turn. It is no wheel: here the cable never moves.
            translate([0, 0, z]) intersection() {
                along_x(cs_turn_x - 2, cs_turn_x + 2, 2 * (cs_r - cs_cable / 2));
                translate([-20, -20, -6]) cube([40, 40, 40]);
            }
            translate([-12.6, -12, z - 10]) cube([2.4, 19, top - z + 10]);
            translate([5.4, -12, z - 8]) cube([1.5, 15.5, top - z + 8]);
            translate([5.4, 0, z - 8]) cube([1.5, 8, 22]);
            translate([-cs_rod[1], 0, z - 10]) cylinder(h = 12, d = cs_rod[0] + 2.8, $fn = fn_hole);
            translate([0, 0, top - 4]) cylinder(h = 4, r = cs_bore - 0.15, $fn = fn_big);
            translate([0, 0, z]) along_x(-12.6, 6.9, cs_axle - 0.02);
            // The shoe that holds the cable clear of the wheels.
            intersection() {
                translate([5.4, 0, cs_shoe[2] - 7]) cube([5, 20, 14]);
                translate([cs_shoe[0], cs_shoe[1], cs_shoe[2] - 2.9]) rotate(atan2(cs_shoe[1], cs_shoe[0])) translate([-cs_bell_r - cs_cable / 2 - 0.05, 0, 0])
                    rotate([90, 0, 0]) cylinder(h = 20, r = cs_bell_r, center = true, $fn = fn_big);
            }
        }
        // The cable's way up through the plate, from the shoe to the bell.
        translate([0, 0, top - 5]) linear_extrude(6) hull() { circle(r = 3.6, $fn = fn_small); translate([2.4, 3.8]) circle(r = 3.6, $fn = fn_small); }
        translate([cs_rod[1], 0, z]) hole(cs_rod[0], top - z - 1.5);
        translate([-cs_rod[1], 0, z - 20]) hole(cs_rod[0], 21);
    }
}
module spool_foot() {
    difference() {
        union() {
            translate([0, 0, cs_foot_z]) cylinder(h = 4, r = cs_bore - 0.2, $fn = fn_big);
            for (x = [-7.4, 5.8]) translate([x, -12, cs_foot_z]) cube([1.6, 24, cs_coil[3] - cs_foot_z + 3]);
        }
        for (s = [-1, 1]) rotate(s * sp_pipe_a) translate([sp_pipe_r, 0, cs_foot_z - 1]) hole(sp_pipe_d + 3.4, 40);
        translate([cs_up[0], cs_up[1], cs_foot_z - 1]) hole(cs_cable + 1.6, 6);
        translate([cs_up[0] - 8, cs_up[1] - 2.8, cs_foot_z - 1]) cube([8, 5.6, 6]);
        for (s = [-1, 1]) translate([s * cs_rod[1], 0, cs_foot_z + 1]) hole(cs_rod[0], 4);
    }
}

// ---- each in its place ----
module at_spool_base_tube() { spool_base_tube(); }
module at_spool_tenon() { spool_tenon(); }
module at_spool_bell() { spool_bell(); }
module at_spool_collars() { for (z = cs_rows) translate([0, 0, z]) thermal_spine_collar(); }
module at_spool_blades() {
    for (z = cs_rows, k = [0:sp_n - 1]) translate([0, 0, z + sp_over]) rotate(k * 360 / sp_n) spine_blade();
}
module at_side_key() {
    rotate(cs_key_a) translate([-tube_od / 2 - saddle_min, 0, cs_key_z]) rotate([0, -90, 0]) key_switch();
}
module at_side_saddle() {
    rotate(cs_key_a) translate([-sqrt(pow(tube_od / 2, 2) - pow(saddle_od / 2, 2)), 0, cs_key_z]) rotate([0, -90, 0]) switch_saddle();
}
module at_spool_foot() { spool_foot(); }
module at_spool_head() { spool_head(); }
module at_spool_rods() {
    translate([cs_rod[1], 0, cs_foot_z + 1]) hole(cs_rod[0] - 0.02, cs_head_top - 1.8 - cs_foot_z - 1);
    translate([-cs_rod[1], 0, cs_foot_z + 1]) hole(cs_rod[0] - 0.02, cs_high_z + 0.8 - cs_foot_z - 1);   // it ends under the saddle
}
module at_spool_springs(go = go) {
    for (s = [-1, 1]) translate([0, s * cs_coil[2], cs_coil[3]]) {
        rotate([0, 90, 0]) difference() {
            cylinder(h = cs_coil[1], d = cs_coil[0], center = true, $fn = fn_hole);
            cylinder(h = cs_coil[1] + 2, d = 12, center = true, $fn = fn_hole);
        }
        translate([-cs_coil[1] / 2, -s * cs_coil[0] / 2 - cs_tape / 2, 0]) cube([cs_coil[1], cs_tape, cs_low_z[0] + go - 20.6 - cs_coil[3]]);
    }
}
module at_spool_carriage(go = go) { translate([0, 0, cs_low_z[0] + go]) spool_carriage(); }
module at_spool_low_wheels(go = go) { for (x = cs_low_x) translate([x, 0, cs_low_z[0] + go]) spool_wheel(); }
module at_spool_low_bearings(go = go) { for (x = cs_low_x) translate([x, 0, cs_low_z[0] + go]) wheel_bearing(); }
module at_spool_high_wheels() { for (x = cs_high_x) translate([x, 0, cs_high_z]) spool_wheel(); }
module at_spool_high_bearings() { for (x = cs_high_x) translate([x, 0, cs_high_z]) wheel_bearing(); }

module at_spool_head_tube(lift = lift) { translate([0, 0, lift]) spool_head_tube(); }
module at_spool_socket(lift = lift) { translate([0, 0, lift]) spool_socket(); }
module at_spool_lock(lift = lift, turn = turn) { translate([0, 0, lift]) rotate(turn) spool_lock(); }
module at_spool_catch(lift = lift) { translate([0, 0, lift]) spool_catch(); }
// Boot and plug of the lead, and the room that is kept for the electronics behind them. Nothing here is designed yet.
module at_spool_plug(lift = lift) {
    translate([0, 0, lift + cs_plug_z]) {
        translate([0, 0, -6]) cylinder(h = 12, r1 = 3.4, r2 = 5.2, $fn = fn_hole);
        translate([-3.3, -6.2, 6]) cube([6.6, 12.4, 18]);
    }
}
module at_spool_board(lift = lift) {
    translate([0, 0, lift + cs_plug_z + 25]) {
        translate([-0.8, -14, 0]) cube([1.6, 28, 88]);
        translate([0.7, -11, 24]) cube([6, 22, 56]);
    }
}

at_spool_base_tube();
at_spool_tenon();
at_spool_bell();
at_spool_collars();
at_spool_blades();
at_side_saddle();
at_side_key();
at_spool_foot();
at_spool_head();
at_spool_rods();
at_spool_springs();
at_spool_carriage();
at_spool_low_wheels();
at_spool_low_bearings();
at_spool_high_wheels();
at_spool_high_bearings();
at_spool_head_tube();
at_spool_socket();
at_spool_lock();
at_spool_catch();
at_spool_plug();
at_spool_board();
