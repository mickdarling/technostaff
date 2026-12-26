// Home dock, socket: a plain sleeve that holds the bottom of the staff upright.
//
// Two rubber cords in its bore take up the play, so the staff does not rock. The
// mouth is flared to lead the tip in. z = 0 stands on the steel base.
include <lib.scad>

sleeve_r = dock_sleeve_od / 2;
bore_r = tube_od / 2 + dock_fit;
flange_r = dock_flange_d / 2;
flange_t = 9;
fillet = 5;
lead = 3;

module dock_socket() {
    difference() {
        rotate_extrude($fn = fn_big) polygon(concat(
            [[bore_r, 0], [flange_r - 1, 0], [flange_r, 1], [flange_r, flange_t - 1], [flange_r - 1, flange_t]],
            [for (a = [270:-15:180]) [sleeve_r + fillet + fillet * cos(a), flange_t + fillet + fillet * sin(a)]],
            [[sleeve_r, dock_depth - 1], [sleeve_r - 1, dock_depth], [bore_r + lead, dock_depth], [bore_r, dock_depth - lead]]));
        for (z = [14, dock_depth - 16]) translate([0, 0, z]) cylinder(h = cord_w, r = bore_r + cord_deep, $fn = fn_big);
        for (a = [45:90:315]) rotate(a) translate([dock_bolt_r, 0, -1]) hole(4.2, flange_t + 5);
    }
}

dock_socket();
