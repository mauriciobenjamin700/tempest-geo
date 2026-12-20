"""Smoke test of an installed wheel, run by ``make smoke`` in a clean venv.

Run it with ``python -I`` from the venv the wheel went into, so the checkout
is not on ``sys.path`` and every import resolves from the installed copy.

Checks, in order: FastAPI, Starlette, SQLAlchemy and Alembic are refused at
import and none of them is installed; ``import tempest_geo`` loads no
submodule; every module of the wheel imports; every lazy name resolves; the
generated Brazil datasets (municipalities and state outlines) are in the
wheel and answer.
"""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.machinery
import importlib.util
import pkgutil
import sys
from collections.abc import Sequence
from types import ModuleType

BLOCKED: frozenset[str] = frozenset({"fastapi", "starlette", "sqlalchemy", "alembic"})
"""Top-level packages refused at import and required to be absent."""

MIN_MODULES: int = 27
"""Fewest modules the wheel must carry (the 0.1.0 count, measured)."""


class Refuse(importlib.abc.MetaPathFinder):
    """Meta-path finder that refuses every :data:`BLOCKED` package."""

    def find_spec(
        self,
        fullname: str,
        path: Sequence[str] | None,
        target: ModuleType | None = None,
    ) -> importlib.machinery.ModuleSpec | None:
        """Refuse a blocked package, let anything else through.

        Args:
            fullname (str): Dotted name being imported.
            path (Sequence[str] | None): Parent package path.
            target (ModuleType | None): Module being reloaded.

        Returns:
            importlib.machinery.ModuleSpec | None: Always ``None`` for
            packages that are not blocked.

        Raises:
            ImportError: When ``fullname`` is under a blocked package.
        """
        if fullname.split(".", 1)[0] in BLOCKED:
            raise ImportError(f"blocked framework import: {fullname}")
        return None


def main() -> None:
    """Run every check and print the version.

    Raises:
        AssertionError: When a check fails.
    """
    assert all(importlib.util.find_spec(name) is None for name in BLOCKED), (
        "a framework is installed with the base wheel"
    )
    sys.meta_path.insert(0, Refuse())

    import tempest_geo

    loaded = [name for name in sys.modules if name.startswith("tempest_geo.")]
    assert loaded == [], f"the root import loaded {loaded}"

    modules = [
        info.name
        for info in pkgutil.walk_packages(tempest_geo.__path__, prefix="tempest_geo.")
    ]
    for name in modules:
        importlib.import_module(name)
    assert len(modules) >= MIN_MODULES, modules
    missing = [name for name in tempest_geo.__all__ if not hasattr(tempest_geo, name)]
    assert missing == [], missing

    from tempest_geo import (
        Coordinate,
        br_municipalities,
        br_state_outlines,
        haversine_km,
        municipality_by_name,
        render_br_map_svg,
    )

    assert len(br_municipalities()) == 5571, "municipality data missing"
    found = municipality_by_name("sao paulo", "SP")
    assert found is not None and found.ibge_code == 3550308, found
    assert len(br_state_outlines()) == 27, "state outline data missing"
    assert render_br_map_svg({"SP": 3}).startswith("<svg"), "map broken"
    distance = haversine_km(
        Coordinate(latitude=-23.5505, longitude=-46.6333),
        Coordinate(latitude=-22.9068, longitude=-43.1729),
    )
    assert 355 < distance < 365, distance
    leaked = sorted(BLOCKED & {name.split(".", 1)[0] for name in sys.modules})
    assert leaked == [], f"framework imported: {leaked}"
    print("Smoke OK (base) · version =", tempest_geo.__version__)


if __name__ == "__main__":
    main()
