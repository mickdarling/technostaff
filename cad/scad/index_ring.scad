// Index ring: the turning half of the puck under the crown. The neck is screwed to it.
//
// Forty-eight grooves in its bore make a click every 7.5 degrees. A curved groove in its underside runs
// over the base's pin and ends the travel. z = 0 is the top of the camera ring; the ring floats 0.2 mm above
// the base's flange, on a thin sliding washer. Turn it from 6061 and mill the grooves.
include <lib.scad>

low = ix_flange + 0.2;
seat = ix_h - ix_lip_t - 0.2;           // the cap's lip rests here
end = ix_stop + 2.5;                    // half the pin's width as an angle

module index_ring() {
    difference() {
        rotate_extrude($fn = fn_big) polygon([
            [ix_run, low], [body_r, low], [body_r, ix_h - 0.6], [body_r - 0.6, ix_h], [ix_lip_r + 0.2, ix_h],
            [ix_lip_r + 0.2, seat], [ix_run, seat]]);
        for (k = [0:ix_clicks - 1]) rotate(k * 360 / ix_clicks)
            translate([ix_run + 0.4, 0, low - 1]) rotate(45) translate([-0.85, -0.85, 0]) cube([1.7, 1.7, ix_h]);
        for (a = [45:90:315]) rotate(a) translate([collar_bolt_r, 0, ix_h - 7.6]) hole(4.0, 9);
        translate([0, 0, low - 1]) sector(ix_stop_r - 1.8, ix_stop_r + 1.8, 2.6, 180 - end, 180 + end);
    }
}

index_ring();
