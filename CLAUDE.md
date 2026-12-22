# CLAUDE.md — tempest-geo

Pacote PyPI público com o **núcleo de geolocalização** do
`tempest-fastapi-sdk` (`tempest_fastapi_sdk.geo`), sem framework, para um
projeto Django ou um script usar (issue #1104 do SDK). Segue as regras do SDK
— leia o `CLAUDE.md`, o `tests/CLAUDE.md` e o `docs/CLAUDE.md` de
`/home/mauriciobenjamin700/projects/my/packages/tempest-fastapi-sdk` — e o
global. Aqui fica só o que difere. Base: `tempest-common` (irmão, mesmas
regras de infra); o `tempest-agents` é o outro irmão que saiu do SDK do mesmo
jeito.

## O que é diferente do SDK

- **Nenhum import de framework.** Nada de `fastapi`, `starlette`,
  `sqlalchemy` ou `alembic`, nem transitivo, nem num `try` no topo do
  módulo. Guard: `tests/test_no_framework_import_guard.py` (subprocesso com
  `meta_path` que recusa os quatro e registra a tentativa, sobre todo
  módulo do pacote). Não há exceção: nenhum import de framework nem dentro
  de função.
- **Os nomes públicos são os do SDK**, e o SDK reexporta **os mesmos
  objetos** (`tempest_fastapi_sdk.geo.X is tempest_geo.X`). Renomear aqui
  quebra o SDK: trate como quebra de API e coordene com ele. As mensagens
  de erro também são as do SDK (os testes dele casam por texto).
- **A raiz é o pacote inteiro**, como `tempest_fastapi_sdk.geo`: todo nome
  público sai de `tempest_geo`, com `from x import Y as Y` no bloco
  `TYPE_CHECKING` + `_LAZY_ATTRIBUTES` + `__all__`. `import tempest_geo`
  não carrega submódulo (a tabela de municípios só entra quando alguém
  pede). Guard: `tests/test_lazy_init_guard.py` (`__all__` × mapa × bloco
  do checker, objeto idêntico ao do submódulo, raiz sem submódulo
  carregado).
- **O que é borda fica no SDK:** `db.py` (SQLAlchemy/PostGIS),
  `live_router.py`, `traffic_router.py`, `BRLocationMixin` e
  `br_location_distribution` (`location.py`) e os fakes de
  `tempest_fastapi_sdk.testing.fakes` (dividem o `_Steerable` do SDK; aqui
  há cópias só para teste em `tests/_fakes/`).
- **O broker é um `Protocol`.** `LivePositionStore` e `TrafficAggregator`
  só publicam; o parâmetro `broker` é `tempest_geo.publisher.EventPublisher`
  (`publish(channel, data, /, *, event=None) -> Awaitable[None]`), não o
  `SSEBroker` do SDK. Parâmetro obrigatório posicional (`/`), como manda a
  regra de protocolo do SDK. Prova: `tests/geo/test_publisher.py` (mypy com
  a assinatura do `SSEBroker.publish` da 1.3.4). Mudou a assinatura no SDK?
  Atualize o snippet do teste.
- **Nada de `tempest_fastapi_sdk.*` aqui.** Tudo que o geo pegava do SDK
  vem do `tempest-common` (`schemas.BaseSchema`, `br.UFEnum`,
  `fields.LatitudeField`, `text.FuzzyIndex`, `http.HTTPClient`,
  `enums.BaseStrEnum`, `errors.ValidationValueError`). Nome que falta no
  common vai para o common, não é copiado para cá.
- **Arquivo gerado passa de 1000 linhas.** `_br_municipalities_data.py` e
  `_br_states_geometry_data.py` têm `Do not edit by hand` na docstring do
  módulo, e o guard de tamanho (`tests/test_file_size_guard.py`) os isenta
  por isso, como no SDK. Regenere com `scripts/regen_br_*.py`.
- **Teste de exemplo de doc roda de verdade** (`tests/test_docs_examples_guard.py`):
  cada bloco `python` executa, confere o `print(...)  # saída` e passa
  `mypy --strict`. A receita Django usa o marcador
  `# docs-example: skip (needs Django)` e foi verificada à mão.

## Estado compartilhado

Mora aqui e o SDK reexporta, nunca copia. Um teste que limpa um cache limpa
o deste pacote:

- `functools.lru_cache` de `municipalities` (`br_municipalities`,
  `_by_code`, `_name_index`, `_state_names`), de `trip_intent`
  (`_country_index`, `_state_names`) e de `br_map` (`br_state_outlines`,
  `_frame`, `_state_paths`).
- `osm._cache`: os `RoadGraph` que `load_road_graph` já leu, por
  `(caminho, tamanho, mtime)`.
- Tabelas de módulo mutáveis: `UF_CENTROIDS`, `BR_CITY_NICKNAMES`,
  `DEFAULT_MODE_DURATION_FACTORS`, `DEFAULT_MODE_PROFILES` e o vocabulário
  de `trip_vocabulary` (`WEEKDAYS`, `MONTHS`, `PERIODS`, `ROMAN_ORDINALS`...).

## Conversão a partir do SDK

Ao portar uma mudança do `tempest_fastapi_sdk/geo/` para cá: troque
`tempest_fastapi_sdk.geo.` por `tempest_geo.`, os imports do SDK pelos do
`tempest-common` (lista acima), `SSEBroker` por `EventPublisher`, e
reescreva comentário inline como docstring. Porte o teste junto para
`tests/geo/`. O que depende de FastAPI ou SQLAlchemy não vem.

## Release

Igual ao `tempest-common`, local: `make release VERSION=X.Y.Z SUBJECT="..."`
→ `git push origin main && git push origin vX.Y.Z` → `make publish
VERSION=X.Y.Z` → `make docs-deploy`. O token do PyPI (do projeto
`tempest-geo`) é digitado no prompt oculto ou chega por uma linha do stdin —
`grep -oP '^UV_PUBLISH_TOKEN_TEMPEST_ACCOUNT=\K.*' ~/.config/tempest/pypi.env
| make publish VERSION=X.Y.Z` — e **nunca é exportado**: o script recusa
começar com `UV_PUBLISH_TOKEN` no ambiente (também com `DRY_RUN=1`), porque o
audit, o build e o `twine` rodam código que o `uv.lock` não fixa e leriam o
token pelo `/proc/<pid>/environ`. Ele fica em memória e só o filho `uv
publish` o recebe; todo outro filho nasce sem a variável e com `/dev/null` no
stdin, e o smoke da publicação instala as dependências de um `uv export
--locked` com `--require-hashes` e a wheel com `--no-deps`. Guards:
`tests/test_publish_guard.py` e `tests/test_publish_token_guard.py` (porte do
SDK, auditoria run-2). `make publish DRY_RUN=1` ensaia sem token. `make smoke`
instala o wheel numa venv limpa e roda `scripts/smoke.py` (frameworks
recusados, raiz sem submódulo, todo módulo importa, dados do Brasil no
wheel). Sem `.github/workflows/` e sem Dependabot
(`tests/test_release_flow_guard.py`); o Actions do repo fica ligado só para o
`pages-build-deployment` do Pages.
