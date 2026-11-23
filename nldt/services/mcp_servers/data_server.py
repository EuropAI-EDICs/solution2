from __future__ import annotations

import asyncio
import json
import os
from typing import Any

from mcp.server.mcpserver import MCPServer

from services.adapters import data_platform
from services.mcp_servers.events import (
    EventDeliveryMode,
    EventType,
    register_event_type,
    register_events_routes,
)

# Create MCP server with Events support
mcp = MCPServer("nldt-data-mcp")

# Register event types for nLDT
PEIL_MEASUREMENT_EVENT = EventType(
    name="ldt.peil.measurement",
    description="Real-time water level measurement from Rijnland depth loggers",
    input_schema={
        "type": "object",
        "properties": {
            "station_id": {
                "type": "string",
                "description": "Filter by specific station ID",
            },
            "min_value": {
                "type": "number",
                "description": "Minimum water level value",
            },
            "max_value": {
                "type": "number",
                "description": "Maximum water level value",
            },
        },
    },
    payload_schema={
        "type": "object",
        "properties": {
            "station_id": {
                "type": "string",
                "description": "Unique identifier for the measurement station",
            },
            "timestamp": {
                "type": "string",
                "format": "date-time",
                "description": "When the measurement was taken",
            },
            "water_level": {
                "type": "number",
                "description": "Water level in meters (NAP)",
            },
            "quality": {
                "type": "string",
                "enum": ["raw", "validated", "corrected"],
                "description": "Data quality indicator",
            },
            "source": {
                "type": "string",
                "description": "Data source identifier",
            },
        },
        "required": ["station_id", "timestamp", "water_level"],
    },
    delivery_modes=[EventDeliveryMode.POLL, EventDeliveryMode.WEBHOOK],
)

NORM_UPDATED_EVENT = EventType(
    name="ldt.norm.updated",
    description="Notification when spatial planning norms are updated",
    input_schema={
        "type": "object",
        "properties": {
            "source": {
                "type": "string",
                "enum": ["ruimtelijkeplannen.nl", "overheid.nl", "omgevingsvisie"],
                "description": "Source of the norm update",
            },
            "document_type": {
                "type": "string",
                "enum": ["Omgevingsverordening", "Omgevingsvisie", "Bestemmingsplan"],
                "description": "Type of document",
            },
            "region": {
                "type": "string",
                "description": "Filter by region/province",
            },
        },
    },
    payload_schema={
        "type": "object",
        "properties": {
            "norm_id": {
                "type": "string",
                "description": "Unique norm identifier",
            },
            "document_id": {
                "type": "string",
                "description": "Source document identifier",
            },
            "change_type": {
                "type": "string",
                "enum": ["created", "updated", "deleted"],
                "description": "Type of change",
            },
            "title": {
                "type": "string",
                "description": "Norm title/description",
            },
            "article": {
                "type": "string",
                "description": "Article number in the document",
            },
            "version": {
                "type": "string",
                "description": "Document version",
            },
            "quotes": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Relevant text quotes",
            },
            "uri": {
                "type": "string",
                "format": "uri",
                "description": "Source URI",
            },
        },
        "required": ["norm_id", "document_id", "change_type"],
    },
    delivery_modes=[EventDeliveryMode.POLL, EventDeliveryMode.WEBHOOK],
)

