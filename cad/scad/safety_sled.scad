// Safety sled: the interlock board on the beam side, the battery protection
// board and the main fuse behind it, on top of the battery stack.
//
// The web stands back from the shaft's axis. That leaves room for the relay in
// front of it and the 37 mm protection board behind it, which no centred web does.
// z runs up the shaft. Prints upright without support.
include <lib.scad>

web_t = 3;
web_x = -6.5;                      // back face of the web
disc_t = 5;
boss_z = [ilk_z + 14, ilk_z + ilk_board[1] - 14];
boss_y = 16;
bms_z = 12;                        // clear of the tie rod's nut
strap_z = [24, 62];
fuse_z = [86, 112];

module safety_sled() {
    difference() {
        intersection() {
            linear_extrude(safety_len) bore_section();
            union() {
                translate([-30, -30, 0]) cube([60, 60, disc_t]);
                translate([web_x, -30, 0]) cube([web_t, 60, safety_len]);
                // Four bosses hold the interlock board 2 mm off the web.
                for (y = [-boss_y, boss_y], z = boss_z) translate([web_x + 1, y, z]) rotate([0, 90, 0])
                    hole(6.5, ilk_x - web_x - 1);
                // Thick edges run against the tube and stiffen the web.
                difference() {
                    translate([-7, -30, 0]) cube([14, 60, safety_len]);
                    translate([0, 0, -1]) cylinder(h = safety_len + 2, r = sled_r - 2.4, $fn = fn_big);
                }
            }
        }
        // M2.5 self-tapping.
        for (y = [-boss_y, boss_y], z = boss_z) translate([web_x - 1, y, z]) rotate([0, 90, 0])
            hole(2.1, ilk_x - web_x + 2);
        // Straps for the protection board. They lie in grooves, so the interlock board clears them.
        for (z = strap_z) {
            for (s = [-1, 1]) translate([web_x - 1, s * 19.8 - 0.9, z]) cube([web_t + 2, 1.8, 3.2]);
            translate([web_x + web_t - 1.3, -19.8, z]) cube([2, 39.6, 3.2]);
        }
        // Ties for the fuse holder.
        for (y = [-8, 8], z = fuse_z) translate([web_x - 1, y - 0.9, z]) cube([web_t + 2, 1.8, 3.2]);
        // Wires from the battery pass under the interlock board, and out over the top of the web.
        translate([web_x - 1, -9, disc_t]) cube([web_t + 2, 18, ilk_z - disc_t - 1]);
        translate([web_x - 1, -13, ilk_z + ilk_board[1] + 1]) cube([web_t + 2, 26, 40]);
        translate([-10.6, 0, -1]) hole(3.4, disc_t + 2);          // tie rod
        // The battery's wires come up behind its sleds.
        translate([-30, -7, -1]) cube([30 - 15.4, 14, disc_t + 2]);
        for (s = [-1, 1]) translate([11, s * 8.5, -1]) cable_anchor(disc_t + 2);
    }
}

safety_sled();
