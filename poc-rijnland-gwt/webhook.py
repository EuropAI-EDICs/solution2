"""
MCP Events Webhook Handler for PoC-6 Rijnland GWT Digital Twin.

Dunne FastAPI-laag over ``gwt.live``: ontvangt gesigned
``ldt.peil.measurement``-events, verifieert de HMAC-signature en
verwerkt de meting via de echte gwt-API's (archive/predict/triggers).

Usage:
    uvicorn webhook:app --host 0.0.0.0 --port 8001

Environment variables:
    NLDT_WEBHOOK_SECRET: HMAC-secret (default: default-secret-change-me,
        gelijk aan services.mcp_servers.events)
    NLDT_GWT_ARCHIVE: pad naar het archief (default: data/gwt/gwt.json)
    NLDT_WEBHOOK_PORT / NLDT_WEBHOOK_HOST: alleen bij __main__-start
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.responses import JSONResponse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent

# Import GWT modules (pure stdlib; geen zware poc-afhankelijkheden meer)
import sys
sys.path.insert(0, str(ROOT))

from gwt.live import LiveIngestError, process_measurement  # noqa: E402

# Load configuration — zelfde secret-default als de MCP-serverzijde
WEBHOOK_SECRET = os.environ.get("NLDT_WEBHOOK_SECRET") or "default-secret-change-me"
ARCHIVE_PATH = Path(os.environ.get("NLDT_GWT_ARCHIVE") or ROOT / "data" / "gwt" / "gwt.json")

DEFAULT_CONFIG = {
    "ingress_depth": 0.4,  # depth <= dit (m -mv) → WaterpumpON
    "drought_depth": 1.2,  # depth >= dit (m -mv) → WaterpumpOFF + vasthouden
    "forecast_days": 5,
}

app = FastAPI(
    title="nLDT Rijnland GWT Webhook",
    description="MCP Events webhook handler for Rijnland Groundwater Table Digital Twin",
    version="1.1.0",
)


# In-memory state for tracking
class WebhookState:
    def __init__(self):
        self.last_processed: deque[str] = deque(maxlen=50)  # begrensde historie
        self.processing: set[str] = set()
        self.stats = {"total": 0, "success": 0, "failed": 0}

    def record_event(self, event_id: str, success: bool):
        self.stats["total"] += 1
        if success:
            self.stats["success"] += 1
        else:
            self.stats["failed"] += 1
        self.last_processed.append(event_id)

    def is_processing(self, event_id: str) -> bool:
        return event_id in self.processing

    def start_processing(self, event_id: str):
        self.processing.add(event_id)

    def end_processing(self, event_id: str):
        self.processing.discard(event_id)


state = WebhookState()


def create_signature(payload: bytes, secret: str | None = None) -> str:
    """HMAC-signature (test-helper en pariteit met de MCP-serverzijde)."""
    if secret is None:
        secret = WEBHOOK_SECRET
    digest = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_signature(payload: bytes, signature: str) -> bool:
    """Verify MCP Events webhook signature (timing-safe)."""
    return hmac.compare_digest(create_signature(payload), signature)


def require_valid_event(request_body: bytes, signature: str | None,
                        expect_name: str | None = None) -> dict:
    """Signature valideren, JSON parsen en minimale structuur controleren."""
    if not signature:
        raise HTTPException(status_code=400, detail="Missing MCP signature")
    if not verify_signature(request_body, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")
    try:
        event_data = json.loads(request_body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")
    for field in ("eventId", "name", "data"):
        if field not in event_data:
            raise HTTPException(status_code=400, detail=f"Missing {field}")
    if expect_name and event_data["name"] != expect_name:
        raise HTTPException(status_code=400,
                            detail=f"Expected {expect_name}, got {event_data['name']}")
    return event_data


async def _handle_peil_payload(event_data: dict) -> JSONResponse:
    """Peil-event → gwt.live-verwerking (blocking werk in een worker-thread)."""
    event_id = event_data["eventId"]
    data = event_data["data"]
    station_id = data.get("station_id")
    water_level = data.get("water_level")
    timestamp = data.get("timestamp")
    quality = data.get("quality", "validated")

    if not station_id or water_level is None:
        raise HTTPException(
            status_code=400,
            detail="Missing required fields: station_id or water_level",
        )

    if state.is_processing(event_id):
        logger.info(f"Skipping duplicate event: {event_id}")
        return JSONResponse(status_code=200,
                            content={"status": "skipped", "reason": "already_processing"})

    state.start_processing(event_id)
    logger.info(
        f"Processing peil measurement: station={station_id}, "
        f"level={water_level}m NAP, timestamp={timestamp}"
    )
    try:
        result = await asyncio.to_thread(
            process_measurement,
            ARCHIVE_PATH,
            station_id=station_id,
            water_level=water_level,
            surface_level=data.get("surface_level"),
            depth=data.get("depth"),
            timestamp=timestamp,
            ingress=DEFAULT_CONFIG["ingress_depth"],
            drought=DEFAULT_CONFIG["drought_depth"],
            forecast_days=DEFAULT_CONFIG["forecast_days"],
        )
        result["quality"] = quality
        state.record_event(event_id, True)
        return JSONResponse(status_code=200, content={
            "status": "processed",
            "event_id": event_id,
            "station_id": station_id,
            "result": result,
        })
    except LiveIngestError as exc:
        state.record_event(event_id, False)
        logger.warning(f"Event {event_id} verworpen: {exc}")
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        state.record_event(event_id, False)
        logger.exception(f"Error processing event {event_id}")
        raise HTTPException(status_code=500,
                            detail=f"Error processing event: {exc}")
    finally:
        state.end_processing(event_id)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "stats": state.stats,
        "last_processed": list(state.last_processed)[-5:],
        "archive": str(ARCHIVE_PATH),
    }


@app.get("/stats")
async def get_stats():
    """Get processing statistics."""
    return state.stats


@app.post("/events/peil")
async def handle_peil_measurement(
    request: Request,
    mcp_signature: str = Header(None, alias="mcp-signature"),
    mcp_event_id: str = Header(None, alias="mcp-event-id"),
    mcp_event_type: str = Header(None, alias="mcp-event-type"),
):
    """Handle ldt.peil.measurement events from MCP Events."""
    body = await request.body()
    event_data = require_valid_event(body, mcp_signature, expect_name="ldt.peil.measurement")
    return await _handle_peil_payload(event_data)


@app.post("/events/{event_type}")
async def handle_generic_event(
    event_type: str,
    request: Request,
    mcp_signature: str = Header(None, alias="mcp-signature"),
    mcp_event_id: str = Header(None, alias="mcp-event-id"),
):
    """
    Generic event handler: peil-events worden verwerkt, andere types
    worden erkend (acknowledged) voor latere uitbreiding.
    """
    body = await request.body()
    event_data = require_valid_event(body, mcp_signature)
    event_name = event_data["name"]

    if event_name == "ldt.peil.measurement":
        return await _handle_peil_payload(event_data)

    logger.info(f"Acknowledged event: {event_name} (id: {event_data['eventId']})")
    return JSONResponse(status_code=200,
                        content={"status": "acknowledged", "event_type": event_name})


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("NLDT_WEBHOOK_PORT", 8001))
    host = os.environ.get("NLDT_WEBHOOK_HOST", "0.0.0.0")

    logger.info(f"Starting nLDT Rijnland GWT Webhook on {host}:{port}")
    uvicorn.run(app, host=host, port=port)