PROCESS_COMPLETED_EVENT = EventType(
    name="ldt.process.completed",
    description="Notification when a PoC process completes",
    input_schema={
        "type": "object",
        "properties": {
            "process_type": {
                "type": "string",
                "enum": ["opportunity_map", "bp2op", "peil_conflict", "scenario_sweep"],
                "description": "Filter by process type",
            },
            "poc": {
                "type": "string",
                "description": "Filter by PoC name",
            },
        },
    },
    payload_schema={
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "Unique job/process identifier",
            },
            "process_type": {
                "type": "string",
                "description": "Type of process that completed",
            },
            "poc": {
                "type": "string",
                "description": "PoC identifier",
            },
            "status": {
                "type": "string",
                "enum": ["success", "failed", "partial"],
                "description": "Completion status",
            },
            "start_time": {
                "type": "string",
                "format": "date-time",
                "description": "When the process started",
            },
            "end_time": {
                "type": "string",
                "format": "date-time",
                "description": "When the process completed",
            },
            "artifacts": {
                "type": "array",
                "items": {"type": "string", "format": "uri"},
                "description": "Generated artifacts URIs",
            },
            "validation_report": {
                "$ref": "#/$defs/validationReport",
            },
        },
        "required": ["job_id", "process_type", "status"],
    },
    delivery_modes=[EventDeliveryMode.POLL, EventDeliveryMode.STREAM],
)

# Register event types
register_event_type(PEIL_MEASUREMENT_EVENT)
register_event_type(NORM_UPDATED_EVENT)
register_event_type(PROCESS_COMPLETED_EVENT)

# Analyse-resultaten van de LLM event agent (nldt/events/simulation) worden
# als eigen event type gepubliceerd; geregistreerd zodat clients ze via
# events/list kunnen ontdekken en via events/poll kunnen lezen.
PEIL_ANALYSIS_EVENT = EventType(
    name="ldt.peil.analysis",
    description="LLM/rule-based analyse van een peilmeting (risico + advies)",
    input_schema={
        "type": "object",
        "properties": {
            "station_id": {"type": "string", "description": "Filter by station ID"},
            "risk_level": {
                "type": "string",
                "enum": ["low", "medium", "high", "critical"],
                "description": "Filter by risk level",
            },
        },
    },
    payload_schema={
        "type": "object",
        "properties": {
            "station_id": {"type": "string"},
            "timestamp": {"type": "string", "format": "date-time"},
            "water_level": {
                "type": "number",
                "description": "Water level in meters (NAP)",
            },
            "depth_m_mv": {
                "type": "number",
                "description": "Water depth in meters below surface (m -mv)",
            },
            "trend": {"type": "string", "enum": ["rising", "falling", "stable"]},
            "risk_level": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "recommendation": {"type": "string"},
            "reasoning": {"type": "string"},
            "thresholds": {
                "type": "object",
                "properties": {
                    "ingress": {"type": "number"},
                    "drought": {"type": "number"},
                },
            },
            "source": {"type": "string"},
        },
        "required": ["station_id", "timestamp", "risk_level"],
    },
    delivery_modes=[EventDeliveryMode.POLL, EventDeliveryMode.WEBHOOK],
)
register_event_type(PEIL_ANALYSIS_EVENT)


@mcp.tool()
async def list_entities(
    entity_type: str,
    scope: str | None = None,
    geoproperty: str | None = None,
) -> str:
    """List NGSI-LD entities from Data Platform / broker."""
    entities = await asyncio.to_thread(
        data_platform.list_entities,
        entity_type=entity_type,
        scope=scope,
        geoproperty=geoproperty,
    )
    return json.dumps(entities, indent=2)


@mcp.tool()
async def entities_to_geojson(
    entity_type: str,
    scope: str | None = None,
) -> str:
    """Fetch entities and convert to GeoJSON FeatureCollection."""
    from services.hybrid_bridge import fetch_ngsi_as_features

    fc = await asyncio.to_thread(fetch_ngsi_as_features, entity_type, scope=scope)
    return json.dumps(fc, indent=2)


@mcp.tool()
async def list_scopes() -> str:
    """List JWT context-data and data-query scopes (EU LDT Data Platform)."""
    return json.dumps(data_platform.list_scopes(), indent=2)


@mcp.tool()
async def trino_query(
    sql: str,
    catalog: str | None = None,
    schema: str | None = None,
    row_limit: int | None = None,
) -> str:
    """Read-only SQL query via Trino (EU LDT dq). Row limit enforced."""
    result = data_platform.trino_query(
        sql,
        catalog=catalog,
        schema=schema,
        row_limit=row_limit,
    )
    return json.dumps(result, indent=2, default=str)


