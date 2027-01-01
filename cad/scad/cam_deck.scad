// Cam deck: the flashlight crown's deck for a pan motor that is turned toward the cable's fin. z = 0 is its underside.
include <lib.scad>
use <axial_deck.scad>

module cam_deck() { axial_deck(cc_motor_a); }

cam_deck();
