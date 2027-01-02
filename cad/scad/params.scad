// Technostaff: every shared dimension, in millimetres.
//
// Change a number here, run `python3 cad/generate_parts.py`, and the meshes,
// drawings, weights and fit checks all follow. Any part file also opens in
// OpenSCAD by itself.
//
// Axes: z runs up the staff from the floor. x points out along the beam and y
// lies along the mirror's tilt axis. Names ending in _z are heights on the staff.

// ---- roundness -------------------------------------------------------------
fn_big = 128;    // shells, tubes, bearing seats
fn_hole = 48;    // ports and medium bores
fn_small = 24;   // screw holes

// ---- fits (added to a radius or a gap, per side) -----------------------------
fit_slide = 0.25;   // printed parts that slide together
fit_press = 0.00;   // reamed or test-fitted seats

// ---- options -----------------------------------------------------------------
v13 = 0;            // G1 v1.3 study. Retain legacy geometry for archived drawings.
radiator = 0;       // 1 fits the finned top section and moves the computer and stop to suit
spine = 0;          // 1 fits blades through a carbon shaft and moves the computer and key to suit
crown = 0;          // 1 fits the open crown that stands still, instead of the turning head

// ---- optics: docs/ARCHITECTURE.md section 4 ---------------------------------
tilt_z = 1650;          // tilt axis, eye level
pivot_drop = 60;        // scanner to tilt axis
mirror_size = 75;       // square first-surface mirror, stock size; 71 mm clear aperture
mirror_t = 3;
mirror_shift = 10;      // reflector centre toward its far edge
tilt_stop_up = 55;      // hard stops, degrees of beam elevation
tilt_stop_down = -55;

// ---- Ultimems HD309U2 module, from the HD309D1-H1 and HD309 outline drawings --
mod_len = 52.0;
mod_wid = 38.4;
mod_thk = 15.2;
mod_head = 1.55;        // screw heads above the label face
mod_pivot_end = 10.52;  // scanner below the exit end
mod_pivot_side = 8.80;  // scanner from the near side
mod_pivot_base = 6.70;  // scanner above the base plate
mod_pin_end = 13.50;    // locating hole below the exit end
mod_pin_side = 6.60;    // locating hole from the near side
mod_pin_pitch = 30.50;  // locating hole to slot
mod_pin_d = 2.0;

// ---- filter, beam camera ------------------------------------------------------
filter_d = 25;          // OD 0.5 absorptive glass
filter_t = 2.0;         // Edmund 48-089, from its catalogue table. Measure it: some OD 0.5 glass is 3 mm
filter_y = 0.9;         // centre of the glass, from the scanner
filter_h = 8.0;         // and above the end of the cradle
filter_tilt = 5;        // degrees; sends its reflection off the scanner
filter_screw_y = [-10.8, 26.6];  // its holder's screws into the cradle
beam_cam_offset = 22;   // lens axis from the scanner, along -y
beam_cam_board = 25;    // square board
beam_cam_pcb = 26;      // board height above the head base
oc_shelf_screw = [24, -25, -18.6];  // the open crown's camera shelf: x of both screws, and y of each

// ---- crown head -----------------------------------------------------------------
head_od = 139.7;        // 5.5 in tube
head_wall = 3.175;      // 0.125 in tube wall
head_z = 1541;          // underside of the head base
head_h = 196;
roof_t = 4;
glass_t = 2.0;          // anti-reflection picture glass
glass_w = 95;
glass_land = 48.8;      // x of the face the glass is bonded to
glass_gap = 0.2;        // adhesive
base_t = 5;
base_clear = 0.6;       // base to shell, on the radius
shell_bolt_r = 61;
shell_bolt_a = [52, -52, 128, -128];

