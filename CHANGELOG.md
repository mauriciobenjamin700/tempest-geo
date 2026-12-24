# Changelog

Todas as mudanças relevantes deste pacote. O formato segue o
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o versionamento,
o [SemVer](https://semver.org/lang/pt-BR/).

## [Unreleased]

## [0.3.0] — 2026-12-24

### Adicionado

- `RetryingGeocoder`: embrulha qualquer `GeocodingBackend` e repete `geocode`
  e `reverse` depois de erro de transporte ou de status transitório
  (`RetryPolicy` do `tempest-common`), esperando o `Retry-After` do servidor
  até `max_retry_after_seconds` (`DEFAULT_MAX_RETRY_AFTER_SECONDS`, 60).
  Outro `4xx` falha na primeira tentativa, e `None` não é repetido
  (`tests/geo/test_geocoding_retry.py`). Substitui a receita que decorava o
  `geocode` com `async_retry` sobre `httpx.HTTPError`: em volta do
  `NominatimBackend` ela nunca repetia, porque ele levanta `RuntimeError`
  ([tempest-fastapi-sdk#1208](https://github.com/mauriciobenjamin700/tempest-fastapi-sdk/issues/1208)).

## [0.2.0] — 2026-12-22

### Segurança

- `TrafficAggregator` não deixa mais um publicador autorizado forçar uma
  busca na malha inteira a cada flush. O `recorded_at` é do aparelho e só
  precisava crescer: posições a quilômetros de distância, com horário
  recuado, passavam no filtro de velocidade, e o map matching buscava num
  raio igual ao salto (2,9 milhões de nós e 3,4 s para 22 posições numa
  grade de 14 400 nós, contra 1 843 nós de uma viagem honesta). Agora um
  passo mais longo que `max_speed_kmh` em `min(dt, max_interval_s)` (mais
  `max_detour_m + 2 * radius_m`) quebra a cadeia antes do encaixe, e a busca
  fica limitada a esse raio, igual em qualquer tamanho de malha
  (`tests/geo/test_traffic_bounds.py`). Um passo honesto de 800 m em 60 s
  continua encaixado; um passo maior que o limite deixa de virar amostra.
- `TrafficPrivacy.max_pending_fixes` (padrão 3600): uma viagem que acumula
  mais posições pendentes que isso termina como em `end_trip`. Antes, um
  aparelho publicando sem sair do lugar crescia a lista sem limite, porque
  o throttle do `LivePositionStore` não vale para o agregador.
- `parse_trip_intent`: o cache de similaridade do `TripCityIndex`
  (`fuzzy_cache`) virou LRU limitado a
  `TRIP_FUZZY_CACHE_MAX_ENTRIES` (4096) e não guarda pedaço com mais de
  `TRIP_FUZZY_CACHE_MAX_PHRASE_CHARS` (64) caracteres, que nenhum nome
  alcança. Antes, toda frase distinta ficava na memória do processo para
  sempre, pelo índice do país em cache. O tipo de `fuzzy_cache` não mudou.

## [0.1.0] — 2026-12-20

Primeira versão. O núcleo de geolocalização sem framework foi copiado do
`tempest_fastapi_sdk.geo` do `tempest-fastapi-sdk` 1.3.4 (issue #1104 do
SDK), com os mesmos nomes públicos, as mesmas mensagens de erro e os mesmos
padrões. Os testes de `tests/geo/` do SDK que não dependem de FastAPI nem de
SQLAlchemy vieram junto e passam aqui.

### Adicionado

- Pacote `tempest_geo`, com todo nome público exportado da raiz de forma
  preguiçosa (`tempest_common.lazy.load_lazy_attribute`): `import
  tempest_geo` não carrega nenhum submódulo, e o `__all__` é o de
  `tempest_fastapi_sdk.geo` menos o que ficou no SDK, mais
  `EventPublisher` e `__version__`.
- Módulos: `distance`, `geometry`, `polyline`, `grid`, `estimate`,
  `routing`, `geocoding`, `osm`, `cache`, `map_matching`, `match_quality`,
  `road_graph`, `road_inference`, `places`, `trip_intent`,
  `trip_vocabulary`, `municipalities`, `br`, `br_map`, `enums`, `schemas`,
  `live`, `traffic` e os dados gerados `_br_municipalities_data` e
  `_br_states_geometry_data` (5571 municípios do IBGE e o contorno das 27
  UFs, dentro do wheel).
- `location` só com a parte pura: `resolve_br_municipality`,
  `UnknownMunicipalityError`, `BRLocationSchema`, `BRStateCountSchema`,
  `BRCityCountSchema`, `BRLocationDistributionSchema` e
  `BR_CITY_MAX_LENGTH`. `BRLocationMixin` e `br_location_distribution`
  (SQLAlchemy) ficaram no SDK.
- `tempest_geo.publisher.EventPublisher`: `Protocol` de um método
  (`publish(channel, data, /, *, event=None)`) que o parâmetro `broker` de
  `LivePositionStore` e de `TrafficAggregator` passa a aceitar no lugar do
  `SSEBroker` do SDK. O `SSEBroker` do SDK 1.3.4 cumpre o protocolo
  (`tests/geo/test_publisher.py` prova com `mypy` sobre a assinatura dele).
- Base: `httpx>=0.28.1`, `pydantic>=2.13.5` e `tempest-common>=0.4.1`, sem
  extra. Nenhum módulo importa FastAPI, Starlette, SQLAlchemy ou Alembic
  (`tests/test_no_framework_import_guard.py`).
- `scripts/regen_br_municipalities.py` e `scripts/regen_br_states_geometry.py`,
  que regeneram os dois módulos de dados.
- Site bilíngue (PT-BR e EN-US): instalação, uma página por tema, a receita
  Django e "Vindo do tempest-fastapi-sdk".
