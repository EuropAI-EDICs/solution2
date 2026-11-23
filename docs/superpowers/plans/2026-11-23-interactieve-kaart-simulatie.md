# Interactieve kaart-simulatie — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** De gebruiker bestuurt de peil-simulatie vanuit de kaartpagina: start/pauze, tempo, live scenario-wissel en een piekbui-knop — stdlib-only, live via polling.

**Architecture:** Een `SimulatieController` (bedieningslogica, thread-safe snapshot) omklem de bestaande `PeilSimulator` + `LLMEventAgent` op de in-memory event bus; `kaart_server.py` (stdlib `ThreadingHTTPServer`, poort 8080) serveert de live-pagina en een JSON-API; de pagina pollt `/api/state` elke 2 s en rendert client-side.

**Tech Stack:** Python 3 stdlib (`ThreadingHTTPServer`, `threading`, `asyncio`), Leaflet 1.9.4 via CDN, pytest. Hergebruikt: `events.py`, `rijnland_peil_simulator.py`, `llm_event_agent.py`, `kaart_demo.py` (alleen `load_station_coords`).

**Spec:** `docs/superpowers/specs/2026-11-23-interactieve-kaart-simulatie-design.md`

## Global Constraints

- Stdlib-only voor server en controller: géén nieuwe pip-dependencies (`httpx` blijft lazy; agent draait rule-based).
- Tempo-bereik exact 1–600; bui exact 6 rondes met piek 10.0 mm/u; scenario-wissel tijdens bui wint pas ná de bui.
- Bestaand gedrag van `events.py`, `gwt/*` en `kaart_demo.py` mag niet wijzigen (alleen additief).
- Tests: `cd nldt && python -m pytest events/ -q` (conftest negeert `test_events.py`, dat draait met `python events/test_events.py`).
- Commit-stijl: conventional prefix + Nederlands (`feat(sim): ...`), zoals de repo-historie.

---

### Task 1: Simulator — `set_scenario` + `force_rain`

**Files:**
- Modify: `nldt/events/simulation/rijnland_peil_simulator.py`
- Test: `nldt/events/test_events.py`

**Interfaces:**
- Consumes: bestaande `PeilSimulator` (attributen `scenario`, `scenario_params`, `weather_state`).
- Produces: `PeilSimulator.set_scenario(scenario: WeatherScenario) -> None` en `generate_measurements(force_rain: float | None = None) -> list[dict]` — Task 2/3 roepen beide aan.

- [ ] **Step 1: Schrijf de falende test** — voeg boven `async def test_peil_measurement_event():` in `nldt/events/test_events.py` toe:

```python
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
```

Registreer in de `tests`-lijst van `main()` vóór `"Peil Measurement Event"`:

```python
        ("set_scenario + force_rain", test_simulator_set_scenario_en_force_rain),
```

- [ ] **Step 2: Verifieer RED**

Run: `cd nldt && /tmp/nldt-verify/bin/python events/test_events.py 2>&1 | grep -A 2 "set_scenario"`
Expected: FAIL — `AttributeError: 'PeilSimulator' object has no attribute 'set_scenario'`

- [ ] **Step 3: Implementatie** — in `rijnland_peil_simulator.py`, direct onder `_get_scenario_params`, voeg toe:

```python
    def set_scenario(self, scenario: WeatherScenario) -> None:
        """Wissel scenario en bijbehorende parameters (geldt voor de
        volgende meting); gebruikt door de interactieve live-server."""
        self.scenario = scenario
        self.scenario_params = self._get_scenario_params(scenario)
```

Vervang het begin van `generate_measurements`:

```python
    async def generate_measurements(
        self, force_rain: float | None = None
    ) -> list[dict[str, Any]]:
        """Generate measurements for all stations.

        ``force_rain`` overschrijft de scenario-regen voor deze ronde
        (gecontroleerde piekbui in de live-server)."""
        self.update_weather()
        if force_rain is not None:
            self.weather_state["rain_intensity"] = force_rain
```

- [ ] **Step 4: Verifieer GREEN**

Run: `cd nldt && /tmp/nldt-verify/bin/python events/test_events.py 2>&1 | tail -4`
Expected: `Passed: 16/16`

- [ ] **Step 5: Commit**

```bash
git add nldt/events/simulation/rijnland_peil_simulator.py nldt/events/test_events.py
git commit -m "feat(sim): PeilSimulator.set_scenario + force_rain voor live-besturing"
```

---

### Task 2: `SimulatieController` — basis (step/snapshot/start/pauze)

