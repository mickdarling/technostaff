"""The living-room demo with a second projector: its small sharp picture goes where you look, by way of a mirror.

``PairShow`` is ``projector_output.Show`` with two pictures. Everything else is the same: the trackers, the viewer, the
steering, and the eyes that stay dark. New is that somebody has to say where the glass is. If nobody can, the second
picture is black in the very next frame, and the first one fills the hole by itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .blackout import cone_spans, dark_part
from .foveated_renderer import FoveatedFrame, FoveatedRenderer
from .projector_output import Show, Shown
from .raster import Raster, fade


class Glass(Protocol):
    """The mirror's motors while the picture runs."""

    trouble: str  # what went wrong last, for people

    def send(self, yaw: float, pitch: float) -> None: ...

    def at(self, when: float) -> tuple[float, float] | None:
        """Where the glass will be at ``when``. None: nobody knows."""
        ...


@dataclass
class PairShow(Show):
    """Give it a ``steering``. ``renderer`` is the first projector's own; only its place and its scene are used."""

    pair: FoveatedRenderer | None = None
    glass: Glass | None = None
    last: FoveatedFrame | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.pair is None or self.glass is None or self.steering is None:
            raise ValueError("two projectors need a renderer for both, a mirror, and somebody who steers it")
        if self.divide:
            raise ValueError("a divided wall has no single place for the sharp picture to go to")

    def frame(self, now: float) -> Shown:
        pair, glass = self.pair, self.glass
        assert pair is not None and glass is not None
        step = 0.0 if self._last is None else max(0.0, now - self._last)
        self._last = now
        self.audience.see(self.tracker.poll(now))
        viewers = self.audience.at(now, self.lead + 0.5 * self.hold)
        eye = self._eye = self._drawn_for(viewers, step)
        self._brighter(viewers, step)
        aim = self._aim(now, viewers, eye) if self._level > 0.0 else None

        lit = now + self.lead  # when this picture's light reaches the wall
        there, then = glass.at(lit), glass.at(lit + self.hold)
        if there is None or then is None:
            aim, there, then = None, (0.0, 0.0), (0.0, 0.0)
        pair.core, pair.feather, pair.hold = self.core, self.feather, self.hold
        pair.late = self.lead + self.tracker.traits.late
        behind = pair.rig.mirror.mirrored(pair.rig.narrow, *there)
        balls = self._dark(now, pair.rig.wide.origin, behind.origin)
        if self._level > 0.0:
            made = pair.frame(now, eye, aim, balls, there, then=then)
            if aim is not None:
                glass.send(*made.order)
            fade(made.wide, self._level)
            fade(made.narrow, self._level)
            self.last, wide, narrow, core = made, made.wide, made.narrow, made.patch.core
        else:
            (w, h), (a, b) = (size or (p.width, p.height) for size, p in (
                (pair.wide_size, pair.rig.wide), (pair.narrow_size, pair.rig.narrow)))
            wide, narrow, core = Raster(w, h), Raster(a, b), 0.0
        beam = self.renderer.beam
        return Shown(wide, eye, viewers, balls, dark_part(beam, cone_spans(beam, balls)), self._level, aim, core,
                     second=narrow)
