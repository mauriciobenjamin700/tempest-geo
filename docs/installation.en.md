---
description: "How to install tempest-geo with uv or pip, what the base brings (pydantic, httpx, tempest-common) and how to check that no framework came along."
---

# Installation

```bash
uv add tempest-geo
```

or

```bash
pip install tempest-geo
```

Python 3.12 or newer.

## What the base brings

| Package | What for |
| --- | --- |
| `pydantic` | `Coordinate`, `TravelEstimate`, `GeocodeResult` and the other schemas |
| `httpx` | the type of the client `OSRMBackend`, `NominatimBackend` and `OverpassPlacesBackend` take |
| `tempest-common` | `BaseSchema`, `UFEnum` and the state list, `FuzzyIndex`, `HTTPClient` |

There is no extra. The Redis stores (`RedisGeocodeCacheStore`,
`LivePositionStore`, `RedisTrafficSnapshotStore`) take a ready client and
never import `redis`: whoever uses them installs `redis` in their own
project.

## Checking the install

```python
import sys

import tempest_geo
from tempest_geo import br_municipalities

print(len(br_municipalities()))  # 5571
print(sorted({"fastapi", "sqlalchemy"} & set(sys.modules)))  # []
print(isinstance(tempest_geo.__version__, str))  # True
```

The first line reads the municipality table bundled in the wheel. The
second shows that neither FastAPI nor SQLAlchemy was imported.

## Recap

- `uv add tempest-geo`, no extra.
- Base: `pydantic`, `httpx` and `tempest-common`.
- Redis, database and web framework belong to your project, not the package.
