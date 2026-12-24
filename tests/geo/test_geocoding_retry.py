"""``RetryingGeocoder``: what earns another attempt, and how long it waits.

The backend under the retry is the real ``NominatimBackend`` over a mocked
httpx transport, because it wraps every failure in ``RuntimeError``: a retry
that only looked at the exception it catches would never see the httpx error.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest
from tempest_common.http import RetryPolicy

from tempest_geo import (
    CachedGeocodingBackend,
    Coordinate,
    GeocodeResult,
    GeocodingBackend,
    InMemoryGeocodeCacheStore,
    NominatimBackend,
    RetryingGeocoder,
)
from tests._fakes.geo import FakeGeocodingBackend

Step = httpx.Response | type[httpx.TransportError]

FAST: RetryPolicy = RetryPolicy(max_attempts=3, backoff_initial_seconds=0.0)
POINT: Coordinate = Coordinate(latitude=-5.0892, longitude=-42.8018)
PLACE: dict[str, str] = {"lat": "-5.0892", "lon": "-42.8018", "display_name": "Centro"}


class Server:
    """A Nominatim that plays a script of answers, one per request.

    Attributes:
        requests (list[httpx.Request]): Everything it received.
    """

    def __init__(self, *steps: Step) -> None:
        """Queue the answers.

        Args:
            *steps (Step): A response to return or a transport error to raise.
        """
        self._steps: list[Step] = list(steps)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """Answer one request with the next step."""
        self.requests.append(request)
        step = self._steps.pop(0)
        if isinstance(step, httpx.Response):
            return step
        raise step("scripted failure", request=request)

    def backend(self) -> NominatimBackend:
        """Return a backend that talks to this server."""
        client = httpx.AsyncClient(transport=httpx.MockTransport(self))
        return NominatimBackend(http_client=client, user_agent="tests/1.0")


def found() -> httpx.Response:
    """Return a successful ``/search`` answer."""
    return httpx.Response(200, json=[PLACE])


@pytest.fixture
def slept(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record every wait instead of waiting."""
    waits: list[float] = []

    async def sleep(seconds: float) -> None:
        waits.append(seconds)

    monkeypatch.setattr("tempest_geo.geocoding.asyncio.sleep", sleep)
    return waits


