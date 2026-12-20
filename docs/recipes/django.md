---
description: "Use para usar o tempest-geo num projeto Django: cache de geocoding sobre o cache do Django, views async, cidade/UF num model, contagem por UF e posição ao vivo pelo Channels."
---

# Django

O `tempest-geo` não tem pacote de integração com Django, e não precisa: os
pontos onde o seu projeto entra são `Protocol`s pequenos e schemas
Pydantic. Esta receita mostra onde cada peça encaixa:

- um **`GeocodeCacheStore`** sobre o cache do Django — dois métodos;
- **views async** que fazem reverse geocoding e validam cidade/UF;
- **cidade e UF num model**, com a grafia oficial e o código do IBGE;
- a **contagem por UF** com o ORM do Django, para o mapa;
- um **`EventPublisher`** sobre o channel layer do Django Channels.

!!! warning "Estes blocos não rodam na suíte do pacote"
    Django não é dependência do `tempest-geo`, nem de desenvolvimento. Por
    isso os blocos desta página começam com o marcador
    `# docs-example: skip (needs Django)` e o guard de exemplos
    (`tests/test_docs_examples_guard.py`) os pula — diferente de todas as
    outras páginas, onde cada bloco roda e passa `mypy --strict`.

    O código foi verificado à mão com Django 6.1.4 e Channels 4.3.2, SQLite
    e `LocMemCache`, servidor Nominatim simulado com `httpx.MockTransport`:
    as duas views (200, 404 e 422), o cache respondendo a segunda chamada
    sem nova requisição, o model gravando a grafia oficial e recusando
    cidade inexistente, a contagem por UF e o evento chegando ao grupo do
    channel layer. As saídas citadas abaixo são dessa execução.

Usa views async, o cache async (`aget`, `aset`) e o ORM async (`acount`,
`async for`), que o Django tem desde a 4.1.

## O cache de geocoding

`CachedGeocodingBackend` aceita qualquer objeto com `get` e `set`
assíncronos sobre texto. O cache do Django serve:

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

Com o Redis como backend do cache do Django (`django.core.cache.backends.redis.RedisCache`),
o cache é compartilhado entre os workers sem mais nada.

## As views

O `httpx.AsyncClient` abre e fecha por requisição. Para um volume alto,
mantenha um cliente por processo (criado no `ready()` do app) e passe o
mesmo para os backends.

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

Na verificação, `POST /geo/location` com `{"city": "belo horizonte",
"state": "MG"}` respondeu `200` com
`{"city": "Belo Horizonte", "state": "MG", "city_ibge_code": 3106200}`, e
com `{"city": "Recife", "state": "SP"}` respondeu `422` com a mensagem
`Value error, SP has no municipality named 'Recife'`. Duas chamadas
seguidas a `GET /geo/reverse` com a mesma coordenada fizeram uma única
requisição ao Nominatim.

## Cidade e UF num model

O `BRLocationMixin` do `tempest-fastapi-sdk` é SQLAlchemy. No Django, são
três campos e um método que chama `resolve_br_municipality`:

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

`store.set_br_location("sao paulo", "sp")` grava `São Paulo`, `SP` e
`3550308`. Uma cidade que a UF não tem levanta `UnknownMunicipalityError`
(`SP has no municipality named 'Recife'`) e o objeto fica como estava. Num
`ModelForm`, chame o mesmo método no `clean()` e converta o erro em
`ValidationError` do Django.

## A contagem por UF, para o mapa

`BRLocationDistributionSchema` é o formato que `render_br_map_svg` lê. A
consulta é do seu ORM:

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

Com quatro lojas (duas em SP, uma em PE, uma sem cidade), a verificação
deu `total=4`, `located=3`, `unlocated=1` e `state_counts()` igual a
`{"SP": 2, "PE": 1}`; `render_br_map_svg(result.state_counts())` devolveu
o SVG.

## Posição ao vivo com Django Channels

`LivePositionStore` e `TrafficAggregator` publicam por um
`EventPublisher`. Sobre o channel layer do Channels:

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

O `channel` que o store passa é o que o seu `audience` devolveu (um id de
usuário, por exemplo); o consumer do Channels entra no grupo com esse nome
e trata a mensagem `geo.event`. Na verificação, um canal inscrito no grupo
`user-42` recebeu
`{"type": "geo.event", "event": "live_position_cleared", "data": {"channel_id": "trip-1"}}`.

O Redis do `LivePositionStore` é um cliente `redis.asyncio.Redis` do seu
projeto.

## Recapitulando

- Cache: um `GeocodeCacheStore` de dois métodos sobre `django.core.cache`.
- Views async chamam os backends com um `httpx.AsyncClient`; a validação
  de cidade/UF é `BRLocationSchema` e o `422` é seu.
- Model: três campos e `resolve_br_municipality`.
- Mapa: a contagem com o ORM do Django preenche
  `BRLocationDistributionSchema`.
- Tempo real: um `EventPublisher` sobre o channel layer.
