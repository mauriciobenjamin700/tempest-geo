"""In-memory state of :class:`~tempest_geo.TrafficAggregator`, never exposed.

Kept apart from :mod:`tempest_geo.traffic` so that module stays readable;
nothing here is public.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from tempest_geo.schemas import Coordinate


@dataclass(slots=True)
class _Fix:
    """One kept position, on the graph's plane.

    Attributes:
        x (float): Plane x, metres.
        y (float): Plane y, metres.
        t (float): Device time, epoch seconds.
        coordinate (Coordinate): The position.
    """

    x: float
    y: float
    t: float
    coordinate: Coordinate


@dataclass(slots=True)
class _Trip:
    """In-memory state of one device's trip. Never stored, never exposed.

    Attributes:
        origin (tuple[float, float]): Where the trip started, plane metres.
        last (_Fix): Latest kept position (for outliers and the end trim).
        seen_at (float): Server time of the latest position, for the gap.
        pending (list[_Fix]): Positions waiting to be far enough behind.
        tail (_Fix | None): Last aggregated position, to join the next
            stretch to the previous one.
        carry (dict[int, list[float]]): Distance and time on the edge the
            device is on, not yet a sample.
        cell (tuple[str, ...]): Quality cell of the trip (its coarse
            dimension values), when quality is measured.
    """

    origin: tuple[float, float]
    last: _Fix
    seen_at: float
    pending: list[_Fix] = field(default_factory=list)
    tail: _Fix | None = None
    carry: dict[int, list[float]] = field(default_factory=dict)
    cell: tuple[str, ...] = ()


@dataclass(slots=True)
class _Sample:
    """One device's pass over one directed edge.

    Attributes:
        t (float): Device time of the pass.
        epoch (int): Salt epoch of ``t``.
        token (bytes): HMAC of the device pseudonym and the edge, under the
            epoch salt.
        speed_mps (float): Speed over the pass.
    """

    t: float
    epoch: int
    token: bytes
    speed_mps: float
