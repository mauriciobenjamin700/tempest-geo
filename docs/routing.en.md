---
description: "Travel time by car, motorcycle, bus, bicycle and on foot: offline estimate, real route through OSRM with an injected httpx client, and the fallback between them."
---

# Routing and OSRM

Two layers that return the same `TravelEstimate`:

- **Offline estimate** — `estimate_travel` takes the straight line,
  multiplies it by the circuity factor (1.3 by default) and divides by the
  mode's average speed. Instant, approximate, no network.
- **Real route** — `OSRMBackend` talks to an
  [OSRM](https://project-osrm.org/) server: the public demo or your own.

## Offline estimate

```python
from tempest_geo import Coordinate, TravelEstimate, TravelModeEnum, estimate_travel

origin = Coordinate(latitude=-23.5505, longitude=-46.6333)
destination = Coordinate(latitude=-23.5015, longitude=-46.6553)

by_car: TravelEstimate = estimate_travel(origin, destination, TravelModeEnum.CAR)
by_bus: TravelEstimate = estimate_travel(origin, destination, TravelModeEnum.BUS)

print(round(by_car.distance_km, 2), round(by_car.duration_minutes, 1))  # 7.66 9.2
print(round(by_bus.duration_minutes, 1))  # 14.7
print(by_car.source)  # heuristic
```

Motorcycle, bus, bicycle and walking derive from the car through a single
map, `DEFAULT_MODE_DURATION_FACTORS` (bus 1.6x because of stops, motorcycle
0.95x). It scales both layers, so everything works with an OSRM that only
has a car profile.

## Real route through OSRM

`OSRMBackend` opens no connection: you **inject** the `httpx.AsyncClient`
and decide timeout, proxy and lifecycle. Here the server is simulated with
`httpx.MockTransport` so the example runs without network; in production,
drop the `transport=`.

```python
import asyncio

import httpx

from tempest_geo import Coordinate, OSRMBackend, TravelModeEnum

origin = Coordinate(latitude=-23.5505, longitude=-46.6333)
destination = Coordinate(latitude=-23.5015, longitude=-46.6553)


def osrm(request: httpx.Request) -> httpx.Response:
    route = {"distance": 9100.0, "duration": 960.0}
    return httpx.Response(200, json={"code": "Ok", "routes": [route]})


async def main() -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(osrm)) as client:
        backend = OSRMBackend(http_client=client)
        route = await backend.route(origin, destination, mode=TravelModeEnum.CAR)
    print(route.distance_km, route.duration_minutes, route.source)  # 9.1 16.0 osrm


asyncio.run(main())
```

!!! warning "The public demo only has the car"
    `router.project-osrm.org` serves the car profile and is rate-limited.
    For real motorcycle or bicycle profiles, run your own OSRM and pass
    `base_url=`.

`OSRMBackend` also routes through stops (`route_through`), returns the
route geometry (`with_geometry=True`) and distance matrices (`matrix`). It
satisfies the `RoutingBackend` `Protocol`: a test can pass any object with
the same three methods.

## Real route when possible, estimate when not

Every OSRM failure (network, error status, unexpected answer) comes out as
`RuntimeError`. The pattern is to try the real route and fall back to the
estimate:

```python
import asyncio

import httpx

from tempest_geo import (
    Coordinate,
    OSRMBackend,
    TravelEstimate,
    TravelModeEnum,
    estimate_travel,
)


async def eta(
    client: httpx.AsyncClient,
    origin: Coordinate,
    destination: Coordinate,
    mode: TravelModeEnum = TravelModeEnum.CAR,
) -> TravelEstimate:
    try:
        return await OSRMBackend(http_client=client).route(
            origin, destination, mode=mode
        )
    except RuntimeError:
        return estimate_travel(origin, destination, mode)


def down(request: httpx.Request) -> httpx.Response:
    return httpx.Response(503)


async def main() -> None:
    origin = Coordinate(latitude=-23.5505, longitude=-46.6333)
    destination = Coordinate(latitude=-23.5015, longitude=-46.6553)
    async with httpx.AsyncClient(transport=httpx.MockTransport(down)) as client:
        result = await eta(client, origin, destination)
    print(result.source)  # heuristic


asyncio.run(main())
```

The `source` field says which layer answered.

## Stops without network

`estimate_route_through` is the offline `route_through`: one leg per pair
of consecutive stops.

```python
from tempest_geo import Coordinate, estimate_route_through

stops = [
    Coordinate(latitude=-23.5505, longitude=-46.6333),
    Coordinate(latitude=-23.5300, longitude=-46.6400),
    Coordinate(latitude=-23.5015, longitude=-46.6553),
]
trip = estimate_route_through(stops)
print(len(trip.legs), round(trip.distance_km, 2), trip.source)  # 2 7.69 heuristic
```

## Recap

- `estimate_travel` is offline; `OSRMBackend.route` is the real road.
- The `httpx` client is yours: the package never opens or closes a
  connection.
- An OSRM failure is `RuntimeError`; falling back to the estimate is a
  `try`.