// ---- pan stage ---------------------------------------------------------------------
body_od = 76;           // pan housing and camera collar
body_wall = 4;
pan_z = 1440;
pan_h = 100;
pan_floor = 4;
motor_d = 40;           // iPower GM3506
motor_h = 17.8;         // bare motor, tilt axis
motor_h_enc = 25.8;     // with AS5048A encoder, pan axis
motor_shaft_d = 12;
motor_bolt_r0 = 8.9;    // slots cover bolt circles from 2*r0 to 2*r1:
motor_bolt_r1 = 13.0;   // the maker does not publish the pattern, so measure first
low_brg = [40, 52, 7];  // 6808ZZ, like the next: rubber seals would drag more than the motor pushes
top_brg = [45, 58, 7];  // 6809ZZ
low_brg_z = 1472;
top_brg_z = 1529;
hub_bolt_r = 18.75;     // head base to spindle
hub_bolt_a = [35, -35, 90, -90, 128, -128];
spindle_bore = 30;
cable_slot = 22;        // width of the flat-cable channel

// ---- camera collar -------------------------------------------------------------------
collar_z = 1308;
collar_h = 132;
ring_z = 1420;          // camera axis height
ring_r = 35;            // entrance pupil radius
lens_head_d = 16.5;     // clearance for an M12 fisheye head
cam_pcb_r = 18;         // front face of each ring camera board
cam_holes = [21, 12.5]; // Raspberry Pi camera pattern; check against the kit
hub_board = [55, 65, 1.6];  // Arducam four-camera board: width, height, thickness
collar_bolt_r = 30.5;
tof_z = 1452;           // time-of-flight ring

// ---- shaft ----------------------------------------------------------------------------
tube_od = 50.8;         // 2 in
tube_wall = 1.651;      // 0.065 in; 1.245 (0.049 in) for the light staff
tube_id = tube_od - 2 * tube_wall;
tube_z = 18;
tube_top_z = 1336;
sled_r = tube_id / 2 - 0.55;  // everything that slides inside
tube_screw_d = 4.3;     // M4, into rivet nuts in the tube
switch_d = 16.2;        // emergency stop and arming key, both 16 mm panel switches
rad_stop_z = 1030;      // with the radiator the grip is below it
stop_z = radiator ? rad_stop_z : 1283;   // top of the grip, at the back
sp_key_z = v13 ? 865 : 905;         // with the thermal spine it sits between the two rows of blades
key_z = spine ? sp_key_z : 850;   // clear of the battery and compute bays in every variant
saddle_od = 24;
saddle_min = 3.5;       // thinnest point of a switch saddle: the thread that holds the switch
saddle_tap = 15.0;      // tapping hole for M16 x 1. Measure the switch's own thread first

// ---- battery -----------------------------------------------------------------------------
cell_d = 21.55;         // 21700
cell_l = 70.15;
cell_gap = 0.35;        // sleeve and clearance, on the diameter
sled_flat = 16.4;       // flat back: prints without support and leaves an air channel
battery_len = 152;
battery_z = 44;

// ---- safety and compute bays -----------------------------------------------------------------
safety_len = 130;
safety_z = 348;         // on top of two battery sleds
compute_len = 200;
rad_compute_z = 1100;   // inside the radiator
sp_compute_z = 482;     // below the blades, so that heat has only to rise
compute_z = radiator ? rad_compute_z : spine ? sp_compute_z : 950;
shoe_len = 60;
shoe_flat = 11;         // x of the face that touches the processor's thermal pad
shoe_r = tube_id / 2 - 0.2;  // closes on the tube wall when its screws pull

// ---- circuit boards and wiring: docs/ELECTRICAL_AND_HARNESS.md -----------------------------------
ilk_board = [39, 100, 1.6];   // interlock board, on the beam side of the safety sled
ilk_x = -1.5;           // its back face
ilk_z = 17;             // above the sled's lower end, so that plugs fit below it
relay_size = [16.5, 25, 53.3];  // Panasonic SF2D-DC5V
relay_y = -15.5;        // off centre: leaves a strip for the battery's plug
bms_size = [5, 37, 68];
head_board = [1.6, 34, 40];   // upright on two brackets, behind the projector
head_board_x = -44;
ring_board = [1.6, 52, 40];   // in its own grooves, beside the four-camera board
ring_board_x = -10.8;
reed_size = [10.5, 2.1];    // glass of a reed switch: length, diameter
esc_size = [9, 30, 41]; // motor driver, strapped to the back of its interface board
notch_x = -18.4;        // where the wiring passes the compute sled
notch_d = 9.4;
loom_side = 12.8;       // and how far off centre it passes the key and the stop button
loom_safe = [8.0, 7.0]; // interlock's own bundle: below the computer, and above it
loom_work = 8.75;       // the computer's bundle
eye_size = [2.7, 7.2, 4.2];   // TCRT1000 light sensor that looks for the filter's edge
diode_size = [5.4, 3.2, 4.3]; // BPW34, looking across the space under the glass

