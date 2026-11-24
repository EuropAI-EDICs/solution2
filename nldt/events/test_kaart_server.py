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
    """Tempo 600 → slaap 0,5 s per ronde; rule-based agent zodat tests
    geen Ollama nodig hebben."""
    return SimulatieController(
        stations=REAL_STATIONS[:2], scenario="rain", tempo=600.0,
        llm_provider="local",
    )


# ------------------------------------------------------- integratie (LLM/log)

def test_snapshot_heeft_agent_log_en_tellingen(controller):
    snap = controller.snapshot()
    assert snap["agent"] == {"provider": "local", "model": "regelgebaseerd"}
    assert snap["tellingen"] == {"metingen": 0, "analyses": 0}
    assert snap["log"] == []

    asyncio.run(controller.step())
    snap = controller.snapshot()
    assert snap["tellingen"]["metingen"] == 2   # 2 stations × 1 ronde
    assert snap["tellingen"]["analyses"] == 2
    soorten = {e["soort"] for e in snap["log"]}
    assert {"meting", "analyse"} <= soorten
    for e in snap["log"]:
        assert e["tijd"] and e["station"] and e["tekst"]


def test_llm_test_zonder_metingen_worpt(controller):
    with pytest.raises(FoutArgument):
        asyncio.run(controller.llm_test())


def test_llm_test_geeft_rule_based_analyse(controller):
    asyncio.run(controller.step())
    uitkomst = asyncio.run(controller.llm_test())
    assert uitkomst["risk"] in ("low", "medium", "high", "critical")
    assert uitkomst["advies"]
    assert uitkomst["model"] == "regelgebaseerd"


def test_llm_status_local(controller):
    assert controller.llm_status() == {
        "provider": "local", "model": "regelgebaseerd",
        "online": True, "regelgebaseerd": True,
    }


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


def test_loop_overleeft_crash_in_ronde(controller, monkeypatch):
    oorspronkelijk = controller.step
    pogingen = {"n": 0}

    async def step_soms_crash():
        pogingen["n"] += 1
        if pogingen["n"] <= 2:
            raise RuntimeError("gesimuleerde ronde-crash")
        return await oorspronkelijk()

    monkeypatch.setattr(controller, "step", step_soms_crash)
    controller.start()
    assert _wacht_tot(lambda: controller.snapshot()["ronde"] >= 1), \
        "loop herstelde niet na ronde-crash"
    controller.pause()


def test_start_herstart_na_crash(controller, monkeypatch):
    oorspronkelijk = controller.step  # gebonden methode, bewaard vóór de patch

    async def _fatale_crash():
        # BaseException ontsnapt aan de try/except in _loop en doodt de
        # thread deterministisch — precies het scenario waarin start()
        # vroeger een no-op bleef.
        raise KeyboardInterrupt("fatale crash")

    monkeypatch.setattr(controller, "step", _fatale_crash)
    controller.start()
    assert _wacht_tot(lambda: controller._thread is not None
                      and not controller._thread.is_alive()), "thread overleefde crash"
    assert controller.snapshot()["draait"] is True
    controller.start()  # moet nu herstarten (oude bug: no-op)
    monkeypatch.setattr(controller, "step", oorspronkelijk)
    assert _wacht_tot(lambda: controller.snapshot()["ronde"] >= 1), \
        "herstart na crash startte geen nieuwe ronde"
    controller.pause()


def test_hervatten_na_pauze_spawn_geen_tweede_thread(controller, monkeypatch):
    oorspronkelijk = controller.step
    stappen = {"n": 0}
    loops = set()  # id's van eventloops die een stap hebben uitgevoerd

    async def tel_step():
        stappen["n"] += 1
        loops.add(id(asyncio.get_running_loop()))
        return await oorspronkelijk()

    monkeypatch.setattr(controller, "step", tel_step)
    controller.start()
    assert _wacht_tot(lambda: stappen["n"] >= 1)
    controller.pause()
    controller.start()  # hervatten binnen het slaapvenster van de oude thread
    time.sleep(1.5)     # > meerdere ronden bij tempo 600 (0,5 s/ronde)
    assert stappen["n"] >= 3, "hervatte loop liep geen rondes"
    # frequentie-signaal (reviewer-probe): één loop ≈ 3 rondes/1,5 s, twee ≈ 6
    n1 = stappen["n"]
    time.sleep(1.5)
    groei = stappen["n"] - n1
    assert len(loops) == 1, \
        f"{len(loops)} gelijktijdige loop-threads na hervatten (I2-regressie)"
    assert groei <= 4, \
        f"rondefrequentie {groei}/1,5 s wijst op twee gelijktijdige loops"
    controller.pause()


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


