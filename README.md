# tempest-geo

> **Docs:** [PT-BR](https://mauriciobenjamin700.github.io/tempest-geo/) · [EN-US](https://mauriciobenjamin700.github.io/tempest-geo/en/)

Framework-free geolocation: distance and geometry, OSRM routing, Nominatim
geocoding with a pluggable cache, HMM map matching, live position, k-anonymous
fleet traffic, and the 5571 IBGE municipalities of Brazil offline. No paid
API, and no FastAPI, Starlette, SQLAlchemy or Alembic — it runs the same in a
FastAPI service, a Django view or a plain script.

## Install

```bash
uv add tempest-geo
```

Python 3.12+. The base depends on `httpx`, `pydantic` and `tempest-common`
only, and there is no extra: the Redis stores take your client and never
import `redis`.

## Example

```python
from tempest_geo import (
    Coordinate,
    TravelModeEnum,
    estimate_travel,
    haversine_km,
    municipality_by_name,
    uf_at,
)

teresina = municipality_by_name("teresina", "PI")
parnaiba = municipality_by_name("parnaiba", "PI")
assert teresina is not None and parnaiba is not None

print(teresina.ibge_code)  # 2211001
print(round(haversine_km(teresina.coordinate, parnaiba.coordinate)))  # 268

trip = estimate_travel(teresina.coordinate, parnaiba.coordinate, TravelModeEnum.BUS)
print(round(trip.duration_minutes))  # 670
print(uf_at(Coordinate(latitude=-5.0892, longitude=-42.8019)))  # PI
```

Nothing above touches the network. `OSRMBackend` and `NominatimBackend`
take an `httpx.AsyncClient` you inject.

## What is in it

Every public name is exported from the `tempest_geo` root, lazily: `import
tempest_geo` loads no submodule.

| Theme | Main names |
| --- | --- |
| Distance and geometry | `Coordinate`, `haversine_km`, `within_radius`, `nearest`, `bounding_box`, `point_in_polygon`, `cell_for` |
| Routing | `estimate_travel`, `OSRMBackend`, `estimate_route_through` |
| Geocoding | `NominatimBackend`, `RetryingGeocoder`, `CachedGeocodingBackend`, `RedisGeocodeCacheStore`, `OverpassPlacesBackend` |
| Map matching | `RoadGraph`, `road_graph_from_overpass`, `match_to_roads`, `MatchQualityTracker`, `infer_road_candidates` |
| Brazil | `municipality_by_name`, `find_municipalities_in_text`, `uf_at`, `render_br_map_svg`, `BRLocationSchema`, `resolve_br_coordinate` |
| Live data | `EventPublisher`, `LivePositionStore`, `TrafficAggregator` |
| Trip intent | `parse_trip_intent` |

## Coming from tempest-fastapi-sdk

This is the framework-free core of `tempest_fastapi_sdk.geo`. A FastAPI
service that uses the SDK changes nothing: the design is for the SDK to
depend on `tempest-geo` and re-export the same objects. The database mixins
(`GeoPointMixin`, `BRLocationMixin`...) and the routers stay in the SDK. See
[Coming from tempest-fastapi-sdk](https://mauriciobenjamin700.github.io/tempest-geo/en/from-sdk/).

## Development

```bash
make install     # uv sync with the docs group
make check       # ruff + format check + mypy --strict + pytest
make docs-build  # mkdocs build --strict, both locales
make smoke       # build the wheel, install it in a clean venv, import everything
```

Releases run locally (`make release`, `make publish`, `make docs-deploy`);
nothing depends on GitHub Actions.

## License

MIT.