// ---- finned radiator, an option: docs/THERMAL_RADIATOR.md --------------------------------------
fin_n = 16;
fin_t = 2.0;            // edges are full half-rounds, R1.0
fin_len = 200;
fin_root = 52;          // diameter of the slots' floor
fin_od = body_od;       // flush with the camera ring
fin_corner = 6;         // at both ends of each fin
rad_neck = 13;          // open neck above the fins, where the warm air leaves
rad_band = 40;          // plain band below them, over the lower tube
rad_band_od = 57.2;     // as the foot's column
rad_lap = 38;           // the lower tube goes this far in
rad_fit = 0.15;         // on the radius, for the adhesive
rad_spigot_id = 43.5;   // thicker wall for tapped holes; the cables pass
carbon_id = 47.625;     // 1.875 in bore of the stock carbon tube
socket_h = tube_top_z - collar_z;        // depth of the camera ring's socket
rad_z = collar_z - rad_neck - fin_len - rad_band;

// ---- thermal spine, an option: docs/THERMAL_SPINE.md ---------------------------------------------
sp_n = 8;               // blades round the shaft; one points along the beam
sp_t = 2.0;             // sheet; edges are full half-rounds, R1.0
sp_od = v13 ? 88 : body_od;        // over blade tips, wider than the camera ring on v1.3
sp_len = v13 ? 120 : 160;           // one blade, and one row
sp_corner = 6;
sp_slot = 2.4;          // slot in the carbon: 0.2 of insulating glue on each side of the blade
sp_over = 20;           // the collar goes on this far past each end of the slots
sp_z = v13 ? [690, 880] : [690, 920];      // lower rims of the two collars
sp_fit = 0.15;          // on the radius, for glue with 0.1 mm glass beads
sp_glue = 0.1;          // each side of a blade's foot
sp_wall = 1.8;          // the ring between the ribs
sp_seat = 2.0;          // how deep a foot goes into the ring
sp_rib = 1.5;           // metal under the foot
sp_rib_w = 5.0;
sp_pipe_d = 6;          // heat pipes, copper and water, sintered wick
sp_pipe_len = v13 ? 540 : 600;      // the longest a maker lists
sp_pipe_fit = 0.15;     // on the diameter: solder in the shoe, grease in the collars
sp_pipe_wall = 1.2;
sp_pipe_a = 22.5;       // degrees either side of the front, half way between two blades
sp_pipe_r = 19.0;

