// Index cap: the lip that keeps the index ring from lifting off its base.
//
// z = 0 is its underside. Turn it from 6061. A wave washer under the lip takes up the play.
include <lib.scad>

module index_cap() {
    difference() {
        rotate_extrude($fn = fn_big) polygon([
            [ix_spigot[0], 0], [ix_lip_r, 0], [ix_lip_r, ix_lip_t - 0.2], [ix_spigot[0], ix_lip_t - 0.2]]);
        for (a = [45:90:315]) rotate(a) translate([21.5, 0, ix_lip_t - 0.2]) countersunk(2.7, 5, 6);
    }
}

index_cap();
