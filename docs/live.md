---
description: "Posição ao vivo (a última por canal, com throttle e TTL, entregue a quem pode ver) e trânsito da frota (velocidade mediana por trecho, k-anônima) sem framework."
---

# Tráfego e posição ao vivo

Duas peças que partem da mesma posição GPS (`LivePositionSchema`):

- **`LivePositionStore`** guarda **só a última** posição de cada canal (uma
  viagem, uma entrega) e a entrega a quem pode vê-la.
- **`TrafficAggregator`** junta as posições de muitos veículos e publica a
  velocidade mediana por trecho de rua, sem expor nenhum veículo.

Nenhuma das duas sabe o que é SSE, WebSocket ou Django Channels. Elas
recebem um **`EventPublisher`**: qualquer objeto com
`async def publish(channel, data, *, event=None)`.

## O publicador: `EventPublisher`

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

O `SSEBroker` do `tempest-fastapi-sdk` já cumpre esse protocolo (os dois
parâmetros obrigatórios são posicionais, então o nome deles não importa).
Num projeto Django, um publicador sobre o channel layer do Channels são
quatro linhas: veja a [receita Django](recipes/django.md#posicao-ao-vivo-com-django-channels).

## Posição ao vivo: `LivePositionStore`

O store guarda a posição num Redis que você passa (ele nunca importa
`redis`). Para o exemplo rodar sozinho, um dicionário faz o papel do Redis:
são quatro métodos.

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

A saída, linha a linha:

```text
-> user-42 live_position
True
False
-> user-42 live_position
True
-42.7974
```

A segunda posição andou 2 m, menos que `min_distance_m` (10 m por padrão),
e foi recusada sem publicar nada. Com `redis.asyncio.Redis` no lugar do
`MemoryRedis`, o resto não muda.

**Quem vê é decisão sua.** O `audience` recebe o canal e devolve os
destinatários. Sem `audience`, o store recusa o publicador: "entregar a
todo mundo" não acontece por omissão.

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

Com `eta_targets` e um `RoutingBackend`, cada destinatário recebe também a
ETA até o seu próprio ponto (o ponto de embarque, por exemplo).

## Trânsito da frota: `TrafficAggregator`

O agregador encaixa as posições na rua ([map matching](map-matching.md)),
calcula a velocidade por trecho e publica a mediana **só** dos trechos com
pelo menos `min_devices` veículos diferentes na janela. Início e fim de
cada viagem (200 m por padrão) são cortados, e os identificadores são
trocados por hashes que giram a cada janela.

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

Dois ônibus a 10 m/s numa avenida de 3 km: 26 dos 30 trechos saíram (os
200 m do começo e do fim de cada viagem foram cortados), cada um com 2
dispositivos e 36 km/h. O `min_devices` de verdade é 5 (o padrão); 2 aqui
é só para o exemplo caber em poucas linhas.

`flush` grava o snapshot num `TrafficSnapshotStore` quando há um
(`InMemoryTrafficSnapshotStore`, `RedisTrafficSnapshotStore`) e avisa o
`audience`. Passe `quality=MatchQualityOptions()` para medir também a
qualidade do encaixe (`aggregator.quality_snapshot()`).

### Limites contra quem publica

O `recorded_at` é escolhido pelo aparelho, então o agregador não confia nele
para decidir quanto trabalho fazer:

- Um passo entre duas posições mais longo do que `max_speed_kmh` cobre em
  `min(dt, max_interval_s)` (mais `max_detour_m + 2 * radius_m` das
  `RoadMatchOptions`) quebra a cadeia: cada lado é encaixado sozinho, e a
  busca na malha nunca passa desse limite mais a folga do matcher (cerca
  de 4 km nos padrões), por maior que seja a cidade. Um passo honesto de 800 m em 60 s
  continua encaixado.
- Uma viagem guarda no máximo `TrafficPrivacy.max_pending_fixes` posições
  esperando ficar para trás (3600, uma hora a 1 Hz). Um aparelho que
  publica sem sair do lugar chega ao limite e a viagem termina como em
  `end_trip`; a próxima posição começa outra.

## Recapitulando

- `EventPublisher` é o único contrato com o seu transporte (SSE, Channels,
  Redis pub/sub).
- `LivePositionStore`: última posição por canal, throttle, distância
  mínima, TTL, `audience` obrigatório com publicador.
- `TrafficAggregator`: velocidade mediana por trecho, k-anônima, com corte
  de início e fim de viagem.