// ---- open crown, an option: docs/OPEN_CROWN.md ---------------------------------------------------
// Heights beginning with oc_ count from the tilt axis, except oc_foot_z.
oc_across = 150;        // over the fins and the deck
oc_count = v13 ? 3 : 4;
oc_pitch = 360 / oc_count;
oc_fin_a = oc_pitch / 2;
oc_fin_t = 2.0;         // stainless sheet; edges are full half-rounds, R1.0
oc_fin_in = 60;         // inner edge: the turning yoke passes inside it
oc_waist = 6;           // what is left of a fin at the mirror's height: its inner edge is hollow there
oc_paint = 0.1;         // matt black, on each face
oc_cable_fin = v13 ? 1 : 2;       // counted from the first. Behind the stop, not hollow, and every cable is on it
oc_film = 0.4;          // flat cable and black film on each of its faces
oc_foot_z = 1535;       // lowest corner of a fin
oc_neck_od = 84;        // wide enough for the beam camera beside the projector
oc_neck_wall = 4;
oc_rim = -52;           // top of the neck
oc_vent_z = [130, 58];  // middles of the windows for the air, above pan_z: in at the front, out at the rear
oc_vent_y = [1.8, 14];  // each window, from and to, beside the rib in the middle
oc_vent_h = 30;
oc_vent_x = 29.7;       // inner face of the two vents, from the axis
oc_vent_screw = [8, 17.8];  // M2.5 from outside: one up on one side, one down on the other
oc_fan = [10, 30, 30];  // the fan stands on the front one
oc_mirror = [80, 60];   // cut from stock glass: along the slope, along the axis
oc_corner = 14;         // cut off each corner, so that the mirror turns inside the fins
oc_shift = 15;          // its centre, up the slope from the axis
oc_floor = 92;          // underside of the hub, where the fins' shoulders meet it
oc_floor_t = 3;
oc_hub_h = 18;          // to the underside of the deck
oc_deck_t = 3;
oc_brg_z = 65;          // underside of the thin bearing round the pan motor, a 6809ZZ
oc_video = [-3, -5];    // the video board moves this far in y and z, to fit the round neck
oc_skirt = 7;           // depth of the lid's skirt: the laser must be off before the lid has risen this far
oc_magnet = [2, 2];     // across, along: lies in the skirt, pointing along the reed switches
oc_magnet_r = 35.8;
oc_reed_r = 35.4;       // middle of the two switches, side by side on the wall of the neck
oc_reed_drop = 5.0;     // from the middle of the magnet down to them; set on the bench before they are glued
oc_board = [38, 26, 1.6];   // crown board, in the hub
oc_boss = 2.5;              // height of the two posts it is screwed to
oc_board_at = [-16, -37];   // its middle: between a motor driver and the cables' fin, clear of the camera cable's slot
oc_post_x = 52;         // front of a deck camera's board
oc_stop = [oc_fin_a + oc_pitch * oc_cable_fin, 5];     // the mirror cannot face this way, behind a rear fin: azimuth, and degrees to each side
oc_stop_r = [45, 52];   // the two lugs that see to it, one on the yoke and one under the hub
oc_stop_z = 66;         // lower end of the hub's lug, above the bar of the yoke and below its rim

// ---- flashlight crown, a study: docs/AXIAL_FLASHLIGHT_MODE.md --------------------------------------
// The open crown with a hole through its top. Heights beginning with ax_ count from the crown's own tilt axis, tilt_z.
ax_drop = 16;           // the mirror tilts about an axis this far below tilt_z
ax_back = 12;           // the silvered face is this far behind that axis, so that the whole tray can stand beside the beam
ax_glass = 70;          // length of the glass, 10 mm less than the open crown's: parked, it must clear the lid
ax_shift = 21;          // its centre, up the slope from the axis
ax_park = 114;          // a beam's elevation that no light reaches: the mirror stands on edge, 12 degrees off upright
ax_stop_up = 118;       // hard stop beyond it
ax_wide = 39;           // the raster, degrees along y with the mirror at pan 0
ax_high = 23;           // and along x
ax_gap = 1.5;           // everything that stands still keeps this far from the raster's edge
ax_ring_z = 62;         // underside of the ring that carries the mirror
ax_ring_in = [50.6, 51.8, 53.0];  // its bore at ax_ring_z, 8 mm higher, and at its top
ax_ring_h = 14;
ax_wall_r = 53.4;       // inside of the channel for the flat cable
ax_shelf_r = 57.4;      // the cable lies on this rim
ax_v_r = 57.1;          // edge that runs in the rollers' grooves
ax_v_z = 73;            // its height
ax_v_half = 3;          // half its height; its flanks are at 45 degrees
ax_v_flat = 0.8;        // blunt edge
ax_lug = [54, 56.9];    // pan stop on the ring, radii
ax_lug_top = 80.5;
ax_skirt = [58.2, 59.5];        // outside of the cable's channel, inside the fins
ax_skirt_z = 62.5;
ax_roller = [3, 12, 4]; // V623ZZ: bore, outside, width
ax_roller_d = 9.5;      // bottom of its groove. Measure it
ax_roller_r = 62.25;
ax_roller_a = v13 ? [48, 126, 234, 312] : [54, 126, 234, 306];      // clear the fin tabs
ax_wheel_r = 7;         // over the rubber of the friction wheel
ax_wheel_z = [70.4, 75.6];
ax_motor_x = -ax_v_r - ax_wheel_r;      // the crown's own pan motor, now beside the beam
ax_motor_z = oc_floor + oc_hub_h - motor_h_enc;  // its rotor face; the still end is under the deck
ax_bulge = 2.4;         // wall round it
ax_board = [24, 56, 12];        // both motor drivers and the crown board on one board, in front
ax_board_x = 41;
ax_cam = [51, 29];      // camera that looks along the staff
ax_tof = [50, -28];     // and the distance sensor beside it
ax_trigger_z = 1205;    // three-position enabling switch, under the front hand's fingers