class TestWhatIsRetried:
    def test_is_geocoding_backend(self) -> None:
        """It goes anywhere a backend goes."""
        assert isinstance(RetryingGeocoder(FakeGeocodingBackend()), GeocodingBackend)

    @pytest.mark.parametrize(
        "error",
        [
            httpx.ConnectError,
            httpx.ConnectTimeout,
            httpx.ReadError,
            httpx.ReadTimeout,
            httpx.RemoteProtocolError,
        ],
    )
    async def test_a_transport_error(self, error: type[httpx.TransportError]) -> None:
        """The second attempt answers, in both directions."""
        server = Server(error, found(), error, httpx.Response(200, json=PLACE))
        geocoder = RetryingGeocoder(server.backend(), policy=FAST)
        result = await geocoder.geocode("Teresina")
        assert result is not None and result.display_name == "Centro"
        reversed_ = await geocoder.reverse(POINT)
        assert reversed_ is not None and reversed_.display_name == "Centro"
        assert [request.url.path for request in server.requests] == [
            "/search",
            "/search",
            "/reverse",
            "/reverse",
        ]

    @pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
    async def test_a_transient_status(self, status: int) -> None:
        """The policy's statuses are retried."""
        server = Server(httpx.Response(status), found())
        geocoder = RetryingGeocoder(server.backend(), policy=FAST)
        assert await geocoder.geocode("Teresina") is not None
        assert len(server.requests) == 2

    @pytest.mark.parametrize("status", [400, 401, 403, 404])
    async def test_another_client_error_fails_at_once(self, status: int) -> None:
        """Asking again with the same query gets the same refusal."""
        server = Server(httpx.Response(status), found())
        geocoder = RetryingGeocoder(server.backend(), policy=FAST)
        with pytest.raises(RuntimeError, match=str(status)):
            await geocoder.geocode("Teresina")
        assert len(server.requests) == 1

    async def test_not_found_is_an_answer(self) -> None:
        """``None`` costs one request, not three."""
        server = Server(httpx.Response(200, json=[]), httpx.Response(200, json={}))
        geocoder = RetryingGeocoder(server.backend(), policy=FAST)
        assert await geocoder.geocode("nowhere") is None
        assert await geocoder.reverse(POINT) is None
        assert len(server.requests) == 2

    async def test_a_body_that_does_not_parse_fails_at_once(self) -> None:
        """A broken payload is not a transport failure."""
        server = Server(httpx.Response(200, text="<html>"), found())
        geocoder = RetryingGeocoder(server.backend(), policy=FAST)
        with pytest.raises(RuntimeError):
            await geocoder.geocode("Teresina")
        assert len(server.requests) == 1

    async def test_a_backend_that_raises_httpx_errors_directly(self) -> None:
        """The error counts with or without a wrapper around it."""
        fake = FakeGeocodingBackend()
        fake.fail_next(httpx.ConnectError("down"))
        await RetryingGeocoder(fake, policy=FAST).geocode("Teresina")
        assert fake.calls == ["geocode", "geocode"]

    async def test_a_programming_error_fails_at_once(self) -> None:
        """A ``TypeError`` retried three times is the same bug, later."""
        fake = FakeGeocodingBackend()
        fake.fail_next(TypeError("bug"))
        with pytest.raises(TypeError, match="bug"):
            await RetryingGeocoder(fake, policy=FAST).geocode("Teresina")
        assert fake.calls == ["geocode"]

    async def test_cancellation_is_honored(self) -> None:
        """A cancelled task is not brought back by the retry."""
        fake = FakeGeocodingBackend()
        fake.fail_next(asyncio.CancelledError())
        with pytest.raises(asyncio.CancelledError):
            await RetryingGeocoder(fake, policy=FAST).geocode("Teresina")
        assert fake.calls == ["geocode"]


class TestThePolicy:
    async def test_the_last_failure_propagates(self) -> None:
        """Callers keep the backend's own error after the budget."""
        server = Server(*[httpx.Response(503) for _ in range(3)])
        geocoder = RetryingGeocoder(server.backend(), policy=FAST)
        with pytest.raises(RuntimeError, match="Nominatim geocode failed") as caught:
            await geocoder.geocode("Teresina")
        assert isinstance(caught.value.__cause__, httpx.HTTPStatusError)
        assert len(server.requests) == 3

    async def test_the_default_policy_makes_three_attempts(
        self, slept: list[float]
    ) -> None:
        """No ``policy`` means ``RetryPolicy()``: 0.5 s, then 1 s."""
        server = Server(*[httpx.Response(503) for _ in range(3)])
        with pytest.raises(RuntimeError):
            await RetryingGeocoder(server.backend()).geocode("Teresina")
        assert len(server.requests) == 3
        assert slept == [0.5, 1.0]

    async def test_read_timeout_follows_the_policy(self) -> None:
        """``retry_on_read_timeout=False`` keeps the request single."""
        server = Server(httpx.ReadTimeout, found())
        policy = RetryPolicy(retry_on_read_timeout=False, backoff_initial_seconds=0.0)
        with pytest.raises(RuntimeError):
            await RetryingGeocoder(server.backend(), policy=policy).geocode("x")
        assert len(server.requests) == 1

    def test_zero_attempts_is_refused(self) -> None:
        """It would never call the backend."""
        with pytest.raises(ValueError, match="max_attempts"):
            RetryingGeocoder(FakeGeocodingBackend(), policy=RetryPolicy(max_attempts=0))

    def test_a_negative_retry_after_cap_is_refused(self) -> None:
        """A wait cannot be negative."""
        with pytest.raises(ValueError, match="max_retry_after_seconds"):
            RetryingGeocoder(FakeGeocodingBackend(), max_retry_after_seconds=-1.0)


