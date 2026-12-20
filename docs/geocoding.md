---
description: "Endereço para coordenada e de volta pelo Nominatim (OpenStreetMap), com cache plugável na frente (memória, Redis ou o cache do seu framework) e pontos de interesse pelo Overpass."
---

# Geocoding

`NominatimBackend` resolve endereço → coordenada (`geocode`) e coordenada →
endereço (`reverse`) em qualquer servidor
[Nominatim](https://nominatim.org/): a instância pública do OpenStreetMap
ou a sua. Como no OSRM, o `httpx.AsyncClient` é injetado.

!!! warning "Regras da instância pública"
    `nominatim.openstreetmap.org` exige um `User-Agent` que identifique a
    sua aplicação e aceita cerca de uma requisição por segundo. Passe o seu
    `user_agent=` e ponha um cache na frente (abaixo).

## Endereço e coordenada

O servidor é simulado com `httpx.MockTransport` para o exemplo rodar sem
rede.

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

Nada encontrado é `None`. Falha de rede ou status de erro é `RuntimeError`.

## Cache na frente

`CachedGeocodingBackend` embrulha qualquer `GeocodingBackend`. O `reverse`
arredonda a coordenada (3 casas, ~111 m) antes de montar a chave, então o
GPS que oscila alguns metros cai na mesma entrada:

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

O store é um `Protocol` de dois métodos assíncronos sobre texto (`get` e
`set` com TTL). Vêm dois prontos: `InMemoryGeocodeCacheStore` (teste e
desenvolvimento) e `RedisGeocodeCacheStore` (recebe o seu cliente
`redis.asyncio`). Um store que falha é registrado no log e tratado como
falta de cache, nunca como erro para quem chamou. A
[receita Django](recipes/django.md) mostra um store sobre o cache do
Django.

## Pontos de interesse

`OverpassPlacesBackend` busca hospitais, farmácias, escolas... em volta de
um ponto pela Overpass API do OpenStreetMap, e `parse_overpass_places`
converte uma resposta `[out:json]` em `PlaceSchema` sem rede nenhuma:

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

## Recapitulando

- `NominatimBackend(http_client=..., user_agent=...)` para `geocode` e
  `reverse`.
- `CachedGeocodingBackend` + um store (memória, Redis ou o seu) para não
  repetir a mesma pergunta.
- `OverpassPlacesBackend` e `parse_overpass_places` para pontos de interesse.
