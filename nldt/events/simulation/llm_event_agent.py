#!/usr/bin/env python3
"""
LLM Event Agent for Rijnland Peil Events

This agent demonstrates how an LLM can consume and process MCP Events
in real-time. The agent:
- Subscribes to peil measurement events
- Analyzes water level trends
- Makes predictions about flood/ingress risks
- Generates action recommendations
- Publishes analysis results as new events

Usage:
    # Run the agent (polls for events)
    python llm_event_agent.py
    
    # With specific LLM provider
    python llm_event_agent.py --llm ollama
    
    # With webhook mode
    python llm_event_agent.py --mode webhook --port 8002

Environment variables:
    NLDT_LLM_PROVIDER: LLM provider (ollama, openai, local)
    NLDT_LLM_MODEL: LLM model name
    NLDT_EVENT_BUS: Event bus type (memory or redis)
    OLLAMA_BASE_URL: Ollama server URL
    OPENAI_API_KEY: OpenAI API key
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# Add nldt to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from services.mcp_servers.events import (
    get_event_bus,
    set_event_bus,
    MemoryEventBus,
    RedisEventBus,
    EventOccurrence,
    create_webhook_signature,
    verify_webhook_signature,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@dataclass
class AnalysisResult:
    """Result of LLM analysis of peil measurements."""
    station_id: str
    timestamp: datetime
    water_level: float
    trend: str  # rising, falling, stable
    risk_level: str  # low, medium, high, critical
    confidence: float  # 0-1
    recommendation: str
    reasoning: str
    threshold_ingress: float = 0.4  # m -mv
    threshold_drought: float = 1.2  # m -mv
    bron: str = "regelgebaseerd"  # of "llm" — eerlijke herkomst voor de UI


@dataclass
class StationState:
    """Tracks state for a station."""
    station_id: str
    measurements: list[dict] = field(default_factory=list)
    current_level: float | None = None
    previous_level: float | None = None
    trend: str = "stable"
    risk_level: str = "low"
    last_analysis: datetime | None = None


class LLMEventAgent:
    """
    LLM Agent that processes peil measurement events.
    
    This agent demonstrates how an LLM can:
    1. Subscribe to MCP Events
    2. Analyze time-series data
    3. Make predictions
    4. Generate recommendations
    5. Publish analysis results
    """

    def __init__(
        self,
        llm_provider: str = "local",
        llm_model: str = "qwen3:8b",
        event_bus: Any = None,
    ):
        self.llm_provider = llm_provider
        self.llm_model = llm_model
        self.event_bus = event_bus or get_event_bus()
        
        # Station state tracking
        self.station_states: dict[str, StationState] = {}
        
        # Initialize LLM client
        self.llm_client = self._init_llm_client()
        
        # Drempels in m -mv op de DIEPTE (consistent met gwt.triggers:
        # depth <= ingress → WaterpumpON, depth >= drought → WaterpumpOFF)
        self.thresholds = {
            "ingress": 0.4,   # m -mv: Waterpump ON
            "drought": 1.2,   # m -mv: Waterpump OFF
            "warning": 0.3,   # m -mv: hoog risico
            "critical": 0.15, # m -mv: water (vrijwel) op maaiveld
        }
        
        logger.info(f"Initialized LLM Event Agent")
        logger.info(f"LLM Provider: {llm_provider}")
        logger.info(f"LLM Model: {llm_model}")

    def _init_llm_client(self):
        """Initialize the LLM client based on provider."""
        if self.llm_provider == "ollama":
            return self._init_ollama_client()
        elif self.llm_provider == "openai":
            return self._init_openai_client()
        else:
            # Local/fallback: use simple analysis without LLM
            return None

    def _init_ollama_client(self):
        """Initialize Ollama client."""
        try:
            import httpx
            base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
            return httpx.AsyncClient(base_url=base_url, timeout=120.0)
        except ImportError:
            logger.warning("httpx not available, using fallback")
            return None

    def _init_openai_client(self):
        """Initialize OpenAI client."""
        try:
            import openai
            api_key = os.environ.get("OPENAI_API_KEY")
            if not api_key:
                logger.warning("OPENAI_API_KEY not set")
                return None
            return openai.AsyncClient(api_key=api_key)
        except ImportError:
            logger.warning("openai not available, using fallback")
            return None

    async def _generate_llm_analysis(
        self,
        station_id: str,
        current_level: float,
        trend: str,
        history: list[dict],
        depth_m_mv: float | None = None,
    ) -> AnalysisResult:
        """
        Generate analysis using LLM (or fallback logic).

        Risico-drempels gelden op de diepte in m -mv (``depth_m_mv``);
        zonder diepte valt de rule-based analyse terug op een band-advies
        zonder drempeluitspraak.
        """
        if self.llm_client:
            # Use LLM for analysis
            return await self._generate_llm_analysis_with_model(
                station_id, current_level, trend, history, depth_m_mv
            )
        else:
            # Fallback: simple rule-based analysis
            return self._generate_rule_based_analysis(
                station_id, current_level, trend, history, depth_m_mv
            )

    async def _generate_llm_analysis_with_model(
        self,
        station_id: str,
        current_level: float,
        trend: str,
        history: list[dict],
        depth_m_mv: float | None = None,
    ) -> AnalysisResult:
        """Generate analysis using the configured LLM."""
        # Prepare prompt
        prompt = self._build_analysis_prompt(station_id, current_level, trend, history,
                                             depth_m_mv)

        try:
            if self.llm_provider == "ollama":
                response = await self._call_ollama(prompt)
            elif self.llm_provider == "openai":
                response = await self._call_openai(prompt)
            else:
                raise ValueError(f"Unknown LLM provider: {self.llm_provider}")

            # Parse response (parse-faal → re-raise → de outer except valt
            # terug op rule-based; bron blijft dan correct "regelgebaseerd")
            return self._parse_llm_response(response, station_id, current_level)

        except Exception as e:
            logger.warning(f"LLM analysis failed: {e}, using fallback")
            return self._generate_rule_based_analysis(
                station_id, current_level, trend, history, depth_m_mv
            )

    def _build_analysis_prompt(
        self,
        station_id: str,
        current_level: float,
        trend: str,
        history: list[dict],
        depth_m_mv: float | None = None,
    ) -> str:
        """Build the prompt for LLM analysis."""
        # Format history
        history_str = "\n".join(
            f"  {m['timestamp']}: {m['water_level']:.3f}m NAP"
            f" (diepte {m.get('depth_m_mv', '?')} m -mv)"
            for m in history[-5:]  # Last 5 measurements
        )

        thresholds = self.thresholds
        depth_str = (
            f"{depth_m_mv:.3f}m onder maaiveld"
            if depth_m_mv is not None
            else "onbekend (geen depth_m_mv in meting — beoordeel op niveau/trend)"
        )

        prompt = f"""Je bent een waterbeheer expert voor Hoogheemraadschap Rijnland.
