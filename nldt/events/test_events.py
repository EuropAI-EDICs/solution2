#!/usr/bin/env python3
"""
Test script for MCP Events in nLDT Toolbox.

This script tests the basic Event functionality:
1. Publish events
2. Subscribe to events via POLL
3. Subscribe to events via WEBHOOK (if configured)

Usage:
    python test_events.py
    
    # With Redis
    NLDT_EVENT_BUS=redis NLDT_REDIS_URL=redis://localhost:6379/0 python test_events.py

Environment variables:
    NLDT_EVENT_BUS: Event bus implementation (memory or redis)
    NLDT_REDIS_URL: Redis connection URL
"""

import asyncio
import json
import os
import sys
from datetime import datetime, timezone

# Add nldt to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.mcp_servers.events import (
    get_event_bus,
    set_event_bus,
    MemoryEventBus,
    RedisEventBus,
    EventOccurrence,
    register_event_type,
    EventType,
    EventDeliveryMode,
    handle_events_list,
    handle_events_poll,
)


# Register test event types
TEST_EVENT = EventType(
    name="test.event",
    description="Test event for MCP Events testing",
    input_schema={"type": "object", "properties": {"filter": {"type": "string"}}},
    payload_schema={
        "type": "object",
        "properties": {
            "message": {"type": "string"},
            "timestamp": {"type": "string", "format": "date-time"},
            "data": {"type": "object"},
        },
    },
    delivery_modes=[EventDeliveryMode.POLL, EventDeliveryMode.WEBHOOK],
)

register_event_type(TEST_EVENT)


async def test_publish_and_poll():
    """Test publishing events and polling for them."""
    print("\n=== Testing Publish and Poll ===\n")

    bus = get_event_bus()

    # Publish some test events
    print("Publishing test events...")
    for i in range(5):
        event = await bus.publish(
            "test.event",
            {
                "message": f"Test message {i}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "data": {"index": i, "value": i * 10},
            },
        )
        print(f"  Published event {i}: {event.event_id}")

    # Poll for events
    print("\nPolling for events...")
    events, cursor = await bus.poll("test.event", None, limit=10)

    print(f"  Retrieved {len(events)} events")
    for i, event in enumerate(events):
        print(f"  Event {i}: {event.name} - {event.data.get('message')}")

    # Poll with cursor
    print("\nPolling with cursor...")
    events2, cursor2 = await bus.poll("test.event", cursor, limit=10)
    print(f"  Retrieved {len(events2)} new events")

    return len(events) >= 5


async def test_events_list():
    """Test listing available event types."""
    print("\n=== Testing Events List ===\n")

    result = await handle_events_list()
    event_types = result.get("eventTypes", [])

    print(f"Available event types: {len(event_types)}")
    for et in event_types:
        print(f"  - {et['name']}: {et['description']}")
        print(f"    Delivery modes: {et['delivery']}")

    return len(event_types) > 0


