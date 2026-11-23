"""
MCP Events Extension for nLDT Toolbox.

Implements the MCP Events extension (SEP-3415) for real-time event-driven
workflows across PoCs: an event bus (memory / Redis), a typed event
registry, HTTP routes on the MCP servers, and signed webhook delivery.

Reference: https://modelcontextprotocol.io/extensions/events/overview
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import uuid as _uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Set

# httpx wordt lazy geïmporteerd (in deliver_webhook): de bussen en handlers
# zijn stdlib-only, zodat de demo's zonder extra dependencies draaien.

logger = logging.getLogger(__name__)

# --------------------------------------------------------------- secrets

DEFAULT_WEBHOOK_SECRET = "default-secret-change-me"  # gelijk aan poc webhook


def get_webhook_secret() -> str:
    """Webhook HMAC-secret: NLDT_WEBHOOK_SECRET, met een vast dev-default.

    Hetzelfde default als ``poc-rijnland-gwt/webhook.py`` zodat zender en
    ontvanger in dev standaard op elkaar uitkomen.
    """
    return os.environ.get("NLDT_WEBHOOK_SECRET") or DEFAULT_WEBHOOK_SECRET


def create_webhook_signature(payload: bytes, secret: str | None = None) -> str:
    """HMAC-SHA256 signature voor een webhook-payload (``sha256=<hex>``)."""
    if secret is None:
        secret = get_webhook_secret()
    digest = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_webhook_signature(
    payload: bytes, signature: str, secret: str | None = None
) -> bool:
    """Controleer een webhook-signature (timing-safe)."""
    expected = create_webhook_signature(payload, secret)
    return hmac.compare_digest(expected, signature)


# --------------------------------------------------------------- model

class EventDeliveryMode(str, Enum):
    POLL = "poll"
    STREAM = "stream"   # gedeclareerd, nog niet geïmplementeerd in deze poc
    WEBHOOK = "webhook"


@dataclass
class EventType:
    """MCP Event Type definition."""
    name: str
    description: str = ""
    input_schema: dict = field(default_factory=dict)
    payload_schema: dict = field(default_factory=dict)
    delivery_modes: list[EventDeliveryMode] = field(
        default_factory=lambda: [EventDeliveryMode.POLL]
    )


@dataclass
class EventOccurrence:
    """A single event occurrence as delivered to clients."""
    event_id: str
    name: str
    timestamp: datetime
    data: dict
    cursor: str

    def to_dict(self) -> dict:
        return {
            "eventId": self.event_id,
            "name": self.name,
            "timestamp": self.timestamp.isoformat(),
            "data": self.data,
            "cursor": self.cursor,
        }


@dataclass
class Subscription:
    """Client subscription to an event type."""
    subscription_id: str
    client_id: str
    event_type: str
    arguments: dict
    cursor: str | None
    callback_url: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    delivery_mode: EventDeliveryMode = EventDeliveryMode.POLL


# --------------------------------------------------------------- bus

class EventBus(ABC):
    """Abstract base class for event bus implementations."""

    @abstractmethod
    async def publish(
        self, event_type: str, data: dict, cursor: str | None = None
    ) -> EventOccurrence:
        """Publish an event to the bus."""
        ...

    @abstractmethod
    async def subscribe(
        self,
        event_type: str,
        arguments: dict,
        cursor: str | None,
        callback_url: str | None,
        client_id: str,
        delivery_mode: EventDeliveryMode,
    ) -> Subscription:
        """Create a new subscription."""
        ...

    @abstractmethod
    async def unsubscribe(self, subscription_id: str) -> bool:
        """Remove a subscription."""
        ...

    @abstractmethod
    async def poll(
        self, event_type: str, cursor: str | None, limit: int = 100
    ) -> tuple[list[EventOccurrence], str | None]:
        """Poll for new events after ``cursor`` (None = vanaf het begin)."""
        ...

    @abstractmethod
    async def list_subscriptions(self, event_type: str) -> list[Subscription]:
        """List active subscriptions for an event type."""
        ...


async def _deliver_webhook_subscriptions(subs: list[Subscription],
                                         occurrence: EventOccurrence) -> None:
    """Bezorg een event bij de gegeven (snapshot van) WEBHOOK-subscriptions."""
    for sub in subs:
        delivered = await deliver_webhook(sub.callback_url, occurrence)
        if not delivered:
            logger.warning("webhook-bezorging mislukt voor %s → %s",
                           occurrence.name, sub.callback_url)


class MemoryEventBus(EventBus):
    """In-memory event bus voor development/testing (één proces)."""

    def __init__(self):
        self._event_streams: dict[str, list[EventOccurrence]] = {}
        self._subscriptions: dict[str, Subscription] = {}
        self._delivery_tasks: Set[asyncio.Task] = set()
        self._lock = asyncio.Lock()

    async def publish(
        self, event_type: str, data: dict, cursor: str | None = None
    ) -> EventOccurrence:
        async with self._lock:
            event_id = str(_uuid.uuid4())
            timestamp = datetime.now(timezone.utc)
            actual_cursor = cursor or f"{event_type}:{len(self._event_streams.get(event_type, []))}"

            occurrence = EventOccurrence(
                event_id=event_id,
                name=event_type,
                timestamp=timestamp,
                data=data,
                cursor=actual_cursor,
            )

            if event_type not in self._event_streams:
                self._event_streams[event_type] = []

            self._event_streams[event_type].append(occurrence)

            # Snapshot op publicatiemoment: bezorging gebeurt met de
            # subscriptions zoals ze waren toen het event werd gepubliceerd.
            webhook_subs = [
                s for s in self._subscriptions.values()
                if s.event_type == event_type
                and s.delivery_mode is EventDeliveryMode.WEBHOOK
                and s.callback_url
            ]

        # Buiten de lock: webhook-bezorging mag publishing niet blokkeren
        task = asyncio.create_task(_deliver_webhook_subscriptions(webhook_subs, occurrence))
        self._delivery_tasks.add(task)
        task.add_done_callback(self._delivery_tasks.discard)
        return occurrence

    async def subscribe(
        self,
        event_type: str,
        arguments: dict,
        cursor: str | None,
        callback_url: str | None,
        client_id: str,
        delivery_mode: EventDeliveryMode,
    ) -> Subscription:
        async with self._lock:
            subscription_id = str(_uuid.uuid4())
            subscription = Subscription(
                subscription_id=subscription_id,
                client_id=client_id,
                event_type=event_type,
                arguments=arguments,
                cursor=cursor,
                callback_url=callback_url,
                delivery_mode=delivery_mode,
            )
            self._subscriptions[subscription_id] = subscription
            return subscription

    async def unsubscribe(self, subscription_id: str) -> bool:
        async with self._lock:
            return self._subscriptions.pop(subscription_id, None) is not None

    async def poll(
        self, event_type: str, cursor: str | None, limit: int = 100
    ) -> tuple[list[EventOccurrence], str | None]:
        async with self._lock:
            events = self._event_streams.get(event_type, [])

            if cursor is not None:
                cursors = [e.cursor for e in events]
                if cursor not in cursors:
                    raise ValueError(
                        f"onbekende cursor {cursor!r} voor {event_type}; "
                        "herstart met cursor=None voor volledige herlevering"
                    )
                events = events[cursors.index(cursor) + 1:]

            result = events[:limit]
            next_cursor = result[-1].cursor if result else cursor
            return result, next_cursor

    async def list_subscriptions(self, event_type: str) -> list[Subscription]:
        async with self._lock:
            return [
                sub for sub in self._subscriptions.values()
                if sub.event_type == event_type
            ]


class RedisEventBus(EventBus):
    """Redis-streams event bus (gedeeld tussen processen).

    Cursors zijn Redis stream-ids (``<ms>-<seq>``); poll is niet-blokkerend
    en hervat exclusief ná de gegeven cursor.
    """

    def __init__(self, redis_url: str = "redis://localhost:6379/0", *,
                 client: Any | None = None):
        if client is None:
            import redis.asyncio as redis
            client = redis.from_url(redis_url)
        self._redis = client
        self._subscription_prefix = "mcp:sub:"
        self._stream_prefix = "mcp:stream:"
        self._delivery_tasks: Set[asyncio.Task] = set()

    async def publish(
        self, event_type: str, data: dict, cursor: str | None = None
    ) -> EventOccurrence:
        event_id = str(_uuid.uuid4())
        timestamp = datetime.now(timezone.utc)

        stream_key = f"{self._stream_prefix}{event_type}"
        message_id = await self._redis.xadd(
            stream_key,
            {
                "eventId": event_id,
                "name": event_type,
                "timestamp": timestamp.isoformat(),
                "data": json.dumps(data),
            },
        )  # laat Redis het stream-id (cursor) bepalen — geldig formaat gegarandeerd

        occurrence = EventOccurrence(
            event_id=event_id,
            name=event_type,
            timestamp=timestamp,
            data=data,
            cursor=message_id.decode() if isinstance(message_id, bytes) else str(message_id),
        )

        try:
            await self._redis.publish(
                f"{self._stream_prefix}{event_type}:new",
                json.dumps({"eventId": occurrence.event_id,
                            "cursor": occurrence.cursor}),
            )
        except Exception as exc:  # noqa: BLE001 — notify is best-effort
            logger.warning("redis notify mislukt: %s", exc)

        # Snapshot op publicatiemoment (async lookup vóór de bezorgtaak)
        try:
            subs = await self.list_subscriptions(event_type)
        except Exception as exc:  # noqa: BLE001
            logger.warning("subscription lookup failed voor %s: %s", event_type, exc)
            subs = []
        webhook_subs = [
            s for s in subs
            if s.delivery_mode is EventDeliveryMode.WEBHOOK and s.callback_url
        ]
        if webhook_subs:
            task = asyncio.create_task(_deliver_webhook_subscriptions(webhook_subs, occurrence))
            self._delivery_tasks.add(task)
            task.add_done_callback(self._delivery_tasks.discard)
        return occurrence

    async def subscribe(
        self,
        event_type: str,
        arguments: dict,
        cursor: str | None,
        callback_url: str | None,
        client_id: str,
        delivery_mode: EventDeliveryMode,
    ) -> Subscription:
        subscription_id = str(_uuid.uuid4())
        sub_key = f"{self._subscription_prefix}{subscription_id}"
        await self._redis.hset(
            sub_key,
            mapping={
                "client_id": client_id,
                "event_type": event_type,
                "arguments": json.dumps(arguments),
                "cursor": cursor or "",
                "callback_url": callback_url or "",
                "delivery_mode": delivery_mode.value,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        await self._redis.expire(sub_key, 86400)  # 24 hours TTL

        return Subscription(
            subscription_id=subscription_id,
            client_id=client_id,
            event_type=event_type,
            arguments=arguments,
            cursor=cursor,
            callback_url=callback_url,
            delivery_mode=delivery_mode,
        )

    async def unsubscribe(self, subscription_id: str) -> bool:
        sub_key = f"{self._subscription_prefix}{subscription_id}"
        deleted = await self._redis.delete(sub_key)
        return deleted > 0

    async def poll(
        self, event_type: str, cursor: str | None, limit: int = 100
    ) -> tuple[list[EventOccurrence], str | None]:
        stream_key = f"{self._stream_prefix}{event_type}"
        start = f"({cursor}" if cursor else "-"  # "(" = exclusief (Redis ≥ 6.2)

        results = await self._redis.xrange(stream_key, min=start, max="+", count=limit)

        events: list[EventOccurrence] = []
        for message_id, message_data in results:
            if isinstance(message_id, bytes):
                message_id = message_id.decode()
            events.append(EventOccurrence(
                event_id=message_data[b"eventId"].decode(),
                name=message_data.get(b"name", event_type.encode()).decode(),
                timestamp=datetime.fromisoformat(message_data[b"timestamp"].decode()),
                data=json.loads(message_data[b"data"].decode()),
                cursor=message_id,
            ))

        next_cursor = events[-1].cursor if events else cursor
        return events, next_cursor

    async def list_subscriptions(self, event_type: str) -> list[Subscription]:
        subscriptions: list[Subscription] = []
        async for key in self._redis.scan_iter(match=f"{self._subscription_prefix}*"):
            data = await self._redis.hgetall(key)
            if not data or data.get(b"event_type", b"").decode() != event_type:
                continue
            raw_sub_id = key.decode().replace(self._subscription_prefix, "")
            subscriptions.append(Subscription(
                subscription_id=raw_sub_id,
                client_id=data.get(b"client_id", b"").decode(),
                event_type=event_type,
                arguments=json.loads(data.get(b"arguments", b"{}").decode() or "{}"),
                cursor=data.get(b"cursor", b"").decode() or None,
                callback_url=data.get(b"callback_url", b"").decode() or None,
                delivery_mode=EventDeliveryMode(
                    data.get(b"delivery_mode", b"poll").decode()
                ),
            ))
        return subscriptions


# Global event bus instance (env-gestuurd; Redis via NLDT_EVENT_BUS=redis)
_event_bus: EventBus | None = None


def get_event_bus() -> EventBus:
    """Get the global event bus instance (kies op eerste aanroep via env)."""
    global _event_bus
    if _event_bus is None:
        if os.environ.get("NLDT_EVENT_BUS", "memory").strip().lower() == "redis":
            redis_url = os.environ.get("NLDT_REDIS_URL", "redis://localhost:6379/0")
            _event_bus = RedisEventBus(redis_url)
            logger.info("event bus: Redis (%s)", redis_url)
        else:
            _event_bus = MemoryEventBus()
            logger.info("event bus: memory")
    return _event_bus


def set_event_bus(bus: EventBus) -> None:
    """Set the global event bus instance."""
    global _event_bus
    _event_bus = bus


# --------------------------------------------------------------- registry

_EVENT_TYPES: dict[str, EventType] = {}


def register_event_type(event_type: EventType) -> None:
    """Register an event type for discovery."""
    _EVENT_TYPES[event_type.name] = event_type


def get_event_type(name: str) -> EventType | None:
    """Get a registered event type by name."""
    return _EVENT_TYPES.get(name)


def list_event_types() -> list[EventType]:
    """List all registered event types."""
    return list(_EVENT_TYPES.values())


# --------------------------------------------------------------- handlers

async def handle_events_list() -> dict:
    """Handle events/list."""
    event_types = [{
        "name": et.name,
        "description": et.description,
        "inputSchema": et.input_schema,
        "payloadSchema": et.payload_schema,
        "delivery": [mode.value for mode in et.delivery_modes],
    } for et in list_event_types()]
    return {"eventTypes": event_types}


async def handle_events_poll(
    name: str, cursor: str | None = None, limit: int = 100
) -> dict:
    """Handle events/poll (POLL delivery mode)."""
    if name not in _EVENT_TYPES:
        raise ValueError(f"Unknown event type: {name}")

    events, next_cursor = await get_event_bus().poll(name, cursor, limit=limit)
    return {
        "events": [e.to_dict() for e in events],
        "cursor": next_cursor,
        "nextPollMs": 5000,
    }


def _validate_callback_url(callback_url: str) -> None:
    """https verplicht; http alleen voor localhost (dev/poc)."""
    if callback_url.startswith("https://"):
        return
    if callback_url.startswith(
        ("http://127.0.0.1", "http://localhost", "http://[::1]")
    ):
        return
    raise ValueError("Callback URL must use HTTPS (http alleen voor localhost)")


async def handle_events_subscribe(
    name: str,
    callback_url: str,
    arguments: dict | None = None,
    cursor: str | None = None,
) -> dict:
    """Handle events/subscribe (WEBHOOK delivery mode)."""
    if name not in _EVENT_TYPES:
        raise ValueError(f"Unknown event type: {name}")
    _validate_callback_url(callback_url)

    subscription = await get_event_bus().subscribe(
        event_type=name,
        arguments=arguments or {},
        cursor=cursor,
        callback_url=callback_url,
        client_id="http-client",
        delivery_mode=EventDeliveryMode.WEBHOOK,
    )
    return {"subscriptionId": subscription.subscription_id}


async def handle_events_unsubscribe(subscription_id: str) -> dict:
    """Handle events/unsubscribe."""
    success = await get_event_bus().unsubscribe(subscription_id)
    return {"success": success}


# --------------------------------------------------------------- delivery

async def deliver_webhook(
    callback_url: str,
    event: EventOccurrence,
    secret: str | None = None,
    timeout: float = 30.0,
) -> bool:
    """Deliver an event to a webhook callback URL (HMAC-signed)."""
    import httpx  # lazy: alleen de bezorging heeft httpx nodig

    payload = json.dumps(event.to_dict()).encode()
    signature = create_webhook_signature(payload, secret)

    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            response = await client.post(
                callback_url,
                content=payload,
                headers={
                    "content-type": "application/json",
                    "mcp-signature": signature,
                    "mcp-event-id": event.event_id,
                    "mcp-event-type": event.name,
                    "user-agent": "nLDT-MCP-Events/1.0",
                },
            )
            return response.status_code == 200
        except httpx.HTTPError as exc:
            logger.warning("webhook delivery naar %s faalde: %s", callback_url, exc)
            return False


# --------------------------------------------------------------- routes

def register_events_routes(mcp) -> None:
    """Registreer de MCP Events HTTP-routes op een MCPServer-instantie.

    ``MCPServer.custom_route`` is een decorator met Starlette
    ``Request``/``Response``-handlers; de routes zijn de HTTP-vorm van
    events/list, events/poll, events/subscribe en events/unsubscribe
    (SEP-3415), plus een /health endpoint voor monitoring.
    """
    from starlette.requests import Request
    from starlette.responses import JSONResponse

    @mcp.custom_route("/health", methods=["GET"])
    async def health(request: Request) -> JSONResponse:
        return JSONResponse({"ok": True})

    @mcp.custom_route("/events/list", methods=["POST"])
    async def events_list(request: Request) -> JSONResponse:
        return JSONResponse(await handle_events_list())

    @mcp.custom_route("/events/poll", methods=["POST"])
    async def events_poll(request: Request) -> JSONResponse:
        body = await request.json()
        try:
            result = await handle_events_poll(body.get("name"), cursor=body.get("cursor"))
        except ValueError as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        return JSONResponse(result)

    @mcp.custom_route("/events/subscribe", methods=["POST"])
    async def events_subscribe(request: Request) -> JSONResponse:
        body = await request.json()
        try:
            result = await handle_events_subscribe(
                body.get("name"),
                body.get("callback_url"),
                arguments=body.get("arguments"),
                cursor=body.get("cursor"),
            )
        except ValueError as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        return JSONResponse(result)

    @mcp.custom_route("/events/unsubscribe", methods=["POST"])
    async def events_unsubscribe(request: Request) -> JSONResponse:
        body = await request.json()
        return JSONResponse(
            await handle_events_unsubscribe(body.get("subscription_id", ""))
        )


# --------------------------------------------------------------- publish-helpers

_BACKGROUND_TASKS: Set[asyncio.Task] = set()


def _publish(bus: EventBus, event_type: str, data: dict) -> None:
    """Publish vanuit sync én async context (geen RuntimeError zonder loop)."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(bus.publish(event_type, data))
        return
    task = loop.create_task(bus.publish(event_type, data))
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_TASKS.discard)


