#!/usr/bin/env python3
"""
Rijnland PoC Simulation with MCP Events and LLM

This script sets up and runs a complete simulation demonstrating:
1. Peil measurement generation (simulator)
2. MCP Events publication
3. LLM-based analysis (agent)
4. Real-time processing workflow

Usage:
    # Run complete simulation (all components)
    python run_simulation.py
    
    # Run specific components
    python run_simulation.py --simulator-only
    python run_simulation.py --agent-only
    
    # With specific configuration
    python run_simulation.py --llm ollama --model qwen3:8b --duration 1h
    
    # With webhook mode
    python run_simulation.py --mode webhook --agent-port 8002

Environment variables:
    NLDT_EVENT_BUS: Event bus type (memory or redis)
    NLDT_REDIS_URL: Redis connection URL
    OLLAMA_BASE_URL: Ollama server URL
    OPENAI_API_KEY: OpenAI API key
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

# Add nldt to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@dataclass
class SimulationConfig:
    """Configuration for the simulation."""
    # Simulator settings
    stations: list[str]
    scenario: str
    speed: float
    duration: timedelta | None
    interval: float
    
    # Agent settings
    llm_provider: str
    llm_model: str
    agent_mode: str
    agent_port: int
    
    # Event bus settings
    event_bus: str
    redis_url: str
    
    # Display settings
    verbose: bool
    headless: bool


class SimulationRunner:
    """Runs and coordinates the Rijnland simulation."""

    def __init__(self, config: SimulationConfig):
        self.config = config
        self.processes: list[asyncio.Task] = []
        
        # Import modules — werkt zowel als package (python -m events.simulation.run_simulation)
        # als direct script (python events/simulation/run_simulation.py)
        from services.mcp_servers.events import (
            get_event_bus,
            set_event_bus,
            MemoryEventBus,
            RedisEventBus,
        )
        try:
            from .rijnland_peil_simulator import PeilSimulator, WeatherScenario
            from .llm_event_agent import LLMEventAgent
        except ImportError:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from rijnland_peil_simulator import PeilSimulator, WeatherScenario
            from llm_event_agent import LLMEventAgent
        
        self.PeilSimulator = PeilSimulator
        self.WeatherScenario = WeatherScenario
        self.LLMEventAgent = LLMEventAgent
        self.get_event_bus = get_event_bus
        self.set_event_bus = set_event_bus
        self.MemoryEventBus = MemoryEventBus
        self.RedisEventBus = RedisEventBus

    def configure_event_bus(self):
        """Configure the event bus based on settings."""
        if self.config.event_bus == "redis":
            bus = self.RedisEventBus(self.config.redis_url)
            self.set_event_bus(bus)
            logger.info(f"Using Redis event bus: {self.config.redis_url}")
        else:
            bus = self.MemoryEventBus()
            self.set_event_bus(bus)
            logger.info("Using in-memory event bus")
        
        return bus

    async def run_simulator(self):
        """Run the peil measurement simulator."""
        # Convert scenario string to enum
        try:
            scenario = self.WeatherScenario(self.config.scenario)
        except ValueError:
            logger.warning(f"Unknown scenario: {self.config.scenario}, using normal")
            scenario = self.WeatherScenario.NORMAL
        
        simulator = self.PeilSimulator(
            stations=self.config.stations,
            scenario=scenario,
            speed=self.config.speed,
        )
        
        logger.info(f"Starting simulator with {len(self.config.stations)} stations")
        logger.info(f"Scenario: {scenario.value}, Speed: {self.config.speed}x")
        
        await simulator.run_simulation(
            duration=self.config.duration,
            interval=self.config.interval,
        )

    async def run_agent(self):
        """Run the LLM event agent."""
        agent = self.LLMEventAgent(
            llm_provider=self.config.llm_provider,
            llm_model=self.config.llm_model,
        )
        
        logger.info(f"Starting LLM agent (provider: {self.config.llm_provider}, model: {self.config.llm_model})")
        
        if self.config.agent_mode == "webhook":
            await agent.run(
                mode="webhook",
                host="0.0.0.0",
                port=self.config.agent_port,
            )
        else:
            await agent.run(
                mode="poll",
                interval=5.0,
            )

    async def run_all(self):
        """Run both simulator and agent concurrently."""
        logger.info("Starting Rijnland MCP Events Simulation")
        logger.info("=" * 60)
        
        # Configure event bus
        self.configure_event_bus()
        
        # Create tasks
        simulator_task = asyncio.create_task(self.run_simulator())
        agent_task = asyncio.create_task(self.run_agent())
        
        self.processes = [simulator_task, agent_task]
        
        # Wait for all tasks to complete
        await asyncio.gather(*self.processes, return_exceptions=True)
        
        logger.info("Simulation completed")

    async def run_component(self, component: str):
        """Run a specific component."""
        self.configure_event_bus()
        
        if component == "simulator":
            await self.run_simulator()
        elif component == "agent":
            await self.run_agent()
        else:
            raise ValueError(f"Unknown component: {component}")

    def cleanup(self):
        """Clean up resources."""
        for task in self.processes:
            if not task.done():
                task.cancel()


async def run_web_dashboard():
    """Run a web dashboard that visualizes the simulation live.

    De dashboard-state wordt gevoed door de event bus: een achtergrondtaak
    pollt ``ldt.peil.measurement`` en ``ldt.peil.analysis`` en publiceert
    die naar alle websocket-clients."""
    from fastapi import FastAPI, WebSocket, WebSocketDisconnect
    from fastapi.staticfiles import StaticFiles

    app = FastAPI(title="Rijnland MCP Events Dashboard")

    # Track events
    class DashboardState:
        def __init__(self):
            self.events = []
            self.analyses = []
            self.connections = []

    state = DashboardState()

    async def feed_from_bus():
        """Bus → dashboard-state (achtergrondtaak)."""
        from services.mcp_servers.events import get_event_bus

        bus = get_event_bus()
        cursors = {"ldt.peil.measurement": None, "ldt.peil.analysis": None}
        while True:
            for name, cursor in cursors.items():
                try:
                    events, next_cursor = await bus.poll(name, cursor, limit=10)
                except Exception:  # noqa: BLE001 — ongeregistreerd type e.d.
                    continue
                cursors[name] = next_cursor if events else cursor
                for event in events:
                    if name == "ldt.peil.analysis":
                        state.analyses.append(event.to_dict())
                    else:
                        state.events.append(event.to_dict())
                    for ws in list(state.connections):
                        try:
                            await ws.send_json({"type": "event", "event": event.to_dict()})
                        except Exception:  # noqa: BLE001
                            pass
            await asyncio.sleep(1.0)

    feeder = asyncio.create_task(feed_from_bus())

    # WebSocket endpoint
    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        await websocket.accept()
        state.connections.append(websocket)

        try:
            # Send current state
            await websocket.send_json({
                "type": "state",
                "events": state.events[-10:],
                "analyses": state.analyses[-10:],
            })

            # Keep connection alive
            while True:
                await asyncio.sleep(1)
        except WebSocketDisconnect:
            if websocket in state.connections:
                state.connections.remove(websocket)

    # API endpoints
    @app.get("/events")
    async def get_events():
        return {"events": state.events[-50:]}

    @app.get("/analyses")
    async def get_analyses():
        return {"analyses": state.analyses[-50:]}

    # Mount static files
    static_dir = Path(__file__).parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/")
    async def dashboard():
        return {
            "message": "Rijnland MCP Events Dashboard",
            "docs": "/docs",
            "websocket": "/ws",
            "events_api": "/events",
            "analyses_api": "/analyses",
        }

    import uvicorn
    logger.info("Starting dashboard on http://localhost:8003")
    # uvicorn.run is sync en blokkeert de event loop; binnen asyncio
    # draait de server via Server.serve().
    config = uvicorn.Config(app, host="0.0.0.0", port=8003, log_level="info")
    server = uvicorn.Server(config)
    try:
        await server.serve()
    finally:
        feeder.cancel()


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    
    # Simulator settings
    parser.add_argument(
        "--stations",
        type=str,
        default="026-105-00003_GH1,026-105-00003_TWG,026-105-00007_GH1",
        help="Comma-separated list of station IDs (echte logger-codes uit het archief)",
    )
    parser.add_argument(
        "--scenario",
        type=str,
        default="normal",
        help="Weather scenario (normal, rain, drought, storm, heatwave)",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=10.0,
        help="Simulation speed multiplier (1.0 = real-time)",
    )
    parser.add_argument(
        "--duration",
        type=str,
        default="5m",
        help="Duration of simulation (e.g., 5m, 1h, 2h30m)",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=5.0,
        help="Measurement interval in minutes",
    )
    
    # Agent settings
    parser.add_argument(
        "--llm",
        type=str,
        default="local",
        choices=["ollama", "openai", "local"],
        help="LLM provider to use",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="qwen3:8b",
        help="LLM model name",
    )
    parser.add_argument(
        "--agent-mode",
        type=str,
        default="poll",
        choices=["poll", "webhook"],
        help="Agent mode",
    )
    parser.add_argument(
        "--agent-port",
        type=int,
        default=8002,
        help="Agent webhook port",
    )
    
    # Event bus settings
    parser.add_argument(
        "--event-bus",
        type=str,
        default="memory",
        choices=["memory", "redis"],
        help="Event bus type",
    )
    parser.add_argument(
        "--redis-url",
        type=str,
        default="redis://localhost:6379/0",
        help="Redis connection URL",
    )
    
    # Mode settings
    parser.add_argument(
        "--simulator-only",
        action="store_true",
        help="Run only the simulator",
    )
    parser.add_argument(
        "--agent-only",
        action="store_true",
        help="Run only the agent",
    )
    parser.add_argument(
        "--dashboard",
        action="store_true",
        help="Run web dashboard (http://localhost:8003) alongside the simulation",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging",
    )
    
    args = parser.parse_args()
    
    # Configure logging
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Parse duration
    duration = None
    if args.duration:
        try:
            parts = args.duration.lower()
            if "h" in parts and "m" in parts:
                hours = int(parts.split("h")[0])
                minutes = int(parts.split("h")[1].split("m")[0])
                duration = timedelta(hours=hours, minutes=minutes)
            elif "h" in parts:
                hours = int(parts.split("h")[0])
                duration = timedelta(hours=hours)
            elif "m" in parts:
                minutes = int(parts.split("m")[0])
                duration = timedelta(minutes=minutes)
        except ValueError:
            logger.warning(f"Invalid duration format: {args.duration}, using 5 minutes")
            duration = timedelta(minutes=5)
    
    # Create configuration
    config = SimulationConfig(
        stations=args.stations.split(","),
        scenario=args.scenario,
        speed=args.speed,
        duration=duration,
        interval=args.interval,
        llm_provider=args.llm,
        llm_model=args.model,
        agent_mode=args.agent_mode,
        agent_port=args.agent_port,
        event_bus=args.event_bus,
        redis_url=args.redis_url,
        verbose=args.verbose,
        headless=False,
    )
    
    # Create runner
    runner = SimulationRunner(config)

    try:
        if args.dashboard:
            # Dashboard draait naast simulator + agent op dezelfde event bus
            await asyncio.gather(run_web_dashboard(), runner.run_all())
        elif args.simulator_only:
            await runner.run_component("simulator")
        elif args.agent_only:
            await runner.run_component("agent")
        else:
            await runner.run_all()
    except KeyboardInterrupt:
        logger.info("Simulation stopped by user")
        runner.cleanup()
    except Exception as e:
        logger.error(f"Simulation error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
