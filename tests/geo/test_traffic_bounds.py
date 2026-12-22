"""Bounds of :class:`TrafficAggregator` against a hostile publisher.

A publisher picks ``recorded_at``; device time only has to increase. These
tests pin the two costs that used to grow without limit: the road-graph
search a long step triggers when the stretch is matched, and the pending
fixes of a trip that never moves away from one spot.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import pytest

from tempest_geo import (
    RoadEdge,
    RoadGraph,
    TrafficAggregator,
    TrafficPrivacy,
)
from tests.geo.traffic_helpers import T0, Clock, at, position

GRID_STEP_M: float = 100.0
"""Block length of the synthetic grid."""


def _grid(size: int) -> RoadGraph:
    """A two-way grid of ``size`` x ``size`` nodes, ``GRID_STEP_M`` apart.

    Args:
        size (int): Nodes per side.

    Returns:
        RoadGraph: The graph.
    """
    nodes = [
        at(j * GRID_STEP_M, i * GRID_STEP_M) for i in range(size) for j in range(size)
    ]
    edges: list[RoadEdge] = []
    for i in range(size):
        for j in range(size):
            k = i * size + j
            if j + 1 < size:
                edges.append(RoadEdge(start=k, end=k + 1))
            if i + 1 < size:
                edges.append(RoadEdge(start=k, end=k + size))
    return RoadGraph(nodes, edges, two_way=True)


def _count_settled(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Count the nodes every ``RoadGraph.shortest_paths`` call settles.

    Args:
        monkeypatch (pytest.MonkeyPatch): Fixture.

    Returns:
        list[int]: One-element counter, updated in place.
    """
    counter = [0]
    original = RoadGraph.shortest_paths

    def counted(
        self: RoadGraph, source: int, targets: Sequence[int], limit: float
    ) -> tuple[dict[int, float], dict[int, int]]:
        """Delegate and count.

        Args:
            self (RoadGraph): The graph.
            source (int): Source node.
            targets (Sequence[int]): Target nodes.
            limit (float): Search bound.

        Returns:
            tuple[dict[int, float], dict[int, int]]: What the original returns.
        """
        dist, prev = original(self, source, targets, limit)
        counter[0] += len(dist)
        return dist, prev

    monkeypatch.setattr(RoadGraph, "shortest_paths", counted)
    return counter


def _feed(
    agg: TrafficAggregator,
    clock: Clock,
    points: list[tuple[float, float]],
    *,
    speed: float,
) -> None:
    """Post ``points`` with device time spaced at ``speed`` m/s, then process.

    Device time starts in 2001, the way a hostile publisher backdates it; the
    server clock advances one second per post.

    Args:
        agg (TrafficAggregator): The aggregator.
        clock (Clock): Server clock.
        points (list[tuple[float, float]]): ``(x, y)`` metres, in order.
        speed (float): Metres per second the device time claims.
    """
    t = 978_307_200.0
    previous: tuple[float, float] | None = None
    for x, y in points:
        if previous is not None:
            t += max(5.0, math.hypot(x - previous[0], y - previous[1]) / speed)
        previous = (x, y)
        clock.now += 1
        agg.add_position("driver-1", position(x, y, t))
    agg.process()


class TestLongStepsDoNotSearchTheGraph:
    """A step longer than ``max_speed_kmh`` allows breaks the chain."""

    def test_corner_to_corner_jumps_settle_no_more_than_honest_driving(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Backdated fixes 7 km apart cost what a short honest drive costs."""
        size = 60
        counter = _count_settled(monkeypatch)
        clock = Clock()
        agg = TrafficAggregator(_grid(size), clock=clock)
        near, far = (200.0, 200.0), (5700.0, 5700.0)
        points = [(3000.0, 200.0)] + [near if k % 2 == 0 else far for k in range(20)]
        points.append((5700.0, 200.0))

        _feed(agg, clock, points, speed=45.0)

        assert counter[0] < 5_000

    def test_longest_allowed_step_costs_the_same_on_a_bigger_graph(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Just under the cap, the search is a ball of the step, not the graph."""
        counter = _count_settled(monkeypatch)
        settled: list[int] = []
        for size in (80, 120):
            counter[0] = 0
            clock = Clock()
            agg = TrafficAggregator(_grid(size), clock=clock)
            near, far = (200.0, 200.0), (2800.0, 2800.0)
            points = [(1500.0, 200.0)] + [near if k % 2 == 0 else far for k in range(6)]
            points.append((2800.0, 200.0))
            _feed(agg, clock, points, speed=45.0)
            settled.append(counter[0])

        assert settled[0] > 0
        assert settled[0] == settled[1]

    def test_sparse_honest_step_is_still_matched(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A 60 s, 800 m step along a street keeps its chain and its sample."""
        counter = _count_settled(monkeypatch)
        clock = Clock()
        agg = TrafficAggregator(_grid(30), clock=clock)
        for n, x in enumerate((0.0, 400.0, 1200.0, 2000.0, 2800.0)):
            clock.now = T0 + 60 * n
            agg.add_position("driver-1", position(x, 1000.0, clock.now))
        agg.process()
        agg.end_trip("driver-1")

        assert counter[0] > 0
        assert agg._samples


class TestPendingIsBounded:
    """A device that never leaves one spot cannot grow its trip forever."""

    def test_stationary_flood_is_capped(self) -> None:
        """Ten thousand fixes on one spot keep at most ``max_pending_fixes``."""
        clock = Clock()
        privacy = TrafficPrivacy()
        agg = TrafficAggregator(_grid(10), privacy=privacy, clock=clock)
        agg.add_position("driver-1", position(0, 0, T0))
        t = T0 + 60
        for n in range(10_000):
            clock.now = T0 + n / 100
            agg.add_position("driver-1", position(500, 0, t))
            t += 1e-6
            if n % 30 == 29:
                agg.process()

        held = sum(len(trip.pending) for trip in agg._trips.values())
        assert held <= privacy.max_pending_fixes
