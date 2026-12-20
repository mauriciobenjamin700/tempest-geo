# Changelog

Todas as mudanças relevantes deste pacote. O formato segue o
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o versionamento,
o [SemVer](https://semver.org/lang/pt-BR/).

## [Unreleased]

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
