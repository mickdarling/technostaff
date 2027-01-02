// The parts of the tripod that are made. Each has its own axes: see the line above it.
include <tripod_lib.scad>

module across(d, from, to) { translate([0, to, 0]) rotate([90, 0, 0]) hole(d, to - from); }    // a hole along y
module sheet(from, to) { translate([0, to, 0]) rotate([90, 0, 0]) linear_extrude(to - from) children(); }       // x, z

// ---- collar. z = 0 is its lower face ----
hz = tp_hinge[1] - tp_low;
vz = tp_pawl[1] - tp_low;

module tripod_hinge_lug() {
    difference() {
        sheet(-tp_lug / 2, tp_lug / 2) {
            hull() {
                translate([tp_hinge[0], hz]) circle(r = 5.4, $fn = fn_hole);
                polygon([[26.2, 1], [33.2, 1], [33.2, 10], [26.2, 10]]);
            }
            hull() {
                translate([tp_hinge[0] - 1, hz]) circle(r = 4.4, $fn = fn_hole);
                translate([tp_hinge[0] + tp_post[0], hz + tp_post[1]]) circle(r = 2.9, $fn = fn_small);
            }
        }
        translate([tp_hinge[0], 0, hz]) across(tp_pin, -9, 9);
        translate([tp_hinge[0] + tp_post[0], 0, hz + tp_post[1]]) across(tp_post_d, -9, 9);
        // A slot for the cord, which swings round the hinge.
        translate([tp_hinge[0], 0, hz]) sheet(-1.1, 1.1) difference() {
            polygon([[-3, 3], [-3, 20], [20, 20], [20, -12], [3, -12], [1, 3]]);
            circle(r = 3.2, $fn = fn_hole);
        }
    }
}

module tripod_collar() {
    difference() {
        union() {
            difference() {
                bar(tp_ring[1], tp_ring[0], 0.8, 0.8);
                translate([0, 0, -1]) cylinder(h = tp_ring[1] + 2, r = tube_od / 2 + tp_fit, $fn = fn_big);
            }
            for (a = tp_a) rotate(a) tripod_hinge_lug();
            // Ears for the hooks.
            rotate(tp_catch_a) for (s = [-1, 1]) sheet(s > 0 ? 7.5 : -12.5, s > 0 ? 12.5 : -7.5) hull() {
                translate([tp_pawl[0], vz]) circle(r = 5.5, $fn = fn_hole);
                polygon([[28, 8], [32, 8], [32, 15], [28, 15]]);
            }
            rotate(tp_clamp_a) translate([31, -10, 0]) cube([tp_clamp[1] - 31, 20, tp_ring[1]]);
        }
        rotate(tp_clamp_a) {
            translate([24, -1, -1]) cube([30, 2, tp_ring[1] + 2]);
            translate([tp_clamp[0], 0, tp_ring[1] / 2]) {
                across(4.4, -11, 11);
                translate([0, 11, 0]) rotate([90, 30, 0]) cylinder(h = 4.5, d = 8.2, $fn = 6);         // M4 nut
            }
        }
        rotate(tp_catch_a) translate([tp_pawl[0], 0, vz]) across(tp_pin, -14, 14);
    }
}

// ---- sleeve. z = 0 is at the struts' pins ----
module tripod_sleeve() {
    difference() {
        union() {
            translate([0, 0, tp_skirt]) cylinder(h = tp_sleeve_top - tp_skirt, r = tp_sleeve_out, $fn = fn_big);
            for (a = tp_a) rotate(a) for (s = [-1, 1]) sheet(s > 0 ? tp_lugs[0] : -tp_lugs[1], s > 0 ? tp_lugs[1] : -tp_lugs[0]) hull() {
                translate([tp_sleeve_r, 0]) circle(r = 6.5, $fn = fn_hole);
                polygon([[20, -10], [24, -10], [24, 14], [20, 14]]);
            }
            // The pedal, with a rib below each side.
            rotate(180 - tp_pedal[1]) translate([0, 0, tp_pedal[2]]) sector(26, tp_pedal[0], tp_pedal[3], 0, 2 * tp_pedal[1]);
            rotate(180) for (s = [-1, 1]) sheet(s > 0 ? 8 : -13, s > 0 ? 13 : -8)
                polygon([[24, tp_pedal[2] + 1], [47, tp_pedal[2] + 1], [24, tp_pedal[2] - 24]]);
            // Lugs for the pin that the hooks go over.
            rotate(tp_catch_a) for (s = [-1, 1]) sheet(s > 0 ? 8 : -14, s > 0 ? 14 : -8) hull() {
                translate([tp_catch_pin[0], tp_catch_pin[1]]) circle(r = 5.5, $fn = fn_hole);
                polygon([[22, tp_catch_pin[1] - 9], [25, tp_catch_pin[1] - 9], [25, tp_catch_pin[1] + 14], [22, tp_catch_pin[1] + 14]]);
            }
        }
        translate([0, 0, tp_skirt - 1]) cylinder(h = tp_sleeve_top - tp_skirt + 2, r = tp_sleeve_in, $fn = fn_big);
        for (a = tp_a) rotate(a) {
            translate([20, -tp_window[0], tp_skirt - 1]) cube([20, 2 * tp_window[0], tp_window[1] - tp_skirt + 1]);
            translate([tp_sleeve_r, 0, 0]) across(tp_pin, -20, 20);
            // Pockets for the struts' round ends.
            for (s = [-1, 1]) sheet(s > 0 ? 8.3 : -12.1, s > 0 ? 12.1 : -8.3) hull() {
                translate([tp_sleeve_r, 0]) circle(r = 6.5, $fn = fn_hole);
                translate([tp_sleeve_r + 1, -16]) circle(r = 6.5, $fn = fn_hole);
            }
        }
        rotate(tp_catch_a) translate([tp_catch_pin[0], 0, tp_catch_pin[1]]) across(tp_pin, -15, 15);
    }
}