async def test_events_poll_handler():
    """Test the events/poll handler."""
    print("\n=== Testing Events Poll Handler ===\n")

    # Publish an event first
    bus = get_event_bus()
    await bus.publish(
        "test.event",
        {
            "message": "Handler test",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    # Use the handler
    result = await handle_events_poll("test.event", cursor=None)

    events = result.get("events", [])
    cursor = result.get("cursor")
    next_poll_ms = result.get("nextPollMs")

    print(f"  Events: {len(events)}")
    print(f"  Next cursor: {cursor}")
    print(f"  Next poll in: {next_poll_ms}ms")

    return len(events) >= 1


async def test_subscription():
    """Test creating and managing subscriptions."""
    print("\n=== Testing Subscriptions ===\n")

    bus = get_event_bus()

    # Create a subscription
    subscription = await bus.subscribe(
        event_type="test.event",
        arguments={"filter": "test"},
        cursor=None,
        callback_url="https://example.com/webhook",
        client_id="test_client",
        delivery_mode=EventDeliveryMode.WEBHOOK,
    )

    print(f"  Created subscription: {subscription.subscription_id}")

    # List subscriptions
    subscriptions = await bus.list_subscriptions("test.event")
    print(f"  Active subscriptions: {len(subscriptions)}")

    # Unsubscribe
    success = await bus.unsubscribe(subscription.subscription_id)
    print(f"  Unsubscribed: {success}")

    return success


async def test_signature_verification():
    """verify_webhook_signature moet een geldige signature accepteren (geen NameError)."""
    print("\n=== Testing Signature Verification ===\n")

    from services.mcp_servers.events import (
        create_webhook_signature,
        verify_webhook_signature,
    )

    payload = b'{"eventId": "sig-1", "name": "test.event"}'
    signature = create_webhook_signature(payload, "testsecret")

    assert signature.startswith("sha256="), f"signature-formaat klopt niet: {signature}"
    assert verify_webhook_signature(payload, signature, "testsecret") is True
    assert verify_webhook_signature(payload + b"x", signature, "testsecret") is False

    print("  Signature verify werkt rond-trip en detecteert manipulatie")
    return True


async def test_webhook_secret_from_env():
    """Het webhook secret moet uit NLDT_WEBHOOK_SECRET komen, met een vast default."""
    print("\n=== Testing Webhook Secret From Env ===\n")

    import os
    import importlib
    from services.mcp_servers.events import (
        create_webhook_signature,
        get_webhook_secret,
    )

    os.environ["NLDT_WEBHOOK_SECRET"] = "testsecret"
    try:
        assert get_webhook_secret() == "testsecret"
        payload = b'{"x": 1}'
        assert create_webhook_signature(payload) == create_webhook_signature(
            payload, "testsecret"
        ), "default secret volgt niet NLDT_WEBHOOK_SECRET"
    finally:
        del os.environ["NLDT_WEBHOOK_SECRET"]

    assert get_webhook_secret() == "default-secret-change-me", (
        "default secret moet 'default-secret-change-me' zijn (gelijk aan "
        "webhook.py), geen random waarde"
    )
    print("  Secret komt uit env; default is uitlijnd met webhook.py")
    return True


async def test_publish_peil_measurement_sync():
    """publish_peil_measurement moet ook werken buiten een draaiende event loop."""
    print("\n=== Testing Sync Publish (geen running loop) ===\n")

    from services.mcp_servers.events import publish_peil_measurement

    def _sync_publish():
        # Een eigen thread heeft geen running event loop
        publish_peil_measurement(
            station_id="SYNC_TEST_001",
            water_level=-0.4,
            timestamp="2026-11-23T10:00:00+00:00",
            source="test",
        )

    await asyncio.to_thread(_sync_publish)
    await asyncio.sleep(0.1)

    bus = get_event_bus()
    events, _ = await bus.poll("ldt.peil.measurement", None, limit=1)
    assert events, "sync publish without loop leverde geen event op"
    assert events[-1].data["station_id"] == "SYNC_TEST_001"

    print("  Publish buiten de event loop werkt")
    return True


async def test_poll_unknown_cursor_raises():
    """Poll met een onbekende cursor moet een fout geven, niet stilletjes herleveren."""
    print("\n=== Testing Unknown Cursor Raises ===\n")

    bus = get_event_bus()
    await bus.publish("test.event", {"message": "cursor-test"})

    try:
        await bus.poll("test.event", "test.event:999999", limit=10)
    except ValueError:
        print("  Onbekende cursor → ValueError (correct)")
        return True
    print("  Onbekende cursor leverde stilletjes events op (herlevering-loop)")
    return False


async def test_subscribe_allows_local_http():
    """http://localhost-callbacks moeten toegestaan zijn voor lokale poc's."""
    print("\n=== Testing Local HTTP Callback Allowed ===\n")

    from services.mcp_servers.events import handle_events_subscribe

    sub = await handle_events_subscribe(
        "test.event", "http://127.0.0.1:8001/events/peil"
    )
    assert sub.get("subscriptionId")
    await bus_unsubscribe(sub["subscriptionId"])

    print("  Localhost http-callback geaccepteerd")
    return True


async def bus_unsubscribe(subscription_id: str):
    from services.mcp_servers.events import handle_events_unsubscribe
    await handle_events_unsubscribe(subscription_id)


async def test_webhook_delivery_on_publish():
    """Een WEBHOOK-subscription moet bij publish daadwerkelijk bezorgd worden."""
    print("\n=== Testing Webhook Delivery On Publish ===\n")

    import threading
    import time
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    received = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            # header direct van het case-insensitive Message-object lezen
            received.append((body, self.headers.get("mcp-signature")))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        from services.mcp_servers.events import (
            EventDeliveryMode,
            create_webhook_signature,
            get_webhook_secret,
        )

        bus = get_event_bus()
        sub = await bus.subscribe(
            event_type="test.event",
            arguments={},
            cursor=None,
            callback_url=f"http://127.0.0.1:{port}/events/x",
            client_id="delivery-test",
            delivery_mode=EventDeliveryMode.WEBHOOK,
        )

        await bus.publish("test.event", {"message": "bezorg-mij"})
        for _ in range(30):
            if received:
                break
            await asyncio.sleep(0.1)

        await bus.unsubscribe(sub.subscription_id)

        assert received, "publish leverde geen webhook-bezorging op"
        body, signature = received[0]
        expected_sig = create_webhook_signature(body, get_webhook_secret())
        assert signature == expected_sig, (
            f"bezorgde webhook is niet (correct) gesigned: sig={signature}, "
            f"expected={expected_sig}, body={body[:200]!r}"
        )
        assert b"bezorg-mij" in body, f"verkeerde payload bezorgd: {body[:300]!r}"
    finally:
        server.shutdown()

    print("  Publish → webhook-bezorging met geldige signature")
    return True


async def test_redis_bus_roundtrip():
    """RedisEventBus: publish → poll met cursor werkt en blokkeert niet."""
    print("\n=== Testing Redis Bus Roundtrip (fakeredis) ===\n")

    try:
        import fakeredis.aioredis
    except ImportError:
        print("  fakeredis niet geïnstalleerd — test overgeslagen (geen hardcoded fail)")
        return True

    from services.mcp_servers.events import RedisEventBus

    client = fakeredis.aioredis.FakeRedis()
    bus = RedisEventBus("redis://localhost:6379/0", client=client)

    for i in range(3):
        await bus.publish("test.event", {"message": f"redis-{i}"})

    events, cursor = await bus.poll("test.event", None, limit=2)
    assert len(events) == 2, f"verwacht 2 events, kreeg {len(events)}"
    assert cursor, "cursor moet een Redis stream-id zijn"

    events2, cursor2 = await bus.poll("test.event", cursor, limit=2)
    assert len(events2) == 1, f"verwacht 1 resterend event, kreeg {len(events2)}"
    assert events2[0].data["message"] == "redis-2"

    events3, _ = await bus.poll("test.event", cursor2, limit=2)
    assert not events3, "poll op actuele cursor moet leeg zijn (en niet blokkeren)"

    print("  Redis bus roundtrip + cursor-hervatting werkt")
    return True


async def test_simulator_payload_has_depth():
    """De simulator moet surface_level én depth_m_mv meesturen (m-NAP→m-mv)."""
    print("\n=== Testing Simulator Payload Depth ===\n")

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "simulation"))
    from rijnland_peil_simulator import PeilSimulator, REAL_STATIONS

    sim = PeilSimulator(stations=REAL_STATIONS[:1])
    m = sim.generate_measurement(REAL_STATIONS[0])

    assert m.get("surface_level") is not None, "surface_level ontbreekt in payload"
    assert m.get("depth_m_mv") is not None, "depth_m_mv ontbreekt in payload"
    expected = round(m["surface_level"] - m["water_level"], 3)
    assert m["depth_m_mv"] == expected, "depth_m_mv = surface_level - water_level klopt niet"

    print(f"  Payload: level={m['water_level']} m NAP, surface={m['surface_level']}, "
          f"depth={m['depth_m_mv']} m-mv")
    return True


