// Lower sleeve of the modular grip. The half with the fingers' bay and the half for the palm turn together round the
// shaft when the two screws in the foot ring are loose, and that fits them to a left or a right, a small or a large
// hand. Drawn with the bay straight ahead. docs/MODULAR_GRIP.md
include <grip_lib.scad>

module gr_lower_body() {
    difference() {
        union() {
            gr_tube(gr_low, -0.4);
            // The lip that the upper sleeve holds.
            translate([0, 0, -1]) difference() {
                cylinder(h = 2.2, r = gr_floor - 0.1, $fn = fn_big);
                translate([0, 0, -1]) cylinder(h = 5, r = gr_in, $fn = fn_big);
            }
            // The foot ring, with edges broken for the hand above it.
            translate([0, 0, gr_low]) difference() {
                rotate_extrude($fn = fn_big) polygon([[gr_in + 1, 0], [gr_ring[0] - 2, 0], [gr_ring[0], 2], [gr_ring[0], gr_ring[1] - 2.4],
                                                     [gr_ring[0] - 2.4, gr_ring[1]], [gr_in + 1, gr_ring[1]]]);
                translate([0, 0, -1]) cylinder(h = 20, r = gr_in, $fn = fn_big);
            }
        }
        for (a = [0, 30, 120, 150, 180, 210, 240, 330]) rotate(a) translate([gr_ring_hole[1], 0, gr_low - 1]) hole(gr_ring_hole[0], 20);
        gr_sides() gr_clamp(gr_clamp_y - 0.4, gr_low + gr_ring[1] / 2, 7.5, 2.9, 4.9, 3.6);
    }
}

module grip_bay_half() {
    difference() {
        union() {
            difference() {
                intersection() { gr_lower_body(); gr_half(true); }
                gr_in_finger_bay() gr_seg(gr_floor, 60, gr_bay_a + 0.4, -gr_fit, gr_bay + gr_fit);
            }
            intersection() { gr_in_finger_bay() gr_bay_rim(); translate([0, -40, -10]) cube([50, 80, 9.6]); }
            gr_in_finger_bay() gr_radial(gr_screw_z, gr_in + 0.2, gr_pillar[0], gr_pillar[1] - gr_in - 0.2);
        }
        gr_in_finger_bay() gr_bay_room();
        // The flat cable comes down beside the bay and crosses under its floor to the pads.
        rotate(-gr_duct_a) gr_seg(gr_in - 1, gr_floor, 8, -gr_bay_z - 47.5, 5);
        rotate(-gr_duct_a / 2) gr_seg(gr_in - 1, gr_in + 0.5, gr_duct_a / 2, -gr_bay_z - 47.5, -gr_bay_z - 40.5);
    }
}
module grip_palm_half() { intersection() { gr_lower_body(); gr_half(false); } }

grip_bay_half();
grip_palm_half();