**Files:**
- Create: `nldt/events/simulation/simulatie_controller.py`
- Create: `nldt/events/test_kaart_server.py`

**Interfaces:**
- Consumes: `PeilSimulator` (Task 1), `LLMEventAgent(llm_provider="local")`, `load_station_coords` uit `kaart_demo.py`, `MemoryEventBus`/`set_event_bus` uit `events.py`.
- Produces: `SimulatieController(stations=None, scenario="rain", tempo=60.0, interval_min=5.0, start_depth=0.45, archive=DEFAULT_ARCHIVE)`; `async step() -> int`; `snapshot() -> dict` met keys `ronde, draait, scenario, tempo, interval_min, regen_mm_u, bui_actief, stations`; `start()`, `pause()`; `FoutArgument(ValueError)`, `BuiActief(RuntimeError)`, constanten `SCENARIOS`, `MIN_TEMPO=1.0`, `MAX_TEMPO=600.0`, `BUI_ROUNDES=6`, `BUI_PIEK_MM_U=10.0`, `DEFAULT_ARCHIVE`. Task 3 voegt `set_scenario`/`set_tempo`/`inject_bui` toe; Task 4 gebruikt `snapshot()` + die mutatoren.

- [ ] **Step 1: Schrijf de falende tests** — maak `nldt/events/test_kaart_server.py`:

```python
"""Tests voor de interactieve kaart-simulatie (controller + HTTP).

Draaien vanuit nldt/: python -m pytest events/test_kaart_server.py -q
"""

import asyncio
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

NLDT_ROOT = Path(__file__).resolve().parents[1]
SIM_DIR = NLDT_ROOT / "events" / "simulation"
for _p in (str(NLDT_ROOT), str(SIM_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from rijnland_peil_simulator import REAL_STATIONS, WeatherScenario  # noqa: E402

if not (NLDT_ROOT.parent / "poc-rijnland-gwt" / "data" / "gwt" / "gwt.json").exists():
    pytest.skip("batch-archief ontbreekt", allow_module_level=True)

from simulatie_controller import (  # noqa: E402
    BuiActief,
    FoutArgument,
    SimulatieController,
)


@pytest.fixture()
def controller():
    """Tempo 600 → slaap 0,5 s per ronde, geschikt voor loop-tests."""
    return SimulatieController(
        stations=REAL_STATIONS[:2], scenario="rain", tempo=600.0
    )


def test_step_levert_metingen_en_analyses(controller):
    asyncio.run(controller.step())
    snap = controller.snapshot()
    assert snap["ronde"] == 1
    assert len(snap["stations"]) == 2
    for st in snap["stations"]:
        assert st["serie"], f"geen metingen voor {st['code']}"
        assert st["laatste"]["risk"] in ("low", "medium", "high", "critical")
        assert st["lat"] is not None and st["lon"] is not None


def _wacht_tot(conditie, timeout=5.0):
    eind = time.time() + timeout
    while time.time() < eind:
        if conditie():
            return True
        time.sleep(0.05)
    return False


def test_start_en_pause(controller):
    controller.start()
    assert _wacht_tot(lambda: controller.snapshot()["ronde"] >= 1), \
        "loop kwam niet op gang"
    controller.pause()
    assert _wacht_tot(lambda: not controller.snapshot()["draait"])
    time.sleep(1.0)  # een lopende stap mag nog afronden
    ronde = controller.snapshot()["ronde"]
    time.sleep(1.0)  # > max. resterende slaap (0,5 s) — ronde moet nu stabiel zijn
    assert controller.snapshot()["ronde"] == ronde, "ronde liep door na pauze"
```

- [ ] **Step 2: Verifieer RED**

Run: `cd nldt && /tmp/nldt-verify/bin/python -m pytest events/test_kaart_server.py -q`
Expected: ERROR/FAIL — `ModuleNotFoundError: No module named 'simulatie_controller'`

- [ ] **Step 3: Implementatie** — maak `nldt/events/simulation/simulatie_controller.py`:

