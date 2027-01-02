"""Which design a drawing, a picture or a film shows. The words here are printed on the file itself.

There are many designs by now, and a picture travels without the page it came from. So every drawing, plate and film
has one line here: the number of its design, and what is fitted. The numbers are explained in docs/THREE_FIN.md.
A file that is missing here fails tests/test_versions.py.

Who prints them: ``sim.figures.signed`` under every figure and board, ``cad.drawings`` and ``hardware.electrical.draw``
in the title of every sheet, ``cad.label`` under the plates, and ``demos.showcase.page`` on every frame of a film.
The outlines for a laser cutter in ``cad/dxf`` carry no words, since a laser would cut them.
"""

from __future__ import annotations

DESIGNS = {
    "G1 v0.9": "Closed head that turns. F has five legs, D a dock, R a radiator under the head",
    "G1 v0.9-F": "Closed head, aluminium tube, five folding steel legs: the first staff",
    "G1 v0.9-D": "Closed head, ferrule and dock, no legs",
    "G1 v0.9-R": "Closed head with a finned radiator under it",
    "G1 v1.0": "Open crown that stands still, four posts, carbon tube with two rows of blades. The order sheets",
    "G1 v1.1": "The same crown with an open middle: light straight out of the top",
    "G1 v1.2": "The same with a cam that moves the mirror aside, and a ring of four mirrors for the floor",
    "G1 v1.3-L": "Three posts, touch pad, plain foot: to walk with",
    "G1 v1.3-H": "Three posts, round screen, three spring-loaded legs: to stand",
    "G1 v1.4-H": "v1.3-H with a grip and crown that come off on a cable",
    "G1": "True for every G1: the same projector and the same filter",
    "G2": "Study of a larger head with three 4K projectors. It has no number yet",
    "Demo": "Projectors from a shop on a stand. No staff",
    "Early concept": "A painted idea from before the numbers, not from the CAD",
}

CLOSED = "closed head"
LAMP = "every version, HD309 projector behind its OD 0.5 filter"
GRIP = "grip B / C"

FIGURES = {
    "antimap_budget.svg": ("G1", "every version, mask against delay"),
    "antimap_hit_rate.svg": ("G1", "every version, mask against delay"),
    "antimap_mask.svg": ("G1 v0.9", f"{CLOSED}, mask for the eyes"),
    "axial_flashlight_clicks.svg": ("G1 v1.1", "four posts, crown turned by clicks"),
    "axial_flashlight_grip.svg": ("G1 v1.1", "motion sensor in the grip"),
    "axial_flashlight_modes.svg": ("G1 v1.1", "four posts, open middle, mirror that swings aside"),
    "axial_flashlight_options.svg": ("G1 v1.1", "three crowns compared"),
    "cam_crown.svg": ("G1 v1.2", "four posts, cam and ring"),
    "cam_crown_states.svg": ("G1 v1.2", "four posts, cam and ring, three states"),
    "crown_heat.svg": ("G1 v1.0", "four posts, necks compared"),
    "crown_section.svg": ("G1 v0.9", f"{CLOSED}, optics"),
    "drawn_hall.png": ("G1", "every version, drawn by the staff's program"),
    "eye_safety.svg": ("G1", LAMP),
    "eyetap_multisensor_turret.svg": ("G1 v0.9", f"{CLOSED}, study of a ring of sensors"),
    "eyetap_optical_path.svg": ("G1 v0.9 and G2", f"{CLOSED} and larger head, study of a shared eye"),
    "eyetap_parallax_vs_offset.svg": ("G1 v0.9", f"{CLOSED}, study of a shared eye"),
    "eyetap_throughput_snr.svg": ("G1 v0.9", f"{CLOSED}, study of a shared eye"),
    "foot_watch.svg": ("G1 v1.0", "in its dock, with a floor watch of seven sensors"),
    "foveated_numbers.svg": ("G2", "one wide and one steered projector, with the demo's rig beside them"),
    "foveated_view.svg": ("Demo", "two projectors and a mirror on a tripod, no staff"),
    "grip_configs.svg": ("G1 v1.3-L / H", "grip with sets A, B and C"),
    "grip_hands.svg": ("G1 v1.3-L / H", f"{GRIP} in four hands"),
    "grip_parts.svg": ("G1 v1.3-L / H", f"{GRIP}, taken apart"),
    "grip_reach.svg": ("G1 v1.3-L / H", f"{GRIP}, reach of the fingers"),
    "grip_sight.svg": ("G1 v1.3-L / H", "screen and thumbstick in view"),
    "holodeck_coverage.svg": ("G1 and G2", "heads compared"),
    "holodeck_crown.svg": ("G2", "three 4K projectors, stacked and fanned"),
    "holodeck_parallax_view.svg": ("G2", "three 4K projectors, one wall as a window"),
    "holodeck_ppd.svg": ("G1 and G2", "heads compared"),
    "illusion_before_after.png": ("G1 v0.9", f"{CLOSED}, room correction"),
    "legless_staff.svg": ("G1 v0.9-D", f"{CLOSED}, with and without legs"),
    "legs.svg": ("G1 v1.0", "four posts, with the first idea for folding legs. Not the tripod of v1.3-H"),
    "mirror_calibration.png": ("Demo", "two projectors and a mirror on a tripod, no staff"),
    "mirror_size.svg": ("G1 v0.9", f"{CLOSED}, size of the mirror"),
    "near_ground.svg": ("G1 v1.0", "four posts, with and without a second mirror for the floor"),
    "open_crown.svg": ("G1 v1.0", "four posts"),
    "radiator_section.svg": ("G1 v0.9-R", f"{CLOSED}, radiator collar"),
    "radiator_thermal_compare.svg": ("G1 v0.9-R", f"{CLOSED}, seven shafts compared"),
    "room_plan.svg": ("G1 v0.9", f"{CLOSED}, one frame in a room"),
    "safety_walkthrough.svg": ("G1 v0.9", f"{CLOSED}, two people in the beam"),
    "sway.svg": ("G1 v0.9", f"{CLOSED}, sway taken out of the picture"),
    "sweep_long_exposure.png": ("G1 v0.9", f"{CLOSED}, 21 directions in one picture"),
    "thermal_spine_heat.svg": ("G1 v1.0 and G2", "heat pipes and blades"),
    "volume_modes.svg": ("G2", "three 4K projectors, one window for eyes or for a lens"),
    "volume_split_room.svg": ("G2", "one 4K projector for each person"),
}

