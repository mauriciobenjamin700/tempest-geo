---
description: "Como instalar o tempest-geo com uv ou pip, o que vem na base (pydantic, httpx, tempest-common) e como conferir que nenhum framework veio junto."
---

# Instalação

```bash
uv add tempest-geo
```

ou

```bash
pip install tempest-geo
```

Python 3.12 ou mais novo.

## O que vem na base

| Pacote | Para quê |
| --- | --- |
| `pydantic` | `Coordinate`, `TravelEstimate`, `GeocodeResult` e os outros schemas |
| `httpx` | o tipo do cliente que `OSRMBackend`, `NominatimBackend` e `OverpassPlacesBackend` recebem |
| `tempest-common` | `BaseSchema`, `UFEnum` e a lista de UFs, `FuzzyIndex`, `HTTPClient` |

Não há extra. Os stores de Redis (`RedisGeocodeCacheStore`,
`LivePositionStore`, `RedisTrafficSnapshotStore`) recebem o cliente pronto
e nunca importam `redis`: quem usa instala o `redis` no próprio projeto.

## Conferindo a instalação

```python
import sys

import tempest_geo
from tempest_geo import br_municipalities

print(len(br_municipalities()))  # 5571
print(sorted({"fastapi", "sqlalchemy"} & set(sys.modules)))  # []
print(isinstance(tempest_geo.__version__, str))  # True
```

A primeira linha lê a tabela de municípios que vem dentro do wheel. A
segunda mostra que nem FastAPI nem SQLAlchemy foram importados.

## Recapitulando

- `uv add tempest-geo`, sem extra.
- Base: `pydantic`, `httpx` e `tempest-common`.
- Redis, banco e framework web são do seu projeto, não do pacote.
