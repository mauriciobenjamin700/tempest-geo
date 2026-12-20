"""``EventPublisher`` accepts the broker ``tempest-fastapi-sdk`` passes.

The SDK is not a dependency of this package, so the broker's ``publish`` is
written here with the exact signature ``tempest_fastapi_sdk.sse.SSEBroker``
has in 1.3.4 (``sse/broker.py``) and its ``SSEData`` alias
(``sse/event_stream.py``). mypy proves it satisfies the protocol, and proves
that a publisher missing ``event=`` does not. The SDK's own suite checks
the real class (``broker: EventPublisher = SSEBroker()``) when it
re-exports this package.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT: Path = Path(__file__).resolve().parents[2]

SDK_BROKER: str = """
from collections.abc import Mapping, Sequence
from typing import Any, TypeAlias

from redis.asyncio import Redis

from tempest_geo import EventPublisher, LivePositionStore, TrafficAggregator
from tempest_geo.road_graph import RoadGraph

SSEData: TypeAlias = (
    str | bytes | Mapping[str, Any] | Sequence[Any] | int | float | bool | None
)


class SSEBroker:
    async def publish(
        self,
        channel: str,
        data: SSEData = "",
        *,
        event: str | None = None,
        id: str | None = None,
        retry: int | None = None,
    ) -> None:
        return None


async def audience(channel_id: str) -> list[str]:
    return [channel_id]


async def everyone() -> list[str]:
    return []


broker: EventPublisher = SSEBroker()
store = LivePositionStore(Redis(), broker=SSEBroker(), audience=audience)
aggregator = TrafficAggregator(
    RoadGraph.from_dict({"nodes": [], "edges": []}),
    broker=SSEBroker(),
    audience=everyone,
)
"""
"""A consumer module passing the SDK's broker shape where the package wants one."""

WRONG_BROKER: str = """
from collections.abc import Mapping

from tempest_geo import EventPublisher


class NoEventName:
    async def publish(self, channel: str, data: Mapping[str, object]) -> None:
        return None


broker: EventPublisher = NoEventName()
"""
"""A publisher without ``event=``: the protocol must refuse it."""


def mypy(source: str) -> subprocess.CompletedProcess[str]:
    """Type-check ``source`` under the repository's mypy configuration.

    Args:
        source (str): The module to check.

    Returns:
        subprocess.CompletedProcess[str]: The finished mypy run.
    """
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "consumer.py"
        path.write_text(source, encoding="utf-8")
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "mypy",
                "--config-file",
                str(ROOT / "pyproject.toml"),
                "--cache-dir",
                str(Path(tmp) / "cache"),
                "--no-error-summary",
                str(path),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )


def test_the_sdk_broker_shape_satisfies_the_protocol() -> None:
    """``SSEBroker.publish`` as the SDK writes it type-checks as a publisher."""
    result = mypy(SDK_BROKER)
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_publisher_without_event_is_refused() -> None:
    """The check is not vacuous: a ``publish`` without ``event=`` fails."""
    result = mypy(WRONG_BROKER)
    assert result.returncode != 0
    assert "EventPublisher" in result.stdout
