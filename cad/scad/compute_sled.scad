// Compute sled: processor board on one face, neural accelerator on the other.
//
// The processor faces the heat shoe, which two screws pull against the inside of
// the shaft. That contact is the thermal path and also what holds the sled.
// z runs up the shaft. Prints upright without support.
include <lib.scad>

web_t = 3;
web_x = -4;                        // back face of the web
disc_t = 5;
carrier = [41, 55];                // Waveshare CM5-NANO-B with the CM5 on it
carrier_z = 14;
adapter = [35.5, 86];              // Waveshare PCIe to M.2 adapter (C)
adapter_z = 12;
fan_y = -4;

module compute_sled() {
    difference() {
        intersection() {
            linear_extrude(compute_len) bore_section();
            union() {
                translate([-30, -30, 0]) cube([60, 60, disc_t]);
                translate([web_x, -30, 0]) cube([web_t, 60, compute_len]);
                difference() {
                    translate([-8, -30, 0]) cube([14, 60, compute_len]);
                    translate([0, 0, -1]) cylinder(h = compute_len + 2, r = sled_r - 2.4, $fn = fn_big);
                }
            }
        }
        // Processor board: M2.5 on the module's 33 x 48 pattern.
        for (y = [-16.5, 16.5], z = [3.5, 51.5]) translate([web_x - 1, y, carrier_z + z]) rotate([0, 90, 0])
            hole(2.7, web_t + 2);
        // Ribbon to the accelerator on the back.
        translate([web_x - 1, -8, carrier_z + 60]) cube([web_t + 2, 16, 6]);
        // Accelerator board, straps because its holes sit outside the web's flat.
        for (z = [adapter_z + 12, adapter_z + 40], y = [-14, 14])
            translate([web_x - 1, y - 1.2, z]) cube([web_t + 2, 2.4, 7]);
        // 5 V regulator, 25.4 mm square, #2 or M2.
        for (y = [-10.6, 10.6], k = [0, 21.2]) translate([web_x - 1, y - 3, 104 + k]) rotate([0, 90, 0])
            hole(2.2, web_t + 2);
        // Its feed crosses the web here. Above it, straps for the camera cable's adapter board.
        translate([web_x - 1, -8, 129]) cube([web_t + 2, 16, 5]);
        for (z = [140, 152], y = [-14, 8]) translate([web_x - 1, y - 1.2, z]) cube([web_t + 2, 2.4, 3.2]);
        // 30 mm fan, to one side so that the computer's bundle passes it.
        for (y = [-12, 12], z = [168, 192]) translate([web_x - 1, y + fan_y, z]) rotate([0, 90, 0])
            hole(3.2, web_t + 2);
        translate([web_x - 1, fan_y, 180]) rotate([0, 90, 0]) hole(20, web_t + 2);
        for (s = [-1, 1]) {
            translate([10, s * 9, -1]) cable_anchor(disc_t + 2);
            translate([-13, s * 9, -1]) hole(8, disc_t + 2);
        }
        // The interlock's bundle passes behind the accelerator, with a tie on each side.
        translate([notch_x, 0, -1]) hole(notch_d, disc_t + 2);
        translate([-40, -notch_d / 2, -1]) cube([40 + notch_x, notch_d, disc_t + 2]);
    }
}

compute_sled();