Analyseer de volgende peilmeting voor station {station_id} en geef een advies.

Huidige meting:
- Waterstand: {current_level:.3f}m NAP
- Diepte: {depth_str}
- Trend: {trend}
- Tijd: {datetime.now(timezone.utc).isoformat()}

Recent verloop (laatste 5 metingen):
{history_str}

Drempels (in m onder maaiveld):
- Ingress (Waterpump ON): {thresholds['ingress']}m
- Droogte (Waterpump OFF): {thresholds['drought']}m

Geef je analyse in JSON formaat:
{{
  "trend": "rising|falling|stable",
  "risk_level": "low|medium|high|critical",
  "confidence": 0.0-1.0,
  "recommendation": "string",
  "reasoning": "string"
}}

Geef ALLEEN het JSON object, zonder andere tekst."""

        return prompt

    async def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API met een verse client per aanroep — de AsyncClient
        van de initializer mag niet hergebruikt worden over verschillende
        event loops heen (loop-thread én llm_test gebruiken eigen loops)."""
        import httpx
        base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                base_url + "/api/chat",
                json={
                    "model": self.llm_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                    "format": "json",
                    "think": False,  # reasoning-models anders leeg met klein budget
                    "options": {"num_predict": 500, "temperature": 0.3},
                },
            )
            response.raise_for_status()
            return response.json()["message"]["content"]

    async def _call_openai(self, prompt: str) -> str:
        """Call OpenAI API."""
        response = await self.llm_client.chat.completions.create(
            model=self.llm_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content

    def _parse_llm_response(
        self, response: str, station_id: str, current_level: float
    ) -> AnalysisResult:
        """Parse LLM response into AnalysisResult."""
        try:
            # Try to extract JSON from response
            if "```json" in response:
                response = response.split("```json")[1].split("```")[0]
            elif "```" in response:
                response = response.split("```")[1].split("```")[0]
            
            data = json.loads(response.strip())

            return AnalysisResult(
                station_id=station_id,
                timestamp=datetime.now(timezone.utc),
                water_level=current_level,
                trend=data.get("trend", "stable"),
                risk_level=data.get("risk_level", "low"),
                confidence=float(data.get("confidence", 0.8)),
                recommendation=data.get("recommendation", ""),
                reasoning=data.get("reasoning", ""),
                threshold_ingress=data.get("threshold_ingress", self.thresholds["ingress"]),
                threshold_drought=data.get("threshold_drought", self.thresholds["drought"]),
                bron="llm",
            )
        except Exception as e:
            # Her-raise: de aanroeper valt terug op rule-based (dan blijft de
            # bron correct "regelgebaseerd" en labelen we geen fallback als LLM)
            logger.warning(f"Failed to parse LLM response: {e}")
            raise

    def _generate_rule_based_analysis(
        self,
        station_id: str,
        current_level: float,
        trend: str,
        history: list[dict],
        depth_m_mv: float | None = None,
    ) -> AnalysisResult:
        """Generate analysis using simple rules (fallback).

        Drempels in m -mv op de diepte (consistent met gwt.triggers:
        depth <= ingress → WaterpumpON, depth >= drought → WaterpumpOFF).
        """
        thresholds = self.thresholds

        if depth_m_mv is None:
            risk_level = "low"
            recommendation = (
                "GEEN DREMPELUITSpraak mogelijk: meting bevat geen depth_m_mv — "
                "monitor op trend."
            )
        elif depth_m_mv <= thresholds["critical"]:
            risk_level = "critical"
            recommendation = (
                "CRITICAL: water tot vrijwel op maaiveld! Waterpomp MAXIMAAL, "
                "noodmaatregelen overwegen."
            )
        elif depth_m_mv <= thresholds["warning"]:
            risk_level = "high"
            recommendation = "HOOG RISICO: Waterpomp AAN, nauwlettend monitoren."
        elif depth_m_mv <= thresholds["ingress"]:
            risk_level = "medium"
            recommendation = "MATIG RISICO: Waterpomp AAN, standaard procedure."
        elif depth_m_mv >= thresholds["drought"]:
            risk_level = "medium"
            recommendation = "DROOGTE RISICO: Waterpomp UIT, vasthouden."
        else:
            risk_level = "low"
            recommendation = "GEEN ACTIE: Normale situatie, continue monitoring."

        # Adjust based on trend
        if trend == "rising" and risk_level == "low":
            risk_level = "medium"
            recommendation += " (stijgende trend, extra alertheid)"
        elif trend == "falling" and risk_level == "medium":
            risk_level = "low"
            recommendation += " (dalende trend, situatie verbetert)"

        return AnalysisResult(
            station_id=station_id,
            timestamp=datetime.now(timezone.utc),
            water_level=current_level,
            trend=trend,
            risk_level=risk_level,
            confidence=0.9,
            recommendation=recommendation,
            reasoning=(f"Waterstand {current_level:.3f}m NAP, diepte "
                       f"{depth_m_mv if depth_m_mv is not None else '?'} m -mv, "
                       f"trend {trend}"),
            threshold_ingress=thresholds["ingress"],
            threshold_drought=thresholds["drought"],
        )

    def update_station_state(
        self,
        station_id: str,
        measurement: dict[str, Any],
    ) -> StationState:
        """Update station state with new measurement."""
        if station_id not in self.station_states:
            self.station_states[station_id] = StationState(station_id=station_id)
        
        state = self.station_states[station_id]
        
        # Add measurement to history
        state.measurements.append(measurement)
        
        # Keep only recent measurements (last 24 hours)
        cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
        state.measurements = [
            m for m in state.measurements
            if datetime.fromisoformat(m["timestamp"].replace("Z", "+00:00")) > cutoff
        ]
        
        # Calculate trend
        if len(state.measurements) >= 2:
            current = measurement["water_level"]
            previous = state.measurements[-2]["water_level"]
            time_diff = (datetime.fromisoformat(measurement["timestamp"].replace("Z", "+00:00")) - 
                        datetime.fromisoformat(state.measurements[-2]["timestamp"].replace("Z", "+00:00"))).total_seconds() / 3600
            
            if time_diff > 0:
                hourly_change = (current - previous) / time_diff
                if hourly_change > 0.01:
                    state.trend = "rising"
                elif hourly_change < -0.01:
                    state.trend = "falling"
                else:
                    state.trend = "stable"
            else:
                state.trend = "stable"
        
        state.current_level = measurement["water_level"]
        state.previous_level = state.measurements[-2]["water_level"] if len(state.measurements) >= 2 else None
        state.last_analysis = datetime.now(timezone.utc)
        
        return state

    async def analyze_measurement(self, measurement: dict[str, Any]) -> AnalysisResult:
        """Analyze a single peil measurement."""
        station_id = measurement["station_id"]
        current_level = measurement["water_level"]
        # Drempels (ingress/drought) gelden in m -mv; gebruik de meegestuurde
        # diepte, of val terug op het niveau zelf (alleen voor trend-analyse).
        depth_m_mv = measurement.get("depth_m_mv", measurement.get("depth"))

        # Update station state
        state = self.update_station_state(station_id, measurement)

        # Generate analysis
        analysis = await self._generate_llm_analysis(
            station_id=station_id,
            current_level=current_level,
            trend=state.trend,
            history=state.measurements,
            depth_m_mv=depth_m_mv,
        )

        # Update state with analysis
        state.risk_level = analysis.risk_level

        return analysis

    async def publish_analysis(self, analysis: AnalysisResult) -> None:
        """Publish analysis result as an MCP Event."""
        measurement = None
        state = self.station_states.get(analysis.station_id)
        if state and state.measurements:
            measurement = state.measurements[-1]

        event_data = {
            "station_id": analysis.station_id,
            "timestamp": analysis.timestamp.isoformat(),
            "water_level": analysis.water_level,
            "depth_m_mv": (measurement or {}).get("depth_m_mv"),
            "trend": analysis.trend,
            "risk_level": analysis.risk_level,
            "confidence": analysis.confidence,
            "recommendation": analysis.recommendation,
            "reasoning": analysis.reasoning,
            "thresholds": {
                "ingress": analysis.threshold_ingress,
                "drought": analysis.threshold_drought,
            },
            "source": "llm_event_agent",
        }
        
        try:
            await self.event_bus.publish("ldt.peil.analysis", event_data)
            logger.debug(f"Published analysis for {analysis.station_id}")
        except Exception as e:
            logger.error(f"Failed to publish analysis: {e}")

    async def process_event(self, event: EventOccurrence) -> None:
        """Process a single event."""
        if event.name != "ldt.peil.measurement":
            logger.debug(f"Ignoring event: {event.name}")
            return
        
        measurement = event.data
        
        logger.info(
            f"Processing measurement: {measurement['station_id']} | "
            f"Level: {measurement['water_level']:.3f}m | "
            f"Quality: {measurement.get('quality', 'unknown')}"
        )
        
        # Analyze measurement
        analysis = await self.analyze_measurement(measurement)
        
        # Publish analysis
        await self.publish_analysis(analysis)
        
        # Log result
        logger.info(
            f"Analysis for {measurement['station_id']}: "
            f"Risk={analysis.risk_level}, Trend={analysis.trend}, "
            f"Recommendation={analysis.recommendation[:50]}..."
        )

    async def poll_events(self, interval: float = 5.0) -> None:
        """Poll for new events and process them."""
        logger.info(f"Starting event polling (interval: {interval}s)")
        
        cursor = None
        
        try:
            while True:
                # Poll for events
                events, next_cursor = await self.event_bus.poll(
                    "ldt.peil.measurement",
                    cursor,
                    limit=10
                )
                
                # Process each event
                for event in events:
                    await self.process_event(event)
                
                # Update cursor
                cursor = next_cursor if events else cursor
                
                # Wait for next interval
                await asyncio.sleep(interval)
                
        except KeyboardInterrupt:
            logger.info("Event polling stopped by user")
        except Exception as e:
            logger.error(f"Polling error: {e}")

    async def run_webhook(self, host: str = "0.0.0.0", port: int = 8002) -> None:
        """Run as a webhook server."""
        from fastapi import FastAPI, Request, HTTPException
        from fastapi.responses import JSONResponse
        
        app = FastAPI(
            title="LLM Event Agent Webhook",
            description="Webhook endpoint for processing MCP Events with LLM",
        )

        WEBHOOK_SECRET = os.environ.get(
            "NLDT_WEBHOOK_SECRET", "default-secret-change-me"
        )
        
        @app.post("/events/{event_type}")
        async def handle_event(
            event_type: str,
            request: Request,
        ):
            # Verify signature
            signature = request.headers.get("mcp-signature")
            if not signature:
                raise HTTPException(status_code=400, detail="Missing signature")
            
            body = await request.body()
            if not verify_webhook_signature(body, signature, WEBHOOK_SECRET):
                raise HTTPException(status_code=401, detail="Invalid signature")
            
            # Parse event
            try:
                event_data = json.loads(body)
            except json.JSONDecodeError:
                raise HTTPException(status_code=400, detail="Invalid JSON")
            
            # Convert to EventOccurrence
            event = EventOccurrence(
                event_id=event_data.get("eventId", ""),
                name=event_data.get("name", event_type),
                timestamp=datetime.fromisoformat(event_data.get("timestamp", "")),
                data=event_data.get("data", {}),
                cursor=event_data.get("cursor", ""),
            )
            
            # Process event
            await self.process_event(event)
            
            return JSONResponse(
                status_code=200,
                content={"status": "processed", "event_id": event.event_id}
            )
        
        @app.get("/health")
        async def health_check():
            return {
                "status": "healthy",
                "stations": len(self.station_states),
                "llm_provider": self.llm_provider,
                "llm_model": self.llm_model,
            }
        
        @app.get("/stats")
        async def get_stats():
            return {
                "stations": len(self.station_states),
                "total_measurements": sum(
                    len(s.measurements) for s in self.station_states.values()
                ),
            }
        
        logger.info(f"Starting webhook server on {host}:{port}")

        import uvicorn
        # uvicorn.run is sync en blokkeert de event loop; binnen asyncio
        # draait de server via Server.serve().
        config = uvicorn.Config(app, host=host, port=port, log_level="info")
        server = uvicorn.Server(config)
        await server.serve()

    async def run(self, mode: str = "poll", **kwargs) -> None:
        """Run the agent in the specified mode."""
        if mode == "poll":
            await self.poll_events(**kwargs)
        elif mode == "webhook":
            await self.run_webhook(**kwargs)
        else:
            raise ValueError(f"Unknown mode: {mode}")


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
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
        "--mode",
        type=str,
        default="poll",
        choices=["poll", "webhook"],
        help="Agent mode",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8002,
        help="Webhook server port",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=5.0,
        help="Polling interval in seconds",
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

    # Configure event bus
    event_bus_type = os.environ.get("NLDT_EVENT_BUS", "memory")
    if event_bus_type == "redis":
        redis_url = os.environ.get("NLDT_REDIS_URL", "redis://localhost:6379/0")
        set_event_bus(RedisEventBus(redis_url))
        logger.info(f"Using Redis event bus: {redis_url}")
    else:
        set_event_bus(MemoryEventBus())
        logger.info("Using in-memory event bus")

    # Create and run agent
    agent = LLMEventAgent(
        llm_provider=args.llm,
        llm_model=args.model,
    )

    logger.info("Starting LLM Event Agent...")
    logger.info(f"Mode: {args.mode}")
    
    try:
        if args.mode == "webhook":
            await agent.run(mode=args.mode, host="0.0.0.0", port=args.port)
        else:
            await agent.run(mode=args.mode, interval=args.poll_interval)
    except KeyboardInterrupt:
        logger.info("Agent stopped by user")
    except Exception as e:
        logger.error(f"Agent error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