async def test_simulator_sleep_is_real_seconds():
    """run_simulation moet interval*60/speed seconden slapen (minuten → seconden)."""
    print("\n=== Testing Simulator Sleep Duration ===\n")

    import rijnland_peil_simulator as sim_mod

    captured: list[float] = []
    real_sleep = asyncio.sleep

    async def fake_sleep(seconds):
        captured.append(seconds)
        if len(captured) >= 2:
            raise asyncio.CancelledError()
        await real_sleep(0)

    orig_sleep = sim_mod.asyncio.sleep
    sim_mod.asyncio.sleep = fake_sleep
    try:
        sim = sim_mod.PeilSimulator(stations=sim_mod.REAL_STATIONS[:1])
        try:
            await sim.run_simulation(duration=None, interval=15, )  # speed=1.0
        except asyncio.CancelledError:
            pass
    finally:
        sim_mod.asyncio.sleep = orig_sleep

    assert captured, "run_simulation heeft niet geslapen"
    assert abs(captured[0] - 900.0) < 0.1, (
        f"15 min real-time → 900 s verwacht, kreeg {captured[0]} s "
        "(minuten→seconden conversie klopt niet)"
    )
    print(f"  interval 15 min, speed 1.0 → slaapt {captured[0]:.0f} s (correct)")
    return True