// The puck between the camera ring and the crown: turned by hand, it clicks.
ix_h = 14;
ix_flange = 4;
ix_spigot = [18, 25];
ix_run = 25.2;          // bore of the ring that turns
ix_clicks = 48;         // 7.5 degrees each
ix_stop = 95;           // degrees to either side
ix_stop_r = 35;
ix_lip_r = 27.4;         // of the cap that holds the ring down
ix_lip_t = 3;

// ---- cam crown, a study: docs/CAM_CROWN.md ---------------------------------------------------------
// The flashlight crown with a mirror that slides while it turns, and a ring of mirrors round its top.
// How far the silvered face is behind the tilt axis changes with the way that it faces. Each row: degrees above level, and
// mm per degree there; in between, the slope changes evenly. The same table is in sim/cam_crown.py, which says what it
// is good for. ``cam_back`` in lib.scad adds it up.
cc_cam = [[-81, -0.35], [-73, -0.72], [-56, -0.72], [-34, 0], [-16, 0], [-2, 0.536], [12, 0]];
cc_parked = 11;         // the setback at the last of them
cc_ends = [-82, 15];    // where the slot stops the roller: the hard stops
cc_follow = 20;         // the roller's middle behind the silvered face
cc_roller = [2, 5, 2.5];        // MR52ZZ: bore, outside, width
cc_slot = 5.04;         // the slot that it runs in
cc_plate_t = 3;         // of the cam plate, cut from sheet
cc_screws = [[-70, 25], [-42, 16], [3, 18.5]];  // where it is screwed down: direction as in cc_cam, and out from the axis
cc_wide = 52;           // the glass, along the axis: 8 mm less than the open crown's
cc_cheek_t = 2.65;      // the cradle's cheeks end at the same place as the other crowns' tray, oc_cheek_y1
cc_slide = [8, 15.5, 4];        // a miniature ball slide, size 3, long block: width, length, height with its rail
cc_rail = [3, 2.6, 42]; // its rail: width, height, length
cc_rail_x = 14;         // up the slope from the axis
cc_rail_z = 1;          // the rail's front end, from the axis towards the light
cc_block_z = 3;         // the block's front end, from the silvered face
cc_wall = [26.25, 27.85];       // the tray's side walls, which the blocks are screwed to
cc_ring_in = 78;        // the four mirrors of the ring: inner edge at the middle of a side, outer edge
cc_ring_out = 98;
cc_ring_z = 94;         // height of the inner edge above tilt_z
cc_ring_lean = 16.5;    // degrees from level, outer edge lower
cc_ring_cut = 106;      // their corners are cut round at this radius
cc_ring_rim = 1.5;      // of the frame, round the glass
cc_ring_glass = 2;      // thick
cc_ring_back = 2.5;     // the frame behind it
cc_ring_gap = 1;        // between two mirrors
cc_motor_a = 22;        // the pan motor's turn from straight behind, towards the cable's fin: there the mirror cannot look anyway
cc_collar = [75.2, 77.7];       // the ring's sleeve round the hub
cc_collar_screws = [20, 70, 110, 160, 250, 290, 340];

