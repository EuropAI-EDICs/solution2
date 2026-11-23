#!/usr/bin/env python3
"""
Rijnland Peil Simulator - MCP Events Edition

This simulator generates realistic water level measurements for Rijnland
peil (groundwater) stations and publishes them as MCP Events.

The simulator can:
- Generate realistic peil data based on weather patterns
- Simulate rain events and their impact on water levels
- Publish events to the MCP Event Bus
- Run in real-time or accelerated mode

Usage:
    # Real-time simulation (1x speed)
    python rijnland_peil_simulator.py
    
    # Accelerated simulation (10x speed)
    python rijnland_peil_simulator.py --speed 10
    
    # Simulate specific weather scenario
    python rijnland_peil_simulator.py --scenario rain
    
    # With custom stations
    python rijnland_peil_simulator.py --stations STATION_001,STATION_002

Environment variables:
    NLDT_EVENT_BUS: Event bus type (memory or redis)
    NLDT_REDIS_URL: Redis connection URL
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any

# Add nldt to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from services.mcp_servers.events import (
    get_event_bus,
    set_event_bus,
    MemoryEventBus,
    RedisEventBus,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class WeatherScenario(str, Enum):
    """Weather scenarios for simulation."""
    NORMAL = "normal"
    RAIN = "rain"
    DROUGHT = "drought"
    STORM = "storm"
    HEATWAVE = "heatwave"


# Echte Rijnland logger-codes uit het batch-archief (data/gwt/gwt.json);
# live events schrijven alléén in het bestaande archief, dus gesimuleerde
# stations moeten echt bestaan. surface = maaiveld (m NAP), verzonnen maar
# plausibel; base_level = surface − typische polderdiepte (~0.8 m -mv).
REAL_STATIONS = [
    "026-105-00003_GH1",
    "026-105-00003_TWG",
    "026-105-00007_GH1",
    "026-105-00007_TWG",
    "026-105-00008_GH1",
]

# Station metadata (name, maaiveld m NAP, base water level m NAP, volatility)
STATION_METADATA = {
    "026-105-00003_GH1": {"name": "Put 026-105-00003 (GH1)", "surface_level": 0.3,
                          "base_level": -0.5, "volatility": 0.1},
    "026-105-00003_TWG": {"name": "Put 026-105-00003 (TWG)", "surface_level": 0.3,
                          "base_level": -0.6, "volatility": 0.08},
    "026-105-00007_GH1": {"name": "Put 026-105-00007 (GH1)", "surface_level": 0.1,
                          "base_level": -0.7, "volatility": 0.12},
    "026-105-00007_TWG": {"name": "Put 026-105-00007 (TWG)", "surface_level": 0.1,
                          "base_level": -0.8, "volatility": 0.15},
    "026-105-00008_GH1": {"name": "Put 026-105-00008 (GH1)", "surface_level": 0.5,
                          "base_level": -0.4, "volatility": 0.1},
}


class PeilSimulator:
    """Simulates water level measurements for Rijnland stations."""

    def __init__(
        self,
        stations: list[str] | None = None,
        scenario: WeatherScenario = WeatherScenario.NORMAL,
        speed: float = 1.0,
        event_bus: Any = None,
    ):
        self.stations = stations or REAL_STATIONS[:3]  # Default: first 3 stations
        self.scenario = scenario
        self.speed = speed
        self.event_bus = event_bus or get_event_bus()
        
        # Initialize station state
        self.station_state: dict[str, dict] = {}
        for station in self.stations:
            metadata = STATION_METADATA.get(station, {})
            self.station_state[station] = {
                "current_level": metadata.get("base_level", -0.5),
                "trend": 0,  # 0 = stable, + = rising, - = falling
                "last_measurement": datetime.now(timezone.utc),
                "metadata": metadata,
            }
        
        # Scenario-specific parameters
        self.scenario_params = self._get_scenario_params(scenario)
        
        # Weather state
        self.weather_state = {
            "rain_intensity": 0.0,  # mm/hour
            "temperature": 15.0,    # °C
            "evaporation": 0.0,    # mm/hour
        }
        
        logger.info(f"Initialized simulator with {len(self.stations)} stations")
        logger.info(f"Scenario: {scenario.value}")
        logger.info(f"Speed: {speed}x")

    def _get_scenario_params(self, scenario: WeatherScenario) -> dict:
        """Get scenario-specific parameters."""
        params = {
            WeatherScenario.NORMAL: {
                "rain_probability": 0.1,
                "rain_intensity": (0.5, 2.0),  # mm/hour
                "temp_range": (10, 20),  # °C
                "evaporation": (0.1, 0.3),  # mm/hour
                "volatility": 1.0,
            },
            WeatherScenario.RAIN: {
                "rain_probability": 0.8,
                "rain_intensity": (2.0, 5.0),  # mm/hour
                "temp_range": (8, 15),  # °C
                "evaporation": (0.0, 0.1),  # mm/hour
                "volatility": 1.5,
            },
            WeatherScenario.DROUGHT: {
                "rain_probability": 0.05,
                "rain_intensity": (0.1, 0.5),  # mm/hour
                "temp_range": (25, 35),  # °C
                "evaporation": (0.5, 1.0),  # mm/hour
                "volatility": 0.5,
            },
            WeatherScenario.STORM: {
                "rain_probability": 0.9,
                "rain_intensity": (5.0, 10.0),  # mm/hour
                "temp_range": (5, 12),  # °C
                "evaporation": (0.0, 0.1),  # mm/hour
                "volatility": 2.0,
            },
            WeatherScenario.HEATWAVE: {
                "rain_probability": 0.0,
                "rain_intensity": (0.0, 0.0),  # mm/hour
                "temp_range": (30, 40),  # °C
                "evaporation": (1.0, 2.0),  # mm/hour
                "volatility": 0.3,
            },
        }
        return params.get(scenario, params[WeatherScenario.NORMAL])

    def set_scenario(self, scenario: WeatherScenario) -> None:
        """Wissel scenario en bijbehorende parameters (geldt voor de
        volgende meting); gebruikt door de interactieve live-server."""
        self.scenario = scenario
        self.scenario_params = self._get_scenario_params(scenario)

    def update_weather(self) -> None:
        """Update weather state based on scenario."""
        params = self.scenario_params
        
        # Random weather changes
        if random.random() < params["rain_probability"]:
            self.weather_state["rain_intensity"] = random.uniform(
                params["rain_intensity"][0], params["rain_intensity"][1]
            )
        else:
            self.weather_state["rain_intensity"] = 0.0
        
        self.weather_state["temperature"] = random.uniform(
            params["temp_range"][0], params["temp_range"][1]
        )
        
        self.weather_state["evaporation"] = random.uniform(
            params["evaporation"][0], params["evaporation"][1]
        )

    def calculate_water_level_change(
        self, station: str, time_step: timedelta
    ) -> float:
        """Calculate water level change for a station."""
        state = self.station_state[station]
        metadata = state["metadata"]
        params = self.scenario_params
        
        # Time step in hours
        hours = time_step.total_seconds() / 3600
        
        # Base volatility
        volatility = metadata.get("volatility", 0.1) * params.get("volatility", 1.0)
        
        # Rain impact (positive change)
        rain_change = self.weather_state["rain_intensity"] * 0.001 * hours  # mm → m
        
        # Evaporation impact (negative change)
        evap_change = -self.weather_state["evaporation"] * 0.001 * hours  # mm → m
        
        # Random fluctuation
        random_change = random.normalvariate(0, volatility * 0.01)
        
        # Total change
        total_change = rain_change + evap_change + random_change
        
        return total_change

    def generate_measurement(self, station: str) -> dict[str, Any]:
        """Generate a single measurement for a station."""
        state = self.station_state[station]
        metadata = state["metadata"]

        # Calculate new water level
        time_step = datetime.now(timezone.utc) - state["last_measurement"]
        change = self.calculate_water_level_change(station, time_step)
        new_level = state["current_level"] + change

        # Update state
        state["current_level"] = new_level
        state["last_measurement"] = datetime.now(timezone.utc)

        # Determine quality
        quality = "validated"
        if abs(change) > 0.2:  # Large change
            quality = "raw"

        # water_level in m NAP + afgeleide diepte in m -mv voor de GWT-keten
        surface_level = metadata.get("surface_level", 0.0)

        return {
            "station_id": station,
            "water_level": round(new_level, 3),
            "surface_level": surface_level,
            "depth_m_mv": round(surface_level - new_level, 3),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "quality": quality,
            "source": "rijnland_peil_simulator",
            "metadata": {
                "station_name": metadata.get("name", station),
                "scenario": self.scenario.value,
                "rain_intensity_mm_h": round(self.weather_state["rain_intensity"], 2),
                "temperature_c": round(self.weather_state["temperature"], 1),
                "evaporation_mm_h": round(self.weather_state["evaporation"], 2),
            },
        }

    async def publish_measurement(self, measurement: dict[str, Any]) -> None:
        """Publish a measurement as an MCP Event."""
        try:
            await self.event_bus.publish("ldt.peil.measurement", measurement)
            logger.debug(f"Published measurement for {measurement['station_id']}")
        except Exception as e:
            logger.error(f"Failed to publish measurement: {e}")

    async def generate_measurements(
        self, force_rain: float | None = None
    ) -> list[dict[str, Any]]:
        """Generate measurements for all stations.

        ``force_rain`` overschrijft de scenario-regen voor deze ronde
        (gecontroleerde piekbui in de live-server)."""
        self.update_weather()
        if force_rain is not None:
            self.weather_state["rain_intensity"] = force_rain

        measurements = []
        for station in self.stations:
            measurement = self.generate_measurement(station)
            measurements.append(measurement)
            
            # Publish immediately
            await self.publish_measurement(measurement)
        
        return measurements

    async def run_simulation(
        self,
        duration: timedelta | None = None,
        interval: float = 15.0,  # minutes
    ) -> None:
        """Run the simulation for a specified duration."""
        logger.info(f"Starting simulation with {len(self.stations)} stations")
        logger.info(f"Interval: {interval} minutes, Duration: {duration}")
        
        start_time = datetime.now(timezone.utc)
        
        try:
            while duration is None or (datetime.now(timezone.utc) - start_time) < duration:
                # Generate and publish measurements
                measurements = await self.generate_measurements()
                
                # Log summary
                avg_level = sum(m["water_level"] for m in measurements) / len(measurements)
                rain = self.weather_state["rain_intensity"]
                
                logger.info(
                    f"[{datetime.now(timezone.utc).isoformat()}] "
                    f"Generated {len(measurements)} measurements | "
                    f"Avg level: {avg_level:.3f}m | "
                    f"Rain: {rain:.1f}mm/h | "
                    f"Temp: {self.weather_state['temperature']:.1f}°C"
                )
                
                # Wait for next interval (adjusted by speed)
                actual_interval = interval * 60 / self.speed  # minuten → seconden
                if actual_interval > 0:
                    await asyncio.sleep(actual_interval)
                
        except KeyboardInterrupt:
            logger.info("Simulation stopped by user")
        except Exception as e:
            logger.error(f"Simulation error: {e}")


class RainEventSimulator:
    """Simulates a specific rain event with increasing intensity."""

    def __init__(
        self,
        stations: list[str],
        duration: timedelta = timedelta(hours=2),
        peak_intensity: float = 10.0,  # mm/hour
        speed: float = 1.0,
        event_bus: Any = None,
    ):
        self.stations = stations
        self.duration = duration
        self.peak_intensity = peak_intensity
        self.speed = speed
        self.event_bus = event_bus or get_event_bus()

        self.simulator = PeilSimulator(
            stations=stations,
            scenario=WeatherScenario.STORM,
            event_bus=self.event_bus,
        )

    async def run_rain_event(self, interval: float = 5.0) -> None:
        """Simulate a rain event with increasing and decreasing intensity.

        ``interval`` is de stap in minuten (simulatietijd), gedeeld door
        ``speed`` voor de werkelijke slaaptijd."""
        start_time = datetime.now(timezone.utc)
        end_time = start_time + self.duration

        logger.info(f"Starting rain event simulation (duration: {self.duration})")

        # Ramp up
        while datetime.now(timezone.utc) < end_time:
            elapsed = (datetime.now(timezone.utc) - start_time).total_seconds() / 3600
            total_hours = self.duration.total_seconds() / 3600

            # Intensity curve (0 to peak to 0)
            if elapsed < total_hours / 2:
                intensity = self.peak_intensity * (elapsed / (total_hours / 2))
            else:
                intensity = self.peak_intensity * (2 - (elapsed / (total_hours / 2)))

            self.simulator.weather_state["rain_intensity"] = intensity

            await self.simulator.generate_measurements()

            logger.info(
                f"Rain event: {elapsed:.1f}h/{total_hours:.1f}h | "
                f"Intensity: {intensity:.1f}mm/h"
            )

            await asyncio.sleep(interval * 60 / self.speed)
        
        logger.info("Rain event simulation completed")


async def main():
    """Main entry point for the simulator."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stations",
        type=str,
        default=None,
        help="Comma-separated list of station IDs (default: first 3 real archive codes)",
    )
    parser.add_argument(
        "--scenario",
        type=WeatherScenario,
        default=WeatherScenario.NORMAL,
        choices=list(WeatherScenario),
        help="Weather scenario to simulate",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="Simulation speed multiplier (1.0 = real-time)",
    )
    parser.add_argument(
        "--duration",
        type=str,
        default="1h",
        help="Duration of simulation (e.g., 1h, 30m, 2h30m)",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=15.0,
        help="Measurement interval in minutes",
    )
    parser.add_argument(
        "--rain-event",
        action="store_true",
        help="Simulate a specific rain event",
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
            logger.warning(f"Invalid duration format: {args.duration}, using 1 hour")
            duration = timedelta(hours=1)

    # Parse stations
    stations = args.stations.split(",") if args.stations else None

    # Run simulation
    if args.rain_event:
        simulator = RainEventSimulator(
            stations=stations or REAL_STATIONS[:3],
            duration=duration or timedelta(hours=2),
            peak_intensity=10.0,
            speed=args.speed,
        )
        await simulator.run_rain_event(interval=args.interval)
    else:
        simulator = PeilSimulator(
            stations=stations,
            scenario=args.scenario,
            speed=args.speed,
        )
        await simulator.run_simulation(
            duration=duration,
            interval=args.interval,
        )


if __name__ == "__main__":
    asyncio.run(main())
