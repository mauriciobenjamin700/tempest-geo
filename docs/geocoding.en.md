---
description: "Address to coordinate and back through Nominatim (OpenStreetMap), with a pluggable cache in front (memory, Redis or your framework's cache) and points of interest via Overpass."
---

# Geocoding

`NominatimBackend` resolves address → coordinate (`geocode`) and
coordinate → address (`reverse`) on any [Nominatim](https://nominatim.org/)
server: the public OpenStreetMap instance or your own. As with OSRM, the
`httpx.AsyncClient` is injected.

!!! warning "Public instance rules"
    `nominatim.openstreetmap.org` requires a `User-Agent` that identifies
    your application and accepts about one request per second. Pass your
    own `user_agent=` and put a cache in front (below).

## Address and coordinate

The server is simulated with `httpx.MockTransport` so the example runs
without network.

```python
import asyncio

import httpx

from tempest_geo import Coordinate, NominatimBackend

ANSWERS: dict[str, object] = {
    "/search": [
        {
            "lat": "-23.5613",
            "lon": "-46.6565",
            "display_name": "Avenida Paulista, São Paulo, Brasil",
            "address": {"city": "São Paulo", "state": "São Paulo"},
        }
    ],
    "/reverse": {
        "lat": "-5.0892",
        "lon": "-42.8018",
        "display_name": "Centro, Teresina, Piauí, Brasil",
        "address": {"city": "Teresina", "state": "Piauí"},
    },
}


def nominatim(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json=ANSWERS[request.url.path])


async def main() -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(nominatim)) as client:
        geocoder = NominatimBackend(
            http_client=client, user_agent="my-app/1.0 (ops@example.com)"
        )
        found = await geocoder.geocode("Avenida Paulista")
        assert found is not None and found.address is not None
        print(found.coordinate.latitude, found.address.city)  # -23.5613 São Paulo

        place = await geocoder.reverse(Coordinate(latitude=-5.0892, longitude=-42.8018))
        assert place is not None and place.address is not None
        print(place.address.city, place.address.state)  # Teresina Piauí


asyncio.run(main())
```

Nothing found is `None`. A network failure or an error status is
`RuntimeError`.

## A cache in front

`CachedGeocodingBackend` wraps any `GeocodingBackend`. `reverse` rounds
the coordinate (3 decimal places, ~111 m) before building the key, so a GPS
that wobbles a few metres hits the same entry:

```python
import asyncio

import httpx

from tempest_geo import (
    CachedGeocodingBackend,
    Coordinate,
    InMemoryGeocodeCacheStore,
    NominatimBackend,
)

calls: list[str] = []


def nominatim(request: httpx.Request) -> httpx.Response:
    calls.append(request.url.path)
    return httpx.Response(
        200,
        json={
            "lat": "-5.0892",
            "lon": "-42.8018",
            "display_name": "Centro, Teresina, Piauí, Brasil",
            "address": {"city": "Teresina"},
        },
    )


async def main() -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(nominatim)) as client:
        cached = CachedGeocodingBackend(
            backend=NominatimBackend(http_client=client, user_agent="my-app/1.0"),
            store=InMemoryGeocodeCacheStore(),
        )
        first = await cached.reverse(Coordinate(latitude=-5.08921, longitude=-42.80179))
        again = await cached.reverse(Coordinate(latitude=-5.08924, longitude=-42.80181))
    print(again == first, len(calls))  # True 1


asyncio.run(main())
```

The store is a `Protocol` with two async methods over text (`get`, and
`set` with a TTL). Two ship ready: `InMemoryGeocodeCacheStore` (tests and
development) and `RedisGeocodeCacheStore` (takes your `redis.asyncio`
client). A failing store is logged and treated as a cache miss, never as
an error to the caller. The [Django recipe](recipes/django.md) shows a
store over Django's cache.

## Points of interest

`OverpassPlacesBackend` searches hospitals, pharmacies, schools... around a
point through OpenStreetMap's Overpass API, and `parse_overpass_places`
turns an `[out:json]` answer into `PlaceSchema` with no network at all:

```python
from pydantic import JsonValue

from tempest_geo import parse_overpass_places

payload: dict[str, JsonValue] = {
    "elements": [
        {
            "type": "node",
            "id": 1,
            "lat": -5.09,
            "lon": -42.80,
            "tags": {"amenity": "pharmacy", "name": "Farmácia Central"},
        }
    ]
}
places = parse_overpass_places(payload)
print(places[0].name, places[0].categories)  # Farmácia Central ['pharmacy']
```

## Recap

- `NominatimBackend(http_client=..., user_agent=...)` for `geocode` and
  `reverse`.
- `CachedGeocodingBackend` + a store (memory, Redis or yours) so the same
  question is not asked twice.
- `OverpassPlacesBackend` and `parse_overpass_places` for points of
  interest.
