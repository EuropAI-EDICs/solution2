"""Bedieningslogica voor de interactieve kaart-simulatie (stdlib-only).

De controller omklem PeilSimulator + LLMEventAgent met een beheerste
simulatieloop en een thread-safe snapshot voor de HTTP-API. Netwerkcode
hoort hier niet: die zit in kaart_server.py.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Any

SIM_DIR = Path(__file__).resolve().parent
NLDT_ROOT = SIM_DIR.parent.parent
DEFAULT_ARCHIVE = NLDT_ROOT.parent / "poc-rijnland-gwt" / "data" / "gwt" / "gwt.json"
for _p in (str(SIM_DIR), str(NLDT_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from llm_event_agent import LLMEventAgent  # noqa: E402
from kaart_demo import load_station_coords  # noqa: E402
from rijnland_peil_simulator import (  # noqa: E402
    PeilSimulator,
    STATION_METADATA,
    WeatherScenario,
)
from services.mcp_servers.events import (  # noqa: E402
    MemoryEventBus,
    get_event_bus,
    set_event_bus,
)

logger = logging.getLogger(__name__)

SCENARIOS = [s.value for s in WeatherScenario]
MIN_TEMPO, MAX_TEMPO = 1.0, 600.0
BUI_CURVE = [0.0, 4.0, 8.0, 10.0, 6.0, 2.0]  # piek 10 mm/u in ronde 4
BUI_ROUNDES = len(BUI_CURVE)
BUI_PIEK_MM_U = max(BUI_CURVE)
ANALYSE_BUDGET_PER_RONDE = 3  # LLM-analyses per ronde, roulerend over stations
MEET_TYPES = ("ldt.peil.measurement", "ldt.peil.analysis")


class FoutArgument(ValueError):
    """Ongeldige API-input → HTTP 400."""


class BuiActief(RuntimeError):
    """Piekbui al actief → HTTP 409."""


class SimulatieController:
    """Bestuurt simulator + agent en houdt thread-safe simulatiestatus."""

    def __init__(
        self,
        *,
        stations: list[str] | None = None,
        station_aantal: int = 3,
        scenario: str = "rain",
        tempo: float = 60.0,
        interval_min: float = 5.0,
        start_depth: float = 0.45,
        archive: Path = DEFAULT_ARCHIVE,
        llm_provider: str = "local",
        llm_model: str | None = None,
    ):
        if scenario not in SCENARIOS:
            raise FoutArgument(f"onbekend scenario: {scenario}")
        if not MIN_TEMPO <= float(tempo) <= MAX_TEMPO:
            raise FoutArgument(f"tempo buiten {MIN_TEMPO}–{MAX_TEMPO}")

        self._lock = threading.Lock()
        set_event_bus(MemoryEventBus())
        self._bus = get_event_bus()

        self.llm_provider = llm_provider
        self._model_param = llm_model or "nemotron-3.5-lightning:latest"
        self.llm_model = (llm_model if llm_provider != "local"
                          else "regelgebaseerd")
        self._start_depth = start_depth
        self._coords = load_station_coords(archive, self._pool_codes(archive))
        self._pool = sorted(self._coords.keys())

        if stations is None:
            n = int(station_aantal)
            if not 1 <= n <= len(self._pool):
                raise FoutArgument(
                    f"station_aantal moet tussen 1 en {len(self._pool)} liggen")
            stations = self._pool[:n]
        stations = list(stations)
        self.station_aantal = len(stations)

        self._sim = PeilSimulator(
            stations=stations, scenario=WeatherScenario(scenario), speed=1.0
        )
        # Demo-start dicht boven de ingress-drempel, zoals in kaart_demo.py
        for code in stations:
            surface = STATION_METADATA.get(code, {}).get("surface_level", 0.0)
            self._sim.station_state[code]["current_level"] = round(
                surface - start_depth, 3
            )
        self._agent = LLMEventAgent(
            llm_provider=llm_provider, llm_model=self._model_param,
        )
        self._cursors: dict[str, str | None] = {t: None for t in MEET_TYPES}
        self._series: dict[str, list[dict[str, Any]]] = {}
        self._analyses: dict[str, dict[str, Any]] = {}
        self._laatste_meting: dict[str, Any] | None = None
        self._log: list[dict[str, str]] = []
        self._tellingen = {"metingen": 0, "analyses": 0}
        self._analyse_wijzer = 0

        self.stations = stations
        self.scenario = scenario
        self.tempo = float(tempo)
        self.interval_min = float(interval_min)
        self.ronde = 0
        self._draait = False
        self._thread: threading.Thread | None = None
        self._bui_ronde: int | None = None
        self._pending_scenario: str | None = None
        self._regen = 0.0
        self._regen_hist: list[float] = []

    @staticmethod
    def _pool_codes(archive: Path) -> list[str]:
        """Alle logger-codes in het archief — de stationspool."""
        doc = json.loads(Path(archive).read_text(encoding="utf-8"))
        return sorted(doc.get("loggers", {}).keys())

    async def step(self) -> int:
        """Eén simulatieronde: metingen genereren en de agent laten
        analyseren. De loop én de tests gebruiken dezezelfde stap."""
        with self._lock:
            self.ronde += 1
            bui = self._bui_ronde
        force_rain = self._bui_regen(bui) if bui is not None else None

        await self._sim.generate_measurements(force_rain=force_rain)

        with self._lock:
            actieve = list(self.stations)
            wijzer = self._analyse_wijzer
        budget = min(ANALYSE_BUDGET_PER_RONDE, len(actieve))
        te_analyseren = {actieve[(wijzer + k) % len(actieve)]
                         for k in range(budget)}
        with self._lock:
            self._analyse_wijzer = (wijzer + budget) % len(actieve)

        events, self._cursors["ldt.peil.measurement"] = await self._bus.poll(
            "ldt.peil.measurement", self._cursors["ldt.peil.measurement"], limit=100
        )
        for event in events:
            data = event.data
            self._series.setdefault(data["station_id"], []).append({
                "t": data["timestamp"][11:19],
                "level": data["water_level"],
                "depth": data["depth_m_mv"],
            })
            self._tellingen["metingen"] += 1
            self._log_append(
                "meting", data["station_id"],
                f"{data['water_level']:+.3f} m NAP ({data['depth_m_mv']} m -mv)",
                tijd=data["timestamp"][11:19],
            )
            self._laatste_meting = data
            if data["station_id"] in te_analyseren:
                await self._agent.process_event(event)

        analyses, self._cursors["ldt.peil.analysis"] = await self._bus.poll(
            "ldt.peil.analysis", self._cursors["ldt.peil.analysis"], limit=100
        )
        for analyse in analyses:
            self._analyses[analyse.data["station_id"]] = analyse.data
            self._tellingen["analyses"] += 1
            risk = analyse.data.get("risk_level", "low")
            soort = "waarschuwing" if risk in ("high", "critical") else "analyse"
            self._log_append(
                soort, analyse.data["station_id"],
                analyse.data.get("recommendation", ""), risk=risk,
            )

        with self._lock:
            self._regen = self._sim.weather_state["rain_intensity"]
            self._regen_hist.append(self._regen)
            if bui is not None:
                self._bui_ronde += 1
                if self._bui_ronde >= BUI_ROUNDES:
                    self._bui_ronde = None
                    if self._pending_scenario:
                        self._pas_scenario_toe(self._pending_scenario)
        return self.ronde

    def _log_append(self, soort: str, station: str, tekst: str, *,
                    tijd: str | None = None, risk: str | None = None) -> None:
        """Voeg een gebeurtenis toe aan het (begrensde) pagina-log."""
        import datetime as _dt
        entry = {
            "tijd": tijd or _dt.datetime.now(_dt.timezone.utc).strftime("%H:%M:%S"),
            "soort": soort,
            "station": station,
            "tekst": tekst[:160],
        }
        if risk:
            entry["risk"] = risk
        self._log.append(entry)
        if len(self._log) > 200:
            del self._log[:-100]

    def llm_status(self) -> dict[str, Any]:
        """Ollama-status voor de statuschip op de pagina (stdlib-ping)."""
        info: dict[str, Any] = {
            "provider": self.llm_provider,
            "model": self.llm_model,
        }
        if self.llm_provider == "local":
            info.update({"online": True, "regelgebaseerd": True})
            return info
        base = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
        try:
            import urllib.request as _ur
            with _ur.urlopen(f"{base}/api/tags", timeout=3) as resp:
                modellen = [m.get("name") for m in json.loads(
                    resp.read().decode()).get("models", [])]
            info.update({"online": True, "beschikbaar": self.llm_model in modellen})
        except Exception:  # noqa: BLE001 — status mag nooit een ronde breken
            info.update({"online": False, "beschikbaar": False})
        return info

    async def llm_test(self) -> dict[str, Any]:
        """Forceer één analyse op de laatste meting (Test LLM-knop)."""
        with self._lock:
            meting = dict(self._laatste_meting) if self._laatste_meting else None
        if not meting:
            raise FoutArgument("geen meting beschikbaar — start de simulatie eerst")
        resultaat = await self._agent.analyze_measurement(meting)
        if resultaat.bron == "llm":
            model = f"{self.llm_model} ({self.llm_provider})"
        else:
            model = ("regelgebaseerd" if self.llm_provider == "local"
                     else f"regelgebaseerd — LLM-route faalde, zie serverlog")
        return {
            "station": resultaat.station_id,
            "risk": resultaat.risk_level,
            "trend": resultaat.trend,
            "advies": resultaat.recommendation,
            "reden": resultaat.reasoning,
            "model": model,
        }

    def start(self) -> None:
        """Start de simulatieloop in een eigen thread (idempotent;
        herstart na crash of pauze)."""
        with self._lock:
            self._draait = True
            if self._thread and self._thread.is_alive():
                return  # bestaande thread hervat zelf (ook na pauze)
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def pause(self) -> None:
        """Pauzeer: de loop stopt na de huidige stap; staat blijft staan."""
        with self._lock:
            self._draait = False

    def set_stations(self, aantal: int) -> int:
        """Kies n stations uit de archive-pool en herbouw de simulator."""
        n = int(aantal)
        if not 1 <= n <= len(self._pool):
            raise FoutArgument(
                f"aantal stations moet tussen 1 en {len(self._pool)} liggen")
        with self._lock:
            self.station_aantal = n
            self.stations = self._pool[:n]
        self._herbouw_simulator()
        return n

    def _herbouw_simulator(self) -> None:
        """Simulator + agent opnieuw opbouwen voor de actieve stations
        (cursors/series/log blijven staan — geen dubbele tellingen)."""
        self._sim = PeilSimulator(
            stations=list(self.stations),
            scenario=WeatherScenario(self.scenario),
            speed=1.0,
        )
        for code in self.stations:
            surface = STATION_METADATA.get(code, {}).get("surface_level", 0.0)
            self._sim.station_state[code]["current_level"] = round(
                surface - self._start_depth, 3
            )
        self._agent = LLMEventAgent(
            llm_provider=self.llm_provider, llm_model=self._model_param,
        )

    def set_tempo(self, value: float) -> float:
        v = float(value)
        if not MIN_TEMPO <= v <= MAX_TEMPO:
            raise FoutArgument(f"tempo moet tussen {MIN_TEMPO} en {MAX_TEMPO} liggen")
        with self._lock:
            self.tempo = v
        return v

    def set_scenario(self, name: str) -> str:
        if name not in SCENARIOS:
            raise FoutArgument(f"onbekend scenario: {name}")
        with self._lock:
            self._pending_scenario = name
            if self._bui_ronde is None:
                self._pas_scenario_toe(name)
            self.scenario = name  # de knop toont de keuze direct
        return name

    def _pas_scenario_toe(self, name: str) -> None:
        """Wissel de simulatorparameters (geldt vanaf de volgende ronde)."""
        self._sim.set_scenario(WeatherScenario(name))
        self._pending_scenario = None

    def inject_bui(self) -> dict:
        """Start een piekbui van BUI_ROUNDES rondes met vaste curve."""
        with self._lock:
            if self._bui_ronde is not None:
                raise BuiActief("er is al een piekbui actief")
            self._bui_ronde = 0
        return {"rondes": BUI_ROUNDES, "piek_mm_u": BUI_PIEK_MM_U}

    def _bui_regen(self, ronde_in_bui: int) -> float:
        """Vaste piekbui-curve: op naar 10 mm/u (ronde 4), daarna af."""
        return BUI_CURVE[ronde_in_bui]

    def _loop(self) -> None:
        async def loop():
            while True:
                with self._lock:
                    if not self._draait:
                        return
                try:
                    await self.step()
                except Exception:  # noqa: BLE001 — mislukte ronde doodt de loop niet
                    logger.exception("simulatieronde faalde")
                with self._lock:
                    if not self._draait:
                        return
                    slaap = self.interval_min * 60 / self.tempo
                if slaap > 0:
                    await asyncio.sleep(slaap)

        asyncio.run(loop())

    def snapshot(self) -> dict[str, Any]:
        """Thread-safe state-dict voor /api/state."""
        with self._lock:
            stations = []
            for code in self.stations:
                coords = self._coords.get(code, {})
                serie = list(self._series.get(code, []))
                laatste = serie[-1] if serie else None
                analyse = self._analyses.get(code) or {}
                stations.append({
                    "code": code,
                    "naam": coords.get("name", code),
                    "polder": coords.get("polder", ""),
                    "lat": coords.get("lat"),
                    "lon": coords.get("lon"),
                    "serie": serie,
                    "laatste": (None if laatste is None else {
                        "level": laatste["level"],
                        "depth": laatste["depth"],
                        "tijdstip": laatste["t"],
                        "trend": analyse.get("trend"),
                        "risk": analyse.get("risk_level"),
                        "advies": analyse.get("recommendation"),
                        "reden": analyse.get("reasoning"),
                    }),
                })
            return {
                "ronde": self.ronde,
                "draait": self._draait,
                "scenario": self.scenario,
                "tempo": self.tempo,
                "interval_min": self.interval_min,
                "regen_mm_u": self._regen,
                "bui_actief": self._bui_ronde is not None,
                "agent": {"provider": self.llm_provider, "model": self.llm_model},
                "tellingen": dict(self._tellingen),
                "log": list(self._log[-100:]),
                "stations": stations,
            }
