---
description: "Straight-line distance (Haversine), radius filter, nearest neighbours, bounding box, geofence, path length and spatial grid, all offline."
---

# Distance and geometry

Everything on this page is pure math: no network, no database. Points are
`Coordinate`, a Pydantic schema that refuses a latitude outside ±90 and a
longitude outside ±180.

## Straight-line distance

`haversine_km` returns the great-circle distance in km — "as the crow
flies", no roads:

```python
from tempest_geo import Coordinate, haversine_km

sao_paulo = Coordinate(latitude=-23.5505, longitude=-46.6333)
rio = Coordinate(latitude=-22.9068, longitude=-43.1729)

print(round(haversine_km(sao_paulo, rio), 1))  # 360.7
```

## Radius and neighbours

`within_radius` keeps the items up to `radius_km` from the centre, and
`nearest` returns the `k` closest. Both take any object: pass `key` to say
where the coordinate is.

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

No item inside the radius is an empty list, not an error.

## Box, bearing and destination point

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

`bounding_box` is the cheap pre-filter of a radius search: compare
latitude and longitude with the box and only then compute the exact
distance.

## Geofence, area and length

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

## Spatial grid

To group points by area (heat map, per-area cache), snap each one to a
decimal grid cell. With 2 decimal places a cell is ~1.1 km wide:

```python
from decimal import Decimal

from tempest_geo import Coordinate, cell_for, neighbor_cells, round_to_grid

point = Coordinate(latitude=-23.5505, longitude=-46.6333)

print(round_to_grid(Decimal("-23.5505")))  # -23.55
cell = cell_for(point)
print(cell.latitude, cell.longitude)  # -23.55 -46.63
print(len(neighbor_cells(cell)))  # 9
```

`neighbor_cells` returns the cell itself and the 8 around it.

## Recap

- `haversine_km` for the straight line; `within_radius` and `nearest` for
  proximity, over any object with `key`.
- `bounding_box`, `destination_point` and `initial_bearing` for box and
  bearing.
- `point_in_polygon`, `polygon_area_km2` and `path_length_km` for geofence.
- `cell_for` and `neighbor_cells` for the grid.
