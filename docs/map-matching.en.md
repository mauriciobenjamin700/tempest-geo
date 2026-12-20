---
description: "Road graph from OpenStreetMap, snapping GPS positions to the road (HMM map matching) and the quality of that matching measured per window."
---

# Map matching and quality

A phone's GPS drifts a few metres sideways. To know **which road** the
vehicle is on — and how fast that road moves — every position has to be
snapped to a road graph. That is what this page covers.

## The road graph

`RoadGraph` is nodes (`Coordinate`) and edges (`RoadEdge`). Build it by
hand, as below, or load it from an OpenStreetMap excerpt with
`road_graph_from_overpass` (an Overpass API `[out:json]` answer),
`road_graph_from_geojson`, `road_graph_from_osm_json` or `load_road_graph`
(a file on disk, cached).

```python
from tempest_geo import road_graph_from_overpass

overpass: dict[str, object] = {
    "elements": [
        {"type": "node", "id": 1, "lat": -5.09, "lon": -42.801},
        {"type": "node", "id": 2, "lat": -5.09, "lon": -42.800},
        {"type": "node", "id": 3, "lat": -5.09, "lon": -42.799},
        {
            "type": "way",
            "id": 10,
            "nodes": [1, 2, 3],
            "tags": {"highway": "residential", "name": "Rua A"},
        },
        {"type": "way", "id": 11, "nodes": [1, 3], "tags": {"highway": "footway"}},
    ]
}
graph = road_graph_from_overpass(overpass)
print(len(graph.nodes), len(graph.edges))  # 3 2
print(graph.edges[0].data["name"], graph.is_two_way(0))  # Rua A True
```

The footway was left out: by default only roads a car drives on come in
(`OSM_DRIVABLE_HIGHWAYS`). One-way follows the OSM `oneway` tag.

## Snapping positions: `match_to_roads`

`match_to_roads` is hidden Markov model (HMM) map matching, ported from
`tempest-react-sdk`: for each position it picks the edge that best explains
the whole sequence, not just the closest one.

```python
from tempest_geo import (
    Coordinate,
    RoadEdge,
    RoadGraph,
    destination_point,
    match_to_roads,
)

corner = Coordinate(latitude=-5.0900, longitude=-42.8000)
graph = RoadGraph(
    [corner, destination_point(corner, 90, 0.4), destination_point(corner, 0, 0.4)],
    [
        RoadEdge(start=0, end=1, two_way=True, id="Rua A"),
        RoadEdge(start=0, end=2, two_way=True, id="Rua B"),
    ],
)

fixes = [
    destination_point(destination_point(corner, 90, km), 0, 0.004)
    for km in (0.05, 0.10, 0.15, 0.20, 0.25)
]
result = match_to_roads(fixes, graph, timestamps=[0.0, 5.0, 10.0, 15.0, 20.0])

print([m.edge.id if m else None for m in result.matches])  # ['Rua A', 'Rua A', 'Rua A', 'Rua A', 'Rua A']
print(round(max(m.distance_m for m in result.matches if m), 1))  # 4.0
print(result.breaks, result.unmatched)  # 0 0
```

The five positions, 4 m north of Rua A, landed on Rua A. `timestamps` is
optional: with it, the detour allowed between two positions grows with the
interval between them, which matters for sparse positions (one every 5 to
30 s). Without it the bound is fixed and tuned for 1 Hz. When no
transition is possible the chain restarts at that position and `breaks`
counts the restarts. The options (search radius, GPS deviation, detour
bound) live in `RoadMatchOptions`.

## Matching quality

Snapping to the wrong road is silent. `MatchQualityTracker` measures,
per time window, indicators of the matching — distance to the road,
switches between parallel roads, unmatched positions — aggregated per cell
of coarse dimensions (city, device model...) and published only when the
cell has enough devices (`min_devices`).

In practice you do not build the tracker: pass
`quality=MatchQualityOptions()` to `TrafficAggregator` (see
[Traffic and live position](live.md)) and read
`aggregator.quality_snapshot()`. The published references
(`MATCH_QUALITY_REFERENCES`) give the measured baseline to compare against.

## Roads the map does not have

When many positions sit off every road in the same place, the road may
exist and the map may lack it. `OffRoadDensity` accumulates those positions
per cell, and `infer_road_candidates` returns the dense cells as
`RoadCandidateSchema` (only the lines away from every existing road), for
someone to review before editing the map: nothing is added to the graph.
`road_candidates_geojson` exports them to open in JOSM or QGIS.

## Recap

- `RoadGraph` by hand or from OpenStreetMap (`road_graph_from_overpass`,
  `load_road_graph`).
- `match_to_roads` snaps a sequence of positions; `timestamps` helps with
  sparse positions.
- `quality=` on `TrafficAggregator` measures the matching k-anonymously.
- `OffRoadDensity` + `infer_road_candidates` suggest missing roads.