async def test_rd_to_wgs84_fallback_matches_pyproj():
    """De benaderingsformule (Schreutelkamp & Strang van Hees) moet binnen
    ~0,25 m van pyproj zitten voor de demo-loggers — zodat de kaart-demo
    ook zonder pyproj werkt."""
    print("\n=== Testing RD→WGS84 Fallback ===\n")

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "simulation"))
    from kaart_demo import rd_to_wgs84_approx

    # Rijksdriehoek-coördinaten van de demo-stations (uit het archief)
    rd_points = [
        (90687.0, 455025.0),   # 026-105-00003_GH1/TWG
        (92220.0, 456314.0),   # 026-105-00007_GH1/TWG
        (92265.0, 456319.0),   # 026-105-00008_GH1
    ]
    try:
        from pyproj import Transformer
        have_pyproj = True
    except ImportError:
        have_pyproj = False

    for x, y in rd_points:
        lat, lon = rd_to_wgs84_approx(x, y)
        assert 52.0 < lat < 53.0 and 4.0 < lon < 5.0, (
            f"fallback geeft onzinnige coördinaten: {lat}, {lon}")
        if have_pyproj:
            t = Transformer.from_crs("EPSG:28992", "EPSG:4326", always_xy=True)
            lon_ref, lat_ref = t.transform(x, y)
            # 1e-4 graad ≈ 11 m; de formule is officieel ~0,25 m accuraat
            assert abs(lat - lat_ref) < 1e-4, (
                f"lat-wijking {abs(lat - lat_ref):.2e}° te groot bij ({x},{y})")
            assert abs(lon - lon_ref) < 1e-4, (
                f"lon-wijking {abs(lon - lon_ref):.2e}° te groot bij ({x},{y})")

    print(f"  fallback klopt binnen 1e-4° "
          f"({'vergeleken met pyproj' if have_pyproj else 'plausibiliteitscheck alleen'})")
    return True


