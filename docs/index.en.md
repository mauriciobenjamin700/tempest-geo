---
description: "What tempest-geo is: geolocation with no web framework and no paid API, for FastAPI, Django or a script. Distance, routing, geocoding, map matching and Brazil."
---

# tempest-geo

**Geolocation with no web framework and no paid API.**

`tempest-fastapi-sdk` shipped everything together: distance, routing,
geocoding, the IBGE municipalities, and FastAPI and SQLAlchemy as well.
Anyone who only wanted the distance between two cities in a Django project
got FastAPI along with it.

`tempest-geo` is the geolocation core, on its own. It does not import
FastAPI, Starlette, SQLAlchemy or Alembic, and it runs the same in a
FastAPI service, a Django view or a script.

```python
from tempest_geo import Coordinate, haversine_km, municipality_by_name

teresina = municipality_by_name("teresina", "PI")
parnaiba = municipality_by_name("parnaiba", "PI")
assert teresina is not None and parnaiba is not None

print(teresina.ibge_code)  # 2211001
print(round(haversine_km(teresina.coordinate, parnaiba.coordinate)))  # 268
print(Coordinate(latitude=-5.09, longitude=-42.8).latitude)  # -5.09
```

No line above touches the network: the 5571 IBGE municipalities, with code
and seat coordinate, ship inside the package.

!!! info "Coming from `tempest-fastapi-sdk`?"
    Change nothing: the design is for the SDK to depend on `tempest-geo`
    and keep exporting the same `tempest_fastapi_sdk.geo` names, as the
    same objects as this package. See
    [Coming from tempest-fastapi-sdk](from-sdk.md).

## What is here

Every public name comes from the root, `tempest_geo`, as it does from
`tempest_fastapi_sdk.geo`:

| Theme | Main names |
| --- | --- |
| [Distance and geometry](distance.md) | `Coordinate`, `haversine_km`, `within_radius`, `nearest`, `bounding_box`, `point_in_polygon`, `cell_for` |
| [Routing and OSRM](routing.md) | `estimate_travel`, `OSRMBackend`, `estimate_route_through`, `TravelModeEnum` |
| [Geocoding](geocoding.md) | `NominatimBackend`, `RetryingGeocoder`, `CachedGeocodingBackend`, `OverpassPlacesBackend` |
| [Map matching and quality](map-matching.md) | `RoadGraph`, `road_graph_from_overpass`, `match_to_roads`, `MatchQualityTracker` |
| [Brazil map and municipalities](brazil.md) | `municipality_by_name`, `find_municipalities_in_text`, `uf_at`, `render_br_map_svg`, `BRLocationSchema` |
| [Traffic and live position](live.md) | `LivePositionStore`, `TrafficAggregator`, `EventPublisher` |
| [Trip intent](trip-intent.md) | `parse_trip_intent` |

`import tempest_geo` loads no submodule: each name is imported on first
access. Code that only uses `haversine_km` does not pay for the
municipality table.

## Where to start

1. [Installation](installation.md).
2. [Distance and geometry](distance.md) — the offline math.
3. [Routing and OSRM](routing.md) — travel time, with and without network.
4. [Brazil map and municipalities](brazil.md) — IBGE, CEP and the state map.
5. The [Django recipe](recipes/django.md).

## Recap

- `tempest-geo` = `tempest_fastapi_sdk.geo` without the web framework.
- Base: `pydantic`, `httpx` and `tempest-common`. No extra.
- What needs a database or an HTTP route (`GeoPointMixin`,
  `BRLocationMixin`, the routers) stayed in the SDK.
