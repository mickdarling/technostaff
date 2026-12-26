// Trunnion pin: the free end of the tilt axis. Turned from brass or 6061,
// because steel would disturb the encoder magnet in its end.
// z = 0 is the face that seats on the mirror carrier.
include <lib.scad>

spigot = 3.0;
collar_t = 2.7;
journal = 6.5;

module trunnion_pin() {
    difference() {
        rotate_extrude($fn = fn_hole) polygon([
            [0, -spigot], [3.7, -spigot], [4, -spigot + 0.3], [4, 0], [6, 0], [6, collar_t],
            [4, collar_t], [4, collar_t + journal - 0.3], [3.7, collar_t + journal], [0, collar_t + journal]]);
        translate([0, 0, -spigot - 1]) hole(2.5, spigot + 5);                       // M3 tapped
        translate([0, 0, collar_t + journal - 2.6]) cylinder(h = 5, d = 6.05, $fn = fn_hole);   // 6 x 2.5 magnet
    }
}

trunnion_pin();
