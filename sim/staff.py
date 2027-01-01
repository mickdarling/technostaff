"""Technostaff optics: projector, folding mirror, exact reflection kinematics.

Frames
------
staff   origin at the foot, z up the shaft.
pan     staff frame rotated about z by the pan angle.
raster  projector axes (right, down, forward), named for how they appear in the
        *output* image after the mirror has folded the beam.

The beam leaves the MEMS pivot going up the shaft axis and meets a flat mirror
whose normal has elevation ``beta``. A central ray comes out at elevation
``el = 90 deg + 2 beta``, so ``beta = (el - 90 deg) / 2``.

A flat mirror maps the projector to a *virtual* projector: the same pinhole seen
in the mirror plane. Everything downstream (ray casting, calibration, mesh
warping) uses that one exact, closed-form identity. See docs/ARCHITECTURE.md 6.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .room import Cylinder
from .vec import Rigid, Vec, add, along, dot, matmul, matvec, rot_z, rotation, scale, sub, unit


@dataclass(frozen=True)
class Projector:
    """Raster-scanned laser module. Defaults: Ultimems HD309 datasheet values."""

    width: int = 1280
    height: int = 720
    fov_h: float = math.radians(39.0)
    fov_v: float = math.radians(23.0)
    lumens: float = 34.0  # full white, before the safety filter
    filter_od: float = 0.5  # fixed neutral filter over the aperture

    @property
    def output_lumens(self) -> float:
        return self.lumens * 10.0**-self.filter_od

    @property
    def fx(self) -> float:
        return 0.5 * self.width / math.tan(0.5 * self.fov_h)

    @property
    def fy(self) -> float:
        return 0.5 * self.height / math.tan(0.5 * self.fov_v)

    @property
    def solid_angle(self) -> float:
        """Exact solid angle of the rectangular raster, steradians."""
        a, b = math.tan(0.5 * self.fov_h), math.tan(0.5 * self.fov_v)
        return 4.0 * math.atan(a * b / math.sqrt(1.0 + a * a + b * b))


@dataclass(frozen=True)
class Plate:
    """An upright plate that points at the pan axis, such as a fin of the open crown. Metres, in the staff's frame.

    Its inner edge may be hollow: only ``waist`` deep at the height ``slim``, and as deep as the rest from ``low``
    downward and from ``high`` upward.
    """

    name: str
    azimuth: float
    inner: float
    outer: float
    thick: float
    waist: float = 0.0  # 0: as deep all the way
    low: float = 0.0
    slim: float = 0.0
    high: float = 0.0

    def begins(self, height: float) -> float:
        """How far from the axis its inner edge is, at a height."""
        if not self.waist:
            return self.inner
        up = (height - self.slim) / ((self.high if height > self.slim else self.low) - self.slim)
        return max(self.inner, self.outer - self.waist - (self.outer - self.inner - self.waist) * up * up)

    def hit(self, p: Vec, d: Vec, reach: float) -> bool:
        """Does the ray from ``p`` along ``d`` meet the plate within ``reach``?"""
        c, s = math.cos(self.azimuth), math.sin(self.azimuth)
        near, far = 0.0, reach
        along, out = p[0] * c + p[1] * s, d[0] * c + d[1] * s
        # Its depth is taken where the ray passes the slimmest place, a hair higher or lower than where it would begin.
        inner = self.begins(p[2] + (self.outer - 0.5 * self.waist - along) / (out or 1e-12) * d[2])
        for at, way, low, high in ((along, out, inner, self.outer),
                                   (p[1] * c - p[0] * s, d[1] * c - d[0] * s, -0.5 * self.thick, 0.5 * self.thick)):
            if abs(way) < 1e-12:
                if not low <= at <= high:
                    return False
                continue
            a, b = (low - at) / way, (high - at) / way
            near, far = max(near, min(a, b)), min(far, max(a, b))
        return near < far


@dataclass(frozen=True)
class StaffParams:
    """Geometry of the crown. The second block is what calibration estimates."""

    mirror_height: float = 1.65  # tilt axis above the floor (eye level)
    mirror_half_len: float = 0.036  # along the tilt plane
    mirror_half_wid: float = 0.036  # along the tilt axis
    mirror_shift: float = 0.010  # reflector centre slid toward its long side
    ring_height: float = 1.42  # 360-degree camera ring
    ring_radius: float = 0.035
    neck_radius: float = 0.0254  # 2 inch shaft and optical-head neck
    co_rotating: bool = True  # projector rides the pan stage
    mirror_corner: float = 0.0  # cut off each corner of the glass
    fins: int = 0  # plates round a crown that stands still, the first at 45 degrees: docs/OPEN_CROWN.md
    fin_inner: float = 0.060
    fin_outer: float = 0.075
    fin_thick: float = 0.0022  # with its paint
    fin_waist: float = 0.0  # how deep a fin is at the mirror's height. 0: as deep as elsewhere
    fin_low: float = -0.059  # heights from the tilt axis at which a hollow fin is at its full depth again
    fin_high: float = 0.092
    cable_fin: int = -1  # this one is not hollow, and has the cables on it
    cable_fin_thick: float = 0.0028

    proj_distance: float = 0.060  # MEMS pivot to tilt axis
    decentre: tuple[float, float] = (0.0, 0.0)
    boresight: Vec = (0.0, 0.0, 0.0)  # rotation vector, projector vs. shaft
    pan_zero: float = 0.0
    tilt_zero: float = 0.0
    axis_skew: float = 0.0  # tilt axis not square to the pan axis
    surface_offset: float = 0.0  # reflecting face ahead of the tilt axis
    axis_offset: float = 0.0  # tilt axis ahead of the pan axis


@dataclass(frozen=True)
class Pose:
    """Motor state: pan angle and mirror-normal elevation, radians."""

    pan: float
    beta: float


def aim(az: float, el: float) -> Pose:
    """Pose that sends the centre of the raster to azimuth ``az``, elevation ``el``."""
    return Pose(az, 0.5 * (el - 0.5 * math.pi))


@dataclass(frozen=True)
class Optics:
    """The staff frozen at one pose: real projector, mirror, virtual projector."""

    proj: Projector
    origin: Vec  # real MEMS pivot
    axes: tuple[Vec, Vec, Vec]  # real raster axes (right, down, forward)
    normal: Vec  # mirror normal, pointing at the room
    mirror_point: Vec
    mirror_long: Vec
    mirror_wide: Vec
    half_len: float
    half_wid: float
    shift: float
    corner: float = 0.0
    occluders: tuple = ()
    v_origin: Vec = field(init=False)
    v_axes: tuple[Vec, Vec, Vec] = field(init=False)

    def __post_init__(self):
        n = self.normal
        object.__setattr__(self, "v_origin", self.reflect_point(self.origin))
        object.__setattr__(
            self, "v_axes", tuple(sub(a, scale(n, 2.0 * dot(n, a))) for a in self.axes)
        )

    def reflect_point(self, x: Vec) -> Vec:
        """Householder reflection of a point in the mirror plane."""
        n = self.normal
        return sub(x, scale(n, 2.0 * dot(n, sub(x, self.mirror_point))))

    def _camera_dir(self, u: float, v: float) -> tuple[float, float]:
        p = self.proj
        return (u - 0.5 * p.width) / p.fx, (v - 0.5 * p.height) / p.fy

    def virtual_ray(self, u: float, v: float) -> tuple[Vec, Vec]:
        """Output ray as seen by the room: from the virtual pivot, unit direction."""
        x, y = self._camera_dir(u, v)
        r, d, f = self.v_axes
        return self.v_origin, unit(
            (x * r[0] + y * d[0] + f[0], x * r[1] + y * d[1] + f[1], x * r[2] + y * d[2] + f[2])
        )

    def trace(self, u: float, v: float) -> tuple[Vec, Vec] | None:
        """Physically trace pixel ``(u, v)``: MEMS pivot -> mirror -> room.

        Returns the point on the mirror and the reflected unit direction, or
        ``None`` if the ray misses the reflector or the staff itself blocks it.
        """
        x, y = self._camera_dir(u, v)
        r, dn, f = self.axes
        d = unit(add(add(scale(r, x), scale(dn, y)), f))
        n = self.normal
        closing = dot(d, n)
        if closing >= -1e-9:  # parallel to, or arriving at the back of, the mirror
            return None
        t = dot(sub(self.mirror_point, self.origin), n) / closing
        if t <= 0.0:
            return None
        q = along(self.origin, d, t)
        if not self.on_mirror(q):
            return None
        out = sub(d, scale(n, 2.0 * closing))
        if any(c.hit(q, out, 5.0) for c in self.occluders):
            return None
        return q, out

    def on_mirror(self, q: Vec) -> bool:
        rel = sub(q, self.mirror_point)
        a, b = abs(dot(rel, self.mirror_long) - self.shift), abs(dot(rel, self.mirror_wide))
        return a <= self.half_len and b <= self.half_wid and a + b <= self.half_len + self.half_wid - self.corner

    def project(self, x: Vec) -> tuple[float, float, float] | None:
        """Closed-form inverse of :meth:`trace`: staff-frame point -> (u, v, depth)."""
        o = self.v_origin
        rel = (x[0] - o[0], x[1] - o[1], x[2] - o[2])
        r, d, f = self.v_axes
        w = rel[0] * f[0] + rel[1] * f[1] + rel[2] * f[2]
        if w <= 1e-6:
            return None
        p = self.proj
        return (
            p.fx * (rel[0] * r[0] + rel[1] * r[1] + rel[2] * r[2]) / w + 0.5 * p.width,
            p.fy * (rel[0] * d[0] + rel[1] * d[1] + rel[2] * d[2]) / w + 0.5 * p.height,
            w,
        )

    def mirror_exit(self, x: Vec) -> Vec | None:
        """Where on the mirror the light heading for ``x`` is reflected."""
        o, n = self.v_origin, self.normal
        d = sub(x, o)
        closing = dot(d, n)
        if closing <= 1e-12:
            return None
        q = along(o, d, dot(sub(self.mirror_point, o), n) / closing)
        return q if self.on_mirror(q) else None

    def in_raster(self, u: float, v: float) -> bool:
        return 0.0 <= u < self.proj.width and 0.0 <= v < self.proj.height

    def matrix(self, staff_to_world: Rigid) -> tuple:
        """3x4 world -> homogeneous pixel matrix, mirror included.

        This is what a GPU vertex shader needs. The reflection is linear, so a
        mirror-folded projector warps with an ordinary projective pipeline.
        """
        p = self.proj
        r, d, f = (staff_to_world.dir(a) for a in self.v_axes)
        o = staff_to_world.point(self.v_origin)
        rows = (
            add(scale(r, p.fx), scale(f, 0.5 * p.width)),
            add(scale(d, p.fy), scale(f, 0.5 * p.height)),
            f,
        )
        return tuple((*row, -dot(row, o)) for row in rows)


class Staff:
    """A staff with given parameters. Two instances matter: truth and estimate."""

    def __init__(self, params: StaffParams = StaffParams(), proj: Projector = Projector()):
        self.params, self.proj = params, proj

    def at(self, pose: Pose) -> Optics:
        p = self.params
        rz = rot_z(pose.pan + p.pan_zero)
        beta = pose.beta + p.tilt_zero
        cb, sb, ce, se = math.cos(beta), math.sin(beta), math.cos(p.axis_skew), math.sin(p.axis_skew)
        n_pan = (cb, -sb * se, sb * ce)
        wide_pan = (0.0, ce, se)
        # Long axis chosen to run from the near (inboard) edge to the far edge.
        long_pan = (-sb, -cb * se, cb * ce)
        axis_point = (p.axis_offset, 0.0, p.mirror_height)
        face = add(axis_point, scale(n_pan, p.surface_offset))

        rb = rotation(p.boresight)
        axes = tuple(matvec(rb, a) for a in ((0.0, -1.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)))
        origin = (p.decentre[0], p.decentre[1], p.mirror_height - p.proj_distance)
        if p.co_rotating:
            axes = tuple(matvec(rz, a) for a in axes)
            origin = matvec(rz, origin)
        return Optics(
            proj=self.proj,
            origin=origin,
            axes=axes,
            normal=matvec(rz, n_pan),
            mirror_point=matvec(rz, face),
            mirror_long=matvec(rz, long_pan),
            mirror_wide=matvec(rz, wide_pan),
            half_len=p.mirror_half_len,
            half_wid=p.mirror_half_wid,
            shift=p.mirror_shift,
            corner=p.mirror_corner,
            occluders=self.occluders(),
        )

    def occluders(self) -> tuple:
        """Parts of the staff that can shadow its own beam."""
        p = self.params
        top = p.mirror_height - p.proj_distance
        return (
            Cylinder("neck", (0.0, 0.0), p.neck_radius, 0.0, top),
            Cylinder("ring", (0.0, 0.0), p.ring_radius + 0.012, p.ring_height - 0.02, p.ring_height + 0.02),
            *(Plate(f"fin {k + 1}", math.radians(45.0) + math.tau * k / p.fins, p.fin_inner, p.fin_outer,
                    *((p.cable_fin_thick,) if k == p.cable_fin else
                      (p.fin_thick, p.fin_waist, p.mirror_height + p.fin_low, p.mirror_height,
                       p.mirror_height + p.fin_high)))
              for k in range(p.fins)),
        )


class RingCamera:
    """360-degree perception: ``count`` wide cameras in a collar below the crown.

    Each camera owns an equal azimuth sector. Pixels sit on an azimuth/elevation
    lattice with the pitch of a 1280 x 800 sensor mounted in portrait behind a
    160-degree lens: 720 of 800 columns fill a 90-degree sector, the rest overlap.
    Camera centres are on the collar radius, so the shaft never blocks the view.
    """

    def __init__(self, params: StaffParams = StaffParams(), count: int = 4,
                 pitch: float = math.radians(160.0 / 1280), el_min: float = math.radians(-72),
                 el_max: float = math.radians(72)):
        self.count, self.pitch = count, pitch
        self.sector = 2.0 * math.pi / count
        self.cols = round(self.sector / pitch)
        self.el_min, self.el_max = el_min, el_max
        self.rows = int((el_max - el_min) / pitch)
        self.centres = [
            (params.ring_radius * math.cos(k * self.sector),
             params.ring_radius * math.sin(k * self.sector), params.ring_height)
            for k in range(count)
        ]

    def ray(self, k: int, ix: float, iy: float) -> tuple[Vec, Vec]:
        az = (k - 0.5) * self.sector + (ix + 0.5) * self.pitch
        el = self.el_min + (iy + 0.5) * self.pitch
        c = math.cos(el)
        return self.centres[k], (c * math.cos(az), c * math.sin(az), math.sin(el))

    def project(self, x: Vec) -> tuple[int, float, float]:
        """Staff-frame point -> (camera index, column, row), fractional pixels."""
        k = round(math.atan2(x[1], x[0]) / self.sector) % self.count
        c = self.centres[k]
        dx, dy, dz = x[0] - c[0], x[1] - c[1], x[2] - c[2]
        rel = math.remainder(math.atan2(dy, dx) - k * self.sector, 2.0 * math.pi)
        el = math.atan2(dz, math.hypot(dx, dy))
        return (k, (rel + 0.5 * self.sector) / self.pitch - 0.5,
                (el - self.el_min) / self.pitch - 0.5)


class ColinearCamera:
    """Camera looking out through the same steering mirror as the beam.

    ``offset`` is its displacement from the projector pivot along (right, down).
    Zero models a perfect beam-splitter; 18 mm models a lens beside the MEMS
    aperture. Angles are returned as tangent-plane coordinates in radians.
    """

    def __init__(self, offset: tuple[float, float] = (0.0, 0.0)):
        self.offset = offset

    def centre(self, optics: Optics) -> Vec:
        r, d, _ = optics.v_axes
        return add(optics.v_origin, add(scale(r, self.offset[0]), scale(d, self.offset[1])))

    def observe(self, optics: Optics, x: Vec) -> tuple[float, float] | None:
        rel = sub(x, self.centre(optics))
        r, d, f = optics.v_axes
        w = dot(rel, f)
        return None if w <= 1e-9 else (dot(rel, r) / w, dot(rel, d) / w)


def world_ray(staff_to_world: Rigid, ray: tuple[Vec, Vec]) -> tuple[Vec, Vec]:
    return staff_to_world.point(ray[0]), staff_to_world.dir(ray[1])


def upright(xy: tuple[float, float], heading: float = 0.0) -> Rigid:
    """Staff standing vertically at ``xy``."""
    return Rigid(rot_z(heading), (xy[0], xy[1], 0.0))


def tilted(base: Rigid, rotvec: Vec, shift: Vec = (0.0, 0.0, 0.0)) -> Rigid:
    """``base`` rocked about the staff foot by ``rotvec`` (world frame), then moved."""
    return Rigid(matmul(rotation(rotvec), base.R), add(base.t, shift))
