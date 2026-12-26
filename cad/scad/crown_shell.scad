// Crown head shroud: a plain cylinder with one flat face of glass.
//
// The shape is the same whether it is printed whole or made from 5.5 x 0.125 in
// tube with a bonded roof disc: the glass lands on the cut edges of the tube.
// z = 0 is the lower rim, at head_z on the staff. Print it upside down, roof on
// the bed; every overhang is then 45 degrees or steeper.
include <lib.scad>

block_z = base_t + 0.2;   // blocks rest on the head base

module crown_shell() {
    difference() {
        union() {
            difference() {
                bar(head_h, head_r, low = 0.8, top = 2.5);
                translate([0, 0, -1]) cylinder(h = head_h - roof_t + 1, r = head_ir, $fn = fn_big);
            }
            for (a = concat(shell_bolt_a, [180]))
                rotate(a) translate([0, 0, block_z]) wall_block(shell_bolt_r - 5, head_ir + 1, 10, 11);
        }
        // Window: open from rim to roof, so nothing crosses the glass.
        translate([glass_land, -100, -1]) cube([100, 200, head_h - roof_t + 1]);
        // Roof trimmed flush with the outside of the glass.
        translate([front_x, -100, -1]) cube([100, 200, head_h + 2]);
        translate([front_x, 0, head_h]) rotate([0, 45, 0]) cube([3.5, 200, 3.5], center = true);
        // M3 heat-set inserts, driven from below through the head base.
        for (a = shell_bolt_a) rotate(a) translate([shell_bolt_r, 0, block_z - 1]) hole(4.0, 9);
        // Magnet for the cover-open sensor.
        rotate(180) translate([shell_bolt_r, 0, block_z - 1]) hole(5.1, 4.1);
    }
}

crown_shell();
