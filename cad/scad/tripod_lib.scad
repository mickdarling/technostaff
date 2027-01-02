// G1 v1.3-H: three spring-loaded legs that a foot pushes out. docs/FREESTANDING_LEGS.md
//
// A collar clamped low on the shaft carries three hinges. A sleeve above it, with a strut to each leg, slides down and opens
// them. A catch on the collar hooks over a pin on the sleeve. Dimensions in the plane of a leg are the same as in
// sim/tripod.py, in millimetres here. tp_t is how far the legs are open, in degrees from straight up.
include <lib.scad>

tp_low = 121;           // lower face of the collar, above the staff's tip: the dock takes 110 mm of the shaft
tp_ring = [33.5, 15];   // the collar's ring: outer radius, height
tp_fit = 0.1;           // on the radius, before the clamp is closed
tp_slide = 0.5;         // the sleeve's, on the radius. Half of it is a strip of slippery tape
tp_a = [0, 120, 240];   // the legs: one ahead, two behind, so that whoever steps on the pedal stands between two
tp_reach = 500;         // from the staff's axis to where a foot touches the floor
tp_lift = 5;            // the open legs hold the tip this far off the floor
tp_hinge = [31, 156];   // radius, height
tp_off = 7;             // a leg's axis, outside its hinge
tp_arm = 90;            // along the leg, from the hinge to the strut's pin
tp_strut = 110;
tp_strut_w = 12;
tp_strut_t = 3;         // aluminium sheet
tp_strut_y = 8.6;       // its inner face, beside the leg
tp_sleeve_r = 32.5;     // the strut's upper pin
tp_post = [2, 10];      // the cord's pin on the collar, from the hinge: out, up
tp_guide = [4.8, 18];  // a pin in the leg that the cord bends over: out, and along the leg
tp_pin = 5;             // steel pins
tp_post_d = 3;          // and the guide
tp_cord_d = 1.4;        // braided polyethylene
tp_tube = [15.875, 1.473];      // legs: 5/8 in, 0.058 in wall
tp_ball = 11;           // rubber foot, radius
tp_lug = 8;             // thickness of the collar's hinge lugs; the leg's fork goes round them
tp_fork = [8.4, 16.8];  // between its cheeks, and over them
tp_socket = [12, 40, 19.5];     // the fork's socket: from, to along the leg, and across
tp_tube_at = 22;        // where the tube begins in it, beyond the guide

tp_spring = [1.55, 9.55, 147.6, 65];    // Century 12341: wire, coil, length inside the hooks when slack, and how far it is stretched with the legs folded
tp_anchor = 330;        // the pin that holds its far end, along the leg
tp_cord_at = tp_off + tp_pin / 2 + tp_cord_d / 2 + 0.2;    // the cord passes the strut's pin on its outer side

// The legs' plane: from the hinge to the middle of an open foot.
tp_fx = tp_reach - tp_hinge[0];
tp_fz = tp_ball - tp_lift - tp_hinge[1];
tp_len = sqrt(tp_fx * tp_fx + tp_fz * tp_fz - tp_off * tp_off);
tp_open = atan2(tp_fx, tp_fz) - atan2(tp_off, tp_len);

function tp_on_leg(t, s) = [tp_hinge[0] + s * sin(t) + tp_off * cos(t), tp_hinge[1] + s * cos(t) - tp_off * sin(t)];
function tp_sleeve_at(t) = let (p = tp_on_leg(t, tp_arm)) p[1] + sqrt(tp_strut * tp_strut - (p[0] - tp_sleeve_r) * (p[0] - tp_sleeve_r));
function tp_strut_a(t) = let (p = tp_on_leg(t, tp_arm)) atan2(tp_sleeve_r - p[0], tp_sleeve_at(t) - p[1]);

// The cord's straight piece, from the guide to the collar's pin, as the leg sees it: [out, along].
function tp_post_in(t) = [tp_post[0] * cos(t) - tp_post[1] * sin(t), tp_post[0] * sin(t) + tp_post[1] * cos(t)];
function tp_bend(t) = let (d = tp_guide - tp_post_in(t)) atan2(d[0], d[1]) + asin((tp_post_d + tp_cord_d) / 2 / norm(d));
function tp_leaves(t) = tp_guide + (tp_post_d + tp_cord_d) / 2 * [cos(tp_bend(t)), -sin(tp_bend(t))];
function tp_cord(t) = norm(tp_leaves(t) - tp_post_in(t)) + (tp_post_d + tp_cord_d) / 2 * tp_bend(t) / 57.29578;

// The catch, between two legs. Seen from the side: radius, height.
tp_catch_a = 60;
tp_catch_pin = [35.5, -24];     // on the sleeve, from the struts' pins
tp_pawl = [34.5, 145];          // what the hook turns on, on the collar. Inside the pin: the load pulls it shut
tp_pawl_y = 4;          // inner faces of the two hooks
tp_pawl_t = 3;          // steel sheet
tp_over = 1.5;          // the sleeve can go this far past the catch
tp_lip = 0.8;           // and has to go this far before the hooks let go
tp_toe = 60;            // how far out a toe finds them

tp_skirt = tp_low + tp_ring[1] - tp_sleeve_at(tp_open) + tp_over;       // the sleeve's lower end, from the struts' pins
tp_sleeve_top = 20;
tp_sleeve_wall = 2.5;
tp_sleeve_in = tube_od / 2 + tp_slide;
tp_sleeve_out = tp_sleeve_in + tp_sleeve_wall;
tp_window = [11.9, -15];        // in the skirt, for hinges and struts: half its width, its upper end
tp_lugs = [12.1, 18.1];         // for the struts' upper pins
tp_pedal = [54, 30, 8, 5];      // outer edge, half its width in degrees, height above the pins, thickness
tp_clamp_a = 300;
tp_clamp = [39.5, 46];  // the clamp's M4 screw, and the outer edge of its two blocks

tp_rest = 5;            // a rubber ring round the shaft, for the folded legs to rest on
tp_rest_z = 600;
