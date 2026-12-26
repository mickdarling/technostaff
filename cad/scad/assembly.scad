// The whole staff. Each `at_...` module puts one item where it belongs, and
// generate_parts.py uses the same modules for renders, clash checks and weights.
//
// el is the beam's elevation in degrees; pan turns the head.
include <lib.scad>
use <bought.scad>
use <crown_shell.scad>
use <head_base.scad>
use <spindle.scad>
use <bearing_cap.scad>
use <pan_housing.scad>
use <camera_ring.scad>
use <camera_core.scad>
use <projector_cradle.scad>
use <module_clamp.scad>
use <filter_holder.scad>
use <mirror_carrier.scad>
use <trunnion_pin.scad>
use <yoke_motor_arm.scad>
use <yoke_bearing_arm.scad>
use <camera_bracket.scad>
use <battery_sled.scad>
use <safety_sled.scad>
use <compute_sled.scad>
use <heat_shoe.scad>
use <foot_hub.scad>
use <foot_lid.scad>
use <foot_leg.scad>
use <ballast_ring.scad>
use <service_endcap.scad>
use <shaft_tube.scad>
use <lower_tube.scad>
use <radiator_collar.scad>
use <spine_tube.scad>
use <thermal_spine_collar.scad>
use <spine_blade.scad>
use <spine_shoe.scad>
use <switch_saddle.scad>
use <ferrule.scad>
use <dock_base.scad>
use <dock_socket.scad>

el = 0;
pan = 0;
legless = 1;            // 0 stands it on its five legs instead
battery_sleds = 2;
ballast_rings = 2;

scanner_z = tilt_z - pivot_drop;

// Mirror frame: its x runs to the far edge, its z is the mirror normal.
module on_mirror(el) {
    beta = (el - 90) / 2;
    translate([0, 0, tilt_z]) rotate([0, 90 - beta, 0]) rotate(180) children();
}

// ---- turns with the pan axis ----
module at_crown_shell() { translate([0, 0, head_z]) crown_shell(); }
module at_window_glass() { translate([glass_land + glass_gap, 0, deck_z + 0.5]) window_glass(); }
module at_head_base() { translate([0, 0, head_z]) head_base(); }
module at_spindle() { translate([0, 0, pan_z + pan_floor + motor_h_enc]) spindle(); }
module at_projector_cradle() { translate([0, 0, deck_z]) projector_cradle(); }
module at_module_clamps() {
    for (z = [12.5, 43.5]) translate([mod_thk - mod_pivot_base + 0.2, mod_wid / 2 - mod_pivot_side, deck_z + z])
        rotate([90, 0, 90]) translate([0, 0, 3]) mirror([0, 0, 1]) module_clamp();
}
module at_projector() { translate([0, 0, scanner_z]) projector_module(); }
module at_video_board() { translate([-mod_pivot_base - 5, -5.5, deck_z + 16]) video_board(); }
module at_filter_holder() { translate([0, 0, deck_z + mod_top - 0.52]) filter_holder(); }
module at_filter_glass() {
    translate([0, filter_y, deck_z + mod_top - 0.52 + filter_h]) rotate([0, filter_tilt, 0]) filter_glass();
}
module at_camera_bracket() { translate([0, 0, deck_z]) camera_bracket(); }
module at_beam_camera() { translate([0, -beam_cam_offset, deck_z + beam_cam_pcb]) board_camera(beam_cam_board, 20); }
module at_yoke_motor_arm() { translate([0, 0, deck_z]) yoke_motor_arm(); }
module at_yoke_bearing_arm() { translate([0, 0, deck_z]) yoke_bearing_arm(); }
module at_mirror_carrier(el = el) { on_mirror(el) mirror_carrier(); }
module at_mirror(el = el) { on_mirror(el) mirror_glass(); }
module at_trunnion_pin() { translate([0, -cheek_y1, tilt_z]) rotate([90, 0, 0]) trunnion_pin(); }
module at_trunnion_bearing() { translate([0, -cheek_y1 - 2.7, tilt_z]) rotate([90, 0, 0]) ball_bearing([8, 16, 5]); }
module at_tilt_motor() { translate([0, cheek_y1, tilt_z]) rotate([90, 0, 0]) gimbal_motor(motor_h); }

// ---- fixed ----
module at_low_bearing() { translate([0, 0, low_brg_z]) ball_bearing(low_brg); }
module at_top_bearing() { translate([0, 0, top_brg_z]) ball_bearing(top_brg); }
module at_pan_motor() { translate([0, 0, pan_z + pan_floor + motor_h_enc]) gimbal_motor(motor_h_enc); }
module at_tof_boards() { for (a = [22.5:45:337.5]) rotate(a) translate([32.6, 0, tof_z]) tof_board(); }
module at_bearing_cap() { translate([0, 0, top_brg_z + top_brg[2]]) bearing_cap(); }
module at_pan_housing() { translate([0, 0, pan_z]) pan_housing(); }
module at_camera_ring() { translate([0, 0, collar_z]) camera_ring(); }
module at_camera_core() { translate([0, 0, pan_z - 32]) camera_core(); }
module at_ring_cameras() {
    for (a = [0:90:270]) rotate(a) translate([cam_pcb_r, 0, ring_z]) rotate([0, 90, 0]) board_camera(25, 19);
}
module at_camera_board() { translate([0, 0, tube_top_z + 5]) four_camera_board(); }
module at_shaft_tube() { translate([0, 0, tube_z]) shaft_tube(); }
module at_lower_tube() { translate([0, 0, tube_z]) lower_tube(); }
module at_radiator_collar() { translate([0, 0, rad_z]) radiator_collar(); }
// ---- the thermal spine, an option ----
module at_spine_tube() { translate([0, 0, tube_z]) spine_tube(); }
module at_spine_collars() { for (z = sp_z) translate([0, 0, z]) thermal_spine_collar(); }
module at_spine_blades() {
    for (z = sp_z, k = [0:sp_n - 1]) translate([0, 0, z + sp_over]) rotate(k * 360 / sp_n) spine_blade();
}
module at_heat_pipes() {
    for (s = [-1, 1]) rotate(s * sp_pipe_a) translate([sp_pipe_r, 0, sp_compute_z + 14]) heat_pipe();
}
module at_spine_shoe() { translate([0, 0, sp_compute_z + 13]) spine_shoe(); }