// ---- modular grip, a study: docs/MODULAR_GRIP.md -------------------------------------------------
// Two sleeves of two halves each round the shaft, under the stop button. The upper one has the thumb's bay and the
// hooks, the lower one the fingers' bay, and turns. z = 0 is the underside of the hooks. A module has its own axes: x
// points out of its bay and z runs from its tongue to its screw. In the fingers' bay it hangs upside down.
gr_top = 67;            // upper end of the grip
gr_z = stop_z - 17 - gr_top;
gr_low = -97.5;
gr_in = tube_od / 2 + 0.5;         // over half a millimetre of silicone
gr_out = gr_in + 3;     // skin of the sleeves, where the palm lies
gr_floor = gr_in + 1.2; // floor of a bay
gr_seam = 0.3;          // each half stops this far short of the middle
gr_bay = 62;            // length of a module
gr_bay_a = 41;          // and half its width, in degrees
gr_bay_z = 3.4;         // a bay begins this far from z = 0, upward or downward
gr_fit = 0.2;           // round a module
gr_tongue = [2, 1.2];   // its tongue: length, thickness
gr_rim = 31;            // the rim that holds the tongue
gr_screw_z = 57;        // the module's one screw
gr_pillar = [7, 30.6];  // and the pillar with its insert: across, and up to
gr_wall = 1.3;
gr_skin = 32.6;         // of the modules for the fingers
gr_thumb_skin = 36.4;   // of the thumbstick's
gr_board = [28.0, 0.8, 21, 16];    // a module's circuit board: inner face, thickness, width, and under the mouse buttons
gr_hook = [10, 51, 30]; // thickness, outer edge, half its width in degrees
gr_hook_neck = [6, 22]; // its upright tongue, which the clamp screw goes through: thickness, height
gr_slot = [22, 3, 45.7];           // for a strap of 20: length, width, place
gr_cheek = [35.5, 12, 34];         // the blocks for the clamp screws: outer edge, half their length, upper end
gr_clamp_y = 31.4;
gr_clamp_z = [24, 60];
gr_ring = [37, 6.4];    // the foot ring: outer edge, thickness
gr_ring_hole = [5, 33.6];          // holes for the strap's cord, one every 30 degrees
gr_pod = 36;            // face of the pod for the controller, in front. Its cable goes through a hole of 8 in the shaft
gr_duct = [7, 1.2];     // for the flat cable: width, depth
gr_duct_a = 48;         // it goes down beside the fingers' bay
gr_bar = [15.5, 36];    // button under a finger: height, half its width in degrees
gr_bar_z = [2.5, 38];   // where the two begin
gr_proud = 0.5;
gr_wheel = [11, 11, 32.9];         // across, wide, and its axle from the shaft's axis
gr_wheel_z = 28.5;
gr_hump = [36.6, 12, 8];           // the skin round it: outer edge, half its width in degrees, half its height
gr_stick = [20, 5.5, 14, 42];      // thumbstick: square body, its height, its cap across, and the cap's top
gr_stick_z = 17;
gr_key = [27, 7, 7];    // the thumb's two buttons: place, half their width in degrees, half their height
gr_pad = [34, 4, 50];   // touch surface: half its width in degrees, and where it begins and ends
gr_seat = [30, 20.5];   // the screen's seat: from the shaft's axis, and its radius
gr_seat_z = 21;
gr_wedge = 25;          // degrees between the seat and the screen
gr_disc = [38, 8];      // round touch screen with its board. Its maker's page does not state either: measure it
gr_glass = 16.2;        // radius of the part that shows
gr_dial = 9.5;          // thickness of its housing
gr_bayonet = [12.5, 14.5, 1.0, 1.4];  // foot of the housing, its lugs, their thickness, and the plate they hold
gr_roll = 45;           // the screen looks up and inward alike. Turned over to the other side for a left hand
gr_contacts = [9, 42, 51.5];          // window in a bay's floor over the cable's gold pads: width, from, to
gr_shelf = [30.2, 31.7];              // under the thumb's two buttons, for a switch on a flexible circuit
gr_switch = [4.2, 2.8, 1.9];          // C&K KMR6
gr_bar_switch = 5;      // two of them under each mouse button, this far to both sides of its middle

