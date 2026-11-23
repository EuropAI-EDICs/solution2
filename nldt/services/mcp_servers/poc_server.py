"""PoC MCP aliases — thin façade over process-mcp for scenario + QA tools.

Also serves Agent Skills (SEP-2640) as skill:// resources — see
``services.mcp_servers.skills_resources`` and ``nldt/20-poc-mcp-skills.md``.

Supports MCP Events extension for real-time process notifications.
"""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer

from services.mcp_servers.client import PROCESS_URL
from services.mcp_servers.headers import mcp_auth_headers
from services.mcp_servers.poc_tools import POC_TOOLS
from services.mcp_servers.skills_resources import (
    POC_SKILLS_INSTRUCTIONS,
    SkillsExtension,
    register_poc_skills,
)
from services.mcp_servers.events import (
    EventDeliveryMode,
    EventType,
    register_event_type,
    get_event_bus,
    publish_process_completed,
    register_events_routes,
)

mcp = MCPServer(
    "nldt-poc-mcp",
    instructions=POC_SKILLS_INSTRUCTIONS,
    extensions=[SkillsExtension()],
)
register_poc_skills(mcp)

# Register process completion event type
PROCESS_COMPLETED_EVENT = EventType(
    name="ldt.poc.process.completed",
    description="Notification when a PoC process completes execution",
    input_schema={
        "type": "object",
        "properties": {
            "tool_name": {
                "type": "string",
                "description": "Filter by specific PoC tool name",
            },
            "poc": {
                "type": "string",
                "description": "Filter by PoC identifier",
            },
            "status": {
                "type": "string",
                "enum": ["success", "failed", "partial"],
                "description": "Filter by completion status",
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
            "tool": {
                "type": "string",
                "description": "Name of the tool that was executed",
            },
            "process_id": {
                "type": "string",
                "description": "Underlying process identifier",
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
            "poc": {
                "type": "string",
                "description": "PoC identifier",
            },
            "outputs": {
                "type": "object",
                "description": "Process outputs (if available)",
            },
            "prov": {
                "type": "object",
                "description": "Provenance information",
            },
        },
        "required": ["job_id", "tool", "status"],
    },
    delivery_modes=[EventDeliveryMode.POLL, EventDeliveryMode.STREAM],
)

# Register the event type
register_event_type(PROCESS_COMPLETED_EVENT)


async def _execute_remote(process_id: str, inputs: dict[str, Any]) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=300.0) as client:
        resp = await client.post(
            f"{PROCESS_URL.rstrip('/')}/processes/{process_id}/execution",
            json={"inputs": inputs, "backend": "local"},
            headers=mcp_auth_headers(),
        )
        resp.raise_for_status()
        return resp.json()


def _execute_local(process_id: str, inputs: dict[str, Any]) -> dict[str, Any]:
    from services.process_adapter import jobs as job_store

    return job_store.create_job(process_id, inputs, backend="local")


async def _run_poc_tool(tool_name: str, arguments: dict[str, Any]) -> str:
    import asyncio
    from datetime import datetime, timezone
    
    spec = POC_TOOLS.get(tool_name)
    if spec is None:
        raise ValueError(f"Unknown tool: {tool_name}")
    process_id = spec["process_id"]
    inputs = {k: v for k, v in arguments.items() if v is not None}
    
    start_time = datetime.now(timezone.utc)
    
    if os.environ.get("NLDT_OFFLINE") == "1":
        result = await asyncio.to_thread(_execute_local, process_id, inputs)
    else:
        result = await _execute_remote(process_id, inputs)
    
    end_time = datetime.now(timezone.utc)
    
    payload = {
        "tool": tool_name,
        "processId": process_id,
        "jobId": result.get("jobId"),
        "status": result.get("status"),
        "outputs": result.get("outputs"),
        "prov": result.get("prov"),
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
    }
    
    # Publish process completion event
    publish_process_completed(
        job_id=result.get("jobId", str(uuid.uuid4())),
        process_type=tool_name,
        status=result.get("status", "unknown"),
        poc=tool_name,  # For now, use tool name as POC identifier
        start_time=start_time.isoformat(),
        end_time=end_time.isoformat(),
        artifacts=result.get("artifacts"),
        validation_report=result.get("validation_report"),
    )
    
    # Compact: pretty-print (indent=2) vergroot grote outputs (zones.geojson
    # 7,4 MB) ~5x tot 35 MB — en het JSON-RPC-antwoord (text + structured-
    # content mirror) wordt dan ~73 MB, boven de SSE-event-limieten. Consumers
    # doen json.loads; compact houdt de events protocol-vriendelijk.
    return json.dumps(payload, default=str)


@mcp.tool(name="run_opportunity_map", description=POC_TOOLS["run_opportunity_map"]["description"])
async def run_opportunity_map(
    mode: str = "replay",
    useCase: str | None = None,
    runDir: str | None = None,
) -> str:
    return await _run_poc_tool(
        "run_opportunity_map",
        {"mode": mode, "useCase": useCase, "runDir": runDir},
    )


@mcp.tool(name="fetch_geo_layer", description=POC_TOOLS["fetch_geo_layer"]["description"])
async def fetch_geo_layer(
    source_id: str,
    bbox: str | None = None,
    refresh: bool = False,
    cache_dir: str | None = None,
) -> str:
    return await _run_poc_tool(
        "fetch_geo_layer",
        {"source_id": source_id, "bbox": bbox, "refresh": refresh, "cache_dir": cache_dir},
    )


@mcp.tool(name="run_artifact", description=POC_TOOLS["run_artifact"]["description"])
async def run_artifact(run_dir: str, artifact: str) -> str:
    return await _run_poc_tool("run_artifact", {"run_dir": run_dir, "artifact": artifact})


@mcp.tool(name="gent_life_event_run", description=POC_TOOLS["gent_life_event_run"]["description"])
async def gent_life_event_run(
    mode: str = "replay",
    package: str = "gent-mobiliteit-ondernemer",
    persona: str = "sanne",
) -> str:
    return await _run_poc_tool(
        "gent_life_event_run",
        {"mode": mode, "package": package, "persona": persona},
    )


@mcp.tool(name="veenendaal_gebiedscheck_run", description=POC_TOOLS["veenendaal_gebiedscheck_run"]["description"])
async def veenendaal_gebiedscheck_run(mode: str = "replay") -> str:
    return await _run_poc_tool("veenendaal_gebiedscheck_run", {"mode": mode})


@mcp.tool(name="propose_scenarios", description=POC_TOOLS["propose_scenarios"]["description"])
async def propose_scenarios(
    baselineRunDir: str,
    author: str = "hybrid",
    maxScenarios: int = 10,
) -> str:
    return await _run_poc_tool(
        "propose_scenarios",
        {"baselineRunDir": baselineRunDir, "author": author, "maxScenarios": maxScenarios},
    )


@mcp.tool(name="run_scenario_sweep", description=POC_TOOLS["run_scenario_sweep"]["description"])
async def run_scenario_sweep(
    useCase: str,
    baselineRunDir: str | None = None,
    author: str | None = None,
    scenarioSetPath: str | None = None,
    outDir: str | None = None,
    noH3: bool = True,
) -> str:
    return await _run_poc_tool(
        "run_scenario_sweep",
        {
            "useCase": useCase,
            "baselineRunDir": baselineRunDir,
            "author": author,
            "scenarioSetPath": scenarioSetPath,
            "outDir": outDir,
            "noH3": noH3,
        },
    )


@mcp.tool(name="ask_scan", description=POC_TOOLS["ask_scan"]["description"])
async def ask_scan(
    question: str,
    runDir: str | None = None,
    asker: str = "auto",
) -> str:
    return await _run_poc_tool(
        "ask_scan",
        {"question": question, "runDir": runDir, "asker": asker},
    )


@mcp.tool(name="run_value_scan", description=POC_TOOLS["run_value_scan"]["description"])
async def run_value_scan(
    mode: str = "replay",
    runDir: str | None = None,
) -> str:
    return await _run_poc_tool("run_value_scan", {"mode": mode, "runDir": runDir})


@mcp.tool(name="run_crosstrack", description=POC_TOOLS["run_crosstrack"]["description"])
async def run_crosstrack(
    mode: str = "replay",
    runDir: str | None = None,
    outDir: str | None = None,
) -> str:
    return await _run_poc_tool(
        "run_crosstrack",
        {"mode": mode, "runDir": runDir, "outDir": outDir},
    )


@mcp.tool(name="run_peil_conflict", description=POC_TOOLS["run_peil_conflict"]["description"])
async def run_peil_conflict(
    mode: str = "replay",
    runDir: str | None = None,
    outDir: str | None = None,
    bbox: str | None = None,
    noH3: bool | None = None,
) -> str:
    return await _run_poc_tool(
        "run_peil_conflict",
        {"mode": mode, "runDir": runDir, "outDir": outDir, "bbox": bbox, "noH3": noH3},
    )


@mcp.tool(
    name="run_peil_conflict_live",
    description=POC_TOOLS["run_peil_conflict_live"]["description"],
)
async def run_peil_conflict_live(
    mode: str = "replay",
    runDir: str | None = None,
) -> str:
    return await _run_poc_tool(
        "run_peil_conflict_live",
        {"mode": mode, "runDir": runDir},
    )


@mcp.tool(name="run_peil_whatif", description=POC_TOOLS["run_peil_whatif"]["description"])
async def run_peil_whatif(
    delta_m: float,
    layer: str = "boezem",
    limit: int | None = None,
    scenarioId: str = "whatif",
    applyToLake: bool = True,
) -> str:
    return await _run_poc_tool(
        "run_peil_whatif",
        {
            "delta_m": delta_m,
            "layer": layer,
            "limit": limit,
            "scenarioId": scenarioId,
            "applyToLake": applyToLake,
        },
    )


@mcp.tool(name="run_bp2op_transform", description=POC_TOOLS["run_bp2op_transform"]["description"])
async def run_bp2op_transform(
    mode: str = "replay",
    useCase: str = "eindhoven",
    runDir: str | None = None,
    outDir: str | None = None,
) -> str:
    return await _run_poc_tool(
        "run_bp2op_transform",
        {"mode": mode, "useCase": useCase, "runDir": runDir, "outDir": outDir},
    )


@mcp.tool(name="build_world_scene", description=POC_TOOLS["build_world_scene"]["description"])
async def build_world_scene(scenarioRunDir: str, hitlApproved: bool = False) -> str:
    return await _run_poc_tool(
        "build_world_scene",
        {"scenarioRunDir": scenarioRunDir, "hitlApproved": hitlApproved},
    )


# --- read-only PoC-run-operaties (harness-unificatie M1) -----------------------

from services.process_adapter.poc_readops import (  # noqa: E402
    crosscheck_formal_rule as _crosscheck,
    get_provenance as _get_provenance,
)


@mcp.tool()
async def get_provenance(run_id: str) -> str:
    """Read-only: provenance-entiteiten (prov.json) van een canonieke PoC-run."""
    return json.dumps(_get_provenance(run_id), indent=2, default=str)


@mcp.tool()
async def crosscheck_formal_rule(scenario_run_id: str, formal_rule_id: str) -> str:
    """Read-only: is een FR-* regel daadwerkelijk door de scenario-engine uitgevoerd in deze run?"""
    return json.dumps(_crosscheck(scenario_run_id, formal_rule_id), indent=2, default=str)


# --- MCP Events Extension (SEP-3415) ---

# HTTP-routes voor events/list, events/poll, events/subscribe,
# events/unsubscribe en /health: gedeelde implementatie met correcte
# Starlette Request/Response-handlers via MCPServer.custom_route.
register_events_routes(mcp)


def main() -> None:
    if os.environ.get("NLDT_MCP_TRANSPORT", "stdio") == "streamable-http":
        from services.mcp_servers.http_transport import run_mcp_http

        run_mcp_http(mcp, 8093)
        return
    mcp.run()


if __name__ == "__main__":
    main()
