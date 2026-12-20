---
description: "Para quem já usa o tempest-fastapi-sdk: de onde cada módulo de geo veio, o que mudou (EventPublisher no lugar do SSEBroker) e o que ficou no SDK (banco e routers)."
---

# Vindo do tempest-fastapi-sdk

O núcleo de `tempest_fastapi_sdk.geo` mora aqui agora. Se o seu serviço é
FastAPI e usa o SDK, **não mude nada**: o desenho é o SDK depender do
`tempest-geo` e continuar exportando os mesmos nomes de
`tempest_fastapi_sdk.geo`, como os mesmos objetos
(`tempest_fastapi_sdk.geo.haversine_km is tempest_geo.haversine_km`).

Instale o `tempest-geo` direto quando o projeto **não** é FastAPI — um
projeto Django, um worker, um script.

## De onde veio cada módulo

Todo nome público sai da raiz nos dois pacotes, então o de-para é uma
troca de prefixo:

| No SDK | Aqui |
| --- | --- |
| `from tempest_fastapi_sdk.geo import X` | `from tempest_geo import X` |
| `tempest_fastapi_sdk.geo.<módulo>` | `tempest_geo.<módulo>` (mesmo nome de módulo) |
| extra `[geo]` (`httpx`) | a base (`httpx` já vem) |

Os módulos que vieram: `distance`, `geometry`, `polyline`, `grid`,
`estimate`, `routing`, `geocoding`, `osm`, `cache`, `map_matching`,
`match_quality`, `road_graph`, `road_inference`, `places`, `trip_intent`,
`trip_vocabulary`, `municipalities`, `br`, `br_map`, `enums`, `schemas`,
`live`, `traffic` e a parte pura de `location`.

## O que mudou

Uma coisa: o parâmetro `broker` de `LivePositionStore` e de
`TrafficAggregator` era anotado como `SSEBroker` (uma classe do SDK, com
Starlette por baixo). Aqui ele é um [`EventPublisher`](live.md#o-publicador-eventpublisher),
um `Protocol` com um método só:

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

O `SSEBroker` do SDK cumpre o protocolo como está, então o código que já
passa `broker=SSEBroker(...)` continua igual. O teste
`tests/geo/test_publisher.py` prova com `mypy` que a assinatura do
`SSEBroker.publish` é aceita.

Nada mais mudou de comportamento: as mensagens de erro, os padrões e os
nomes são os do SDK. O `user_agent` padrão do `NominatimBackend` continua
`"tempest-fastapi-sdk"` — passe o seu.

## O que ficou no SDK

Tudo o que depende de FastAPI ou de SQLAlchemy:

| Ficou no SDK | Por quê | Aqui, o equivalente |
| --- | --- | --- |
| `GeoPointMixin`, `GeoRepositoryMixin`, `PostGISRepositoryMixin`, `NearbyMatch`, `haversine_distance_sql`, `make_geo_point_model` | colunas e consultas SQLAlchemy/PostGIS | `bounding_box` + `haversine_km` para a mesma conta em Python |
| `BRLocationMixin`, `br_location_distribution` | colunas e `GROUP BY` do SQLAlchemy | `resolve_br_municipality`, `BRLocationSchema`, `BRLocationDistributionSchema` — veja a [receita Django](recipes/django.md) |
| `make_live_position_router`, `LivePositionPublishResponseSchema`, `LIVE_POSITION_INACTIVE_ERROR` | router FastAPI | `LivePositionStore` |
| `make_traffic_router`, `make_match_quality_router`, `RoadGraphTileSchema`, `TRAFFIC_INVALID_BBOX_ERROR` | router FastAPI | `TrafficAggregator`, `TrafficSnapshotSchema.within` |
| `FakeGeocodingBackend`, `FakeRoutingBackend`, `FakePlacesBackend` (`tempest_fastapi_sdk.testing.fakes`) | dividem a base de fakes do SDK | qualquer objeto com os métodos de `GeocodingBackend`, `RoutingBackend` ou `PlacesBackend` |

## Recapitulando

- No SDK, nada muda.
- Fora do FastAPI, troque `tempest_fastapi_sdk.geo` por `tempest_geo`.
- `broker=` aceita qualquer `EventPublisher`; o `SSEBroker` é um.
- Banco e rotas HTTP ficaram no SDK.
