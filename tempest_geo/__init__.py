"""Geolocation without a framework: distance, routing, geocoding and Brazil.

The framework-free core of ``tempest_fastapi_sdk.geo``, for FastAPI, Django
or a plain script. ``tempest-fastapi-sdk`` is meant to re-export these same
objects (``tempest_fastapi_sdk.geo.haversine_km is tempest_geo.haversine_km``),
never copies of them.

Layers, all sharing the same schemas:

* **Offline math** (no network): :func:`haversine_km`, the spatial helpers
  in :mod:`tempest_geo.geometry` (:func:`bounding_box`,
  :func:`within_radius`, :func:`nearest`, :func:`destination_point`,
  :func:`initial_bearing`, :func:`point_in_polygon`,
  :func:`polygon_area_km2`, :func:`path_length_km`), decimal spatial grid
  tiling in :mod:`tempest_geo.grid` (:class:`GridCellSchema`,
  :func:`round_to_grid`, :func:`cell_for`, :func:`generate_grid`,
  :func:`neighbor_cells`), plus :func:`estimate_travel` for a road distance
  and per-mode time.
* **Real routing** (free, open-source): :class:`OSRMBackend` for routes,
  routes through stops (:meth:`OSRMBackend.route_through`, with
  :func:`estimate_route_through` as the offline fallback), route geometry
  and distance/duration matrices; :class:`NominatimBackend` for forward and
  reverse geocoding. Both take an injected ``httpx.AsyncClient``.
  :class:`RetryingGeocoder` wraps a geocoder with bounded retries.
* **Caching**: :class:`CachedGeocodingBackend` wraps any
  :class:`GeocodingBackend` in front of a pluggable
  :class:`GeocodeCacheStore` — :class:`InMemoryGeocodeCacheStore` for tests
  and dev, :class:`RedisGeocodeCacheStore` for a shared Redis.
* **Live position**: :class:`LivePositionStore` keeps the latest
  :class:`LivePositionSchema` per channel in Redis (throttle, least
  movement, TTL) and delivers accepted positions through an
  :class:`EventPublisher` to the recipients an ``audience`` callback names.
* **Fleet traffic**: :class:`RoadGraph`, :func:`match_to_roads` (HMM
  map-matching), :class:`TrafficAggregator` (k-anonymous median speed per
  road stretch), map-matching quality per window and
  :func:`infer_road_candidates`.
* **Brazil**: :func:`uf_centroid`, :func:`cep_to_coordinate`,
  :func:`extract_cep`, :func:`resolve_br_coordinate`, every IBGE
  municipality offline (:func:`municipality_by_ibge_code`,
  :func:`search_municipalities`, :func:`find_municipalities_in_text`), the
  state map (:func:`render_br_map_svg`) and trip intent
  (:func:`parse_trip_intent`).

The database mixins (``GeoPointMixin``, ``BRLocationMixin``...) and the
FastAPI routers stay in ``tempest-fastapi-sdk``: they need SQLAlchemy or
FastAPI, which this package never imports.

Names load on first access (PEP 562) through :func:`__getattr__`, so
``import tempest_geo`` imports none of the submodules it re-exports. Type
checkers read the names from the ``TYPE_CHECKING`` block.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tempest_common.lazy import load_lazy_attribute

if TYPE_CHECKING:
    from tempest_geo.br import CEP_PATTERN as CEP_PATTERN
    from tempest_geo.br import UF_CENTROIDS as UF_CENTROIDS
    from tempest_geo.br import cep_to_coordinate as cep_to_coordinate
    from tempest_geo.br import extract_cep as extract_cep
    from tempest_geo.br import resolve_br_coordinate as resolve_br_coordinate
    from tempest_geo.br import uf_centroid as uf_centroid
    from tempest_geo.br_map import BR_MAP_LEVELS as BR_MAP_LEVELS
    from tempest_geo.br_map import BR_MAP_MAX_RADIUS as BR_MAP_MAX_RADIUS
    from tempest_geo.br_map import BR_MAP_MIN_RADIUS as BR_MAP_MIN_RADIUS
    from tempest_geo.br_map import BR_MAP_PADDING as BR_MAP_PADDING
    from tempest_geo.br_map import BR_MAP_WIDTH as BR_MAP_WIDTH
    from tempest_geo.br_map import BRMapLegendEntry as BRMapLegendEntry
    from tempest_geo.br_map import BRMapPoint as BRMapPoint
    from tempest_geo.br_map import br_map_height as br_map_height
    from tempest_geo.br_map import br_map_legend as br_map_legend
    from tempest_geo.br_map import br_state_outlines as br_state_outlines
    from tempest_geo.br_map import project_br as project_br
    from tempest_geo.br_map import render_br_map_svg as render_br_map_svg
    from tempest_geo.br_map import uf_at as uf_at
    from tempest_geo.cache import (
        DEFAULT_GEOCODE_CACHE_KEY_PREFIX as DEFAULT_GEOCODE_CACHE_KEY_PREFIX,
    )
    from tempest_geo.cache import (
        DEFAULT_GEOCODE_CACHE_PRECISION as DEFAULT_GEOCODE_CACHE_PRECISION,
    )
    from tempest_geo.cache import (
        DEFAULT_GEOCODE_CACHE_TTL_SECONDS as DEFAULT_GEOCODE_CACHE_TTL_SECONDS,
    )
    from tempest_geo.cache import CachedGeocodingBackend as CachedGeocodingBackend
    from tempest_geo.cache import GeocodeCacheStore as GeocodeCacheStore
    from tempest_geo.cache import InMemoryGeocodeCacheStore as InMemoryGeocodeCacheStore
    from tempest_geo.cache import RedisGeocodeCacheStore as RedisGeocodeCacheStore
    from tempest_geo.distance import EARTH_RADIUS_KM as EARTH_RADIUS_KM
    from tempest_geo.distance import haversine_km as haversine_km
    from tempest_geo.enums import TravelModeEnum as TravelModeEnum
    from tempest_geo.enums import TripRoleEnum as TripRoleEnum
    from tempest_geo.estimate import DEFAULT_CAR_SPEED_KMH as DEFAULT_CAR_SPEED_KMH
    from tempest_geo.estimate import DEFAULT_CIRCUITY_FACTOR as DEFAULT_CIRCUITY_FACTOR
    from tempest_geo.estimate import (
        DEFAULT_MODE_DURATION_FACTORS as DEFAULT_MODE_DURATION_FACTORS,
    )
    from tempest_geo.estimate import duration_factor as duration_factor
    from tempest_geo.estimate import estimate_route_through as estimate_route_through
    from tempest_geo.estimate import estimate_travel as estimate_travel
    from tempest_geo.geocoding import (
        DEFAULT_MAX_RETRY_AFTER_SECONDS as DEFAULT_MAX_RETRY_AFTER_SECONDS,
    )
    from tempest_geo.geocoding import (
        DEFAULT_NOMINATIM_BASE_URL as DEFAULT_NOMINATIM_BASE_URL,
    )
    from tempest_geo.geocoding import GeocodingBackend as GeocodingBackend
    from tempest_geo.geocoding import NominatimBackend as NominatimBackend
    from tempest_geo.geocoding import RetryingGeocoder as RetryingGeocoder
    from tempest_geo.geometry import bounding_box as bounding_box
    from tempest_geo.geometry import destination_point as destination_point
    from tempest_geo.geometry import initial_bearing as initial_bearing
    from tempest_geo.geometry import nearest as nearest
    from tempest_geo.geometry import path_length_km as path_length_km
    from tempest_geo.geometry import point_in_polygon as point_in_polygon
    from tempest_geo.geometry import polygon_area_km2 as polygon_area_km2
    from tempest_geo.geometry import within_radius as within_radius
    from tempest_geo.grid import cell_for as cell_for
    from tempest_geo.grid import generate_grid as generate_grid
    from tempest_geo.grid import neighbor_cells as neighbor_cells
    from tempest_geo.grid import round_to_grid as round_to_grid
    from tempest_geo.live import (
        DEFAULT_LIVE_POSITION_CLEARED_EVENT as DEFAULT_LIVE_POSITION_CLEARED_EVENT,
    )
    from tempest_geo.live import (
        DEFAULT_LIVE_POSITION_EVENT as DEFAULT_LIVE_POSITION_EVENT,
    )
    from tempest_geo.live import (
        DEFAULT_LIVE_POSITION_INTERVAL_SECONDS as DEFAULT_LIVE_POSITION_INTERVAL_SECONDS,  # noqa: E501
    )
    from tempest_geo.live import (
        DEFAULT_LIVE_POSITION_KEY_PREFIX as DEFAULT_LIVE_POSITION_KEY_PREFIX,
    )
    from tempest_geo.live import (
        DEFAULT_LIVE_POSITION_MIN_DISTANCE_M as DEFAULT_LIVE_POSITION_MIN_DISTANCE_M,
    )
    from tempest_geo.live import (
        DEFAULT_LIVE_POSITION_TTL_SECONDS as DEFAULT_LIVE_POSITION_TTL_SECONDS,
    )
    from tempest_geo.live import (
        LIVE_POSITION_MAX_CLOCK_SKEW as LIVE_POSITION_MAX_CLOCK_SKEW,
    )
    from tempest_geo.live import AudienceResolver as AudienceResolver
    from tempest_geo.live import EtaTargetsResolver as EtaTargetsResolver
    from tempest_geo.live import LiveEtaSchema as LiveEtaSchema
    from tempest_geo.live import LivePositionEventSchema as LivePositionEventSchema
    from tempest_geo.live import LivePositionSchema as LivePositionSchema
    from tempest_geo.live import LivePositionStore as LivePositionStore
    from tempest_geo.location import BR_CITY_MAX_LENGTH as BR_CITY_MAX_LENGTH
    from tempest_geo.location import BRCityCountSchema as BRCityCountSchema
    from tempest_geo.location import (
        BRLocationDistributionSchema as BRLocationDistributionSchema,
    )
    from tempest_geo.location import BRLocationSchema as BRLocationSchema
    from tempest_geo.location import BRStateCountSchema as BRStateCountSchema
    from tempest_geo.location import (
        UnknownMunicipalityError as UnknownMunicipalityError,
    )
    from tempest_geo.location import resolve_br_municipality as resolve_br_municipality
    from tempest_geo.map_matching import ROAD_MATCH_DEFAULTS as ROAD_MATCH_DEFAULTS
    from tempest_geo.map_matching import MatchedFix as MatchedFix
    from tempest_geo.map_matching import MatchedRoute as MatchedRoute
    from tempest_geo.map_matching import RoadMatchOptions as RoadMatchOptions
    from tempest_geo.map_matching import RoadMatchResult as RoadMatchResult
    from tempest_geo.map_matching import RoadTraversal as RoadTraversal
    from tempest_geo.map_matching import match_to_roads as match_to_roads
    from tempest_geo.match_quality import (
        MATCH_QUALITY_REFERENCE_BRAZIL_OSM as MATCH_QUALITY_REFERENCE_BRAZIL_OSM,
    )
    from tempest_geo.match_quality import (
        MATCH_QUALITY_REFERENCE_KUBICKA as MATCH_QUALITY_REFERENCE_KUBICKA,
    )
    from tempest_geo.match_quality import (
        MATCH_QUALITY_REFERENCES as MATCH_QUALITY_REFERENCES,
    )
    from tempest_geo.match_quality import (
        MatchQualityCellSchema as MatchQualityCellSchema,
    )
    from tempest_geo.match_quality import (
        MatchQualityIndicatorsSchema as MatchQualityIndicatorsSchema,
    )
    from tempest_geo.match_quality import MatchQualityOptions as MatchQualityOptions
    from tempest_geo.match_quality import (
        MatchQualityReferenceSchema as MatchQualityReferenceSchema,
    )
    from tempest_geo.match_quality import (
        MatchQualityReportSchema as MatchQualityReportSchema,
    )
    from tempest_geo.match_quality import (
        MatchQualitySnapshotSchema as MatchQualitySnapshotSchema,
    )
    from tempest_geo.match_quality import MatchQualityTracker as MatchQualityTracker
    from tempest_geo.match_quality import QualityHistogram as QualityHistogram
    from tempest_geo.match_quality import QualityTrackPoint as QualityTrackPoint
    from tempest_geo.municipalities import BR_CITY_NICKNAMES as BR_CITY_NICKNAMES
    from tempest_geo.municipalities import BRASILIA_IBGE_CODE as BRASILIA_IBGE_CODE
    from tempest_geo.municipalities import Municipality as Municipality
    from tempest_geo.municipalities import MunicipalityMatch as MunicipalityMatch
    from tempest_geo.municipalities import br_municipalities as br_municipalities
    from tempest_geo.municipalities import (
        find_municipalities_in_text as find_municipalities_in_text,
    )
    from tempest_geo.municipalities import (
        municipality_by_ibge_code as municipality_by_ibge_code,
    )
    from tempest_geo.municipalities import municipality_by_name as municipality_by_name
    from tempest_geo.municipalities import (
        search_municipalities as search_municipalities,
    )
    from tempest_geo.osm import OSM_DRIVABLE_HIGHWAYS as OSM_DRIVABLE_HIGHWAYS
    from tempest_geo.osm import (
        OSM_GEOJSON_COORDINATE_DIGITS as OSM_GEOJSON_COORDINATE_DIGITS,
    )
    from tempest_geo.osm import OSM_GRAPH_CACHE_SIZE as OSM_GRAPH_CACHE_SIZE
    from tempest_geo.osm import load_road_graph as load_road_graph
    from tempest_geo.osm import road_graph_from_geojson as road_graph_from_geojson
    from tempest_geo.osm import road_graph_from_osm_json as road_graph_from_osm_json
    from tempest_geo.osm import road_graph_from_overpass as road_graph_from_overpass
    from tempest_geo.places import (
        DEFAULT_OVERPASS_AMENITY_TYPES as DEFAULT_OVERPASS_AMENITY_TYPES,
    )
    from tempest_geo.places import (
        DEFAULT_OVERPASS_RETRY_STATUSES as DEFAULT_OVERPASS_RETRY_STATUSES,
    )
    from tempest_geo.places import DEFAULT_OVERPASS_URL as DEFAULT_OVERPASS_URL
    from tempest_geo.places import BoundingBoxPlacesBackend as BoundingBoxPlacesBackend
    from tempest_geo.places import OverpassPlacesBackend as OverpassPlacesBackend
    from tempest_geo.places import PlacesBackend as PlacesBackend
    from tempest_geo.places import PlaceSchema as PlaceSchema
    from tempest_geo.places import parse_overpass_places as parse_overpass_places
    from tempest_geo.polyline import decode_polyline as decode_polyline
    from tempest_geo.polyline import encode_polyline as encode_polyline
    from tempest_geo.publisher import EventPublisher as EventPublisher
    from tempest_geo.road_graph import ROAD_GRID_CELL_M as ROAD_GRID_CELL_M
    from tempest_geo.road_graph import RoadCandidate as RoadCandidate
    from tempest_geo.road_graph import RoadEdge as RoadEdge
    from tempest_geo.road_graph import RoadGraph as RoadGraph
    from tempest_geo.road_inference import (
        DEFAULT_DENSITY_BLOCK_CELLS as DEFAULT_DENSITY_BLOCK_CELLS,
    )
    from tempest_geo.road_inference import (
        DEFAULT_DENSITY_CELL_M as DEFAULT_DENSITY_CELL_M,
    )
    from tempest_geo.road_inference import (
        DEFAULT_DENSITY_EPOCH_SECONDS as DEFAULT_DENSITY_EPOCH_SECONDS,
    )
    from tempest_geo.road_inference import DEFAULT_OFF_ROAD_M as DEFAULT_OFF_ROAD_M
    from tempest_geo.road_inference import OffRoadDensity as OffRoadDensity
    from tempest_geo.road_inference import RoadCandidateSchema as RoadCandidateSchema
    from tempest_geo.road_inference import (
        infer_road_candidates as infer_road_candidates,
    )
    from tempest_geo.road_inference import (
        road_candidates_geojson as road_candidates_geojson,
    )
    from tempest_geo.routing import DEFAULT_MODE_PROFILES as DEFAULT_MODE_PROFILES
    from tempest_geo.routing import DEFAULT_OSRM_BASE_URL as DEFAULT_OSRM_BASE_URL
    from tempest_geo.routing import DEFAULT_OSRM_MAX_POINTS as DEFAULT_OSRM_MAX_POINTS
    from tempest_geo.routing import OSRMBackend as OSRMBackend
    from tempest_geo.routing import RoutingBackend as RoutingBackend
    from tempest_geo.schemas import (
        DEFAULT_GRID_DECIMAL_PLACES as DEFAULT_GRID_DECIMAL_PLACES,
    )
    from tempest_geo.schemas import BoundingBox as BoundingBox
    from tempest_geo.schemas import Coordinate as Coordinate
    from tempest_geo.schemas import DistanceMatrix as DistanceMatrix
    from tempest_geo.schemas import GeocodeAddress as GeocodeAddress
    from tempest_geo.schemas import GeocodeResult as GeocodeResult
    from tempest_geo.schemas import GridCellSchema as GridCellSchema
    from tempest_geo.schemas import RouteThroughResult as RouteThroughResult
    from tempest_geo.schemas import TravelEstimate as TravelEstimate
    from tempest_geo.traffic import DEFAULT_TRAFFIC_EVENT as DEFAULT_TRAFFIC_EVENT
    from tempest_geo.traffic import DEFAULT_TRAFFIC_PRIVACY as DEFAULT_TRAFFIC_PRIVACY
    from tempest_geo.traffic import (
        DEFAULT_TRAFFIC_SNAPSHOT_KEY as DEFAULT_TRAFFIC_SNAPSHOT_KEY,
    )
    from tempest_geo.traffic import (
        TRAFFIC_MIN_DEVICES_FLOOR as TRAFFIC_MIN_DEVICES_FLOOR,
    )
    from tempest_geo.traffic import (
        InMemoryTrafficSnapshotStore as InMemoryTrafficSnapshotStore,
    )
    from tempest_geo.traffic import (
        RedisTrafficSnapshotStore as RedisTrafficSnapshotStore,
    )
    from tempest_geo.traffic import TrafficAggregator as TrafficAggregator
    from tempest_geo.traffic import TrafficAudienceResolver as TrafficAudienceResolver
    from tempest_geo.traffic import (
        TrafficDimensionsResolver as TrafficDimensionsResolver,
    )
    from tempest_geo.traffic import TrafficEdgeSchema as TrafficEdgeSchema
    from tempest_geo.traffic import TrafficPrivacy as TrafficPrivacy
    from tempest_geo.traffic import TrafficSnapshotSchema as TrafficSnapshotSchema
    from tempest_geo.traffic import TrafficSnapshotStore as TrafficSnapshotStore
    from tempest_geo.trip_intent import CityMention as CityMention
    from tempest_geo.trip_intent import TripCityIndex as TripCityIndex
    from tempest_geo.trip_intent import TripIntent as TripIntent
    from tempest_geo.trip_intent import build_trip_city_index as build_trip_city_index
    from tempest_geo.trip_intent import parse_trip_intent as parse_trip_intent

__version__: str = "0.3.0"

_LAZY_ATTRIBUTES: dict[str, str] = {
    "AudienceResolver": "tempest_geo.live",
    "bounding_box": "tempest_geo.geometry",
    "BoundingBox": "tempest_geo.schemas",
    "BoundingBoxPlacesBackend": "tempest_geo.places",
    "BR_CITY_MAX_LENGTH": "tempest_geo.location",
    "BR_CITY_NICKNAMES": "tempest_geo.municipalities",
    "br_map_height": "tempest_geo.br_map",
    "br_map_legend": "tempest_geo.br_map",
    "BR_MAP_LEVELS": "tempest_geo.br_map",
    "BR_MAP_MAX_RADIUS": "tempest_geo.br_map",
    "BR_MAP_MIN_RADIUS": "tempest_geo.br_map",
    "BR_MAP_PADDING": "tempest_geo.br_map",
    "BR_MAP_WIDTH": "tempest_geo.br_map",
    "br_municipalities": "tempest_geo.municipalities",
    "br_state_outlines": "tempest_geo.br_map",
    "BRASILIA_IBGE_CODE": "tempest_geo.municipalities",
    "BRCityCountSchema": "tempest_geo.location",
    "BRLocationDistributionSchema": "tempest_geo.location",
    "BRLocationSchema": "tempest_geo.location",
    "BRMapLegendEntry": "tempest_geo.br_map",
    "BRMapPoint": "tempest_geo.br_map",
    "BRStateCountSchema": "tempest_geo.location",
    "build_trip_city_index": "tempest_geo.trip_intent",
    "CachedGeocodingBackend": "tempest_geo.cache",
    "cell_for": "tempest_geo.grid",
    "CEP_PATTERN": "tempest_geo.br",
    "cep_to_coordinate": "tempest_geo.br",
    "CityMention": "tempest_geo.trip_intent",
    "Coordinate": "tempest_geo.schemas",
    "decode_polyline": "tempest_geo.polyline",
    "DEFAULT_CAR_SPEED_KMH": "tempest_geo.estimate",
    "DEFAULT_CIRCUITY_FACTOR": "tempest_geo.estimate",
    "DEFAULT_DENSITY_BLOCK_CELLS": "tempest_geo.road_inference",
    "DEFAULT_DENSITY_CELL_M": "tempest_geo.road_inference",
    "DEFAULT_DENSITY_EPOCH_SECONDS": "tempest_geo.road_inference",
    "DEFAULT_GEOCODE_CACHE_KEY_PREFIX": "tempest_geo.cache",
    "DEFAULT_GEOCODE_CACHE_PRECISION": "tempest_geo.cache",
    "DEFAULT_GEOCODE_CACHE_TTL_SECONDS": "tempest_geo.cache",
    "DEFAULT_GRID_DECIMAL_PLACES": "tempest_geo.schemas",
    "DEFAULT_LIVE_POSITION_CLEARED_EVENT": "tempest_geo.live",
    "DEFAULT_LIVE_POSITION_EVENT": "tempest_geo.live",
    "DEFAULT_LIVE_POSITION_INTERVAL_SECONDS": "tempest_geo.live",
    "DEFAULT_LIVE_POSITION_KEY_PREFIX": "tempest_geo.live",
    "DEFAULT_LIVE_POSITION_MIN_DISTANCE_M": "tempest_geo.live",
    "DEFAULT_LIVE_POSITION_TTL_SECONDS": "tempest_geo.live",
    "DEFAULT_MAX_RETRY_AFTER_SECONDS": "tempest_geo.geocoding",
    "DEFAULT_MODE_DURATION_FACTORS": "tempest_geo.estimate",
    "DEFAULT_MODE_PROFILES": "tempest_geo.routing",
    "DEFAULT_NOMINATIM_BASE_URL": "tempest_geo.geocoding",
    "DEFAULT_OFF_ROAD_M": "tempest_geo.road_inference",
    "DEFAULT_OSRM_BASE_URL": "tempest_geo.routing",
    "DEFAULT_OSRM_MAX_POINTS": "tempest_geo.routing",
    "DEFAULT_OVERPASS_AMENITY_TYPES": "tempest_geo.places",
    "DEFAULT_OVERPASS_RETRY_STATUSES": "tempest_geo.places",
    "DEFAULT_OVERPASS_URL": "tempest_geo.places",
    "DEFAULT_TRAFFIC_EVENT": "tempest_geo.traffic",
    "DEFAULT_TRAFFIC_PRIVACY": "tempest_geo.traffic",
    "DEFAULT_TRAFFIC_SNAPSHOT_KEY": "tempest_geo.traffic",
    "destination_point": "tempest_geo.geometry",
    "DistanceMatrix": "tempest_geo.schemas",
    "duration_factor": "tempest_geo.estimate",
    "EARTH_RADIUS_KM": "tempest_geo.distance",
    "encode_polyline": "tempest_geo.polyline",
    "estimate_route_through": "tempest_geo.estimate",
    "estimate_travel": "tempest_geo.estimate",
    "EtaTargetsResolver": "tempest_geo.live",
    "EventPublisher": "tempest_geo.publisher",
    "extract_cep": "tempest_geo.br",
    "find_municipalities_in_text": "tempest_geo.municipalities",
    "generate_grid": "tempest_geo.grid",
    "GeocodeAddress": "tempest_geo.schemas",
    "GeocodeCacheStore": "tempest_geo.cache",
    "GeocodeResult": "tempest_geo.schemas",
    "GeocodingBackend": "tempest_geo.geocoding",
    "GridCellSchema": "tempest_geo.schemas",
    "haversine_km": "tempest_geo.distance",
    "infer_road_candidates": "tempest_geo.road_inference",
    "initial_bearing": "tempest_geo.geometry",
    "InMemoryGeocodeCacheStore": "tempest_geo.cache",
    "InMemoryTrafficSnapshotStore": "tempest_geo.traffic",
    "LIVE_POSITION_MAX_CLOCK_SKEW": "tempest_geo.live",
    "LiveEtaSchema": "tempest_geo.live",
    "LivePositionEventSchema": "tempest_geo.live",
    "LivePositionSchema": "tempest_geo.live",
    "LivePositionStore": "tempest_geo.live",
    "load_road_graph": "tempest_geo.osm",
    "MATCH_QUALITY_REFERENCE_BRAZIL_OSM": "tempest_geo.match_quality",
    "MATCH_QUALITY_REFERENCE_KUBICKA": "tempest_geo.match_quality",
    "MATCH_QUALITY_REFERENCES": "tempest_geo.match_quality",
    "match_to_roads": "tempest_geo.map_matching",
    "MatchedFix": "tempest_geo.map_matching",
    "MatchedRoute": "tempest_geo.map_matching",
    "MatchQualityCellSchema": "tempest_geo.match_quality",
    "MatchQualityIndicatorsSchema": "tempest_geo.match_quality",
    "MatchQualityOptions": "tempest_geo.match_quality",
    "MatchQualityReferenceSchema": "tempest_geo.match_quality",
    "MatchQualityReportSchema": "tempest_geo.match_quality",
    "MatchQualitySnapshotSchema": "tempest_geo.match_quality",
    "MatchQualityTracker": "tempest_geo.match_quality",
    "Municipality": "tempest_geo.municipalities",
    "municipality_by_ibge_code": "tempest_geo.municipalities",
    "municipality_by_name": "tempest_geo.municipalities",
    "MunicipalityMatch": "tempest_geo.municipalities",
    "nearest": "tempest_geo.geometry",
    "neighbor_cells": "tempest_geo.grid",
    "NominatimBackend": "tempest_geo.geocoding",
    "OffRoadDensity": "tempest_geo.road_inference",
    "OSM_DRIVABLE_HIGHWAYS": "tempest_geo.osm",
    "OSM_GEOJSON_COORDINATE_DIGITS": "tempest_geo.osm",
    "OSM_GRAPH_CACHE_SIZE": "tempest_geo.osm",
    "OSRMBackend": "tempest_geo.routing",
    "OverpassPlacesBackend": "tempest_geo.places",
    "parse_overpass_places": "tempest_geo.places",
    "parse_trip_intent": "tempest_geo.trip_intent",
    "path_length_km": "tempest_geo.geometry",
    "PlacesBackend": "tempest_geo.places",
    "PlaceSchema": "tempest_geo.places",
    "point_in_polygon": "tempest_geo.geometry",
    "polygon_area_km2": "tempest_geo.geometry",
    "project_br": "tempest_geo.br_map",
    "QualityHistogram": "tempest_geo.match_quality",
    "QualityTrackPoint": "tempest_geo.match_quality",
    "RedisGeocodeCacheStore": "tempest_geo.cache",
    "RedisTrafficSnapshotStore": "tempest_geo.traffic",
    "render_br_map_svg": "tempest_geo.br_map",
    "resolve_br_coordinate": "tempest_geo.br",
    "resolve_br_municipality": "tempest_geo.location",
    "road_candidates_geojson": "tempest_geo.road_inference",
    "road_graph_from_geojson": "tempest_geo.osm",
    "road_graph_from_osm_json": "tempest_geo.osm",
    "road_graph_from_overpass": "tempest_geo.osm",
    "ROAD_GRID_CELL_M": "tempest_geo.road_graph",
    "ROAD_MATCH_DEFAULTS": "tempest_geo.map_matching",
    "RetryingGeocoder": "tempest_geo.geocoding",
    "RoadCandidate": "tempest_geo.road_graph",
    "RoadCandidateSchema": "tempest_geo.road_inference",
    "RoadEdge": "tempest_geo.road_graph",
    "RoadGraph": "tempest_geo.road_graph",
    "RoadMatchOptions": "tempest_geo.map_matching",
    "RoadMatchResult": "tempest_geo.map_matching",
    "RoadTraversal": "tempest_geo.map_matching",
    "round_to_grid": "tempest_geo.grid",
    "RouteThroughResult": "tempest_geo.schemas",
    "RoutingBackend": "tempest_geo.routing",
    "search_municipalities": "tempest_geo.municipalities",
    "TRAFFIC_MIN_DEVICES_FLOOR": "tempest_geo.traffic",
    "TrafficAggregator": "tempest_geo.traffic",
    "TrafficAudienceResolver": "tempest_geo.traffic",
    "TrafficDimensionsResolver": "tempest_geo.traffic",
    "TrafficEdgeSchema": "tempest_geo.traffic",
    "TrafficPrivacy": "tempest_geo.traffic",
    "TrafficSnapshotSchema": "tempest_geo.traffic",
    "TrafficSnapshotStore": "tempest_geo.traffic",
    "TravelEstimate": "tempest_geo.schemas",
    "TravelModeEnum": "tempest_geo.enums",
    "TripCityIndex": "tempest_geo.trip_intent",
    "TripIntent": "tempest_geo.trip_intent",
    "TripRoleEnum": "tempest_geo.enums",
    "uf_at": "tempest_geo.br_map",
    "uf_centroid": "tempest_geo.br",
    "UF_CENTROIDS": "tempest_geo.br",
    "UnknownMunicipalityError": "tempest_geo.location",
    "within_radius": "tempest_geo.geometry",
}
"""Exported name -> the module that defines it."""


def __getattr__(name: str) -> object:
    """Load ``name`` from the submodule that defines it, on first access.

    Args:
        name (str): The attribute being looked up.

    Returns:
        object: The exported object, or the submodule ``name`` names.

    Raises:
        AttributeError: When ``name`` is neither exported nor a submodule.
    """
    return load_lazy_attribute(__name__, name, _LAZY_ATTRIBUTES, globals())


def __dir__() -> list[str]:
    """List the exported names, for ``dir()`` and completion.

    Returns:
        list[str]: ``__all__``, sorted.
    """
    return sorted(__all__)


__all__: list[str] = [
    "BRASILIA_IBGE_CODE",
    "BR_CITY_MAX_LENGTH",
    "BR_CITY_NICKNAMES",
    "BR_MAP_LEVELS",
    "BR_MAP_MAX_RADIUS",
    "BR_MAP_MIN_RADIUS",
    "BR_MAP_PADDING",
    "BR_MAP_WIDTH",
    "CEP_PATTERN",
    "DEFAULT_CAR_SPEED_KMH",
    "DEFAULT_CIRCUITY_FACTOR",
    "DEFAULT_DENSITY_BLOCK_CELLS",
    "DEFAULT_DENSITY_CELL_M",
    "DEFAULT_DENSITY_EPOCH_SECONDS",
    "DEFAULT_GEOCODE_CACHE_KEY_PREFIX",
    "DEFAULT_GEOCODE_CACHE_PRECISION",
    "DEFAULT_GEOCODE_CACHE_TTL_SECONDS",
    "DEFAULT_GRID_DECIMAL_PLACES",
    "DEFAULT_LIVE_POSITION_CLEARED_EVENT",
    "DEFAULT_LIVE_POSITION_EVENT",
    "DEFAULT_LIVE_POSITION_INTERVAL_SECONDS",
    "DEFAULT_LIVE_POSITION_KEY_PREFIX",
    "DEFAULT_LIVE_POSITION_MIN_DISTANCE_M",
    "DEFAULT_LIVE_POSITION_TTL_SECONDS",
    "DEFAULT_MAX_RETRY_AFTER_SECONDS",
    "DEFAULT_MODE_DURATION_FACTORS",
    "DEFAULT_MODE_PROFILES",
    "DEFAULT_NOMINATIM_BASE_URL",
    "DEFAULT_OFF_ROAD_M",
    "DEFAULT_OSRM_BASE_URL",
    "DEFAULT_OSRM_MAX_POINTS",
    "DEFAULT_OVERPASS_AMENITY_TYPES",
    "DEFAULT_OVERPASS_RETRY_STATUSES",
    "DEFAULT_OVERPASS_URL",
    "DEFAULT_TRAFFIC_EVENT",
    "DEFAULT_TRAFFIC_PRIVACY",
    "DEFAULT_TRAFFIC_SNAPSHOT_KEY",
    "EARTH_RADIUS_KM",
    "LIVE_POSITION_MAX_CLOCK_SKEW",
    "MATCH_QUALITY_REFERENCES",
    "MATCH_QUALITY_REFERENCE_BRAZIL_OSM",
    "MATCH_QUALITY_REFERENCE_KUBICKA",
    "OSM_DRIVABLE_HIGHWAYS",
    "OSM_GEOJSON_COORDINATE_DIGITS",
    "OSM_GRAPH_CACHE_SIZE",
    "ROAD_GRID_CELL_M",
    "ROAD_MATCH_DEFAULTS",
    "TRAFFIC_MIN_DEVICES_FLOOR",
    "UF_CENTROIDS",
    "AudienceResolver",
    "BRCityCountSchema",
    "BRLocationDistributionSchema",
    "BRLocationSchema",
    "BRMapLegendEntry",
    "BRMapPoint",
    "BRStateCountSchema",
    "BoundingBox",
    "BoundingBoxPlacesBackend",
    "CachedGeocodingBackend",
    "CityMention",
    "Coordinate",
    "DistanceMatrix",
    "EtaTargetsResolver",
    "EventPublisher",
    "GeocodeAddress",
    "GeocodeCacheStore",
    "GeocodeResult",
    "GeocodingBackend",
    "GridCellSchema",
    "InMemoryGeocodeCacheStore",
    "InMemoryTrafficSnapshotStore",
    "LiveEtaSchema",
    "LivePositionEventSchema",
    "LivePositionSchema",
    "LivePositionStore",
    "MatchQualityCellSchema",
    "MatchQualityIndicatorsSchema",
    "MatchQualityOptions",
    "MatchQualityReferenceSchema",
    "MatchQualityReportSchema",
    "MatchQualitySnapshotSchema",
    "MatchQualityTracker",
    "MatchedFix",
    "MatchedRoute",
    "Municipality",
    "MunicipalityMatch",
    "NominatimBackend",
    "OSRMBackend",
    "OffRoadDensity",
    "OverpassPlacesBackend",
    "PlaceSchema",
    "PlacesBackend",
    "QualityHistogram",
    "QualityTrackPoint",
    "RedisGeocodeCacheStore",
    "RedisTrafficSnapshotStore",
    "RetryingGeocoder",
    "RoadCandidate",
    "RoadCandidateSchema",
    "RoadEdge",
    "RoadGraph",
    "RoadMatchOptions",
    "RoadMatchResult",
    "RoadTraversal",
    "RouteThroughResult",
    "RoutingBackend",
    "TrafficAggregator",
    "TrafficAudienceResolver",
    "TrafficDimensionsResolver",
    "TrafficEdgeSchema",
    "TrafficPrivacy",
    "TrafficSnapshotSchema",
    "TrafficSnapshotStore",
    "TravelEstimate",
    "TravelModeEnum",
    "TripCityIndex",
    "TripIntent",
    "TripRoleEnum",
    "UnknownMunicipalityError",
    "__version__",
    "bounding_box",
    "br_map_height",
    "br_map_legend",
    "br_municipalities",
    "br_state_outlines",
    "build_trip_city_index",
    "cell_for",
    "cep_to_coordinate",
    "decode_polyline",
    "destination_point",
    "duration_factor",
    "encode_polyline",
    "estimate_route_through",
    "estimate_travel",
    "extract_cep",
    "find_municipalities_in_text",
    "generate_grid",
    "haversine_km",
    "infer_road_candidates",
    "initial_bearing",
    "load_road_graph",
    "match_to_roads",
    "municipality_by_ibge_code",
    "municipality_by_name",
    "nearest",
    "neighbor_cells",
    "parse_overpass_places",
    "parse_trip_intent",
    "path_length_km",
    "point_in_polygon",
    "polygon_area_km2",
    "project_br",
    "render_br_map_svg",
    "resolve_br_coordinate",
    "resolve_br_municipality",
    "road_candidates_geojson",
    "road_graph_from_geojson",
    "road_graph_from_osm_json",
    "road_graph_from_overpass",
    "round_to_grid",
    "search_municipalities",
    "uf_at",
    "uf_centroid",
    "within_radius",
]
