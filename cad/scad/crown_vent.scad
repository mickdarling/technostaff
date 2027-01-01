// Crown vent: lets air through the wall of the neck, and no light. Two alike: the front one takes room air in and carries
// the fan, the rear one lets the warm air out, lower down.
//
// The air goes up and down again through five bent channels. No straight line leads through, so light has to meet black
// walls on its way, and rain would have to run uphill. Two noses fill the windows in the neck, one on each side of a rib.
// They end level with the neck's rim, 1.7 mm proud of its thin wall: shorter, and light would find a straight way.
// Put it in from inside. x points outward from the staff's axis, z = 0 is the middle of the windows.
// Print it in black on its flat inner face.
include <lib.scad>

bore = oc_neck_od / 2 - oc_neck_wall;
face = oc_vent_x;                       // flat, toward the inside: the fan sits on it
half = 15.5;
high = 20.2;
free = 0.15;                            // round the noses
way_y = [2.7, 13.1];                    // the channels, on each side of the middle
way_h = 4.2;                            // upright height of a channel
pitch = 5.8;
ways = 5;
bend = 35;                              // where they turn, from the axis
fan_hole = 24;                          // pitch of a 30 mm fan's holes. It has three; here are four, so it fits any way up

module way() {
    rise = bend - face;
    drop = 46 - bend;
    for (y = [way_y[1], -way_y[0]]) translate([0, y, 0]) rotate([90, 0, 0]) linear_extrude(way_y[1] - way_y[0])
        polygon([[face - 1, -1], [bend, rise], [46, rise - drop], [46, rise - drop + way_h], [bend, rise + way_h],
                 [face - 1, way_h - 1]]);
}

module crown_vent() {
    difference() {
        union() {
            intersection() {
                translate([0, 0, -high]) cylinder(h = 2 * high, r = bore - 0.2, $fn = fn_big);
                translate([face, -half, -high]) cube([20, 2 * half, 2 * high]);
            }
            intersection() {
                translate([0, 0, -high]) cylinder(h = 2 * high, r = oc_neck_od / 2 - 0.1, $fn = fn_big);
                for (y = [oc_vent_y[0], -oc_vent_y[1]]) translate([face, y + free, -oc_vent_h / 2 + free])
                    cube([20, oc_vent_y[1] - oc_vent_y[0] - 2 * free, oc_vent_h - 2 * free]);
            }
        }
        difference() {
            for (k = [0:ways - 1]) translate([0, 0, (k - (ways - 1) / 2) * pitch - way_h / 2 - 0.4]) way();
            // The fan's screws bite here.
            for (y = [-1, 1], z = [-1, 1]) translate([face - 1, y * fan_hole / 2, z * fan_hole / 2]) rotate([0, 90, 0])
                cylinder(h = 8, d = 5, $fn = fn_small);
            // And the upper one of the two from outside.
            translate([face - 1, oc_vent_screw[0], oc_vent_screw[1]]) rotate([0, 90, 0]) cylinder(h = 9, d = 4.4, $fn = fn_small);
        }
        for (y = [-1, 1], z = [-1, 1]) translate([face - 1, y * fan_hole / 2, z * fan_hole / 2]) rotate([0, 90, 0])
            hole(2.05, 7);
        for (s = [-1, 1]) translate([face + 1.5, s * oc_vent_screw[0], s * oc_vent_screw[1]]) rotate([0, 90, 0]) hole(2.05, 12);
    }
}

crown_vent();
