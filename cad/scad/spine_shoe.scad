// Heat shoe of the thermal spine: the ordinary shoe with two heat pipes through it.
//
// The pipes are soldered in, so shoe, pipes and compute sled slide out of the shaft
// together. z runs up the shaft from the shoe's lower end.
include <lib.scad>
use <heat_shoe.scad>

module spine_shoe() {
    difference() {
        heat_shoe();
        for (s = [-1, 1]) rotate(s * sp_pipe_a) translate([sp_pipe_r, 0, -1])
            cylinder(h = shoe_len + 2, d = sp_pipe_d + sp_pipe_fit, $fn = fn_hole);
    }
}

spine_shoe();
