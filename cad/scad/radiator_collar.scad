// Finned radiator: an optional top section for the shaft, right under the camera ring.
//
// One piece of 6061, turned and slotted, then blasted and black anodised. The heat
// shoe screws to the bore behind the fins. Air enters the slots at the bottom and
// leaves through the open neck above them. Every fin edge that a hand can meet is
// a full half-round of fin_t / 2.
// z = 0 is the lower rim, at rad_z. It rests on nothing: the shaft tube goes up
// into the band, and the spigot goes up into the camera ring.
include <lib.scad>

fins_z = rad_band;                       // lower and upper ends of the fins
fins_top = rad_band + fin_len;
neck_top = fins_top + rad_neck;          // underside of the camera ring
collar_len = neck_top + socket_h;
bore_r = tube_id / 2;
root_r = fin_root / 2;
tip_r = fin_od / 2;
edge = fin_t / 2;                        // radius of the fin edges
socket_r = tube_od / 2 + rad_fit;
band_r = rad_band_od / 2;
slope = band_r - root_r;                 // 45 degrees, from the band to the slots' floor
shoe_z = rad_compute_z + 13 - rad_z;     // lower end of the heat shoe
seat_r = root_r - 0.4;                   // flat for the shoe's screw heads

// One fin on the +x side: a flat plate whose whole rim is round.
module fin() {
    c = fin_corner;
    flat = c - edge;
    in_r = root_r - 1.2;                 // buried in the wall
    translate([0, edge, 0]) rotate([90, 0, 0]) linear_extrude(fin_t) polygon(concat(
        [[in_r, fins_z + edge]],
        [for (a = [-90:15:0]) [tip_r - c + flat * cos(a), fins_z + c + flat * sin(a)]],
        [for (a = [0:15:90]) [tip_r - c + flat * cos(a), fins_top - c + flat * sin(a)]],
        [[in_r, fins_top - edge]]));
    translate([tip_r - edge, 0, fins_z + c]) cylinder(h = fin_len - 2 * c, r = edge, $fn = fn_small);
    for (z = [fins_z + edge, fins_top - edge]) translate([in_r, 0, z]) rotate([0, 90, 0])
        cylinder(h = tip_r - c - in_r, r = edge, $fn = fn_small);
    translate([tip_r - c, 0, fins_z + c]) rotate([90, 0, 0]) rotate(-90) fin_corner_edge(flat);
    translate([tip_r - c, 0, fins_top - c]) rotate([90, 0, 0]) fin_corner_edge(flat);
}

// Quarter turn of the same round edge.
module fin_corner_edge(r) {
    rotate_extrude(angle = 90, $fn = fn_small) translate([r, 0]) circle(r = edge, $fn = fn_small);
}

module radiator_collar() {
    difference() {
        union() {
            rotate_extrude($fn = fn_big) polygon([
                [socket_r + 0.8, 0], [band_r - 1, 0], [band_r, 1], [band_r, fins_z], [root_r, fins_z + slope],
                [root_r, neck_top - 0.2], [tube_od / 2, neck_top - 0.2], [tube_od / 2, collar_len - 1],
                [tube_od / 2 - 1, collar_len], [rad_spigot_id / 2, collar_len],
                [rad_spigot_id / 2, neck_top], [bore_r, neck_top - (bore_r - rad_spigot_id / 2)],
                [bore_r, rad_lap], [socket_r, rad_lap], [socket_r, 0.8]]);
            for (k = [0:fin_n - 1]) rotate((k + 0.5) * 360 / fin_n) fin();
        }
        // Heat shoe screws, M4 socket heads on small flats at the bottom of the front slot.
        for (z = [12, shoe_len - 12]) translate([seat_r, 0, shoe_z + z]) rotate([0, 90, 0]) {
            hole(7.6, 6);
            translate([0, 0, -10]) hole(tube_screw_d, 11);
        }
        // Camera ring screws, tapped M4 through the spigot.
        for (a = [60, 180, 300]) rotate(a) translate([bore_r - 4, 0, neck_top + 14]) rotate([0, 90, 0]) hole(3.3, 8);
    }
}

radiator_collar();
