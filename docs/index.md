---
description: "O que é o tempest-geo: geolocalização sem framework e sem API paga, para FastAPI, Django ou script. Distância, rotas, geocoding, map matching e Brasil."
---

# tempest-geo

**Geolocalização sem framework web e sem API paga.**

O `tempest-fastapi-sdk` trazia tudo junto: distância, rotas, geocoding,
municípios do IBGE, e também FastAPI e SQLAlchemy. Quem só queria saber a
distância entre duas cidades num projeto Django levava o FastAPI junto.

O `tempest-geo` é o núcleo de geolocalização, separado. Ele não importa
FastAPI, Starlette, SQLAlchemy nem Alembic, e roda igual num serviço FastAPI,
numa view Django ou num script.

```python
from tempest_geo import Coordinate, haversine_km, municipality_by_name

teresina = municipality_by_name("teresina", "PI")
parnaiba = municipality_by_name("parnaiba", "PI")
assert teresina is not None and parnaiba is not None

print(teresina.ibge_code)  # 2211001
print(round(haversine_km(teresina.coordinate, parnaiba.coordinate)))  # 268
print(Coordinate(latitude=-5.09, longitude=-42.8).latitude)  # -5.09
```

Nenhuma linha acima faz rede: os 5571 municípios do IBGE, com código e
coordenada da sede, vêm dentro do pacote.

!!! info "Você vem do `tempest-fastapi-sdk`?"
    Não mude nada: o desenho é o SDK depender do `tempest-geo` e continuar
    exportando os mesmos nomes de `tempest_fastapi_sdk.geo`, como os mesmos
    objetos deste pacote. Veja [Vindo do tempest-fastapi-sdk](from-sdk.md).

## O que tem aqui

Todo nome público sai da raiz, `tempest_geo`, como em
`tempest_fastapi_sdk.geo`:

| Tema | Nomes principais |
| --- | --- |
| [Distância e geometria](distance.md) | `Coordinate`, `haversine_km`, `within_radius`, `nearest`, `bounding_box`, `point_in_polygon`, `cell_for` |
| [Rotas e OSRM](routing.md) | `estimate_travel`, `OSRMBackend`, `estimate_route_through`, `TravelModeEnum` |
| [Geocoding](geocoding.md) | `NominatimBackend`, `RetryingGeocoder`, `CachedGeocodingBackend`, `OverpassPlacesBackend` |
| [Map matching e qualidade](map-matching.md) | `RoadGraph`, `road_graph_from_overpass`, `match_to_roads`, `MatchQualityTracker` |
| [Mapa do Brasil e municípios](brazil.md) | `municipality_by_name`, `find_municipalities_in_text`, `uf_at`, `render_br_map_svg`, `BRLocationSchema` |
| [Tráfego e posição ao vivo](live.md) | `LivePositionStore`, `TrafficAggregator`, `EventPublisher` |
| [Intenção de viagem](trip-intent.md) | `parse_trip_intent` |

`import tempest_geo` não carrega nenhum submódulo: cada nome é importado no
primeiro acesso. Quem usa só `haversine_km` não paga pela tabela de
municípios.

## Por onde começar

1. [Instalação](installation.md).
2. [Distância e geometria](distance.md) — a matemática offline.
3. [Rotas e OSRM](routing.md) — tempo de viagem, com e sem rede.
4. [Mapa do Brasil e municípios](brazil.md) — IBGE, CEP e o mapa por UF.
5. A [receita Django](recipes/django.md).

## Recapitulando

- `tempest-geo` = o `tempest_fastapi_sdk.geo` sem framework web.
- Base: `pydantic`, `httpx` e `tempest-common`. Nenhum extra.
- O que precisa de banco ou de rota HTTP (`GeoPointMixin`,
  `BRLocationMixin`, os routers) ficou no SDK.
