"""The report's diagrams, drawn from the simulator's own geometry."""

from __future__ import annotations

import math
from pathlib import Path

from .eyesafety import RasterBeam
from .figures import AQUA, BLUE, CRITICAL, INK, MUTED, ORANGE, Axes, Svg
from .interlock import SafetyRun, Zone, blank_mask
from .recovery import RoomMesh
from .room import Box, Cylinder, Person, Scene, Sphere
from .stabilize import SwayRun
from .staff import Optics, Staff, aim
from .trades import mirror_footprint
from .vec import Rigid, along, direction

METAL, OUTLINE = "#8c8c8c", "#9a9a9a"
# The head and body in metres; tests hold them to cad/scad/params.scad.
HEAD_RADIUS, WINDOW_FACE, BODY_RADIUS = 0.06985, 0.051, 0.038
HEAD_FLOOR, HEAD_TOP = 1.541, 1.737


def draw_crown(staff: Staff, path: Path) -> None:
    """Side section of the crown with the raster fan traced at three tilts."""
    p, k, x_axis, y_axis, ceiling = staff.params, 1.75e3, 440, 236, 74
    svg = Svg(1000, 720, "Crown optics, side section",
              "Rays from the scanner fold at the tilting mirror and leave through the window.")
    svg.heading("Crown optics in section (to scale)",
                "Raster fan traced through the mirror at three tilts. "
                "Projector and mirror share the pan stage.")

    def at(x: float, z: float) -> tuple[float, float]:
        return x_axis + x * k, y_axis - (z - p.mirror_height) * k

    launch = p.mirror_height - p.proj_distance
    # Outline of the head as drawn in cad/scad/params.scad.
    back, window, body = -HEAD_RADIUS, WINDOW_FACE, BODY_RADIUS
    for x in (-body, body):
        svg.path([at(x, p.ring_height - 0.045), at(x, HEAD_FLOOR)], METAL, 3)
    svg.path([at(window, HEAD_FLOOR), at(back, HEAD_FLOOR), at(back, HEAD_TOP), at(window, HEAD_TOP)], OUTLINE,
             1.5)
    svg.path([at(window, HEAD_FLOOR), at(window, HEAD_TOP)], AQUA, 2.5)

    for el, colour, fade in ((35, ORANGE, 0.55), (-35, AQUA, 0.65), (0, BLUE, 1.0)):
        optics = staff.at(aim(0.0, math.radians(el)))
        ends = [along(optics.mirror_point, optics.mirror_long, optics.shift + s * optics.half_len)
                for s in (-1, 1)]
        svg.path([at(e[0], e[2]) for e in ends], colour, 5 if el == 0 else 3, opacity=fade)
        for v in range(0, 721, 120):
            ray = optics.trace(640, v)
            if not ray:
                continue
            q, d = ray
            reach = min(0.31 / d[0], 0.36)
            if d[2] > 0:  # stay clear of the heading
                reach = min(reach, ((y_axis - ceiling) / k - (q[2] - p.mirror_height)) / d[2])
            points = (optics.origin, q, along(q, d, reach))
            svg.path([at(a[0], a[2]) for a in points], colour, 1.3, opacity=fade * 0.8)
        far = 0.24 if el <= 0 else 0.13
        tip = along(optics.mirror_point, direction(0, math.radians(el)), far)
        x, y = at(tip[0], tip[2])
        svg.text(x, y + 4, f"{el:+d}°" if el else "level", 13, INK, "middle", "600", halo=True)

    x0, y0 = at(-0.0067, launch + 0.0105)  # the module seen edge-on, scanner 10.5 mm below its exit end
    svg.rect(x0, y0, 0.0152 * k, 0.052 * k, "#e9eef5", BLUE, 1.5, 3)
    svg.circle(*at(0.0, launch), 3, BLUE)
    cam_x, cam_y = at(0.0, launch - 0.004)  # in front of the module, 22 mm along the tilt axis
    svg.rect(cam_x - 8, cam_y, 16, 26, "#e9f7f3", AQUA, 1.5, 2)
    ring_x, ring_y = at(0, p.ring_height)
    half = body * k
    svg.rect(ring_x - half, ring_y - 0.02 * k, 2 * half, 0.04 * k, "#f3f3f3", METAL, 1.5, 6)
    for side in (-1, 1):
        cx, cy = at(side * p.ring_radius, p.ring_height)
        svg.circle(cx, cy, 8, "#444444")
        for el in (-72, 72):
            a = math.radians(el)
            svg.line(cx, cy, cx + side * 135 * math.cos(a), cy - 135 * math.sin(a), MUTED, 1, "3 4")

    notes = (  # leader points from the part outward, label height, text
        ([at(back, p.mirror_height + 0.05)], 142, "Head, 140 mm across",
         "flat front window; pans with the beam"),
        ([at(-0.0195, p.mirror_height - 0.019)], 252, "Steering mirror, 75 × 75 mm",
         "tilts here; pans with the stage"),
        ([at(-0.0067, launch - 0.034)], 384, "HD309 laser module", "turns with the mirror"),
        ([(cam_x - 8, cam_y + 13), (cam_x - 60, cam_y + 13)], 318, "Beam-side camera",
         "22 mm to one side, same mirror"),
        ([at(-body, p.ring_height)], 632, "Camera ring, 230 mm below",
         "four wide global-shutter cameras"),
    )
    for leader, y, name, detail in notes:
        svg.path([*leader, (226, y - 4)], OUTLINE, 1)
        svg.text(24, y, name, 13, INK, weight="600")
        svg.text(24, y + 17, detail, 12, MUTED)
    svg.line(880, 690, 880 + 0.05 * k, 690, INK, 2)
    svg.text(880, 682, "50 mm", 12, MUTED)
    svg.save(path)


