// Clamp bar across the front of the projector. Two needed.
// Lies flat to print; the shallow recess takes a 0.5 mm silicone strip.
include <lib.scad>

bar_l = mod_wid + 0.2 + 7;
bar_w = 7;
bar_t = 3;

module module_clamp() {
    difference() {
        translate([-bar_l / 2, -bar_w / 2, 0]) cube([bar_l, bar_w, bar_t]);
        for (s = [-1, 1]) translate([s * (bar_l / 2 - 1.75), 0, -1]) hole(2.7, bar_t + 2);
        translate([-mod_wid / 2 + 1, -bar_w / 2 - 1, bar_t - 0.3]) cube([mod_wid - 2, bar_w + 2, 1]);
    }
}

module_clamp();
