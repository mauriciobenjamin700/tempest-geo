---
description: "Use to run tempest-geo in a Django project: geocoding cache over Django's cache, async views, city/state on a model, per-state count and live position via Channels."
---

# Django

`tempest-geo` has no Django integration package, and does not need one:
the places where your project plugs in are small `Protocol`s and Pydantic
schemas. This recipe shows where each piece fits:

- a **`GeocodeCacheStore`** over Django's cache — two methods;
- **async views** that reverse-geocode and validate city/state;
- **city and state on a model**, with the official spelling and IBGE code;
- the **per-state count** with the Django ORM, for the map;
- an **`EventPublisher`** over the Django Channels channel layer.

!!! warning "These blocks do not run in the package's suite"
    Django is not a dependency of `tempest-geo`, not even a development
    one. So the blocks on this page start with the marker
    `# docs-example: skip (needs Django)` and the examples guard
    (`tests/test_docs_examples_guard.py`) skips them — unlike every other
    page, where each block runs and passes `mypy --strict`.

    The code was checked by hand with Django 6.1.4 and Channels 4.3.2,
    SQLite and `LocMemCache`, with the Nominatim server simulated by
    `httpx.MockTransport`: both views (200, 404 and 422), the cache
    answering the second call with no new request, the model storing the
    official spelling and refusing a city that does not exist, the
    per-state count and the event reaching the channel layer group. The
    outputs quoted below come from that run.

It uses async views, the async cache (`aget`, `aset`) and the async ORM
(`acount`, `async for`), which Django has had since 4.1.

## The geocoding cache

`CachedGeocodingBackend` takes any object with async `get` and `set` over
text. Django's cache does:

```python title="geo/stores.py"
# docs-example: skip (needs Django)
from django.core.cache import cache


class DjangoCacheGeocodeStore:
    async def get(self, key: str) -> str | None:
        value = await cache.aget(f"geocode:{key}")
        return value if isinstance(value, str) else None

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        await cache.aset(f"geocode:{key}", value, timeout=ttl_seconds)
```

With Redis as Django's cache backend
(`django.core.cache.backends.redis.RedisCache`), the cache is shared
between workers with nothing else.

## The views

