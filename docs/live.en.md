---
description: "Live position (the latest per channel, throttled, with a TTL, delivered to who may see it) and fleet traffic (median speed per stretch, k-anonymous) with no framework."
---

# Traffic and live position

Two pieces that start from the same GPS position (`LivePositionSchema`):

- **`LivePositionStore`** keeps **only the latest** position of each
  channel (a trip, a delivery) and delivers it to who may see it.
- **`TrafficAggregator`** gathers the positions of many vehicles and
  publishes the median speed per road stretch, exposing no vehicle.

Neither knows what SSE, WebSocket or Django Channels is. They take an
**`EventPublisher`**: any object with
`async def publish(channel, data, *, event=None)`.

## The publisher: `EventPublisher`

```python
from collections.abc import Mapping

from tempest_geo import EventPublisher


class PrintPublisher:
    async def publish(
        self, channel: str, data: Mapping[str, object], *, event: str | None = None
    ) -> None:
        print(channel, event, dict(data))


publisher: EventPublisher = PrintPublisher()
print(type(publisher).__name__)  # PrintPublisher
```

`tempest-fastapi-sdk`'s `SSEBroker` already satisfies this protocol (the
two required parameters are positional, so their names do not matter). In
a Django project, a publisher over the Channels channel layer is four
lines: see the [Django recipe](recipes/django.md#live-position-with-django-channels).

## Live position: `LivePositionStore`

The store keeps the position in a Redis you pass (it never imports
`redis`). For the example to run on its own, a dictionary plays Redis:
four methods.

```python
import asyncio
from collections.abc import Mapping
from datetime import UTC, datetime

from tempest_geo import (
    Coordinate,
    LivePositionSchema,
    LivePositionStore,
    destination_point,
)


class MemoryRedis:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    async def get(self, key: str, /) -> str | None:
        return self.values.get(key)

    async def set(self, key: str, value: str, /, *, ex: int) -> bool:
        self.values[key] = value
        return True

    async def expire(self, key: str, seconds: int, /) -> bool:
        return key in self.values

    async def delete(self, key: str, /) -> int:
        return 1 if self.values.pop(key, None) is not None else 0


class PrintPublisher:
    async def publish(
        self, channel: str, data: Mapping[str, object], *, event: str | None = None
    ) -> None:
        print("->", channel, event)


async def riders(channel_id: str) -> list[str]:
    return ["user-42"]


def fix(point: Coordinate) -> LivePositionSchema:
    return LivePositionSchema(
        lat=point.latitude,
        lng=point.longitude,
        accuracy_m=5.0,
        recorded_at=datetime.now(UTC),
    )


async def main() -> None:
    store = LivePositionStore(
        MemoryRedis(),
        broker=PrintPublisher(),
        audience=riders,
        min_interval_seconds=0,
    )
    start = Coordinate(latitude=-5.0892, longitude=-42.8019)
    print(await store.publish("trip-1", fix(start)))
    print(await store.publish("trip-1", fix(destination_point(start, 90, 0.002))))
    print(await store.publish("trip-1", fix(destination_point(start, 90, 0.5))))
    latest = await store.latest("trip-1")
    assert latest is not None
    print(round(latest.lng, 4))  # -42.7974


asyncio.run(main())
```

The output, line by line:

```text
-> user-42 live_position
True
False
-> user-42 live_position
True
-42.7974
```

The second position moved 2 m, less than `min_distance_m` (10 m by
default), and was refused without publishing anything. With
`redis.asyncio.Redis` in place of `MemoryRedis`, nothing else changes.

**Who sees it is your decision.** `audience` takes the channel and returns
the recipients. Without `audience`, the store refuses the publisher:
"deliver to everyone" does not happen by omission.

```python
from collections.abc import Mapping

from tempest_geo import LivePositionStore


class Publisher:
    async def publish(
        self, channel: str, data: Mapping[str, object], *, event: str | None = None
    ) -> None:
        return None


class NoRedis:
    async def get(self, key: str, /) -> str | None:
        return None

    async def set(self, key: str, value: str, /, *, ex: int) -> bool:
        return True

    async def expire(self, key: str, seconds: int, /) -> bool:
        return True

    async def delete(self, key: str, /) -> int:
        return 0


try:
    LivePositionStore(NoRedis(), broker=Publisher())
except ValueError as exc:
    print(str(exc).split(":")[0])  # broker and audience go together
```

With `eta_targets` and a `RoutingBackend`, each recipient also gets the
ETA to their own point (the pick-up point, for instance).

## Fleet traffic: `TrafficAggregator`

The aggregator snaps the positions to the road
([map matching](map-matching.md)), computes the speed per stretch and
publishes the median **only** for stretches with at least `min_devices`
different vehicles in the window. The start and end of every trip (200 m
by default) are cut, and identifiers are replaced by hashes that rotate
every window.

```python
import asyncio
from collections.abc import Mapping
from datetime import UTC, datetime

from tempest_geo import (
    Coordinate,
    LivePositionSchema,
    RoadEdge,
    RoadGraph,
    TrafficAggregator,
    TrafficPrivacy,
    destination_point,
)

start = Coordinate(latitude=-5.09, longitude=-42.8)
street = RoadGraph(
    [destination_point(start, 90, block * 0.1) for block in range(31)],
    [RoadEdge(start=i, end=i + 1, two_way=True, id=f"av-{i}") for i in range(30)],
)
t0 = datetime(2026, 12, 18, 8, tzinfo=UTC).timestamp()
clock: list[float] = [t0]


class PrintPublisher:
    async def publish(
        self, channel: str, data: Mapping[str, object], *, event: str | None = None
    ) -> None:
        print("->", channel, event, data["edges"])  # -> ops traffic_updated 26


async def dispatchers() -> list[str]:
    return ["ops"]


aggregator = TrafficAggregator(
    street,
    privacy=TrafficPrivacy(min_devices=2),
    broker=PrintPublisher(),
    audience=dispatchers,
    clock=lambda: clock[0],
)
for device in ("bus-1", "bus-2"):
    for second in range(301):
        clock[0] = t0 + second
        point = destination_point(start, 90, second * 0.01)
        aggregator.add_position(
            device,
            LivePositionSchema(
                lat=point.latitude,
                lng=point.longitude,
                accuracy_m=5.0,
                recorded_at=datetime.fromtimestamp(clock[0], UTC),
            ),
        )
    aggregator.end_trip(device)

snapshot = asyncio.run(aggregator.flush())
edge = snapshot.edges[0]
print(len(snapshot.edges), edge.devices, round(edge.speed_kmh))  # 26 2 36
```

Two buses at 10 m/s on a 3 km avenue: 26 of the 30 stretches came out (the
first and last 200 m of each trip were cut), each with 2 devices and
36 km/h. The real `min_devices` is 5 (the default); 2 here only keeps the
example short.

`flush` saves the snapshot to a `TrafficSnapshotStore` when there is one
(`InMemoryTrafficSnapshotStore`, `RedisTrafficSnapshotStore`) and tells the
`audience`. Pass `quality=MatchQualityOptions()` to also measure the
matching quality (`aggregator.quality_snapshot()`).

### Limits against the publisher

`recorded_at` is chosen by the device, so the aggregator does not trust it
to decide how much work to do:

- A step between two positions longer than `max_speed_kmh` covers in
  `min(dt, max_interval_s)` (plus `max_detour_m + 2 * radius_m` of the
  `RoadMatchOptions`) breaks the chain: each side is matched alone, and the
  road search never goes past that bound plus the matcher's slack (about
  4 km at the defaults), however large the city. An honest 800 m step in 60 s is still
  matched.
- A trip holds at most `TrafficPrivacy.max_pending_fixes` positions waiting
  to fall behind (3600, an hour at 1 Hz). A device that keeps publishing
  without leaving its spot reaches the cap and the trip ends as with
  `end_trip`; the next position starts a new one.

## Recap

- `EventPublisher` is the only contract with your transport (SSE,
  Channels, Redis pub/sub).
- `LivePositionStore`: latest position per channel, throttle, minimum
  distance, TTL, `audience` required with a publisher.
- `TrafficAggregator`: median speed per stretch, k-anonymous, with the
  start and end of each trip cut.
