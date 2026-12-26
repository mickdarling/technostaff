// Service cap: closes the shaft from below and carries the charging socket.
//
// Remove three screws and the battery and safety stack slides out. The socket is
// underneath on purpose: the staff has to lie down to charge, and the plug breaks
// the laser's enable loop. z = 0 is the outer face, flush with the hub.
include <lib.scad>

cap_h = 26;
plug_r = 23.3;

module service_endcap() {
    difference() {
        rotate_extrude($fn = fn_big) polygon([
            [0, 0], [cap_r - 0.5, 0], [cap_r, 0.5], [cap_r, cap_lip], [cap_r - cap_cone, cap_lip + cap_cone],
            [plug_r, cap_lip + cap_cone], [plug_r, cap_h - 1], [plug_r - 1, cap_h], [0, cap_h]]);
        // Hollow plug, with a deck that carries the socket well inside the rim.
        translate([0, 0, 14]) cylinder(h = cap_h, r = 20.8, $fn = fn_big);
        translate([0, 0, -1]) cylinder(h = 12, r = 12.5, $fn = fn_big);
        hole(16.2, 40);                                          // GX16-4 panel socket
        for (a = [30, 150, 270]) rotate(a) translate([28.2, 0, 0]) mirror([0, 0, 1]) countersunk(3.4, 6.0, 9);
    }
}

service_endcap();
