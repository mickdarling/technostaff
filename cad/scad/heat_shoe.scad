// Heat shoe: carries the processor's heat to the shaft wall.
//
// A length of 6061 bar turned to the tube's bore and split. Two M4 screws from
// outside pull its round face against the tube. z runs up the shaft.
include <lib.scad>

module heat_shoe() {
    difference() {
        intersection() {
            cylinder(h = shoe_len, r = shoe_r, $fn = fn_big);
            translate([shoe_flat, -30, -1]) cube([30, 60, shoe_len + 2]);
        }
        for (z = [12, shoe_len - 12]) translate([shoe_flat - 1, 0, z]) rotate([0, 90, 0]) hole(3.3, 20);
    }
}

heat_shoe();