The `httpx.AsyncClient` opens and closes per request. For high volume,
keep one client per process (created in the app's `ready()`) and pass the
same one to the backends.

```python title="geo/views.py"
# docs-example: skip (needs Django)
import httpx
from django.http import HttpRequest, JsonResponse
from pydantic import ValidationError

from tempest_geo import (
    BRLocationSchema,
    CachedGeocodingBackend,
    Coordinate,
    NominatimBackend,
)

from geo.stores import DjangoCacheGeocodeStore


async def reverse_geocode(request: HttpRequest) -> JsonResponse:
    try:
        point = Coordinate(
            latitude=float(request.GET["lat"]), longitude=float(request.GET["lng"])
        )
    except (KeyError, ValueError, ValidationError):
        return JsonResponse({"detail": "lat and lng are required"}, status=422)
    async with httpx.AsyncClient(timeout=10.0) as client:
        geocoder = CachedGeocodingBackend(
            backend=NominatimBackend(
                http_client=client, user_agent="my-site/1.0 (ops@example.com)"
            ),
            store=DjangoCacheGeocodeStore(),
        )
        result = await geocoder.reverse(point)
    if result is None:
        return JsonResponse({"detail": "nothing found"}, status=404)
    return JsonResponse(result.model_dump(mode="json"))


async def check_location(request: HttpRequest) -> JsonResponse:
    try:
        location = BRLocationSchema.model_validate_json(request.body)
    except ValidationError as exc:
        errors = exc.errors(include_url=False, include_context=False)
        return JsonResponse({"detail": errors}, status=422)
    return JsonResponse(location.model_dump(mode="json"))
```

```python title="geo/urls.py"
# docs-example: skip (needs Django)
from django.urls import path

from geo import views

urlpatterns = [
    path("geo/reverse", views.reverse_geocode),
    path("geo/location", views.check_location),
]
```

In the check, `POST /geo/location` with `{"city": "belo horizonte",
"state": "MG"}` answered `200` with
`{"city": "Belo Horizonte", "state": "MG", "city_ibge_code": 3106200}`, and
with `{"city": "Recife", "state": "SP"}` answered `422` with the message
`Value error, SP has no municipality named 'Recife'`. Two consecutive
calls to `GET /geo/reverse` with the same coordinate made a single request
to Nominatim.

## City and state on a model

`tempest-fastapi-sdk`'s `BRLocationMixin` is SQLAlchemy. In Django it is
three fields and a method that calls `resolve_br_municipality`:

```python title="geo/models.py"
# docs-example: skip (needs Django)
from django.db import models

from tempest_geo import Municipality, resolve_br_municipality


class Store(models.Model):
    name = models.CharField(max_length=100)
    city = models.CharField(max_length=64, null=True, blank=True)
    state = models.CharField(max_length=2, null=True, blank=True, db_index=True)
    city_ibge_code = models.IntegerField(null=True, blank=True, db_index=True)

    def set_br_location(self, city: str, state: str) -> Municipality:
        municipality = resolve_br_municipality(city, state)
        self.city = municipality.name
        self.state = municipality.uf.value
        self.city_ibge_code = municipality.ibge_code
        return municipality
```

`store.set_br_location("sao paulo", "sp")` stores `São Paulo`, `SP` and
`3550308`. A city the state does not have raises `UnknownMunicipalityError`
(`SP has no municipality named 'Recife'`) and the object is left as it
was. In a `ModelForm`, call the same method in `clean()` and turn the
error into a Django `ValidationError`.

## The per-state count, for the map

`BRLocationDistributionSchema` is the shape `render_br_map_svg` reads. The
query belongs to your ORM:

```python title="geo/reports.py"
# docs-example: skip (needs Django)
from django.db.models import Count

from tempest_geo import BRLocationDistributionSchema, BRStateCountSchema

from geo.models import Store


async def store_distribution() -> BRLocationDistributionSchema:
    total = await Store.objects.acount()
    states = [
        BRStateCountSchema(state=row["state"], count=row["count"])
        async for row in Store.objects.exclude(state=None)
        .values("state")
        .annotate(count=Count("id"))
        .order_by("-count", "state")
    ]
    located = sum(entry.count for entry in states)
    return BRLocationDistributionSchema(
        total=total, located=located, unlocated=total - located, states=states
    )
```

With four stores (two in SP, one in PE, one without a city), the check
gave `total=4`, `located=3`, `unlocated=1` and `state_counts()` equal to
`{"SP": 2, "PE": 1}`; `render_br_map_svg(result.state_counts())` returned
the SVG.

## Live position with Django Channels

`LivePositionStore` and `TrafficAggregator` publish through an
`EventPublisher`. Over the Channels channel layer:

```python title="geo/publisher.py"
# docs-example: skip (needs Django)
from collections.abc import Mapping

from channels.layers import get_channel_layer


class ChannelsPublisher:
    async def publish(
        self, channel: str, data: Mapping[str, object], *, event: str | None = None
    ) -> None:
        layer = get_channel_layer()
        await layer.group_send(
            channel, {"type": "geo.event", "event": event, "data": dict(data)}
        )
```

The `channel` the store passes is what your `audience` returned (a user
id, for instance); the Channels consumer joins the group with that name and
handles the `geo.event` message. In the check, a channel subscribed to the
`user-42` group received
`{"type": "geo.event", "event": "live_position_cleared", "data": {"channel_id": "trip-1"}}`.

The Redis of `LivePositionStore` is a `redis.asyncio.Redis` client of your
project.

## Recap

- Cache: a two-method `GeocodeCacheStore` over `django.core.cache`.
- Async views call the backends with an `httpx.AsyncClient`; city/state
  validation is `BRLocationSchema` and the `422` is yours.
- Model: three fields and `resolve_br_municipality`.
- Map: the Django ORM count fills `BRLocationDistributionSchema`.
- Real time: an `EventPublisher` over the channel layer.
