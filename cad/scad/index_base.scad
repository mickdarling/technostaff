// Index base: the still half of the puck that lets a hand turn the whole crown in clicks.
//
// Screwed to the camera ring in the neck's place, with the same four screws. The index ring turns on its
// spigot; four ball plungers in the spigot drop into the ring's grooves. A pin ends the travel before the
// cables in the middle are twisted too far. z = 0 is the top of the camera ring. Turn it from 6061.
include <lib.scad>

plunger = 2.5;          // tapping hole, M3
module index_base() {
    difference() {
        union() {
            rotate_extrude($fn = fn_big) polygon([
                [ix_spigot[0], 0], [body_r - 0.6, 0], [body_r, 0.6], [body_r, ix_flange], [ix_spigot[1], ix_flange],
                [ix_spigot[1], ix_h - ix_lip_t], [ix_spigot[0], ix_h - ix_lip_t]]);
            rotate(180) translate([ix_stop_r, 0, ix_flange - 0.5]) cylinder(h = 2, d = 3, $fn = fn_hole);
        }
        for (a = [45:90:315]) rotate(a) translate([collar_bolt_r, 0, ix_flange]) countersunk(3.4, 6.4, 6);
        for (a = [0:90:270]) rotate(a) translate([ix_spigot[0] - 1, 0, 7.4]) rotate([0, 90, 0]) hole(plunger, 9);
        for (a = [45:90:315]) rotate(a) translate([21.5, 0, 4.5]) hole(2.05, 10);
    }
}

index_base();
