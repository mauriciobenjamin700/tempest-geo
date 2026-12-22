"""The similarity memo of a :class:`TripCityIndex` stays bounded.

The country index lives as long as the process, so every distinct phrase a
caller sends used to stay in ``fuzzy_cache`` forever.
"""

from __future__ import annotations

from datetime import date

import pytest

from tempest_geo import build_trip_city_index, municipality_by_name, parse_trip_intent
from tempest_geo import trip_intent as trip_intent_module
from tempest_geo.trip_vocabulary import (
    TRIP_FUZZY_CACHE_MAX_ENTRIES,
    TRIP_FUZZY_CACHE_MAX_PHRASE_CHARS,
)

TODAY: date = date(2026, 10, 14)
"""Wednesday of reference."""


def _index() -> trip_intent_module.TripCityIndex:
    """A small restricted index, fresh per test.

    Returns:
        trip_intent_module.TripCityIndex: Teresina and Parnaíba.
    """
    cities = [municipality_by_name(name, "PI") for name in ("Teresina", "Parnaíba")]
    return build_trip_city_index([c for c in cities if c is not None])


class TestFuzzyCacheIsBounded:
    """Distinct phrases evict old entries instead of piling up."""

    def test_distinct_phrases_never_exceed_the_cap(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Hundreds of distinct phrases leave at most the cap behind."""
        monkeypatch.setattr(trip_intent_module, "TRIP_FUZZY_CACHE_MAX_ENTRIES", 40)
        index = _index()

        for n in range(300):
            parse_trip_intent(
                f"quero ir de zxqw{n}a pra vbnm{n}b amanha",
                TODAY,
                municipalities=index,
            )

        assert 0 < len(index.fuzzy_cache) <= 40

    def test_recent_entry_survives_eviction(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A phrase looked up again moves to the young end and is kept."""
        monkeypatch.setattr(trip_intent_module, "TRIP_FUZZY_CACHE_MAX_ENTRIES", 40)
        index = _index()
        parse_trip_intent("de teresinha pra parnaiba", TODAY, municipalities=index)
        kept = ("teresinha", 1)
        assert kept in index.fuzzy_cache

        for n in range(300):
            parse_trip_intent("de teresinha pra parnaiba", TODAY, municipalities=index)
            parse_trip_intent(f"de zxqw{n}a pra x", TODAY, municipalities=index)

        assert kept in index.fuzzy_cache

    def test_piece_longer_than_any_name_is_not_kept(self) -> None:
        """A piece no name can reach is answered and then forgotten."""
        index = _index()
        token = "z" * (TRIP_FUZZY_CACHE_MAX_PHRASE_CHARS + 1)

        intent = parse_trip_intent(
            f"de {token} pra teresina", TODAY, municipalities=index
        )

        assert intent.destination is not None
        assert all(
            len(phrase) <= TRIP_FUZZY_CACHE_MAX_PHRASE_CHARS
            for phrase, _ in index.fuzzy_cache
        )

    def test_default_cap_is_a_few_thousand(self) -> None:
        """The default keeps a busy worker's hits without growing forever."""
        assert 1_000 <= TRIP_FUZZY_CACHE_MAX_ENTRIES <= 10_000
