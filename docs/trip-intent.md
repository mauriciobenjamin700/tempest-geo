---
description: "Origem, destino, data e período de uma frase de viagem em português, digitada ou transcrita da fala, com typos, homônimos e cidade não reconhecida."
---

# Intenção de viagem

"quero ir de teresina pra parnaiba sexta de manhã" tem quatro informações:
origem, destino, data e período. `parse_trip_intent` lê as quatro, offline,
sobre os 5571 municípios do IBGE.

```python
from datetime import date

from tempest_geo import parse_trip_intent

intent = parse_trip_intent(
    "quero ir de teresina pra parnaiba sexta de manha", date(2026, 12, 20)
)
assert intent.origin is not None and intent.destination is not None

print(intent.origin.name, "->", intent.destination.name)  # Teresina -> Parnaíba
print(intent.departure_date, intent.period)  # 2026-12-25 manha
print(intent.period_start, intent.period_end)  # 06:00:00 11:59:00
```

`today` é argumento, não `date.today()`: "sexta" e "amanhã" são relativos,
e o teste passa a data que quiser. Em 20/12/2026 (domingo), "sexta" é
25/12.

## Fala transcrita

A transcrição de voz erra a grafia ("teresinha") e perde acento. O parser
compara também pela forma falada:

```python
from datetime import date

from tempest_geo import parse_trip_intent

spoken = parse_trip_intent("de teresinha para sao luis amanha", date(2026, 12, 20))
assert spoken.origin is not None and spoken.destination is not None
print(spoken.origin.name, "->", spoken.destination.name)  # Teresina -> São Luís
print(spoken.departure_date)  # 2026-12-21
```

## Homônimos e cidade desconhecida

Uma cidade que existe em mais de uma UF volta com todos os candidatos, e
`resolved` só escolhe quando sobra um. Uma palavra no lugar da cidade que
nenhum município explica vai para `unrecognized`, em vez de sumir:

```python
from datetime import date

from tempest_geo import TripRoleEnum, parse_trip_intent

today = date(2026, 12, 20)

ambiguous = parse_trip_intent("quero ir pra santa rita amanha", today)
assert ambiguous.destination is not None
print(ambiguous.destination.name, ambiguous.destination.resolved)  # Santa Rita None
print([m.uf.value for m in ambiguous.destination.candidates])  # ['MA', 'PB']

unknown = parse_trip_intent("quero ir pra xyzlandia amanha", today)
print(unknown.destination, unknown.unrecognized[TripRoleEnum.DESTINATION])  # None xyzlandia
```

A decisão entre candidatos é do seu produto: perguntar ao usuário, usar a
UF do perfil, ou a mais próxima.

## Memória do índice

O índice do país vive o processo inteiro, e cada frase distinta que chega
calcula similaridades. O índice guarda no máximo
`TRIP_FUZZY_CACHE_MAX_ENTRIES` resultados (4096), descartando o usado há
mais tempo, e nunca guarda um pedaço com mais de
`TRIP_FUZZY_CACHE_MAX_PHRASE_CHARS` caracteres (64), que nenhum nome alcança.
Os dois ficam em `tempest_geo.trip_vocabulary`. Um endpoint de busca aberto
ao público pode passar texto do usuário sem que a memória do worker cresça
sem limite.

## Recapitulando

- `parse_trip_intent(texto, hoje)` devolve origem, destino, data e
  período.
- Typo e fala transcrita casam; homônimo volta com todos os candidatos.
- O que não foi reconhecido aparece em `unrecognized`.
