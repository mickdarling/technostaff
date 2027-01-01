// Shapes shared by the parts of the modular grip. docs/MODULAR_GRIP.md
include <lib.scad>

// Part of a ring, centred on x.
module gr_seg(r0, r1, a, z0, z1) { translate([0, 0, z0]) sector(r0, r1, z1 - z0, -a, a); }

// A screw or a pillar that points at the shaft, at height z.
module gr_radial(z, x, d, l) { translate([x, 0, z]) rotate([0, 90, 0]) hole(d, l); }

// From a module's own axes into the two bays.
module gr_in_thumb_bay() { rotate(180) translate([0, 0, gr_bay_z]) children(); }
module gr_in_finger_bay() { translate([0, 0, -gr_bay_z]) rotate([180, 0, 0]) children(); }

// What a bay takes out of its sleeve, in a module's axes.
module gr_bay_room() {
    difference() {
        union() {
            gr_seg(gr_floor, 60, gr_bay_a + 0.4, -gr_fit, gr_bay + gr_fit);
            gr_seg(gr_floor, gr_floor + gr_tongue[1] + 0.3, gr_bay_a - 4, -gr_tongue[0] - gr_fit, 1);
        }
        gr_radial(gr_screw_z, gr_in, gr_pillar[0], gr_pillar[1] - gr_in);
    }
    gr_radial(gr_screw_z, gr_in + 0.6, 3.6, 10);                          // M2.5 insert, 4 mm long
    // The flat cable ends here with its gold pads, and lies on the silicone round the shaft.
    translate([gr_in - 2, -gr_contacts[0] / 2, gr_contacts[1]]) cube([4, gr_contacts[0], gr_contacts[2] - gr_contacts[1]]);
}
// The rim over the tongue, and a wall behind the far end.
// It stands back a little more than the rest, because a module leans out while its tongue goes in.
module gr_bay_rim() { gr_seg(gr_in, gr_rim, gr_bay_a + 0.4, -gr_bay_z, -0.45); }

// An empty module: a curved lid with a tongue at one end and a screw at the other, open toward the shaft.
module gr_shell(skin, wall = gr_wall) {
    difference() {
        union() {
            difference() {
                gr_seg(gr_floor + 0.1, skin, gr_bay_a, 0, gr_bay);
                gr_seg(gr_floor - 1, skin - wall, gr_bay_a - 3.4, 1.5, gr_bay - 1.5);
            }
            intersection() {
                gr_radial(gr_screw_z, gr_floor + 0.1, 10.4, 20);
                gr_seg(gr_floor + 0.1, skin, gr_bay_a, 0, gr_bay);
            }
            gr_seg(gr_floor + 0.1, gr_floor + gr_tongue[1], gr_bay_a - 5, -gr_tongue[0], 1);
        }
        gr_radial(gr_screw_z, gr_floor - 1, gr_pillar[0] + 0.5, gr_pillar[1] + 0.1 - gr_floor + 1);
        gr_radial(gr_screw_z, 20, 2.8, 40);
        // The head sits 1.5 mm over the pillar, whatever the skin.
        translate([gr_pillar[1] + 0.9, 0, gr_screw_z]) rotate([0, 90, 0]) {
            cylinder(h = 1.1, d1 = 2.8, d2 = 5, $fn = fn_small);
            translate([0, 0, 1.1]) hole(5, 20);
        }
    }
}

// Ring of the sleeve between two heights, with the two seams left open.
module gr_tube(z0, z1) { translate([0, 0, z0]) difference() { cylinder(h = z1 - z0, r = gr_out, $fn = fn_big); translate([0, 0, -1]) cylinder(h = z1 - z0 + 2, r = gr_in, $fn = fn_big); } }
// Everything on one side of the seam.
module gr_half(front) { translate([front ? gr_seam : -80 - gr_seam, -80, -150]) cube([80, 160, 300]); }
module gr_sides() { children(); mirror([0, 1, 0]) children(); }

// Two blocks that the clamp screw pulls together, before they are cut at the seam.
module gr_cheek(z0, z1, l) {
    intersection() {
        translate([0, 0, z0]) cylinder(h = z1 - z0, r = gr_cheek[0], $fn = fn_big);
        translate([-l, gr_in, z0]) cube([2 * l, 20, z1 - z0]);
    }
}
// Clamp screw along x: its head in the front half, an M3 insert in the back half.
module gr_clamp(y, z, head, d = 3.4, head_d = 6, insert = 4) {
    translate([0, y, z]) rotate([0, 90, 0]) hole(d, 30);
    translate([head, y, z]) rotate([0, 90, 0]) hole(head_d, 30);
    translate([-9, y, z]) rotate([0, 90, 0]) hole(insert, 10);
}
