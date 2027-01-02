// G1 v1.4-H · COLD FIT STUDY. Local z = 0 at the split. All dimensions in mm.
// OpenSCAD preview: slide the keeper first, then lift the upper assembly.
// The button, secondary keeper catch, bond joints and cable boot are not modeled.
include <params.scad>
withdraw = 0;
lift = 0;
half_span = 22;
pilot_h = 18;
pilot_d = carbon_id - 0.5;
bore = 40;
outside = 64;
groove_d = 57;
groove_z = 7;
groove_w = 3.6;

module band() {
    difference() {
        cylinder(d = outside, h = half_span, $fn = 96);
        translate([0, 0, -1]) cylinder(d = tube_od + 0.4, h = half_span + 2, $fn = 96);
        translate([0, 0, groove_z - groove_w / 2]) difference() {
            cylinder(d = outside + 1, h = groove_w, $fn = 96);
            translate([0, 0, -1]) cylinder(d = groove_d, h = groove_w + 2, $fn = 96);
        }
    }
}

// The inner pilot stays on the base. A single external dog sets the crown's clocking.
module base_band() {
    rotate([180, 0, 0]) band();
    translate([26.5, -2.5, -1]) cube([4, 5, 5]);
}

module pilot() {
    translate([0, 0, -half_span]) difference() {
        cylinder(d = pilot_d, h = half_span + pilot_h, $fn = 96);
        translate([0, 0, -1]) cylinder(d = bore, h = half_span + pilot_h + 2, $fn = 96);
    }
}

module grip_band() {
    difference() {
        band();
        translate([26.2, -2.8, -1]) cube([4.6, 5.6, 5.3]);
    }
}

// Two parallel U plates linked outside the sleeve. The open end faces +x.
// Translation along -x frees both halves without turning the cable or the optics.
module keeper() {
    union() {
        for (z = [-groove_z, groove_z]) translate([0, 0, z - 1.5]) difference() {
            translate([-37, -34, 0]) cube([43, 68, 3]);
            translate([0, 0, -1]) cylinder(d = 58, h = 5, $fn = 96);
            translate([0, -29, -1]) cube([8, 58, 5]);
        }
        translate([-37, -11, -8.5]) cube([4, 22, 17]);
    }
}

module shaft(z) {
    translate([0, 0, z]) difference() {
        cylinder(d = tube_od, h = 28, $fn = 96);
        translate([0, 0, -1]) cylinder(d = carbon_id, h = 30, $fn = 96);
    }
}

color("#314b61") { base_band(); shaft(-28); }
color("#bdcad2") pilot();
color("#158375") translate([0, 0, lift]) { grip_band(); shaft(0); }
color("#d96232") translate([-withdraw, 0, 0]) keeper();