def publish_peil_measurement(
    station_id: str,
    water_level: float,
    timestamp: str | None = None,
    quality: str = "validated",
    source: str = "rijnland_peilen",
    surface_level: float | None = None,
    depth_m_mv: float | None = None,
) -> None:
    """Publish a peil measurement event. Werkt in sync en async context."""
    event_data: dict[str, Any] = {
        "station_id": station_id,
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
        "water_level": water_level,
        "quality": quality,
        "source": source,
    }
    if surface_level is not None:
        event_data["surface_level"] = surface_level
    if depth_m_mv is not None:
        event_data["depth_m_mv"] = depth_m_mv
    _publish(get_event_bus(), "ldt.peil.measurement", event_data)


def publish_norm_updated(
    norm_id: str,
    document_id: str,
    change_type: str,
    title: str | None = None,
    article: str | None = None,
    version: str | None = None,
    quotes: list[str] | None = None,
    uri: str | None = None,
) -> None:
    """Publish a norm updated event. Werkt in sync en async context."""
    event_data = {
        "norm_id": norm_id,
        "document_id": document_id,
        "change_type": change_type,
        "title": title,
        "article": article,
        "version": version,
        "quotes": quotes or [],
        "uri": uri,
    }
    _publish(get_event_bus(), "ldt.norm.updated", event_data)


def publish_process_completed(
    job_id: str,
    process_type: str,
    status: str,
    poc: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    artifacts: list[str] | None = None,
    validation_report: dict | None = None,
) -> None:
    """Publish a process completed event. Werkt in sync en async context."""
    event_data = {
        "job_id": job_id,
        "process_type": process_type,
        "status": status,
        "poc": poc,
        "start_time": start_time,
        "end_time": end_time,
        "artifacts": artifacts or [],
        "validation_report": validation_report,
    }
    _publish(get_event_bus(), "ldt.process.completed", event_data)
