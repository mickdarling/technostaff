// Ferrule: closes the bottom of the legless staff, flush with the shaft.
//
// A rubber ring is glued to its lower face and wears instead of the metal. The
// charging contacts sit in a recess inside that ring, 6 mm clear of the floor, as
// concentric gold rings on a small circuit board: any way round will dock.
// Three flush screws, and the battery and safety stack slides out. The mouth is
// wider at the top, where the charging wires pass over to the back of the battery.
// z = 0 is the lower metal face, at tip_t on the staff.
include <lib.scad>

shoulder = tube_z - tip_t;                // the tube stands on this ledge
plug_r = tube_id / 2 - 0.1;
ferrule_len = ferrule_top_z - tip_t;
floor_t = 7;

module ferrule() {
    difference() {
        rotate_extrude($fn = fn_big) polygon([
            [0, 0], [tube_od / 2 - 1, 0], [tube_od / 2, 1], [tube_od / 2, shoulder], [plug_r, shoulder],
            [plug_r, ferrule_len - 1], [plug_r - 1, ferrule_len], [0, ferrule_len]]);
        translate([0, 0, floor_t]) cylinder(h = ferrule_len, r = ferrule_bore / 2, $fn = fn_big);
        translate([0, 0, ferrule_len - 8]) cylinder(h = 9, r = ferrule_bore / 2 + 2, $fn = fn_big);
        // Contact board, flush with the metal, and room for its solder joints.
        translate([0, 0, -1]) cylinder(h = 1 + contact_t, d = contact_d + 0.3, $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = 1 + contact_t + 2, d = contact_d - 6, $fn = fn_hole);
        hole(8, 20);                                          // charging wires
        for (a = [60, 180, 300]) rotate(a) translate([plug_r - 6, 0, ferrule_screw_z - tip_t]) rotate([0, 90, 0])
            hole(2.5, 10);
    }
}

ferrule();
