// Safety sled: the normally-off supply switch, its microcontroller, the main
// fuse and the battery protection board, on top of the battery stack.
//
// The force-guided relay stands in a cut-out so it is held on four sides. The
// projector's 5 V feed only exists while this board keeps the relay closed.
// z runs up the shaft. Prints upright without support.
include <lib.scad>

web_t = 3;
web_x = -1.5;                      // back face of the web
relay = [53.3, 25, 16];            // Panasonic SF2D-DC5V
relay_z = 14;
disc_t = 5;

module safety_sled() {
    difference() {
        intersection() {
            linear_extrude(safety_len) bore_section();
            union() {
                translate([-30, -30, 0]) cube([60, 60, disc_t]);
                translate([web_x, -30, 0]) cube([web_t, 60, safety_len]);
                // Thick edges run against the tube and stiffen the web.
                difference() {
                    translate([-7, -30, 0]) cube([14, 60, safety_len]);
                    translate([0, 0, -1]) cylinder(h = safety_len + 2, r = sled_r - 2.4, $fn = fn_big);
                }
            }
        }
        // The relay's pins and base pass through the web.
        translate([web_x - 1, -relay[1] / 2 - 0.3, relay_z]) cube([web_t + 2, relay[1] + 0.6, relay[0] + 0.6]);
        // Ties or M2 screws for the microcontroller, M3 for the fuse holder.
        for (y = [-7.6, 7.6], z = [77, 119]) translate([web_x - 1, y, z]) rotate([0, 90, 0]) hole(2.2, web_t + 2);
        for (z = [84, 112]) translate([web_x - 1, 15, z]) rotate([0, 90, 0]) hole(3.2, web_t + 2);
        // Straps for the protection board on the other face.
        for (y = [-16.5, 16.5], z = [24, 60]) translate([web_x - 1, y - 1.2, z]) cube([web_t + 2, 2.4, 8]);
        translate([-10.6, 0, -1]) hole(3.4, disc_t + 2);          // tie rod
        for (s = [-1, 1]) translate([11, s * 8.5, -1]) cable_anchor(disc_t + 2);
    }
}

safety_sled();
