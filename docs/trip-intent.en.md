---
description: "Origin, destination, date and period of a Portuguese trip sentence, typed or transcribed from speech, with typos, homonyms and an unrecognized city."
---

# Trip intent

"quero ir de teresina pra parnaiba sexta de manhã" ("I want to go from
Teresina to Parnaíba on Friday morning") carries four facts: origin,
destination, date and period. `parse_trip_intent` reads all four, offline,
over the 5571 IBGE municipalities. The vocabulary is Brazilian Portuguese.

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

`today` is an argument, not `date.today()`: "sexta" (Friday) and "amanhã"
(tomorrow) are relative, and a test passes whatever date it wants. On
2026-12-20 (a Sunday), "sexta" is 2026-12-25.

## Transcribed speech

Speech transcription gets the spelling wrong ("teresinha") and drops
accents. The parser also compares the spoken form:

```python
from datetime import date

from tempest_geo import parse_trip_intent

spoken = parse_trip_intent("de teresinha para sao luis amanha", date(2026, 12, 20))
assert spoken.origin is not None and spoken.destination is not None
print(spoken.origin.name, "->", spoken.destination.name)  # Teresina -> São Luís
print(spoken.departure_date)  # 2026-12-21
```

## Homonyms and an unknown city

A city that exists in more than one state comes back with every candidate,
and `resolved` only picks when one is left. A word in the city slot that no
municipality explains goes to `unrecognized` instead of vanishing:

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

Choosing between candidates is your product's call: ask the user, use the
state on their profile, or the closest one.

## Index memory

The country index lives as long as the process, and every distinct phrase
that arrives computes similarities. The index keeps at most
`TRIP_FUZZY_CACHE_MAX_ENTRIES` results (4096), dropping the least recently
used, and never keeps a piece longer than
`TRIP_FUZZY_CACHE_MAX_PHRASE_CHARS` characters (64), which no name reaches.
Both live in `tempest_geo.trip_vocabulary`. A public search endpoint can
pass user text without the worker's memory growing without bound.

## Recap

- `parse_trip_intent(text, today)` returns origin, destination, date and
  period.
- Typos and transcribed speech match; a homonym comes back with every
  candidate.
- What was not recognized shows up in `unrecognized`.
