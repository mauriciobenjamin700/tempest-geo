"""The one method the live and traffic modules need from a broker.

:class:`~tempest_geo.live.LivePositionStore` and
:class:`~tempest_geo.traffic.TrafficAggregator` only ever *publish*: one
JSON object, to one channel, under an event name. They never subscribe,
stream or own a connection. So instead of importing a server-sent-events
broker (which lives with the web framework), they take anything with that
one method.

``tempest-fastapi-sdk``'s ``SSEBroker`` satisfies :class:`EventPublisher`
as it is. In a Django project or a script, a class with an ``async def
publish(self, channel, data, *, event=None)`` that writes to Channels, to
Redis pub/sub or to a list in a test is enough.
"""

from __future__ import annotations

from collections.abc import Awaitable, Mapping
from typing import Protocol


class EventPublisher(Protocol):
    """Delivers one JSON object to one channel, under an event name.

    The two required parameters are positional-only, so an implementation
    may name them as it likes (the SDK's ``SSEBroker`` and a Redis client
    do not agree on names), and the method may be an ``async def``: a
    coroutine is an :class:`~collections.abc.Awaitable`.
    """

    def publish(
        self,
        channel: str,
        data: Mapping[str, object],
        /,
        *,
        event: str | None = None,
    ) -> Awaitable[None]:
        """Publish ``data`` to every subscriber of ``channel``.

        Args:
            channel (str): Target channel (usually a user id).
            data (Mapping[str, object]): The JSON object to deliver.
            event (str | None): The event name the subscriber listens for.

        Returns:
            Awaitable[None]: Resolves once the event is handed over.
        """
        ...


__all__: list[str] = ["EventPublisher"]