# These say it themselves, in larger letters than a line at the bottom.
OWN = {"g1-v1.3.svg": "G1 v1.3", "g1-v1.3-H_tripod.svg": "G1 v1.3-H", "g1-v1.4-h.svg": "G1 v1.4-H",
       "g1-v1.3-H_tripod.png": "G1 v1.3-H"}

PLATES = {
    "axial_flashlight.png": ("G1 v1.1", "four posts, mirror aside and mirror in the light"),
    "foot.png": ("G1 v0.9-F", "foot with five folding steel legs"),
    "legless.png": ("G1 v1.0", "four posts, in its dock"),
    "near_ground_projection.png": ("G1 v1.0", "four posts, in its dock, with a second mirror for the floor"),
    "open_crown.png": ("G1 v1.0", "four posts"),
    "open_crown_corner.png": ("G1 v1.0", "four posts, picture across a corner"),
    "open_crown_wall.png": ("G1 v1.0", "four posts, picture on a wall"),
    "overview.png": ("G1 v1.0", "four posts, two rows of cooling blades"),
    "radiator.png": ("G1 v0.9-R", f"{CLOSED}, finned radiator"),
    "shaft_inside.png": ("G1 v0.9", "aluminium tube, its battery, safety and compute sleds"),
    "staff_exploded.png": ("G1 v1.0", "four posts, two rows of cooling blades, taken apart"),
    "staff_studio.png": ("G1 v1.0", "four posts, two rows of cooling blades, in its dock"),
    "thermal_spine.png": ("G1 v1.0", "carbon tube with two rows of cooling blades"),
    "walkthrough_frame_01_room.png": ("G1 v0.9-D", f"{CLOSED} on the bladed tube of v1.0, light of a G2 study"),
    "walkthrough_frame_02_parallax_pov.png": ("G1 v0.9-D",
                                              f"{CLOSED} on the bladed tube of v1.0, light of a G2 study"),
    "walkthrough_frame_03_two_viewers.png": ("G1 v0.9-D", f"{CLOSED} on the bladed tube of v1.0, light of a G2 study"),
}

CONCEPTS = {
    "01-technostaff-studio-product.jpg": ("Early concept", "no number, not from the CAD"),
    "02-technostaff-holodeck-room.jpg": ("Early concept", "no number, not from the CAD"),
    "03-technostaff-hires-crown-cutaway.jpg": ("Early concept", "no number, not from the CAD"),
}

FILMS = {
    "demo_eye_safety_masking.mp4": ("Demo", "one projector on a stand, no staff"),
    "demo_foveated_steering.mp4": ("Demo", "two projectors and a mirror, no staff"),
    "demo_living_room_instantiated.mp4": ("Demo", "one projector on a stand, no staff"),
    "demo_open_crown_safety.mp4": ("G1 v1.0", "crown with four posts on a plain tube"),
    "volume_in_a_stick_demo.mp4": ("G1 v0.9-D", f"{CLOSED} on the bladed tube of v1.0, light of a G2 study"),
}


# The dimensioned sheets, by the name of the part. A part of v1.0 may be in v0.9 as well.
_SHEETS = {
    ("G1 v1.0", "open crown, four posts, carbon tube"):
        "camera_ring camera_core battery_sled safety_sled compute_sled switch_saddle trunnion_pin module_clamp ferrule "
        "dock_base dock_socket spine_tube thermal_spine_collar spine_blade spine_shoe crown_neck crown_lid "
        "crown_cradle crown_shelf crown_vent crown_fin crown_cable_fin crown_hub crown_deck crown_post crown_yoke "
        "crown_tray thermal_spine",
    ("G1 v0.9", "closed head, aluminium tube"):
        "crown_shell head_base spindle bearing_cap pan_housing projector_cradle filter_holder mirror_carrier "
        "yoke_motor_arm yoke_bearing_arm camera_bracket heat_shoe shaft_tube",
    ("G1 v0.9-F", "closed head, five folding legs"):
        "foot_hub foot_lid foot_leg ballast_ring service_endcap assembly",
    ("G1 v0.9-R", "closed head, finned radiator"): "radiator_collar lower_tube",
}
SHEETS = {name: shown for shown, names in _SHEETS.items() for name in names.split()}

ELECTRICAL = ("G1 v1.0", "open crown, four posts")  # all boards and wires, as the order sheets have them
BOARDS = {"crown.svg": ("G1 v1.0", "open crown, four posts, crown board")}


def label(name: str) -> str | None:
    """What is printed on this file, or None if it is not one of ours or says it in letters of its own."""
    for shelf in (FIGURES, PLATES, CONCEPTS, FILMS, BOARDS):
        if name in shelf:
            return " · ".join(shelf[name])
    return None