```python
"""Bedieningslogica voor de interactieve kaart-simulatie (stdlib-only).

De controller omklem PeilSimulator + LLMEventAgent met een beheerste
simulatieloop en een thread-safe snapshot voor de HTTP-API. Netwerkcode
hoort hier niet: die zit in kaart_server.py.
"""

from __future__ import annotations

import asyncio
import logging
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
    REAL_STATIONS,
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
        scenario: str = "rain",
        tempo: float = 60.0,
        interval_min: float = 5.0,
        start_depth: float = 0.45,
        archive: Path = DEFAULT_ARCHIVE,
    ):
        stations = list(stations or REAL_STATIONS[:3])
        if scenario not in SCENARIOS:
            raise FoutArgument(f"onbekend scenario: {scenario}")
        if not MIN_TEMPO <= float(tempo) <= MAX_TEMPO:
            raise FoutArgument(f"tempo buiten {MIN_TEMPO}–{MAX_TEMPO}")

        self._lock = threading.Lock()
        set_event_bus(MemoryEventBus())
        self._bus = get_event_bus()

        self._sim = PeilSimulator(
            stations=stations, scenario=WeatherScenario(scenario), speed=1.0
        )
        # Demo-start dicht boven de ingress-drempel, zoals in kaart_demo.py
        for code in stations:
            surface = STATION_METADATA.get(code, {}).get("surface_level", 0.0)
            self._sim.station_state[code]["current_level"] = round(
                surface - start_depth, 3
            )
        self._agent = LLMEventAgent(llm_provider="local")
        self._coords = load_station_coords(archive, stations)
        self._cursors: dict[str, str | None] = {t: None for t in MEET_TYPES}
        self._series: dict[str, list[dict[str, Any]]] = {}
        self._analyses: dict[str, dict[str, Any]] = {}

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

    async def step(self) -> int:
        """Eén simulatieronde: metingen genereren en de agent laten
        analyseren. De loop én de tests gebruiken dezezelfde stap."""
        with self._lock:
            self.ronde += 1
            bui = self._bui_ronde
        force_rain = self._bui_regen(bui) if bui is not None else None

        await self._sim.generate_measurements(force_rain=force_rain)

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
            await self._agent.process_event(event)

        analyses, self._cursors["ldt.peil.analysis"] = await self._bus.poll(
            "ldt.peil.analysis", self._cursors["ldt.peil.analysis"], limit=100
        )
        for analyse in analyses:
            self._analyses[analyse.data["station_id"]] = analyse.data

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

    def start(self) -> None:
        """Start de simulatieloop in een eigen thread (idempotent)."""
        with self._lock:
            if self._draait:
                return
            self._draait = True
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def pause(self) -> None:
        """Pauzeer: de loop stopt na de huidige stap; staat blijft staan."""
        with self._lock:
            self._draait = False

    def _loop(self) -> None:
        async def loop():
            while True:
                with self._lock:
                    if not self._draait:
                        return
                await self.step()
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
                "stations": stations,
            }
```

- [ ] **Step 4: Verifieer GREEN**

Run: `cd nldt && /tmp/nldt-verify/bin/python -m pytest events/test_kaart_server.py -q`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add nldt/events/simulation/simulatie_controller.py nldt/events/test_kaart_server.py
git commit -m "feat(sim): SimulatieController basis — step/snapshot/start/pauze"
```

---

### Task 3: Controller — scenario-wissel, tempo, piekbui

**Files:**
- Modify: `nldt/events/simulation/simulatie_controller.py`
- Test: `nldt/events/test_kaart_server.py`

**Interfaces:**
- Consumes: Task 1 (`PeilSimulator.set_scenario`, `generate_measurements(force_rain=...)`), Task 2-controller.
- Produces: `set_scenario(name: str) -> str` (returnt de naam; 400-waardig via `FoutArgument`), `set_tempo(value: float) -> float` (returnt de waarde; 400-waardig), `inject_bui() -> dict` (`{"rondes": 6, "piek_mm_u": 10.0}`; `BuiActief` → 409). De HTTP-taak gebruikt precies deze returns.

- [ ] **Step 1: Schrijf de falende tests** — voeg toe aan `nldt/events/test_kaart_server.py`:

```python
def test_tempo_grenzen(controller):
    with pytest.raises(FoutArgument):
        controller.set_tempo(0)
    with pytest.raises(FoutArgument):
        controller.set_tempo(601)
    assert controller.set_tempo(120) == 120
    assert controller.snapshot()["tempo"] == 120


def test_scenario_onbekend(controller):
    with pytest.raises(FoutArgument):
        controller.set_scenario("bovenwater")


def test_scenario_wissel_geldt_volgende_ronde(controller):
    asyncio.run(controller.step())
    assert controller.set_scenario("storm") == "storm"
    assert controller.snapshot()["scenario"] == "storm"
    asyncio.run(controller.step())
    assert controller._sim.scenario is WeatherScenario.STORM


def test_bui_curve_zes_rondes(controller):
    assert controller.inject_bui() == {"rondes": 6, "piek_mm_u": 10.0}
    for _ in range(6):
        asyncio.run(controller.step())
    assert controller._regen_hist == [0.0, 4.0, 8.0, 10.0, 6.0, 2.0]
    assert controller.snapshot()["bui_actief"] is False


