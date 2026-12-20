---
description: "Distância em linha reta (Haversine), filtro por raio, vizinhos mais próximos, caixa envolvente, geofence, comprimento de trajeto e grade espacial, tudo offline."
---

# Distância e geometria

Tudo nesta página é matemática pura: nenhuma rede, nenhum banco. Os
pontos são `Coordinate`, um schema Pydantic que recusa latitude fora de
±90 e longitude fora de ±180.

## Distância em linha reta

`haversine_km` devolve a distância great-circle em km — a "distância do
pássaro", sem estradas:

```python
from tempest_geo import Coordinate, haversine_km

sao_paulo = Coordinate(latitude=-23.5505, longitude=-46.6333)
rio = Coordinate(latitude=-22.9068, longitude=-43.1729)

print(round(haversine_km(sao_paulo, rio), 1))  # 360.7
```

## Raio e vizinhos

`within_radius` filtra os itens a até `radius_km` do centro, e `nearest`
devolve os `k` mais próximos. Os dois aceitam qualquer objeto: passe `key`
para dizer onde está a coordenada.

```python
from tempest_geo import Coordinate, nearest, within_radius

center = Coordinate(latitude=-23.5505, longitude=-46.6333)
stores: dict[str, Coordinate] = {
    "Paulista": Coordinate(latitude=-23.5614, longitude=-46.6559),
    "Pinheiros": Coordinate(latitude=-23.5670, longitude=-46.6920),
    "Santos": Coordinate(latitude=-23.9608, longitude=-46.3336),
}

close = within_radius(center, stores.items(), 10, key=lambda item: item[1])
print([name for name, _ in close])  # ['Paulista', 'Pinheiros']

first = nearest(center, stores.items(), key=lambda item: item[1])
print(first[0][0])  # Paulista
```

Nenhum item dentro do raio é lista vazia, não erro.

## Caixa, rumo e ponto de destino

```python
from tempest_geo import (
    Coordinate,
    bounding_box,
    destination_point,
    haversine_km,
    initial_bearing,
)

center = Coordinate(latitude=-23.5505, longitude=-46.6333)

box = bounding_box(center, 5)
print(round(box.max_latitude - box.min_latitude, 4))  # 0.0899

north = destination_point(center, 0, 1)
print(round(haversine_km(center, north), 3))  # 1.0
print(round(initial_bearing(center, north)) % 360)  # 0
```

`bounding_box` é o pré-filtro barato de uma busca por raio: compare
latitude e longitude com a caixa e só então calcule a distância exata.

## Geofence, área e comprimento

```python
from tempest_geo import (
    Coordinate,
    path_length_km,
    point_in_polygon,
    polygon_area_km2,
)

area = [
    Coordinate(latitude=-23.54, longitude=-46.64),
    Coordinate(latitude=-23.54, longitude=-46.62),
    Coordinate(latitude=-23.56, longitude=-46.62),
    Coordinate(latitude=-23.56, longitude=-46.64),
]
inside = Coordinate(latitude=-23.5505, longitude=-46.6333)
outside = Coordinate(latitude=-23.60, longitude=-46.63)

print(point_in_polygon(inside, area), point_in_polygon(outside, area))  # True False
print(round(polygon_area_km2(area), 2))  # 4.53
print(round(path_length_km(area), 2))  # 6.3
```

## Grade espacial

Para agrupar pontos por região (mapa de calor, cache por área), encaixe
cada um numa célula de grade decimal. Com 2 casas, a célula tem ~1,1 km de
lado:

```python
from decimal import Decimal

from tempest_geo import Coordinate, cell_for, neighbor_cells, round_to_grid

point = Coordinate(latitude=-23.5505, longitude=-46.6333)

print(round_to_grid(Decimal("-23.5505")))  # -23.55
cell = cell_for(point)
print(cell.latitude, cell.longitude)  # -23.55 -46.63
print(len(neighbor_cells(cell)))  # 9
```

`neighbor_cells` devolve a própria célula e as 8 em volta.

## Recapitulando

- `haversine_km` para a linha reta; `within_radius` e `nearest` para
  proximidade, sobre qualquer objeto com `key`.
- `bounding_box`, `destination_point` e `initial_bearing` para caixa e rumo.
- `point_in_polygon`, `polygon_area_km2` e `path_length_km` para geofence.
- `cell_for` e `neighbor_cells` para a grade.