@pytest.fixture()
def server(controller):
    from kaart_server import make_server
    httpd = make_server(controller, host="127.0.0.1", port=0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _get(url: str):
    with urllib.request.urlopen(url, timeout=5) as r:
        status, text = r.status, r.read().decode()
    try:  # JSON-endpoints parsen; HTML-pagina's blijven string
        return status, json.loads(text)
    except json.JSONDecodeError:
        return status, text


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


def _post_raw(url: str, data: bytes):
    req = urllib.request.Request(
        url, data=data, headers={"content-type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode())


def test_garbage_input_geeft_400(server):
    status, body = _post(server + "/api/tempo", {"value": "abc"})
    assert status == 400 and "error" in body
    status, body = _post_raw(server + "/api/tempo", b"null")
    assert status == 400
    status, body = _post_raw(server + "/api/tempo", b"[]")
    assert status == 400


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


def test_llm_endpoints_over_http(server, controller):
    status, body = _get(server + "/api/llm/status")
    assert status == 200 and body["provider"] == "local"

    status, body = _post(server + "/api/llm/test")
    assert status == 400 and "error" in body      # nog geen metingen

    asyncio.run(controller.step())
    status, body = _post(server + "/api/llm/test")
    assert status == 200
    assert body["risk"] in ("low", "medium", "high", "critical")
    assert body["advies"]


def test_ollama_analyse_over_verschillende_loops(monkeypatch):
    """De Ollama-client mag niet hergebruikt worden over event loops heen:
    een analyse in llm_test (eigen asyncio.run) moet nét zoals de loop-thread
    de echte LLM-route nemen, niet stilletjes naar rule-based vallen."""
    import json as _json
    import threading as _threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    antwoorden = {"n": 0}

    class FakeOllama(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"  # keep-alive, zoals de echte Ollama

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            self.rfile.read(length)
            antwoorden["n"] += 1
            body = _json.dumps({"message": {"content": _json.dumps({
                "trend": "stable", "risk_level": "low", "confidence": 0.9,
                "recommendation": "test-advies", "reasoning": "test-reden",
            })}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    fake = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
    _threading.Thread(target=fake.serve_forever, daemon=True).start()
    monkeypatch.setenv("OLLAMA_BASE_URL",
                       f"http://127.0.0.1:{fake.server_address[1]}")

    controller = SimulatieController(
        stations=REAL_STATIONS[:1], scenario="rain", tempo=600.0,
        llm_provider="ollama", llm_model="fake:latest",
    )
    try:
        asyncio.run(controller.step())                  # analyse in loop 1
        assert controller.snapshot()["tellingen"]["analyses"] == 1
        uitkomst = asyncio.run(controller.llm_test())   # analyse in loop 2
        assert uitkomst["advies"] == "test-advies", (
            "llm_test viel stilletjes terug op rule-based: "
            + uitkomst["advies"])
        assert uitkomst["model"] == "fake:latest (ollama)", (
            "model-label moet de échte LLM-route tonen: "
            + uitkomst["model"])
        assert antwoorden["n"] >= 2, "fake-Ollama niet twee keer aangeroepen"
    finally:
        fake.shutdown()


def test_set_stations_herbouwt_uit_pool():
    """set_stations kiest n stations uit de archive-pool en herbouwt de
    simulator; buiten 1–poolgrootte → FoutArgument."""
    controller = SimulatieController(tempo=600.0, llm_provider="local")
    poolgrootte = len(controller._pool)
    assert poolgrootte >= 50, f"archive-pool te klein: {poolgrootte}"

    with pytest.raises(FoutArgument):
        controller.set_stations(0)
    with pytest.raises(FoutArgument):
        controller.set_stations(poolgrootte + 1)

    assert controller.set_stations(10) == 10
    snap = controller.snapshot()
    assert len(snap["stations"]) == 10
    for st in snap["stations"]:
        assert st["lat"] is not None and st["lon"] is not None


def test_analyse_budget_en_rotatie():
    """Per ronde max. ANALYSE_BUDGET_PER_RONDE analyses, roulerend over de
    stations; na genoeg rondes heeft ieder station er één gehad."""
    controller = SimulatieController(
        tempo=600.0, llm_provider="local", station_aantal=5
    )
    assert len(controller.snapshot()["stations"]) == 5

    for _ in range(2):
        asyncio.run(controller.step())

    snap = controller.snapshot()
    assert snap["tellingen"]["metingen"] == 10        # 5 stations × 2 rondes
    assert snap["tellingen"]["analyses"] == 6         # budget 3 per ronde
    assert len(controller._analyses) == 5             # rotatie dekt alle stations