def test_tweede_bui_gaat_fout(controller):
    controller.inject_bui()
    with pytest.raises(BuiActief):
        controller.inject_bui()


def test_scenario_tijdens_bui_wint_na_afloop(controller):
    controller.inject_bui()
    asyncio.run(controller.step())            # bui-ronde 1
    controller.set_scenario("drought")        # knop toont keuze direct
    asyncio.run(controller.step())            # bui-ronde 2: nog rain
    assert controller._sim.scenario is WeatherScenario.RAIN
    for _ in range(4):                        # bui afmaken
        asyncio.run(controller.step())
    assert controller._sim.scenario is WeatherScenario.DROUGHT
```

- [ ] **Step 2: Verifieer RED**

Run: `cd nldt && /tmp/nldt-verify/bin/python -m pytest events/test_kaart_server.py -q`
Expected: 6 FAIL — `AttributeError: ... has no attribute 'set_tempo'` (etc.)

- [ ] **Step 3: Implementatie** — voeg toe aan `SimulatieController` (na `pause()`):

```python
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
```

- [ ] **Step 4: Verifieer GREEN**

Run: `cd nldt && /tmp/nldt-verify/bin/python -m pytest events/test_kaart_server.py -q`
Expected: 8 passed

- [ ] **Step 5: Commit**

```bash
git add nldt/events/simulation/simulatie_controller.py nldt/events/test_kaart_server.py
git commit -m "feat(sim): controller scenario-wissel, tempo en piekbui (409/400-pad)"
```

---

### Task 4: `kaart_server.py` — HTTP-laag met foutpaden

**Files:**
- Create: `nldt/events/simulation/kaart_server.py`
- Test: `nldt/events/test_kaart_server.py`

**Interfaces:**
- Consumes: `SimulatieController` + mutatoren uit Task 2/3 (exacte returns: `set_scenario→str`, `set_tempo→float`, `inject_bui→dict`, `snapshot→dict`).
- Produces: `make_server(controller, host="127.0.0.1", port=8080) -> ThreadingHTTPServer`; `LIVE_HTML` (Task 5 vult de inhoud; deze taak plaatst een placeholder-string `"<!doctype html><html><body>live kaart</body></html>"` die Task 5 vervangt); `main()` met CLI `--scenario/--speed/--interval/--start-depth/--stations/--pause/--host/--port`.

- [ ] **Step 1: Schrijf de falende tests** — voeg toe aan `nldt/events/test_kaart_server.py` (imports bovenaan uitbreiden met `threading` staat er al):

```python
@pytest.fixture()
def server(controller):
    from kaart_server import make_server
    httpd = make_server(controller, host="127.0.0.1", port=0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _get(url: str):
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.status, r.read().decode()


def _post(url: str, body: dict | None = None):
    data = json.dumps(body or {}).encode()
    req = urllib.request.Request(
        url, data=data, headers={"content-type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode())


def test_get_pagina_en_state(server):
    status, html = _get(server + "/")
    assert status == 200 and "api/state" in html
    status, state = _get(server + "/api/state")
    assert status == 200 and state["stations"] and "draait" in state


def test_post_endpoints_en_foutpaden(server):
    status, _ = _post(server + "/api/scenario", {"name": "storm"})
    assert status == 200
    status, body = _post(server + "/api/scenario", {"name": "x"})
    assert status == 400 and "error" in body
    status, _ = _post(server + "/api/tempo", {"value": 120})
    assert status == 200
    status, _ = _post(server + "/api/tempo", {"value": 0})
    assert status == 400
    status, _ = _post(server + "/api/bui")
    assert status == 200
    status, _ = _post(server + "/api/bui")
    assert status == 409
    status, _ = _post(server + "/api/start")
    assert status == 200
    status, _ = _post(server + "/api/pause")
    assert status == 200
    status, _ = _post(server + "/onbekend")
    assert status == 404
```

- [ ] **Step 2: Verifieer RED**

Run: `cd nldt && /tmp/nldt-verify/bin/python -m pytest events/test_kaart_server.py -q`
Expected: 2 FAIL — `ModuleNotFoundError: No module named 'kaart_server'`

- [ ] **Step 3: Implementatie** — maak `nldt/events/simulation/kaart_server.py`:

```python
"""Interactieve kaart-simulatie: stdlib HTTP-server rond SimulatieController.

Serveert de live-kaartpagina (met controlepaneel) en de JSON-API.
Geen externe dependencies; de agent draait rule-based.

Gebruik:
    cd nldt && python3 events/simulation/kaart_server.py --scenario rain
"""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parent
for _p in (str(SIM_DIR), str(SIM_DIR.parent.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from simulatie_controller import (  # noqa: E402
    BuiActief,
    FoutArgument,
    SCENARIOS,
    SimulatieController,
)

# Wordt vervangen door de volledige pagina in de volgende taak.
LIVE_HTML = "<!doctype html><html><body>live kaart (volgt)</body></html>"


class _KaartHandler(BaseHTTPRequestHandler):
    controller: SimulatieController  # gezet via make_server

    def _json(self, obj: dict, status: int = 200) -> None:
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _html(self, body: str) -> None:
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode())

    def do_GET(self):
        if self.path in ("/", "/kaart", "/kaart.html"):
            self._html(LIVE_HTML)
        elif self.path == "/api/state":
            self._json(self.controller.snapshot())
        else:
            self._json({"error": "onbekend pad"}, status=404)

    def do_POST(self):
        try:
            body = self._body()
            if self.path == "/api/start":
                self.controller.start()
                self._json({"ok": True})
            elif self.path == "/api/pause":
                self.controller.pause()
                self._json({"ok": True})
            elif self.path == "/api/scenario":
                self._json({"ok": True, "scenario": self.controller.set_scenario(body.get("name"))})
            elif self.path == "/api/tempo":
                self._json({"ok": True, "tempo": self.controller.set_tempo(body.get("value"))})
            elif self.path == "/api/bui":
                self._json({"ok": True, "bui": self.controller.inject_bui()})
            else:
                self._json({"error": "onbekend pad"}, status=404)
        except FoutArgument as exc:
            self._json({"error": str(exc)}, status=400)
        except BuiActief as exc:
            self._json({"error": str(exc)}, status=409)
        except (json.JSONDecodeError, TypeError) as exc:
            self._json({"error": f"ongeldige body: {exc}"}, status=400)

    def log_message(self, fmt, *args):  # stil op de console
        pass


def make_server(controller: SimulatieController, host: str = "127.0.0.1",
                port: int = 8080) -> ThreadingHTTPServer:
    handler = type("KaartHandler", (_KaartHandler,), {"controller": controller})
    return ThreadingHTTPServer((host, port), handler)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", default="rain", choices=SCENARIOS)
    parser.add_argument("--speed", type=float, default=60.0, help="tempo (1–600)")
    parser.add_argument("--interval", type=float, default=5.0, help="minuten per ronde")
    parser.add_argument("--start-depth", type=float, default=0.45)
    parser.add_argument("--stations", default=None, help="comma-separated logger-codes")
    parser.add_argument("--pause", action="store_true", help="start gepauzeerd")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()

    controller = SimulatieController(
        stations=args.stations.split(",") if args.stations else None,
        scenario=args.scenario,
        tempo=args.speed,
        interval_min=args.interval,
        start_depth=args.start_depth,
    )
    if not args.pause:
        controller.start()

    httpd = make_server(controller, host=args.host, port=args.port)
    print(f"Live kaart: http://{args.host}:{args.port}"
          f" (scenario {args.scenario}, tempo {args.speed:g}x,"
          f" {'gepauzeerd' if args.pause else 'draait'})")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Verifieer GREEN**

Run: `cd nldt && /tmp/nldt-verify/bin/python -m pytest events/test_kaart_server.py -q`
Expected: 10 passed

- [ ] **Step 5: Commit**

```bash
git add nldt/events/simulation/kaart_server.py nldt/events/test_kaart_server.py
git commit -m "feat(sim): kaart_server JSON-API met 400/409-foutpaden + integratietests"
```

---

### Task 5: Live-pagina met controlepaneel

**Files:**
- Modify: `nldt/events/simulation/kaart_server.py` (alleen `LIVE_HTML` vervangen)

**Interfaces:**
- Consumes: `/api/state`-vorm uit Task 2 (`stations[].{code,naam,polder,lat,lon,serie[].{t,level,depth},laatste.{level,depth,tijdstip,trend,risk,advies,reden}}`) en de POST-endpoints uit Task 4.
- Produces: volledige Leaflet-pagina met controlebalk; client-side render op `/api/state`-polling (2 s).

- [ ] **Step 1: Vervang `LIVE_HTML`** in `kaart_server.py` door (volledige reguliere Python-string, géén f-string):

```python
LIVE_HTML = """<!doctype html>
<html lang="nl"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rijnland peil-simulatie — live</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  body { margin:0; font-family: system-ui, sans-serif; }
  header { background:#0f172a; color:#fff; padding:10px 16px; display:flex;
           align-items:center; gap:14px; flex-wrap:wrap; }
  header h1 { font-size:16px; margin:0; }
  header .sub { color:#94a3b8; font-size:12px; width:100%; }
  button, select { font:inherit; padding:4px 10px; border-radius:6px;
                   border:1px solid #334155; background:#1e293b; color:#fff;
                   cursor:pointer; }
  button.primary { background:#0ea5e9; border-color:#0ea5e9; }
  button.bui { background:#7c3aed; border-color:#7c3aed; }
  button:disabled { opacity:.45; cursor:default; }
  label { font-size:12px; color:#cbd5e1; }
  input[type=range] { width:140px; }
  #fout { display:none; background:#dc2626; color:#fff; padding:6px 16px;
          font-size:13px; }
  #wrap { display:flex; height: calc(100vh - 92px); }
  #map { flex:1; }
  #side { width:320px; overflow:auto; background:#f8fafc;
          border-left:1px solid #e2e8f0; }
  .row { display:flex; gap:10px; align-items:center; padding:10px 14px;
         border-bottom:1px solid #e2e8f0; }
  .dot { width:12px; height:12px; border-radius:50%; flex:none;
         display:inline-block; }
  .row div { flex:1; font-size:13px; }
  .row .sub { color:#64748b; font-size:12px; }
  .chip { color:#fff; padding:1px 8px; border-radius:10px; font-size:11px; }
  .legend { padding:12px 14px; font-size:12px; color:#334155;
            border-top:2px solid #e2e8f0; }
</style></head>
<body>
<header>
  <h1>Rijnland peil-simulatie — live</h1>
  <button id="toggle" class="primary">⏸ Pauzeer</button>
  <select id="scenario">
    <option value="normal">normal</option>
    <option value="rain">rain</option>
    <option value="drought">drought</option>
    <option value="storm">storm</option>
    <option value="heatwave">heatwave</option>
  </select>
  <label>tempo <input id="tempo" type="range" min="1" max="600" step="1" value="60">
    <span id="tempo-label">60×</span></label>
  <button id="bui" class="bui">🌧 Piekbui</button>
  <span class="sub" id="status"></span>
</header>
<div id="fout">Server niet bereikbaar — het kan zijn dat de simulatie gestopt is.</div>
<div id="wrap"><div id="map"></div><div id="side"></div></div>
<script>
const KLEUR = { low:'#16a34a', medium:'#eab308', high:'#f97316',
                critical:'#dc2626' };
const LABEL = { low:'geen actie', medium:'letten', high:'hoog risico',
                critical:'kritiek' };
const TREND = { rising:'▲ stijgend', falling:'▼ dalend', stable:'▬ stabiel' };
const FOUT_DEFAULT = document.getElementById('fout').textContent;
const map = L.map('map');
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  { maxZoom:19, attribution:'&copy; OpenStreetMap' }).addTo(map);
let markers = {}, boundsGezet = false;

function spark(serie) {
  if (!serie || serie.length < 2) return '';
  const dieptes = serie.map(m => m.depth);
  const lo = Math.min(...dieptes), hi = Math.max(...dieptes);
  const span = (hi - lo) || 1, step = 150 / (serie.length - 1);
  const pts = serie.map((m, i) =>
    (i * step).toFixed(1) + ',' + (32 - (m.depth - lo) / span * 24).toFixed(1));
  return '<svg width="150" height="36"><polyline points="' + pts.join(' ') +
    '" fill="none" stroke="#0f766e" stroke-width="2"/></svg>';
}

function popup(st) {
  const l = st.laatste || {};
  const kleur = KLEUR[l.risk] || '#64748b';
  const basis = '<div style="min-width:240px;font-family:system-ui">' +
    '<b>' + st.naam + '</b><br><span style="color:#64748b">' + st.code +
    ' · ' + st.polder + '</span><hr style="margin:4px 0">';
  const meet = l.level == null ? 'wacht op metingen…' :
    '<b>Waterstand:</b> ' + l.level.toFixed(3) + ' m NAP<br>' +
    '<b>Diepte:</b> ' + l.depth.toFixed(3) + ' m -mv<br>' +
    '<b>Moment:</b> ' + l.tijdstip + '<br>' +
    '<b>Trend:</b> ' + (TREND[l.trend] || l.trend || '?') + '<br>' +
    '<b>Risico:</b> <span style="color:' + kleur + ';font-weight:700">' +
    (l.risk || '?') + ' (' + (LABEL[l.risk] || '?') + ')</span><br>' +
    '<b>Advies:</b> ' + (l.advies || '') + '<br>' +
    '<span style="color:#475569">' + (l.reden || '') + '</span>';
  return basis + meet +
    '<div style="margin-top:6px"><b>Diepteverloop</b> (' +
    (st.serie || []).length + ' metingen)<br>' + spark(st.serie) + '</div></div>';
}

function render(s) {
  const toggle = document.getElementById('toggle');
  toggle.textContent = s.draait ? '⏸ Pauzeer' : '▶ Start';
  document.getElementById('bui').disabled = s.bui_actief;
  const scenario = document.getElementById('scenario');
  if (scenario.value !== s.scenario) scenario.value = s.scenario;
  const tempo = document.getElementById('tempo');
  if (tempo.valueAsNumber !== s.tempo) tempo.value = s.tempo;
  document.getElementById('tempo-label').textContent = s.tempo + '×';
  document.getElementById('status').textContent =
    'ronde ' + s.ronde + ' · regen ' + s.regen_mm_u.toFixed(1) + ' mm/u · ' +
    'scenario ' + s.scenario + ' · ' + (s.draait ? 'draait' : 'gepauzeerd') +
    (s.bui_actief ? ' · PIEKBUI' : '');

  const side = document.getElementById('side');
  const bounds = [];
  for (const st of s.stations) {
    const l = st.laatste || {};
    const kleur = KLEUR[l.risk] || '#64748b';
    if (!markers[st.code]) {
      markers[st.code] = L.circleMarker([st.lat, st.lon], {
        radius:13, color:'#fff', weight:2, fillOpacity:.92 }).addTo(map);
    }
    markers[st.code].setStyle({ fillColor: kleur });
    markers[st.code].bindPopup(popup(st));
    bounds.push([st.lat, st.lon]);
  }
  side.innerHTML = s.stations.map(st => {
    const l = st.laatste || {};
    const kleur = KLEUR[l.risk] || '#64748b';
    const info = l.depth != null
      ? l.depth.toFixed(2) + ' m -mv · ' + (TREND[l.trend] || '')
      : 'wacht op metingen…';
    return '<div class="row"><span class="dot" style="background:' + kleur +
      '"></span><div><b>' + st.naam + '</b><br><span class="sub">' + st.code +
      ' · ' + info + '</span></div><span class="chip" style="background:' +
      kleur + '">' + (LABEL[l.risk] || '—') + '</span></div>';
  }).join('') +
  '<div class="legend"><b>Legenda (risico uit ldt.peil.analysis)</b><br>' +
  '<span class="dot" style="background:' + KLEUR.low + '"></span> geen actie ' +
  '<span class="dot" style="background:' + KLEUR.medium + '"></span> letten ' +
  '<span class="dot" style="background:' + KLEUR.high + '"></span> hoog risico ' +
  '<span class="dot" style="background:' + KLEUR.critical + '"></span> kritiek' +
  '<br><span style="color:#64748b">diepte ≤ 0,4 m → WaterpumpON · ' +
  '≥ 1,2 m → WaterpumpOFF</span></div>';
  if (!boundsGezet && bounds.length) {
    map.fitBounds(bounds, { padding:[40,40] });
    boundsGezet = true;
  }
}

async function tick() {
  try {
    const resp = await fetch('/api/state');
    const s = await resp.json();
    const fout = document.getElementById('fout');
    fout.textContent = FOUT_DEFAULT;
    fout.style.display = 'none';
    render(s);
  } catch (e) {
    document.getElementById('fout').style.display = 'block';
  }
}
setInterval(tick, 2000);
tick();

async function post(url, body) {
  const resp = await fetch(url, { method:'POST',
    headers:{'content-type':'application/json'},
    body: body ? JSON.stringify(body) : undefined });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({}));
    const fout = document.getElementById('fout');
    fout.textContent = err.error || ('HTTP ' + resp.status);
    fout.style.display = 'block';
    setTimeout(() => { document.getElementById('fout').style.display = 'none'; },
               4000);
  }
  tick();
}

document.getElementById('toggle').onclick = () =>
  post(document.getElementById('toggle').textContent.includes('Start')
    ? '/api/start' : '/api/pause');
document.getElementById('scenario').onchange = e =>
  post('/api/scenario', { name: e.target.value });
document.getElementById('tempo').onchange = e =>
  post('/api/tempo', { value: e.target.valueAsNumber });
document.getElementById('bui').onclick = () => post('/api/bui');
</script>
</body></html>"""
```

- [ ] **Step 2: Verifieer GREEN (tests nog steeds groen)**

Run: `cd nldt && /tmp/nldt-verify/bin/python -m pytest events/test_kaart_server.py -q`
Expected: 10 passed (de pagina-test assert `"api/state" in html` ✓)

- [ ] **Step 3: Handmatige browser-acceptatie** — start de server en controleer in de browser:

```bash
cd nldt && /tmp/nldt-verify/bin/python events/simulation/kaart_server.py --scenario rain
# open http://localhost:8080  (vergeet de statische server op 8080 niet te stoppen)
```

Controleer: (1) markers + sidebar verschijnen binnen ~2 s; (2) ⏸/▶ wisselt en de ronde stopt/loopt; (3) scenario storm kiezen → statusregel + regengedrag verandert; (4) 🌧 Piekbui → status toont "PIEKBUI", knop disabled tijdens de bui, tweede klik toont de 409-foutmelding; (5) tempo-slider reageert (rondefrequentie). Als poort 8080 al door de statische server bezet is: stop die eerst (`kill $(cat /tmp/nldt-kaart-server.pid)`).

- [ ] **Step 4: Commit**

```bash
git add nldt/events/simulation/kaart_server.py
git commit -m "feat(sim): live kaartpagina met controlepaneel (start/pauze, scenario, tempo, piekbui)"
```

---

### Task 6: `start_kaart.sh --live` + documentatie + eindverificatie

**Files:**
- Modify: `nldt/events/simulation/start_kaart.sh`
- Modify: `nldt/events/simulation/README.md`

**Interfaces:**
- Consumes: `kaart_server.py` (Task 4/5).
- Produces: `./start_kaart.sh --live [kaart_server-args]` start de interactieve server; batch-modus blijft ongewijzigd.

- [ ] **Step 1: Pas `start_kaart.sh` aan** — na het server-blok (dat alleen in batch-modus relevant is) en vóór de demo-run, voeg toe:

```bash
LIVE=0
if [ "${1:-}" = "--live" ]; then LIVE=1; shift; fi
```

(bovenaan, direct na `cd "$(dirname "$0")"`), en vóór het blok `echo "[kaart] simulatie starten: ...`:

```bash
if [ "$LIVE" = "1" ]; then
  echo "[kaart] live-server starten: $PY kaart_server.py $*"
  ( sleep 2
    if [ "${NO_OPEN:-0}" != "1" ] && command -v open >/dev/null 2>&1; then
      open "$URL"
    fi ) &
  exec "$PY" kaart_server.py "$@"
fi
```

- [ ] **Step 2: Verifieer de launcher**

```bash
cd nldt/events/simulation
NO_OPEN=1 PYTHON=/tmp/nldt-verify/bin/python timeout 8 ./start_kaart.sh --live --scenario storm
```

Expected: uitvoer `[kaart] live-server starten: ...` en `Live kaart: http://127.0.0.1:8080 (scenario storm, tempo 60x, draait)`; na 8 s stopt `timeout` het proces (exit 124 is verwacht). Let op: poort 8080 moet vrij zijn (stop de statische server).

- [ ] **Step 3: README bijwerken** — voeg in `nldt/events/simulation/README.md`, direct onder de sectiekop `## 🗺️ Zelf draaien: simulatie + events op de kaart`, boven het bestaande batch-voorbeeld toe:

```markdown
**Interactief (aanbevolen):** start de live-server en bedien alles met
knoppen op de kaart — start/pauze, tempo, scenario wisselen en een piekbui:

```bash
cd nldt/events/simulation
./start_kaart.sh --live                 # rain-scenario, tempo 60×
./start_kaart.sh --live --scenario storm --speed 120
```

De pagina op http://localhost:8080 pollt de simulatiestatus elke 2 s;
geen terminal nodig nadat de server draait.
```

En voeg bij "Handmatig kan hetzelfde met" deze regel toe:

```markdown
python3 events/simulation/kaart_server.py --help         # interactieve live-server
```

- [ ] **Step 4: Eindverificatie — alle suites**

```bash
cd nldt
/tmp/nldt-verify/bin/python events/test_events.py 2>&1 | tail -3
/tmp/nldt-verify/bin/python -m pytest events/ -q 2>&1 | tail -1
cd ../poc-rijnland-gwt && /tmp/nldt-verify/bin/python -m pytest tests -q 2>&1 | tail -1
```

Expected: `Passed: 16/16`, `17 passed` (7 routes + 10 kaart-server), `29 passed`.

- [ ] **Step 5: Commit**

```bash
git add nldt/events/simulation/start_kaart.sh nldt/events/simulation/README.md
git commit -m "feat(sim): start_kaart.sh --live start de interactieve kaart-server"
```
