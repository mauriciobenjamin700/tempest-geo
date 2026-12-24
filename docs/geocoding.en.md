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

## Trying again when the server fails

A refused connection or a `429` usually clears in seconds.
`RetryingGeocoder` wraps any `GeocodingBackend` and repeats `geocode` and
`reverse` in those cases. Here the server refuses the first request and asks
for one second:

```python
import asyncio

import httpx
from tempest_common.http import RetryPolicy

from tempest_geo import NominatimBackend, RetryingGeocoder

calls: list[str] = []


def nominatim(request: httpx.Request) -> httpx.Response:
    calls.append(request.url.path)
    if len(calls) == 1:
        return httpx.Response(429, headers={"Retry-After": "1"})
    return httpx.Response(
        200, json=[{"lat": "-23.5613", "lon": "-46.6565", "display_name": "Paulista"}]
    )


async def main() -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(nominatim)) as client:
        geocoder = RetryingGeocoder(
            NominatimBackend(http_client=client, user_agent="my-app/1.0"),
            policy=RetryPolicy(max_attempts=3),
        )
        found = await geocoder.geocode("Avenida Paulista")
    print(found.display_name if found else None, len(calls))  # Paulista 2


asyncio.run(main())
```

What it repeats and what it does not:

| What happened | Repeats? |
| --- | --- |
| refused connection, dropped connection, timeout | yes |
| a status in `policy.retry_statuses` (`429`, `500`, `502`, `503`, `504`) | yes |
| another `4xx` (`403` for a missing `User-Agent`, say) | no, it fails at once |
| place not found (`None`) | no, that is the answer |

Between attempts it waits what the `RetryPolicy` says, or the server's
`Retry-After` when that is longer. A `Retry-After` above
`max_retry_after_seconds` (60 by default) ends the attempts there: raise that
limit in a background job. When the attempts run out, the backend's last
error goes up unchanged.

!!! tip "`NominatimBackend` raises `RuntimeError`"
    So a decorator that retries `httpx.HTTPError` around it never fires.
    `RetryingGeocoder` looks for the httpx error in the cause
    (`raise ... from`), so it works for a backend of yours too.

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

To use both, the cache goes outside:
`CachedGeocodingBackend(backend=RetryingGeocoder(...), store=...)`.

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
- `RetryingGeocoder` around the backend to get past network failures and `429`.
- `CachedGeocodingBackend` + a store (memory, Redis or yours) so the same
  question is not asked twice.
- `OverpassPlacesBackend` and `parse_overpass_places` for points of
  interest.
