"""Tests voor live peilmeting-ingest via MCP events (gwt/live.py).

Draaien vanuit poc-rijnland-gwt/:

    python -m pytest tests/test_live.py -q

De live-ingest schrijft in hetzelfde groeiende archief als de batch-poc
(``data/gwt/gwt.json``, loggers → days → depth in m-onder-maaiveld) en
gebruikt de echte gwt-API's (archive/predict/triggers).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gwt.live import LiveIngestError, process_measurement, resolve_depth  # noqa: E402

CODE = "026-105-00003_GH1"
SURFACE = 0.3  # maaiveld (m NAP), verzonnen maar plausibel voor een polder


@pytest.fixture()
def archive_path(tmp_path):
    """Minimaal geseed archief met één logger en 5 dagen historie."""
    days = {f"2026-11-{18 + i:02d}": {"depth": 0.80 + 0.01 * i} for i in range(5)}
    doc = {
        "version": "poc-rijnland-gwt-archive/0.1",
        "unit": "m-onder-maaiveld",
        "loggers": {
            CODE: {
                "name": "Test-logger",
                "polder": "Testpolder",
                "x": 95100.0,
                "y": 460100.0,
                "days": days,
            },
        },
    }
    path = tmp_path / "gwt.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


# ------------------------------------------------------------- diepte-conversie

def test_resolve_depth_from_water_level_and_surface():
    assert resolve_depth(water_level=-0.5, surface_level=0.3) == pytest.approx(0.8)


def test_resolve_depth_direct():
    assert resolve_depth(depth=0.8) == pytest.approx(0.8)


def test_resolve_depth_missing_raises():
    with pytest.raises(LiveIngestError):
        resolve_depth(water_level=-0.5)  # surface_level ontbreekt


def test_resolve_depth_rejects_both_units():
    """depth én water_level samen is dubbelzinnig → weigeren."""
    with pytest.raises(LiveIngestError):
        resolve_depth(water_level=-0.5, surface_level=0.3, depth=0.9)


# ------------------------------------------------------------- ingest

def test_unknown_station_rejected(archive_path):
    with pytest.raises(LiveIngestError, match="onbekende logger"):
        process_measurement(
            archive_path, station_id="B01H01",  # verzonnen simulatie-code
            water_level=-0.5, surface_level=SURFACE,
        )


def test_process_updates_archive_and_evaluates_trigger(archive_path):
    result = process_measurement(
        archive_path, station_id=CODE,
        water_level=-0.45, surface_level=SURFACE,  # depth = 0.75 → binnen band
        timestamp="2026-11-23T10:30:00+00:00",
    )

    assert result["depth"] == pytest.approx(0.75)
    assert result["trigger"]["event"] == "Monitor"

    doc = json.loads(archive_path.read_text(encoding="utf-8"))
    entry = doc["loggers"][CODE]
    assert entry["days"]["2026-11-23"]["depth"] == pytest.approx(0.75)
    assert entry["measured"] is True


def test_shallow_depth_triggers_pump_on(archive_path):
    result = process_measurement(
        archive_path, station_id=CODE,
        water_level=0.1, surface_level=SURFACE,  # depth = 0.2 ≤ ingress 0.4
        timestamp="2026-11-23T10:30:00+00:00",
    )
    assert result["trigger"]["event"] == "WaterpumpON"
    assert result["trigger"]["retain"] is False


def test_deep_depth_triggers_pump_off(archive_path):
    result = process_measurement(
        archive_path, station_id=CODE,
        water_level=-1.5, surface_level=SURFACE,  # depth = 1.8 ≥ drought 1.2
        timestamp="2026-11-23T10:30:00+00:00",
    )
    assert result["trigger"]["event"] == "WaterpumpOFF"
    assert result["trigger"]["retain"] is True


def test_forecast_uses_real_predict_api(archive_path):
    result = process_measurement(
        archive_path, station_id=CODE,
        water_level=-0.45, surface_level=SURFACE,
        timestamp="2026-11-23T10:30:00+00:00",
    )
    forecast = result["forecast"]
    assert forecast["method"] in ("persistence", "cart")
    assert len(forecast["forecast"]) == 5
    assert forecast["forecast"][0]["date"] == "2026-11-24"


def test_same_day_event_overwrites(archive_path):
    process_measurement(archive_path, station_id=CODE,
                        water_level=-0.45, surface_level=SURFACE,
                        timestamp="2026-11-23T08:00:00+00:00")
    process_measurement(archive_path, station_id=CODE,
                        water_level=-0.55, surface_level=SURFACE,
                        timestamp="2026-11-23T16:00:00+00:00")
    doc = json.loads(archive_path.read_text(encoding="utf-8"))
    assert doc["loggers"][CODE]["days"]["2026-11-23"]["depth"] == pytest.approx(0.85)


# ------------------------------------------------------------- webhook-e2e

def test_webhook_e2e(archive_path, tmp_path, monkeypatch):
    """FastAPI-route: signature → processing → archive-update, end-to-end."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    monkeypatch.setenv("NLDT_WEBHOOK_SECRET", "e2e-secret")
    monkeypatch.setenv("NLDT_GWT_ARCHIVE", str(archive_path))

    import webhook
    import importlib
    importlib.reload(webhook)  # lees env-override in

    client = TestClient(webhook.app)

    body = json.dumps({
        "eventId": "e2e-1",
        "name": "ldt.peil.measurement",
        "timestamp": "2026-11-23T10:30:00+00:00",
        "data": {
            "station_id": CODE,
            "water_level": -0.45,
            "surface_level": SURFACE,
            "timestamp": "2026-11-23T10:30:00+00:00",
            "quality": "validated",
        },
    }).encode()
    sig = webhook.create_signature(body)

    r = client.post("/events/peil", content=body,
                    headers={"mcp-signature": sig, "content-type": "application/json"})
    assert r.status_code == 200, f"webhook → {r.status_code}: {r.text}"
    assert r.json()["status"] == "processed"
    assert r.json()["result"]["depth"] == pytest.approx(0.75)

    # verkeerde signature → 401
    r2 = client.post("/events/peil", content=body, headers={"mcp-signature": "sha256=deadbeef"})
    assert r2.status_code == 401
