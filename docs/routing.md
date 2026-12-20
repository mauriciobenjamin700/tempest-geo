---
description: "Tempo de viagem por carro, moto, ônibus, bicicleta e a pé: estimativa offline, rota real pelo OSRM com cliente httpx injetado e o fallback entre os dois."
---

# Rotas e OSRM

Duas camadas que devolvem o mesmo `TravelEstimate`:

- **Estimativa offline** — `estimate_travel` pega a linha reta, multiplica
  pelo fator de sinuosidade (1,3 por padrão) e divide pela velocidade média
  do modo. Instantânea, aproximada, sem rede.
- **Rota real** — `OSRMBackend` conversa com um servidor
  [OSRM](https://project-osrm.org/): o demo público ou o seu.

## Estimativa offline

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

Moto, ônibus, bicicleta e a pé derivam do carro por um único mapa,
`DEFAULT_MODE_DURATION_FACTORS` (ônibus 1,6x por causa das paradas, moto
0,95x). Ele escala as duas camadas, então tudo funciona com um OSRM que só
tem perfil de carro.

## Rota real pelo OSRM

`OSRMBackend` não abre conexão: você **injeta** o `httpx.AsyncClient` e
decide timeout, proxy e ciclo de vida. Aqui o servidor é simulado com
`httpx.MockTransport`, para o exemplo rodar sem rede; em produção é só
tirar o `transport=`.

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

!!! warning "O demo público só tem carro"
    `router.project-osrm.org` expõe o perfil de carro e limita a taxa. Para
    perfis reais de moto ou bicicleta, rode o seu OSRM e passe `base_url=`.

`OSRMBackend` também faz rota com paradas (`route_through`), geometria da
rota (`with_geometry=True`) e matriz de distâncias (`matrix`). Ele satisfaz
o `Protocol` `RoutingBackend`: um teste pode passar qualquer objeto com os
mesmos três métodos.

## Rota real quando dá, estimativa quando não

Toda falha do OSRM (rede, status de erro, resposta inesperada) sai como
`RuntimeError`. O padrão é tentar a rota real e cair na estimativa:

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

O campo `source` diz qual camada respondeu.

## Paradas sem rede

`estimate_route_through` é a versão offline do `route_through`: uma perna
por par de paradas consecutivas.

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

## Recapitulando

- `estimate_travel` é offline; `OSRMBackend.route` é a estrada real.
- O cliente `httpx` é seu: o pacote nunca abre nem fecha conexão.
- Falha do OSRM é `RuntimeError`; o fallback para a estimativa é um `try`.