def draw_plan(scene: Scene, base: Rigid, mesh: RoomMesh, person: Person, zone: Zone,
              optics: Optics, path: Path) -> dict:
    """Plan view: the true room, the recovered map and a beam cut around a head."""
    k, ox, oy = 104.0, 56.0, 84.0
    w, h = scene.shell.size[0] * k, scene.shell.size[1] * k
    svg = Svg(int(w + 2 * ox), int(h + oy + 62), "Room plan",
              "Recovered wall points over the true plan, with the beam cut around a person.")
    svg.heading("One frame in plan: the beam parts around a face",
                "Blue dots: surfaces the staff mapped by itself, 0.9 to 1.6 m up. Grey: the true room.")

    def at(x: float, y: float) -> tuple[float, float]:
        return ox + x * k, oy + h - y * k

    svg.rect(ox, oy, w, h, "#fbfbfb", METAL, 2)
    names = []
    for obj in scene.objects:
        if isinstance(obj, Box):
            c, s = math.cos(obj.yaw), math.sin(obj.yaw)
            half = [(sx * obj.size[0] / 2, sy * obj.size[1] / 2)
                    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            svg.path([at(obj.center[0] + c * a - s * b, obj.center[1] + s * a + c * b) for a, b in half],
                     "#b5b5b5", 1.2, "#eeeeee", True)
            names.append((obj.name, *at(obj.center[0], obj.center[1])))
        elif isinstance(obj, (Sphere, Cylinder)) and obj.name != "table-leg":
            x, y = obj.center[:2] if isinstance(obj, Sphere) else obj.xy
            svg.circle(*at(x, y), obj.radius * k, "#e4e4e4", "#b5b5b5")

    a, b = at(zone.near[0], zone.near[1]), at(zone.far[0], zone.far[1])
    svg.parts.append(
        f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{CRITICAL}" '
        f'stroke-width="{2 * zone.radius * k:.1f}" stroke-linecap="round" opacity="0.16"/>')
    rows, cols, lit, dark = 36, 48, 0, 0
    mask = blank_mask(optics, base, (zone,), cols=cols, rows=rows)
    j = rows // 2  # the eye-level row
    for i in range(cols):
        ray = optics.trace((i + 0.5) * 1280 / cols, (j + 0.5) * 720 / rows)
        if ray is None:
            continue
        a, d = base.point(ray[0]), base.dir(ray[1])
        blocked = mask[j * cols + i]
        hit = scene.raycast(a, d, extra=person.solids() if blocked else ())
        lit, dark = lit + (not blocked), dark + blocked
        svg.line(*at(a[0], a[1]), *at(hit.point[0], hit.point[1]), "#777777" if blocked else ORANGE,
                 0.7 if blocked else 1.3, "", 0.45 if blocked else 0.85)
    mapped = (base.point(v) for v in mesh.vertices)
    dots = {tuple(round(c) for c in at(x, y)) for x, y, z in mapped if 0.9 < z < 1.6}
    for x, y in sorted(dots):
        svg.circle(x, y, 1.6, BLUE)
    for name, x, y in names:
        svg.text(x, y + 4, name, 11, MUTED, "middle", halo=True)
    px, py = at(person.x, person.y)
    svg.circle(px, py, person.head_radius * k, "#ffffff", CRITICAL, 2)
    svg.text(px, py - person.head_radius * k - 8, "head", 12, INK, "middle", "600", halo=True)
    sx, sy = at(base.t[0], base.t[1])
    svg.circle(sx, sy, 7, INK)
    svg.text(sx - 12, sy + 22, "staff", 12, INK, "end", "600", halo=True)
    x, y = ox, oy + h + 34
    for colour, name in ((ORANGE, "lit rays"), ("#777777", "blanked rays")):
        svg.line(x, y - 4, x + 24, y - 4, colour, 2.5 if colour == ORANGE else 1.0)
        svg.text(x + 30, y, name, 12.5, INK)
        x += 130
    svg.rect(x, y - 12, 24, 14, CRITICAL, opacity=0.16, rx=6)
    svg.text(x + 30, y, "where the head could be before the next frame lands", 12.5, INK)
    svg.save(path)
    return {"eye_level_rays_lit": lit, "eye_level_rays_blanked": dark}


def draw_eye_safety(filter_od: float, path: Path) -> None:
    svg = Svg(860, 456, "Exposure relative to the Class 2 limit",
              "The bare module exceeds the Class 2 limit close to the scanner; the filter clears it everywhere.")
    svg.heading("A fixed filter, not software, is what brings the beam inside Class 2",
                "Accessible emission ÷ Class 2 limit, full white, eye focused on the scanner. "
                "Line: 0.8 mm beam. Band: 0.6 to 1.0 mm.")
    ax = Axes(svg, (74, 98, 740, 296), (0.1, 3.0), (0.02, 5.0), log_x=True, log_y=True)
    ax.frame((0.1, 0.2, 0.5, 1, 2, 3), (0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5),
             "Distance from the scanner along the beam (m)", "Times the limit", lambda v: f"{v:g}")
    xs = [0.1 * 30 ** (i / 300) for i in range(301)]
    kept = 34 * 10**-filter_od
    for lumens, colour, name, label_y in (
        (34.0, ORANGE, "Bare module, 34 lm", 1.55),
        (kept, BLUE, f"With OD {filter_od:g} filter, {kept:.0f} lm", 0.49),
    ):
        curves = []
        for d in (0.6e-3, 0.8e-3, 1.0e-3):
            beam = RasterBeam(lumens=lumens, beam_diameter=d)
            curves.append([max(beam.ratios(r).values()) for r in xs])
        ax.band(xs, [min(c) for c in zip(*curves)], [max(c) for c in zip(*curves)], colour)
        ax.plot(xs, curves[1], colour)
        svg.text(ax.px(0.21), ax.py(label_y), name, 12.5, INK, weight="600", halo=True)
    ax.threshold(1.0, "Class 2 limit")
    svg.save(path)


def draw_mirror_size(staff: Staff, path: Path) -> None:
    distance, fitted = staff.params.proj_distance, 2e3 * staff.params.mirror_half_len
    svg = Svg(860, 450, "Mirror length against beam elevation",
              "Letting the projector turn with the mirror cuts the mirror length by about half or more.")
    svg.heading("Turning the projector with the mirror halves the mirror, or better",
                f"Mirror length needed to catch the whole raster, scanner pivot {1e3 * distance:.0f} mm "
                "below the tilt axis.")
    ax = Axes(svg, (74, 98, 740, 276), (-40, 40), (0, 200))
    ax.frame(range(-40, 41, 10), range(0, 201, 50), "Beam elevation (degrees)", "Length (mm)")
    xs = list(range(-40, 41))
    ride, fixed = [], []
    for e in map(math.radians, xs):
        low, high, _ = mirror_footprint(e, distance)
        ride.append(1e3 * (high - low))
        spans = [mirror_footprint(e, distance, False, math.radians(p)) for p in range(0, 91, 15)]
        fixed.append(1e3 * (max(s[1] for s in spans) - min(s[0] for s in spans)))
    cut = next((i for i, v in enumerate(fixed) if v > 200), len(xs))
    ax.plot(xs[:cut], fixed[:cut], ORANGE)
    ax.plot(xs, ride, BLUE)
    svg.text(ax.px(-39), ax.py(100), "Projector fixed in the shaft, worst pan angle", 12.5, INK, weight="600")
    svg.text(ax.px(-39), ax.py(12), "Projector on the pan stage", 12.5, INK, weight="600")
    ax.threshold(fitted, f"{fitted:.0f} mm mirror fitted", MUTED)
    svg.save(path)


def draw_safety_run(run: SafetyRun, path: Path) -> None:
    svg = Svg(860, 500, "Walk-through safety run",
              "Closest lit ray to each head, and share of the raster blanked, over time.")
    svg.heading("Two people cross the beam; no lit ray reaches a head",
                "Closed loop: 60 Hz detection, about 80 ms total latency, 5% missed detections. "
                "The beam waits for 0.5 s of clear view.")
    ts = run.times
    top = Axes(svg, (74, 104, 740, 160), (0, ts[-1]), (0, 1.5))
    top.frame((), (0, 0.5, 1.0, 1.5), y_label="Gap from nearest lit ray to a head (m), capped at 1.5")
    xs, ys = [], []
    for t, c in zip([*ts, None], [*run.clearance, math.inf]):
        if t is not None and math.isfinite(c):
            xs.append(t)
            ys.append(min(c, 1.5))
        elif xs:
            top.plot(xs, ys, BLUE)
            xs, ys = [], []
    top.threshold(0.0, "touching a head")
    low = Axes(svg, (74, 316, 740, 130), (0, ts[-1]), (0, 100))
    low.frame(range(0, int(ts[-1]) + 1), (0, 50, 100), "Time (s)", "Raster blanked (%)")
    low.plot(ts, [100 * b for b in run.blanked], ORANGE)
    svg.save(path)


def draw_sway(run: SwayRun, path: Path) -> None:
    svg = Svg(860, 430, "Picture motion with and without sway compensation",
              "Compensation reduces picture motion on a wall 3.4 metres away.")
    svg.heading("Sway compensation holds the picture still",
                "Picture shift on a wall 3.4 m away. The staff is bumped at 3 s. "
                "No moving parts: only the warp changes.")
    ax = Axes(svg, (74, 98, 740, 256), (0, run.times[-1]), (0, 40))
    ax.frame(range(0, int(run.times[-1]) + 1), range(0, 41, 10), "Time (s)", "Shift (mm)")
    ax.plot(run.times, [1e3 * v for v in run.raw], ORANGE, 1.6)
    ax.plot(run.times, [1e3 * v for v in run.corrected], BLUE)
    ax.legend((("Uncorrected", ORANGE), ("Corrected", BLUE)))
    svg.save(path)