@mcp.tool()
async def list_catalogs() -> str:
    """List Trino catalogs and schemas for planner hints."""
    return json.dumps(data_platform.list_catalogs(), indent=2)


@mcp.tool()
async def list_stream_tables(include_restricted: bool = False) -> str:
    """List CDC-backed lake stream tables (whitelist). Restricted hidden unless allowed."""
    from services.adapters import stream as stream_adapter

    return json.dumps(
        stream_adapter.list_stream_tables(include_restricted=include_restricted),
        indent=2,
    )


@mcp.tool()
async def query_stream_table(
    name: str,
    limit: int | None = None,
    include_restricted: bool = False,
) -> str:
    """Read-only query of a CDC-applied lake stream table (DuckDB/Parquet)."""
    from services.adapters import stream as stream_adapter

    return json.dumps(
        stream_adapter.query_stream_table(
            name, limit=limit, include_restricted=include_restricted
        ),
        indent=2,
        default=str,
    )


@mcp.tool()
async def get_freshness(name: str = "rijnland_peilen") -> str:
    """Freshness of a CDC-applied stream table (max measured_at / last apply)."""
    from services.adapters import stream as stream_adapter

    return json.dumps(stream_adapter.get_freshness(name), indent=2, default=str)


# --- read-only PoC-run-operatie (harness-unificatie M1) ------------------------

from services.process_adapter.poc_readops import inspect_geo_layer as _inspect_geo_layer  # noqa: E402


@mcp.tool()
async def inspect_geo_layer(run_id: str, layer: str) -> str:
    """Read-only: laag-metadata + zones van één zoneId binnen een canonieke PoC-run."""
    return json.dumps(_inspect_geo_layer(run_id, layer), indent=2, default=str)


# --- read-only leerstaat-operatie (decision-trail memory, retrieval v2) --------

from services.memory.store import load_trails  # noqa: E402


@mcp.tool()
async def list_decision_trails(
    status: str | None = None,
    learning_level: str | None = None,
    observation_type: str | None = None,
) -> str:
    """Read-only: decision trails (leerstaat) uit de semantic memory — optioneel gefilterd op status (open|handled), learning_level (operationeel|organisatie|institutioneel) of observation_type (journal_error|hitl_needs_human|ledger_reject|golden_drift)."""
    trails = load_trails()
    if status:
        trails = [t for t in trails if t["status"] == status]
    if learning_level:
        trails = [t for t in trails if t["learningLevel"] == learning_level]
    if observation_type:
        trails = [t for t in trails if t["observation"]["type"] == observation_type]
    return json.dumps({"count": len(trails), "trails": trails}, indent=2, default=str)


# --- MCP Events Extension (SEP-3415) ---

# HTTP-routes voor events/list, events/poll, events/subscribe,
# events/unsubscribe en /health: gedeelde implementatie met correcte
# Starlette Request/Response-handlers via MCPServer.custom_route.
register_events_routes(mcp)

# Publish-hulpfuncties zijn gedeeld met events.py (sync- én async-safe);
# hier her-exporteerd zodat bestaande imports blijven werken.
from services.mcp_servers.events import (  # noqa: E402
    publish_norm_updated,
    publish_peil_measurement,
    publish_process_completed,
)


def main() -> None:
    # Initialize event bus (can be configured via environment)
    event_bus_type = os.environ.get("NLDT_EVENT_BUS", "memory")
    if event_bus_type == "redis":
        from services.mcp_servers.events import RedisEventBus
        redis_url = os.environ.get("NLDT_REDIS_URL", "redis://localhost:6379/0")
        from services.mcp_servers.events import set_event_bus
        set_event_bus(RedisEventBus(redis_url))
    # else: uses default MemoryEventBus

    if os.environ.get("NLDT_MCP_TRANSPORT", "stdio") == "streamable-http":
        from services.mcp_servers.http_transport import run_mcp_http

        run_mcp_http(mcp, 8092)
        return
    mcp.run()


if __name__ == "__main__":
    main()
