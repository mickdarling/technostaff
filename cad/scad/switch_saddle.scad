// Switch saddle: a flat seat on the round shaft for a 16 mm panel switch.
// Two needed, for the emergency stop and the arming key.
// The shaft's axis runs along x; z = 0 is where the saddle's rim meets the tube.
include <lib.scad>

saddle_r = saddle_od / 2;
crest = tube_od / 2 - sqrt(pow(tube_od / 2, 2) - pow(saddle_r, 2));   // rise of the tube under the saddle
saddle_h = crest + saddle_min;

module switch_saddle() {
    difference() {
        rotate_extrude($fn = fn_hole) polygon([
            [0, -1], [saddle_r, -1], [saddle_r, saddle_h - 0.6], [saddle_r - 0.6, saddle_h], [0, saddle_h]]);
        translate([-saddle_od, 0, crest - tube_od / 2]) rotate([0, 90, 0])
            cylinder(h = 2 * saddle_od, d = tube_od, $fn = fn_big);
        translate([0, 0, -2]) hole(switch_d, saddle_h + 4);
    }
}

switch_saddle();
