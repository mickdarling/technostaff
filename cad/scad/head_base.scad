// Head base: the turning floor of the crown. Everything optical stands on it.
//
// Machine it from 6061 for use: it carries the projector's heat to the shell.
// A printed one is good enough for the bench. z = 0 is the underside at head_z.
include <lib.scad>

boss_h = base_t;   // clamps the inner ring of the upper bearing

module head_base() {
    difference() {
        union() {
            intersection() {
                bar(base_t, head_ir - base_clear, low = 0.5);
                translate([-100, -100, -1]) cube([100 + glass_land - 0.8, 200, base_t + 2]);
            }
            intersection() {   // sill under the glass
                cylinder(h = base_t, r = head_r, $fn = fn_big);
                translate([0, -44.9, 0]) cube([front_x, 89.8, base_t]);
            }
            translate([0, 0, -boss_h]) cylinder(h = boss_h + 1, r = 24.3, $fn = fn_big);
        }
        translate([0, 0, -boss_h - 1]) hole(spindle_bore, base_t + boss_h + 2);
        // Channel that leads the flat cables out from under the projector.
        translate([-50, -cable_slot / 2, 1.5]) cube([50, cable_slot, base_t]);
        // Screws down into the spindle.
        for (a = hub_bolt_a) rotate(a) translate([hub_bolt_r, 0, base_t]) countersunk(3.4, 6.4, 12);
        // Screws up into the shell, hidden on the underside.
        for (a = shell_bolt_a) rotate(a) translate([shell_bolt_r, 0, 0]) mirror([0, 0, 1]) countersunk(3.4, 6.4, 6);
        // Screws up into the two yoke arms.
        for (x = [-9, 9]) {
            translate([x, 51, 0]) mirror([0, 0, 1]) countersunk(3.4, 6.4, 6);
            translate([x, -55.5, 0]) mirror([0, 0, 1]) countersunk(3.4, 6.4, 6);
        }
        // M3 tapped holes for the projector cradle and the camera bracket.
        for (p = [[-22, -15.5], [-22, 15.5], [-22, 27], [27, -31], [27, -17]])
            translate([p[0], p[1], -1]) hole(2.5, base_t + 2);
        // And for the two brackets that hold the interface board upright.
        for (y = [-13.5, 13.5]) translate([head_board_x - 5, y, -1]) hole(2.5, base_t + 2);
        // Two reed switches side by side under the shroud's magnet: the cover-open interlock.
        translate([-shell_bolt_r - 3, -3.5, base_t - 3]) cube([11, 7, 4]);
        translate([-shell_bolt_r + 7, -1.5, base_t - 3]) cube([8, 3, 4]);
    }
}

head_base();