module on_back(z, r) { translate([-r, 0, z]) rotate([0, -90, 0]) children(); }
module at_switch_saddles() {
    for (z = [stop_z, key_z]) on_back(z, sqrt(pow(tube_od / 2, 2) - pow(saddle_od / 2, 2))) switch_saddle();
}
module at_stop_button() { on_back(stop_z, tube_od / 2 + saddle_min) stop_button(); }
module at_key_switch() { on_back(key_z, tube_od / 2 + saddle_min) key_switch(); }
module at_compute_sled() { translate([0, 0, compute_z]) compute_sled(); }
module at_processor() { translate([1.6, 0, compute_z + 14]) processor(); }
module at_accelerator() { translate([-5.6, 0, compute_z + 12]) accelerator(); }
module at_heat_shoe() { translate([0, 0, compute_z + 13]) heat_shoe(); }
module at_safety_sled() { translate([0, 0, battery_z + battery_sleds * battery_len]) safety_sled(); }
module at_relay() { translate([-16, -12.5, battery_z + battery_sleds * battery_len + 14.3]) relay(); }
module at_battery_sleds(n = battery_sleds) {
    for (k = [0:n - 1]) translate([0, 0, battery_z + k * battery_len]) battery_sled();
}
module at_cells(n = battery_sleds) {
    for (k = [0:n - 1], s = [-1, 1], j = [0, 1])
        translate([0, s * 11, battery_z + k * battery_len + 5.3 + j * (cell_l + 1)]) cell();
}
module at_foot_hub() { translate([0, 0, hub_z]) foot_hub(); }
module at_foot_lid() { translate([0, 0, hub_z + hub_h]) foot_lid(); }
module at_foot_legs() {
    for (k = [0:legs - 1]) rotate(k * 360 / legs) translate([leg_pivot_r, leg_t / 2, hub_z + leg_pivot_h])
        rotate([90, 0, 0]) foot_leg();
}
module at_ballast(n = ballast_rings) {
    for (k = [0:n - 1]) translate([0, 0, hub_z + hub_floor + k * ballast_t]) ballast_ring();
}
// ---- instead of the foot. The dock is drawn round a docked staff, so it goes below z = 0 ----
module at_ferrule() { translate([0, 0, tip_t]) ferrule(); }
module at_tip_ring() { tip_ring(); }
module at_contact_board() { translate([0, 0, tip_t]) contact_board(); }
module at_dock_base() { translate([0, 0, -dock_t]) dock_base(); }
module at_dock_socket() { dock_socket(); }
module at_dock_contacts() { translate([0, 0, -dock_t]) dock_contacts(); }
module at_dock_mat() { translate([0, 0, -dock_t - dock_mat]) dock_mat_ring(); }

module at_service_endcap() { translate([0, 0, hub_z]) service_endcap(); }

module head() {
    color("#c9ccd0") at_crown_shell();
    color("#1c2026") at_window_glass();
    color("#b9bcc0") at_head_base();
    color("#a9acb0") { at_spindle(); at_projector_cradle(); at_trunnion_pin(); }
    color("#3a3d42") { at_module_clamps(); at_filter_holder(); at_camera_bracket(); at_yoke_motor_arm(); at_yoke_bearing_arm(); at_mirror_carrier(); }
    color("#5c6670") at_projector();
    color("#2f6b45") { at_video_board(); at_beam_camera(); }
    color("#dfe9f2") at_mirror();
    color("#54506b") at_filter_glass();
    color("#7a7d82") { at_trunnion_bearing(); at_tilt_motor(); }
}

module body() {
    color("#c9ccd0") { at_pan_housing(); at_camera_ring(); if (!radiator && !spine) at_shaft_tube(); }
    if (radiator) color("#26282c") { at_lower_tube(); at_radiator_collar(); }
    if (spine) color("#26282c") { at_spine_tube(); at_spine_blades(); }
    if (spine) color("#b87333") at_heat_pipes();
    if (spine) color("#a9acb0") { at_spine_collars(); at_spine_shoe(); }
    color("#7a7d82") { at_low_bearing(); at_top_bearing(); at_pan_motor(); at_relay(); if (!legless) at_ballast(); }
    color("#a9acb0") { at_bearing_cap(); if (!spine) at_heat_shoe(); if (legless) at_ferrule(); }
    if (legless) color("#1b1e22") { at_tip_ring(); at_contact_board(); }
    color("#3a3d42") { at_camera_core(); at_compute_sled(); at_safety_sled(); at_battery_sleds(); at_switch_saddles(); if (!legless) { at_foot_hub(); at_foot_lid(); at_service_endcap(); at_foot_legs(); } }
    color("#2f6b45") { at_tof_boards(); at_ring_cameras(); at_camera_board(); at_processor(); at_accelerator(); }
    color("#3f7fbf") at_cells();
    color("#b3261e") at_stop_button();
    color("#7a7d82") at_key_switch();
}

module dock() {
    color("#3a3d42") { at_dock_base(); at_dock_socket(); }
    color("#1b1e22") { at_dock_contacts(); at_dock_mat(); }
}

rotate(pan) head();
body();
if (legless) dock();
