---
description: "Grafo de ruas a partir do OpenStreetMap, encaixe de posições GPS na rua (map matching por HMM) e a qualidade desse encaixe medida por janela."
---

# Map matching e qualidade

O GPS de um celular erra alguns metros para o lado. Para saber **em que rua**
o veículo está — e a que velocidade ela anda — cada posição precisa ser
encaixada num grafo de ruas. É o que esta página cobre.

## O grafo de ruas

`RoadGraph` são nós (`Coordinate`) e arestas (`RoadEdge`). Dá para montar à
mão, como abaixo, ou carregar de um recorte do OpenStreetMap com
`road_graph_from_overpass` (resposta `[out:json]` da Overpass API),
`road_graph_from_geojson`, `road_graph_from_osm_json` ou `load_road_graph`
(arquivo em disco, com cache).

```python
from tempest_geo import road_graph_from_overpass

overpass: dict[str, object] = {
    "elements": [
        {"type": "node", "id": 1, "lat": -5.09, "lon": -42.801},
        {"type": "node", "id": 2, "lat": -5.09, "lon": -42.800},
        {"type": "node", "id": 3, "lat": -5.09, "lon": -42.799},
        {
            "type": "way",
            "id": 10,
            "nodes": [1, 2, 3],
            "tags": {"highway": "residential", "name": "Rua A"},
        },
        {"type": "way", "id": 11, "nodes": [1, 3], "tags": {"highway": "footway"}},
    ]
}
graph = road_graph_from_overpass(overpass)
print(len(graph.nodes), len(graph.edges))  # 3 2
print(graph.edges[0].data["name"], graph.is_two_way(0))  # Rua A True
```

A calçada (`footway`) ficou de fora: por padrão só entram as vias que carro
percorre (`OSM_DRIVABLE_HIGHWAYS`). Mão única segue a tag `oneway` do OSM.

## Encaixando posições: `match_to_roads`

`match_to_roads` é um map matching por modelo oculto de Markov (HMM),
portado do `tempest-react-sdk`: para cada posição, ele escolhe a aresta que
melhor explica a sequência inteira, não só a mais próxima.

```python
from tempest_geo import (
    Coordinate,
    RoadEdge,
    RoadGraph,
    destination_point,
    match_to_roads,
)

corner = Coordinate(latitude=-5.0900, longitude=-42.8000)
graph = RoadGraph(
    [corner, destination_point(corner, 90, 0.4), destination_point(corner, 0, 0.4)],
    [
        RoadEdge(start=0, end=1, two_way=True, id="Rua A"),
        RoadEdge(start=0, end=2, two_way=True, id="Rua B"),
    ],
)

fixes = [
    destination_point(destination_point(corner, 90, km), 0, 0.004)
    for km in (0.05, 0.10, 0.15, 0.20, 0.25)
]
result = match_to_roads(fixes, graph, timestamps=[0.0, 5.0, 10.0, 15.0, 20.0])

print([m.edge.id if m else None for m in result.matches])  # ['Rua A', 'Rua A', 'Rua A', 'Rua A', 'Rua A']
print(round(max(m.distance_m for m in result.matches if m), 1))  # 4.0
print(result.breaks, result.unmatched)  # 0 0
```

As cinco posições, 4 m ao norte da Rua A, caíram na Rua A. `timestamps`
é opcional: com ele, o desvio permitido entre duas posições cresce com o
intervalo entre elas, o que importa para posições esparsas (uma a cada 5 a
30 s). Sem ele, o limite é fixo e ajustado para 1 Hz. Quando nenhuma
transição é possível, a cadeia recomeça naquela posição e `breaks` conta
as quebras. As opções (raio de busca, desvio do GPS, limite de desvio)
estão em `RoadMatchOptions`.

## A qualidade do encaixe

Encaixar na rua errada é silencioso. `MatchQualityTracker` mede, por
janela de tempo, indicadores do encaixe — distância até a rua, trocas
entre ruas paralelas, posições sem encaixe — agregados por célula de
dimensões grossas (cidade, modelo de aparelho...) e publicados só quando a
célula tem dispositivos suficientes (`min_devices`).

Na prática você não instancia o tracker: passe `quality=MatchQualityOptions()`
ao `TrafficAggregator` (veja [Tráfego e posição ao vivo](live.md)) e leia
`aggregator.quality_snapshot()`. As referências publicadas
(`MATCH_QUALITY_REFERENCES`) dão o patamar medido para comparar.

## Ruas que o mapa não tem

Quando muitas posições ficam fora de qualquer rua no mesmo lugar, talvez a
rua exista e o mapa não. `OffRoadDensity` acumula essas posições por
célula, e `infer_road_candidates` devolve as células densas como
`RoadCandidateSchema` (só as linhas longe de toda rua existente), para
alguém revisar antes de editar o mapa: nada é acrescentado ao grafo.
`road_candidates_geojson` exporta para abrir no JOSM ou no QGIS.

## Recapitulando

- `RoadGraph` à mão ou do OpenStreetMap (`road_graph_from_overpass`,
  `load_road_graph`).
- `match_to_roads` encaixa uma sequência de posições; `timestamps` ajuda
  com posições esparsas.
- `quality=` no `TrafficAggregator` mede o encaixe de forma k-anônima.
- `OffRoadDensity` + `infer_road_candidates` sugerem ruas que faltam.
