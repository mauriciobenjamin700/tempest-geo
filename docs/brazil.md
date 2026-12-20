---
description: "Os 5571 municípios do IBGE offline (código, sede, typos, cidade no texto), UF de uma coordenada, centroide por UF, CEP, mapa SVG por estado e cidade/UF validadas."
---

# Mapa do Brasil e municípios

Tudo aqui é offline. A tabela de municípios (nome e UF do IBGE, sede de
cada município) e o contorno das 27 UFs vêm dentro do pacote, gerados por
`scripts/regen_br_municipalities.py` e `scripts/regen_br_states_geometry.py`.

## Município por nome ou por código

```python
from tempest_geo import municipality_by_ibge_code, municipality_by_name

sp = municipality_by_name("SAO PAULO", "sp")
assert sp is not None
print(sp.name, sp.ibge_code, sp.uf.value)  # São Paulo 3550308 SP

teresina = municipality_by_ibge_code(2211001)
assert teresina is not None
print(teresina.name, teresina.capital, teresina.coordinate.latitude)  # Teresina True -5.09194

print(municipality_by_name("Recife", "SP"))  # None
```

Caixa, acento e pontuação não importam. Grafia antiga que o IBGE já trocou
também casa.

## Erro de digitação e cidade no meio do texto

```python
from tempest_geo import find_municipalities_in_text, search_municipalities

matches = search_municipalities("florianopoles", uf="SC")
print(matches[0].municipality.name, round(matches[0].score, 2))  # Florianópolis 0.92

found = find_municipalities_in_text("moro em sao jose dos campos - sp desde 2020")
print([(m.municipality.name, m.uf_confirmed) for m in found])  # [('São José dos Campos', True)]
```

`search_municipalities` ordena por semelhança (trigramas, sem modelo e sem
rede). `find_municipalities_in_text` acha a cidade numa frase e diz se a UF
escrita logo depois confirmou a escolha.

## UF, centroide e CEP

```python
from tempest_geo import Coordinate, extract_cep, uf_at, uf_centroid

print(uf_at(Coordinate(latitude=-5.0892, longitude=-42.8019)))  # PI
print(uf_at(Coordinate(latitude=0.0, longitude=-30.0)))  # None
print(uf_centroid("PI"))  # latitude=-7.4 longitude=-42.5
print(extract_cep("Rua X, 100", "CEP 64000-020"))  # 64000-020
```

`uf_at` testa a coordenada contra o contorno das UFs (`None` fora do
Brasil). `uf_centroid` é um ponto aproximado por estado, para quando só a
UF é conhecida. `cep_to_coordinate` e `resolve_br_coordinate` vão além:
recebem um `GeocodingBackend` e tentam CEP, depois endereço, depois o
centroide da UF.

## Cidade e UF validadas

`BRLocationSchema` confere que a cidade existe na UF e devolve a grafia
oficial e o código do IBGE. Fora dele, `resolve_br_municipality` faz o
mesmo e levanta `UnknownMunicipalityError` (subclasse de `ValueError`):

```python
from pydantic import ValidationError

from tempest_geo import BRLocationSchema

location = BRLocationSchema.model_validate({"city": "belo horizonte", "state": "MG"})
print(location.city, location.city_ibge_code)  # Belo Horizonte 3106200

try:
    BRLocationSchema.model_validate({"city": "Recife", "state": "SP"})
except ValidationError as exc:
    print(exc.errors()[0]["msg"])  # Value error, SP has no municipality named 'Recife'
```

## O mapa por estado

`render_br_map_svg` desenha o Brasil com cada UF pintada pelo seu valor e,
opcionalmente, uma bolha por ponto. Devolve o SVG como texto, pronto para
um template:

```python
from tempest_geo import BRMapPoint, municipality_by_name, render_br_map_svg

sp = municipality_by_name("sao paulo", "SP")
assert sp is not None

svg = render_br_map_svg(
    {"SP": 840, "PI": 120, "RJ": 300},
    [BRMapPoint(coordinate=sp.coordinate, value=500, label="São Paulo")],
    value_label="pedidos",
)
print(svg[:4], svg.count("<path"))  # <svg 27
```

`BRLocationDistributionSchema` é o formato da contagem por UF e por
cidade que alimenta o mapa. A consulta que a preenche depende do seu ORM:
no `tempest-fastapi-sdk` é `br_location_distribution` (SQLAlchemy); a
[receita Django](recipes/django.md) mostra a mesma contagem com o ORM do
Django.

## Recapitulando

- `municipality_by_name`, `municipality_by_ibge_code`,
  `search_municipalities` e `find_municipalities_in_text`: os 5571
  municípios, offline.
- `uf_at`, `uf_centroid`, `extract_cep` para UF e CEP.
- `BRLocationSchema` e `resolve_br_municipality` para validar cidade e UF.
- `render_br_map_svg` para o mapa.
