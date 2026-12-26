// Battery sled: four 21700 cells, two layers of side-by-side pairs.
//
// The flat back prints on the bed and leaves a channel for wiring and air
// between the sled and the shaft. An M3 rod down the middle ties the stack
// together, so it all slides out through the foot as one piece.
// z runs up the shaft from the lower end of the sled.
include <lib.scad>

end_t = 5;
pocket = battery_len - 2 * end_t;
cell_y = (cell_d + cell_gap) / 2 + 0.05;
rod_x = -10.6;

module battery_sled() {
    difference() {
        intersection() {
            linear_extrude(battery_len) bore_section();
            union() {
                translate([-sled_flat, -30, 0]) cube([sled_flat + 3, 60, battery_len]);
                for (z = [0, battery_len - end_t]) translate([-sled_flat, -30, z]) cube([sled_flat + 14, 60, end_t]);
            }
        }
        for (s = [-1, 1]) translate([0, s * cell_y, end_t])
            cylinder(h = pocket, d = cell_d + cell_gap, $fn = fn_big);
        // Links and sense wires past the end walls.
        for (z = [-1, battery_len - end_t - 1], s = [-1, 1]) translate([0, s * cell_y, z]) hole(12, end_t + 2);
        // Tie rod.
        translate([rod_x, 0, -1]) hole(3.4, battery_len + 2);
        // Retaining strap round each layer of cells.
        for (z = [end_t + pocket / 4, end_t + 3 * pocket / 4]) translate([0, 0, z - 6]) difference() {
            cylinder(h = 12, r = sled_r + 1, $fn = fn_big);
            translate([0, 0, -1]) cylinder(h = 14, r = sled_r - 0.8, $fn = fn_big);
        }
    }
}

battery_sled();
