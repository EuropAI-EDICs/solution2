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