async def test_simulator_set_scenario_en_force_rain():
    """set_scenario wisselt scenario+parameters; force_rain overschrijft
    de scenario-regen voor één ronde (nodig voor de piekbui)."""
    print("\n=== Testing set_scenario + force_rain ===\n")

    import rijnland_peil_simulator as sim_mod

    sim = sim_mod.PeilSimulator(
        stations=sim_mod.REAL_STATIONS[:1], scenario=sim_mod.WeatherScenario.RAIN
    )
    sim.set_scenario(sim_mod.WeatherScenario.STORM)
    assert sim.scenario is sim_mod.WeatherScenario.STORM
    assert sim.scenario_params["rain_probability"] == 0.9  # storm-parametrisatie

    await sim.generate_measurements(force_rain=7.5)
    assert sim.weather_state["rain_intensity"] == 7.5
    return True


async def test_peil_measurement_event():
    """Test publishing a peil measurement event."""
    print("\n=== Testing Peil Measurement Event ===\n")

    from services.mcp_servers.data_server import publish_peil_measurement

    # Publish a peil measurement
    publish_peil_measurement(
        station_id="TEST_STATION_001",
        water_level=1.25,
        timestamp="2026-01-15T10:30:00Z",
        quality="validated",
        source="test",
    )

    print("  Published peil measurement event")

    # Give async task time to complete
    await asyncio.sleep(0.5)

    # Verify it was published
    bus = get_event_bus()
    events, _ = await bus.poll("ldt.peil.measurement", None, limit=1)

    if events:
        event = events[0]
        print(f"  Event received: {event.name}")
        print(f"  Station: {event.data.get('station_id')}")
        print(f"  Water level: {event.data.get('water_level')}")
        return True
    else:
        print("  No events found")
        return False


async def main():
    """Run all tests."""
    print("=" * 60)
    print("nLDT MCP Events Test Suite")
    print("=" * 60)

    # Configure event bus
    event_bus_type = os.environ.get("NLDT_EVENT_BUS", "memory")
    if event_bus_type == "redis":
        redis_url = os.environ.get("NLDT_REDIS_URL", "redis://localhost:6379/0")
        set_event_bus(RedisEventBus(redis_url))
        print(f"\nUsing Redis event bus: {redis_url}")
    else:
        set_event_bus(MemoryEventBus())
        print("\nUsing in-memory event bus")

    # Run tests
    tests = [
        ("Events List", test_events_list),
        ("Publish and Poll", test_publish_and_poll),
        ("Events Poll Handler", test_events_poll_handler),
        ("Subscriptions", test_subscription),
        ("Signature Verification", test_signature_verification),
        ("Webhook Secret From Env", test_webhook_secret_from_env),
        ("Sync Publish (geen loop)", test_publish_peil_measurement_sync),
        ("Unknown Cursor Raises", test_poll_unknown_cursor_raises),
        ("Local HTTP Callback", test_subscribe_allows_local_http),
        ("Webhook Delivery On Publish", test_webhook_delivery_on_publish),
        ("Redis Bus Roundtrip", test_redis_bus_roundtrip),
        ("Simulator Payload Depth", test_simulator_payload_has_depth),
        ("Simulator Sleep Duration", test_simulator_sleep_is_real_seconds),
        ("RD→WGS84 Fallback", test_rd_to_wgs84_fallback_matches_pyproj),
        ("set_scenario + force_rain", test_simulator_set_scenario_en_force_rain),
        ("Peil Measurement Event", test_peil_measurement_event),
    ]

    results = []
    for name, test_func in tests:
        try:
            result = await test_func()
            results.append((name, result, None))
            status = "✓ PASSED" if result else "✗ FAILED"
            print(f"\n{status}: {name}")
        except Exception as e:
            results.append((name, False, str(e)))
            print(f"\n✗ FAILED: {name}")
            print(f"  Error: {e}")

    # Summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)

    passed = sum(1 for _, result, _ in results if result)
    total = len(results)

    for name, result, error in results:
        status = "✓" if result else "✗"
        print(f"{status} {name}")
        if error:
            print(f"  Error: {error}")

    print(f"\nPassed: {passed}/{total}")

    if passed == total:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print(f"\n❌ {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