class TestRetryAfter:
    async def test_seconds(self, slept: list[float]) -> None:
        """The server's number wins over a shorter backoff."""
        server = Server(httpx.Response(429, headers={"Retry-After": "7"}), found())
        await RetryingGeocoder(server.backend(), policy=FAST).geocode("Teresina")
        assert slept == [7.0]

    async def test_http_date(self, slept: list[float]) -> None:
        """The date form of the header works too."""
        when = format_datetime(datetime.now(UTC) + timedelta(seconds=30), usegmt=True)
        server = Server(httpx.Response(503, headers={"Retry-After": when}), found())
        await RetryingGeocoder(server.backend(), policy=FAST).geocode("Teresina")
        assert len(slept) == 1 and 25.0 < slept[0] <= 30.0

    async def test_never_shorter_than_the_backoff(self, slept: list[float]) -> None:
        """``Retry-After: 0`` does not turn the retry into a hot loop."""
        server = Server(httpx.Response(429, headers={"Retry-After": "0"}), found())
        policy = RetryPolicy(backoff_initial_seconds=2.0)
        await RetryingGeocoder(server.backend(), policy=policy).geocode("Teresina")
        assert slept == [2.0]

    @pytest.mark.parametrize("value", ["soon", "", "-5", "nan", "inf", "1e400"])
    async def test_an_unreadable_value_uses_the_backoff(
        self, value: str, slept: list[float]
    ) -> None:
        """A bad header is not a reason to stop, nor to wait forever."""
        server = Server(httpx.Response(429, headers={"Retry-After": value}), found())
        policy = RetryPolicy(backoff_initial_seconds=2.0)
        await RetryingGeocoder(server.backend(), policy=policy).geocode("Teresina")
        assert slept == [2.0]

    async def test_longer_than_the_cap_gives_up(self, slept: list[float]) -> None:
        """Asking earlier would disobey the server; waiting would hang."""
        server = Server(httpx.Response(429, headers={"Retry-After": "3600"}), found())
        with pytest.raises(RuntimeError, match="429"):
            await RetryingGeocoder(server.backend(), policy=FAST).geocode("Teresina")
        assert slept == []
        assert len(server.requests) == 1

    async def test_the_cap_is_configurable(self, slept: list[float]) -> None:
        """A background job can afford the long wait."""
        server = Server(httpx.Response(429, headers={"Retry-After": "3600"}), found())
        geocoder = RetryingGeocoder(
            server.backend(), policy=FAST, max_retry_after_seconds=7200.0
        )
        assert await geocoder.geocode("Teresina") is not None
        assert slept == [3600.0]


class TestLogs:
    async def test_the_retry_is_logged_without_the_address(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """An address is personal data, and httpx puts it in the message."""
        server = Server(httpx.Response(503), httpx.ConnectError, found())
        with caplog.at_level(logging.WARNING, logger="tempest_geo.geocoding"):
            await RetryingGeocoder(server.backend(), policy=FAST).geocode("Rua Secreta")
        messages = [record.getMessage() for record in caplog.records]
        assert len(messages) == 2
        assert "HTTP 503" in messages[0] and "ConnectError" in messages[1]
        assert "Secreta" not in "".join(messages)


async def test_composes_with_the_cache() -> None:
    """The cache outside, the retry inside: the retried answer is cached."""
    server = Server(httpx.Response(503), httpx.Response(200, json=PLACE))
    cached = CachedGeocodingBackend(
        backend=RetryingGeocoder(server.backend(), policy=FAST),
        store=InMemoryGeocodeCacheStore(),
    )
    first: GeocodeResult | None = await cached.reverse(POINT)
    assert first is not None
    assert await cached.reverse(POINT) == first
    assert len(server.requests) == 2
