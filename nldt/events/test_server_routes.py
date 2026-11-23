"""Tests voor de MCP Events HTTP-routes op de MCP-servers.

Draaien met pytest vanuit ``nldt/`` (vereist mcp>=2.3.0 en httpx):

    python -m pytest events/test_server_routes.py -q
"""

from __future__ import annotations

import sys
from pathlib import Path

NLDT_ROOT = Path(__file__).resolve().parents[1]
if str(NLDT_ROOT) not in sys.path:
    sys.path.insert(0, str(NLDT_ROOT))


def _make_client():
    """MCPServer met geregistreerde events-routes → Starlette TestClient."""
    from mcp.server.mcpserver import MCPServer
    from services.mcp_servers.events import (
        register_event_type,
        EventType,
        EventDeliveryMode,
        register_events_routes,
    )
    from starlette.testclient import TestClient

    register_event_type(EventType(
        name="routes.test.event",
        description="test event voor route-tests",
        delivery_modes=[EventDeliveryMode.POLL],
    ))

    mcp = MCPServer("events-routes-test")
    register_events_routes(mcp)
    return TestClient(mcp.streamable_http_app())


def test_events_list_route():
    client = _make_client()
    r = client.post("/events/list")
    assert r.status_code == 200, f"events/list → {r.status_code}: {r.text}"
    names = [et["name"] for et in r.json()["eventTypes"]]
    assert "routes.test.event" in names


def test_health_route():
    client = _make_client()
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json().get("ok") is True


def test_events_poll_known_event():
    import asyncio
    from services.mcp_servers.events import get_event_bus

    client = _make_client()
    bus = get_event_bus()
    asyncio.run(bus.publish("routes.test.event", {"message": "hallo"}))

    r = client.post("/events/poll", json={"name": "routes.test.event", "cursor": None})
    assert r.status_code == 200, f"events/poll → {r.status_code}: {r.text}"
    events = r.json()["events"]
    assert any(e["data"].get("message") == "hallo" for e in events)
    assert r.json()["cursor"]


def test_events_poll_unknown_event_400():
    client = _make_client()
    r = client.post("/events/poll", json={"name": "onbestaand.event", "cursor": None})
    assert r.status_code == 400, f"onbekend event type moet 400 zijn, kreeg {r.status_code}"


def test_events_subscribe_local_http():
    client = _make_client()
    r = client.post("/events/subscribe", json={
        "name": "routes.test.event",
        "callback_url": "http://127.0.0.1:8001/events/peil",
    })
    assert r.status_code == 200, f"events/subscribe → {r.status_code}: {r.text}"
    assert r.json().get("subscriptionId")

    sub_id = r.json()["subscriptionId"]
    r2 = client.post("/events/unsubscribe", json={"subscription_id": sub_id})
    assert r2.status_code == 200 and r2.json().get("success") is True


def test_poc_server_imports_uuid():
    """Regression: _run_poc_tool gebruikt uuid.uuid4() — moet geïmporteerd zijn."""
    import services.mcp_servers.poc_server as ps
    assert hasattr(ps, "uuid"), "poc_server gebruikt uuid.uuid4() maar importeert uuid niet"


def test_data_server_registers_events_routes():
    """data_server moet register_events_routes aanroepen (routes bestaan dan echt)."""
    import services.mcp_servers.data_server as ds
    src = Path(ds.__file__).read_text(encoding="utf-8")
    assert "register_events_routes(mcp)" in src, (
        "data_server roept register_events_routes(mcp) niet aan"
    )