// ---- a leg's inner end. The hinge is the origin, z runs along the leg, and x points out when it is folded ----
module tripod_fork() {
    difference() {
        union() {
            sheet(-tp_fork[1] / 2, tp_fork[1] / 2) hull() {
                circle(r = 6, $fn = fn_hole);
                polygon([[tp_off - 7.5, tp_socket[0] + 2], [tp_off - 7.5, tp_socket[0] - 1], [tp_off + 4, tp_socket[0] - 1], [tp_off + 7.5, tp_socket[0] + 2]]);
            }
            translate([tp_off, 0, tp_socket[0]]) bar(tp_socket[1] - tp_socket[0], tp_socket[2] / 2, 1, 1);
        }
        translate([-20, -tp_fork[0] / 2, -20]) cube([50, tp_fork[0], tp_socket[0] + 22]);
        translate([tp_off, 0, tp_tube_at]) cylinder(h = 40, r = tp_tube[0] / 2 + 0.1, $fn = fn_hole);
        translate([tp_off, 0, tp_socket[0]]) cylinder(h = 10, d = tp_tube[0] - 2 * tp_tube[1], $fn = fn_hole);
        across(tp_pin, -12, 12);
        translate([tp_guide[0], 0, tp_guide[1]]) across(tp_post_d, -12, 12);
    }
}

// ---- leg tube, cut and drilled. z = 0 is its inner end, which stands in the fork ----
tp_cut = [tp_tube_at, tp_len - 4];        // along the leg
module tripod_leg() {
    difference() {
        cylinder(h = tp_cut[1] - tp_cut[0], d = tp_tube[0], $fn = fn_hole);
        translate([0, 0, -1]) cylinder(h = tp_cut[1] - tp_cut[0] + 2, d = tp_tube[0] - 2 * tp_tube[1], $fn = fn_hole);
        translate([0, 0, tp_arm - tp_cut[0]]) across(tp_pin, -12, 12);
        translate([0, 0, tp_anchor - tp_cut[0]]) across(tp_post_d, -12, 12);
    }
}

// ---- strut, from sheet. The leg's pin is the origin, and z runs to the sleeve's ----
module tripod_strut() {
    difference() {
        sheet(0, tp_strut_t) hull() for (z = [0, tp_strut]) translate([0, z]) circle(d = tp_strut_w, $fn = fn_hole);
        for (z = [0, tp_strut]) translate([0, 0, z]) across(tp_pin + 0.1, -1, tp_strut_t + 1);
    }
}

// ---- hook, from steel sheet, as it lies when it holds. What it turns on is the origin ----
qx = tp_catch_pin[0] - tp_pawl[0];
qz = tp_sleeve_at(tp_open) + tp_catch_pin[1] - tp_pawl[1];
seat = tp_pin / 2 + 0.1;
tip_z = seat - tp_lip;
tip_x = -sqrt(seat * seat - tip_z * tip_z);

module tripod_hook() {
    difference() {
        sheet(0, tp_pawl_t) {
            circle(r = 5, $fn = fn_hole);
            polygon([[-5, 0], [-4.6, -8.8], [-1.5, -8.8], [3, -4], [3, 0]]);      // its heel stands on the collar: the hook can't swing in too far
            polygon([[-4, 3], [3, -4], [tp_toe - tp_pawl[0], -4], [tp_toe - tp_pawl[0], 1], [qx + 9, 1], [qx + 9, 8], [-1, 8]]);
            polygon([[qx + 3, 2], [qx + 9, 2], [qx + 9, qz + 9], [qx + 6, qz + 11], [qx + 3, qz + 11]]);
            polygon([[qx + tip_x, qz + tip_z], [qx + 4, qz + tip_z], [qx + 4, qz + 11], [qx + 3, qz + 11], [qx + tip_x, qz + 5]]);
        }
        translate([qx, 0, qz]) across(2 * seat, -1, tp_pawl_t + 1);
        across(tp_pin + 0.1, -1, tp_pawl_t + 1);
        translate([tp_toe - tp_pawl[0] - 6, 0, -1.5]) across(3.1, -1, tp_pawl_t + 1);
    }
}

// ---- toe plate between the two hooks. Same axes as the hook, with y = 0 in the middle ----
module tripod_toe() {
    x = tp_toe - tp_pawl[0];
    difference() {
        translate([x - 12, -11, -6]) cube([12, 22, 9]);
        for (s = [-1, 1]) translate([x - 20, s * (tp_pawl_y + tp_pawl_t / 2) - tp_pawl_t / 2 - 0.1, -4.1]) cube([40, tp_pawl_t + 0.2, 5.2]);
        translate([x - 6, 0, -1.5]) across(3.1, -12, 12);
    }
}

// ---- rubber foot. z = 0 is the middle of its ball, and the leg goes up into it ----
module tripod_foot() {
    difference() {
        rotate_extrude($fn = fn_hole) polygon(concat(
            [for (a = [-90:10:0]) [tp_ball * cos(a), tp_ball * sin(a)]], [[tp_ball, 4], [tp_ball - 1, 22], [0, 22]]));
        translate([0, 0, 4]) cylinder(h = 30, d = tp_tube[0] - 0.1, $fn = fn_hole);
    }
}
