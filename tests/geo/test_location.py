"""resolve_br_municipality, BRLocationSchema and the distribution schemas.

The ORM half (``BRLocationMixin``, ``br_location_distribution``) stays in
``tempest-fastapi-sdk`` with its tests; these cover what moved.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tempest_geo import (
    BRCityCountSchema,
    BRLocationDistributionSchema,
    BRLocationSchema,
    BRStateCountSchema,
    UnknownMunicipalityError,
    resolve_br_municipality,
)


class TestResolve:
    def test_returns_the_official_record(self) -> None:
        municipality = resolve_br_municipality("sao paulo", "sp")
        assert (municipality.name, municipality.uf.value, municipality.ibge_code) == (
            "São Paulo",
            "SP",
            3550308,
        )

    def test_unknown_city_raises_with_city_and_state(self) -> None:
        with pytest.raises(
            UnknownMunicipalityError, match="SP has no municipality"
        ) as info:
            resolve_br_municipality("Recife", "SP")
        assert (info.value.city, info.value.state) == ("Recife", "SP")
        assert isinstance(info.value, ValueError)

    def test_unknown_state_raises(self) -> None:
        with pytest.raises(UnknownMunicipalityError):
            resolve_br_municipality("Recife", "XX")

    def test_typo_cutoff_accepts_a_near_spelling(self) -> None:
        with pytest.raises(UnknownMunicipalityError):
            resolve_br_municipality("Florianopoles", "SC")
        found = resolve_br_municipality("Florianopoles", "SC", typo_cutoff=0.85)
        assert found.name == "Florianópolis"


class TestSchema:
    def test_known_city_comes_back_official(self) -> None:
        data = BRLocationSchema.model_validate(
            {"city": "  belo horizonte ", "state": "MG"}
        )
        assert data.model_dump(mode="json") == {
            "city": "Belo Horizonte",
            "state": "MG",
            "city_ibge_code": 3106200,
        }

    def test_a_sent_code_is_overwritten(self) -> None:
        data = BRLocationSchema.model_validate(
            {"city": "Recife", "state": "PE", "city_ibge_code": 1}
        )
        assert data.city_ibge_code == 2611606

    def test_unknown_city_fails_validation(self) -> None:
        with pytest.raises(
            ValidationError, match="SP has no municipality named 'Recife'"
        ):
            BRLocationSchema.model_validate({"city": "Recife", "state": "SP"})

    def test_unknown_state_fails_validation(self) -> None:
        with pytest.raises(ValidationError):
            BRLocationSchema.model_validate({"city": "Recife", "state": "XX"})


class TestDistributionSchema:
    def test_state_counts_reads_the_states(self) -> None:
        result = BRLocationDistributionSchema(
            total=4,
            located=3,
            unlocated=1,
            states=[
                BRStateCountSchema(state="SP", count=2),
                BRStateCountSchema(state="PE", count=1),
            ],
            cities=[
                BRCityCountSchema(
                    city_ibge_code=3550308,
                    city="São Paulo",
                    state="SP",
                    latitude=-23.5329,
                    longitude=-46.6395,
                    count=2,
                )
            ],
        )
        assert result.state_counts() == {"SP": 2, "PE": 1}

    def test_empty_collections_default_to_lists(self) -> None:
        result = BRLocationDistributionSchema(total=0, located=0, unlocated=0)
        assert (result.states, result.cities) == ([], [])