// ---- foot --------------------------------------------------------------------------------------
hub_z = 6;
hub_od = 164;
hub_floor = 8;
hub_h = 38;             // up to the underside of the lid
column_h = 76;
column_od = 57.2;
lid_t = 4;
cap_r = 32;             // service cap: a 45 degree cone, so hub and cap print without support
cap_lip = 0.6;
cap_cone = 8;
legs = 5;
leg_reach = 280;        // floor contact radius
leg_pivot_r = 76;
leg_pivot_h = 26;       // above the hub's underside
leg_t = 8;
leg_nose = 16;
pad_h = 6;              // rubber bumper
ballast_od = 118;
ballast_id = 58;
ballast_t = 9.525;      // 3/8 in plate

// ---- ferrule and home dock, instead of the foot: docs/LEGLESS_STAFF.md ---------------------------
tip_t = 6;              // rubber ring under the ferrule
tip_od = 48;
tip_id = 28;
ferrule_top_z = 42;     // just below the battery
ferrule_bore = 38;
ferrule_screw_z = 30;   // M3 countersunk, flush in the tube wall, so the staff slides into its dock
contact_d = 25;         // board with concentric gold rings
contact_t = 1.6;
dock_block = 2.5;       // the block that carries the dock's spring pins stops this far above the base
pin_travel = 3.0;       // spring pins sold for this give no more
pin_squeeze = 2.0;      // how far a docked staff presses them
dock_od = 280;
dock_t = 15.875;        // 5/8 in plate
dock_hole = 26;
dock_mat = 5;           // rubber ring under the base; the cable leaves through a gap in it
dock_depth = 110;       // how far the staff goes in
dock_fit = 0.35;        // on the radius
dock_sleeve_od = 64;
dock_flange_d = 104;
dock_bolt_r = 42.5;
cord_w = 2.6;           // grooves for 2 mm rubber cord
cord_deep = 1.5;

// ---- derived ---------------------------------------------------------------------------------------
head_r = head_od / 2;
head_ir = head_r - head_wall;
body_r = body_od / 2;
body_ir = body_r - body_wall;
front_x = glass_land + glass_gap + glass_t;   // flush front of the head
deck_z = head_z + base_t;                      // top of the head base
pivot_h = tilt_z - pivot_drop - deck_z;        // scanner above the deck
axis_h = tilt_z - deck_z;                      // tilt axis above the deck
mod_top = pivot_h + mod_pivot_end;             // exit end of the module above the deck
cheek_y0 = mirror_size / 2 + 0.25;             // mirror carrier, inside of its cheeks
cheek_y1 = cheek_y0 + 4.55;                               // and outside, where the motor bolts on
oc_cheek_y0 = oc_mirror[1] / 2 + 0.25;         // the same for the open crown
oc_cheek_y1 = oc_cheek_y0 + 4.3;
oc_rotor = oc_floor - motor_h_enc;             // rotor face of the pan motor, which hangs from the hub
oc_deck_z = tilt_z + oc_floor + oc_hub_h;      // underside of the deck
tilt_y = crown ? oc_cheek_y1 : cheek_y1;       // face that the tilt motor bolts to

assert(mod_top - mod_len > 1, "the projector would touch the head base");
assert(tube_id / 2 - sled_r > 0.4, "sleds need clearance in the tube");
assert(ballast_id > column_od, "ballast has to pass over the column");
assert(sqrt(pow(loom_side + loom_safe[1] / 2, 2)) < 21.7, "the wiring would touch the ribs of a collar");
assert(tip_t + pin_squeeze - pin_travel > dock_block, "the staff would stand on the pins' housings");
assert(ferrule_top_z < battery_z, "the ferrule would push the battery up");
assert(rad_compute_z + compute_len < collar_z - 2, "the compute sled has to end below the spigot");
assert(sp_compute_z + compute_len < sp_z[0], "the compute sled has to end below the first spine collar");
assert(sp_z[0] + sp_len + 2 * sp_over < sp_key_z - switch_d / 2, "the key's hole would cut into the lower collar");
assert(sp_key_z + saddle_od / 2 < sp_z[1] + sp_over, "the key's saddle would cover a slot");
