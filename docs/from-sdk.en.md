---
description: "For tempest-fastapi-sdk users: where each geo module came from, what changed (EventPublisher in place of SSEBroker) and what stayed in the SDK (database and routers)."
---

# Coming from tempest-fastapi-sdk

The core of `tempest_fastapi_sdk.geo` lives here now. If your service is
FastAPI and uses the SDK, **change nothing**: the design is for the SDK to
depend on `tempest-geo` and keep exporting the same
`tempest_fastapi_sdk.geo` names, as the same objects
(`tempest_fastapi_sdk.geo.haversine_km is tempest_geo.haversine_km`).

Install `tempest-geo` directly when the project is **not** FastAPI — a
Django project, a worker, a script.

## Where each module came from

Every public name comes from the root in both packages, so the mapping is
a prefix swap:

| In the SDK | Here |
| --- | --- |
| `from tempest_fastapi_sdk.geo import X` | `from tempest_geo import X` |
| `tempest_fastapi_sdk.geo.<module>` | `tempest_geo.<module>` (same module name) |
| `[geo]` extra (`httpx`) | the base (`httpx` is already in it) |

The modules that came: `distance`, `geometry`, `polyline`, `grid`,
`estimate`, `routing`, `geocoding`, `osm`, `cache`, `map_matching`,
`match_quality`, `road_graph`, `road_inference`, `places`, `trip_intent`,
`trip_vocabulary`, `municipalities`, `br`, `br_map`, `enums`, `schemas`,
`live`, `traffic` and the pure part of `location`.

## What changed

One thing: the `broker` parameter of `LivePositionStore` and
`TrafficAggregator` was annotated as `SSEBroker` (an SDK class, with
Starlette underneath). Here it is an
[`EventPublisher`](live.md#the-publisher-eventpublisher), a one-method
`Protocol`:

```python
from collections.abc import Awaitable, Mapping

from tempest_geo import EventPublisher


class Recorder:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str | None]] = []

    def publish(
        self, channel: str, data: Mapping[str, object], /, *, event: str | None = None
    ) -> Awaitable[None]:
        self.sent.append((channel, event))
        return _done()


async def _done() -> None:
    return None


publisher: EventPublisher = Recorder()
print(isinstance(publisher, Recorder))  # True
```

The SDK's `SSEBroker` satisfies the protocol as it is, so code that already
passes `broker=SSEBroker(...)` stays the same. The test
`tests/geo/test_publisher.py` proves with `mypy` that the signature of
`SSEBroker.publish` is accepted.

No other behaviour changed: error messages, defaults and names are the
SDK's. The default `user_agent` of `NominatimBackend` is still
`"tempest-fastapi-sdk"` — pass your own.

## What stayed in the SDK

Everything that depends on FastAPI or SQLAlchemy:

| Stayed in the SDK | Why | Here, the equivalent |
| --- | --- | --- |
| `GeoPointMixin`, `GeoRepositoryMixin`, `PostGISRepositoryMixin`, `NearbyMatch`, `haversine_distance_sql`, `make_geo_point_model` | SQLAlchemy/PostGIS columns and queries | `bounding_box` + `haversine_km` for the same math in Python |
| `BRLocationMixin`, `br_location_distribution` | SQLAlchemy columns and `GROUP BY` | `resolve_br_municipality`, `BRLocationSchema`, `BRLocationDistributionSchema` — see the [Django recipe](recipes/django.md) |
| `make_live_position_router`, `LivePositionPublishResponseSchema`, `LIVE_POSITION_INACTIVE_ERROR` | FastAPI router | `LivePositionStore` |
| `make_traffic_router`, `make_match_quality_router`, `RoadGraphTileSchema`, `TRAFFIC_INVALID_BBOX_ERROR` | FastAPI router | `TrafficAggregator`, `TrafficSnapshotSchema.within` |
| `FakeGeocodingBackend`, `FakeRoutingBackend`, `FakePlacesBackend` (`tempest_fastapi_sdk.testing.fakes`) | they share the SDK's fake base | any object with the methods of `GeocodingBackend`, `RoutingBackend` or `PlacesBackend` |

## Recap

- In the SDK, nothing changes.
- Outside FastAPI, swap `tempest_fastapi_sdk.geo` for `tempest_geo`.
- `broker=` takes any `EventPublisher`; `SSEBroker` is one.
- Database and HTTP routes stayed in the SDK.
