"""Where something is in Brazil: its city and state, checked against the IBGE.

* :func:`resolve_br_municipality` — the municipality a city name and a state
  point at, or :class:`UnknownMunicipalityError` when the state has none by
  that name.
* :class:`BRLocationSchema` — the same check at the edge of an API or a
  form: an unknown city fails validation, a known one comes back with the
  official spelling and its IBGE code.
* :class:`BRLocationDistributionSchema` — rows per state and per city, the
  shape a map (:func:`~tempest_geo.render_br_map_svg`) or a report reads.

The ORM side stays in ``tempest-fastapi-sdk``: ``BRLocationMixin`` (the
``city``/``state``/``city_ibge_code`` columns) and
``br_location_distribution`` (the ``GROUP BY`` queries that fill
:class:`BRLocationDistributionSchema`) need SQLAlchemy, which this package
never imports.

Brazil only: the state is one of the 27 federative units and the city one
of the 5571 municipalities. Nothing here makes a request.
"""

from __future__ import annotations

from typing import Self

from pydantic import Field, model_validator
from tempest_common.br import UFEnum
from tempest_common.schemas import BaseSchema

from tempest_geo.municipalities import Municipality, municipality_by_name

BR_CITY_MAX_LENGTH: int = 64
"""Width of the ``city`` column; the longest IBGE name has 32 characters."""


class UnknownMunicipalityError(ValueError):
    """The state has no municipality by that name.

    Attributes:
        city (str): The name that was looked up.
        state (str): The state it was looked up in.
    """

    def __init__(self, city: str, state: str) -> None:
        """Build the error.

        Args:
            city (str): The name that was looked up.
            state (str): The state it was looked up in.
        """
        super().__init__(f"{state} has no municipality named {city!r}")
        self.city: str = city
        self.state: str = state


def resolve_br_municipality(
    city: str, state: UFEnum | str, *, typo_cutoff: float | None = None
) -> Municipality:
    """Return the municipality a city name and a state point at.

    Case, accents and punctuation do not matter (``"sao paulo"``,
    ``"SÃO PAULO"``), and older IBGE spellings count.

    Args:
        city (str): The city name.
        state (UFEnum | str): The state, as enum or acronym.
        typo_cutoff (float | None): Accept the most similar name in the
            state at this similarity or above when no name matches exactly
            (see :func:`~tempest_geo.municipality_by_name`).
            ``None`` (default) is exact only.

    Returns:
        Municipality: The municipality.

    Raises:
        UnknownMunicipalityError: When the state has no such municipality,
            or ``state`` is not a Brazilian state.
    """
    found = municipality_by_name(city, state, typo_cutoff=typo_cutoff)
    if found is None:
        raise UnknownMunicipalityError(city, str(state))
    return found


class BRLocationSchema(BaseSchema):
    """A Brazilian city and state, checked at the API edge.

    The city must exist in the state; an unknown one fails validation (a
    FastAPI route answers ``422``, a Django view catching
    ``pydantic.ValidationError`` decides its own answer). On success
    ``city`` holds the official spelling and ``city_ibge_code`` is filled.

    Attributes:
        city (str): The city; replaced by its official IBGE name.
        state (UFEnum): The state.
        city_ibge_code (int | None): Filled by validation; any value sent is
            overwritten.
    """

    city: str = Field(min_length=1, max_length=BR_CITY_MAX_LENGTH)
    state: UFEnum
    city_ibge_code: int | None = None

    @model_validator(mode="after")
    def _resolve(self) -> Self:
        """Resolve the city in the state and store its official form.

        Returns:
            Self: The schema, with ``city`` and ``city_ibge_code`` set.

        Raises:
            ValueError: When the state has no municipality by that name.
        """
        municipality = resolve_br_municipality(self.city, self.state)
        object.__setattr__(self, "city", municipality.name)
        object.__setattr__(self, "city_ibge_code", municipality.ibge_code)
        return self


class BRStateCountSchema(BaseSchema):
    """How many rows one state has.

    Attributes:
        state (str): The state's acronym.
        count (int): Rows with that state.
    """

    state: str
    count: int


class BRCityCountSchema(BaseSchema):
    """How many rows one city has.

    Attributes:
        city_ibge_code (int): The city's IBGE code.
        city (str): Its official name.
        state (str): Its state's acronym.
        latitude (float): Its municipal seat, or the territory centroid for
            the five municipalities whose source seat lies outside their
            territory.
        longitude (float): Same point as ``latitude``.
        count (int): Rows with that city.
    """

    city_ibge_code: int
    city: str
    state: str
    latitude: float
    longitude: float
    count: int


class BRLocationDistributionSchema(BaseSchema):
    """Rows of a model per state and per city.

    Attributes:
        total (int): Rows counted.
        located (int): Rows with a state.
        unlocated (int): Rows with no state.
        states (list[BRStateCountSchema]): One entry per state with rows,
            largest first.
        cities (list[BRCityCountSchema]): One entry per city with rows,
            largest first; a row with a state and no IBGE code counts in
            ``states`` only.
    """

    total: int
    located: int
    unlocated: int
    states: list[BRStateCountSchema] = Field(default_factory=list)
    cities: list[BRCityCountSchema] = Field(default_factory=list)

    def state_counts(self) -> dict[str, int]:
        """Return the count of each state, for the map.

        Returns:
            dict[str, int]: ``{"SP": 840, ...}``.
        """
        return {entry.state: entry.count for entry in self.states}


__all__: list[str] = [
    "BR_CITY_MAX_LENGTH",
    "BRCityCountSchema",
    "BRLocationDistributionSchema",
    "BRLocationSchema",
    "BRStateCountSchema",
    "UnknownMunicipalityError",
    "resolve_br_municipality",
]
