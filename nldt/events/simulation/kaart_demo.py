#!/usr/bin/env python3
"""
Kaart-demo: draait de peil-simulator + LLM event agent op de memory bus
en schrijft elke ronde een zelfstandige HTML-kaart (Leaflet) met per
station de laatste meting, de analyse en het risico.

Gebruik:
    cd nldt
    python -m events.simulation.kaart_demo            # of:
    python events/simulation/kaart_demo.py --rondes 15

Open daarna (of tijdens de run — de kaart ververst zichzelf):
    events/simulation/kaart.html

De stations zijn echte Rijnland logger-codes; de coördinaten komen uit
het batch-archief (poc-rijnland-gwt/data/gwt/gwt.json, RD → WGS84).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from html import escape
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parent
NLDT_ROOT = SIM_DIR.parent.parent
DEFAULT_ARCHIVE = NLDT_ROOT.parent / "poc-rijnland-gwt" / "data" / "gwt" / "gwt.json"

sys.path.insert(0, str(NLDT_ROOT))
sys.path.insert(0, str(SIM_DIR))

from services.mcp_servers.events import (  # noqa: E402
    get_event_bus,
    MemoryEventBus,
    set_event_bus,
)
from rijnland_peil_simulator import (  # noqa: E402
    PeilSimulator,
    REAL_STATIONS,
    STATION_METADATA,
    WeatherScenario,
)
from llm_event_agent import LLMEventAgent  # noqa: E402

RISK_COLORS = {
    "low": "#16a34a",
    "medium": "#eab308",
    "high": "#f97316",
    "critical": "#dc2626",
}
RISK_LABELS = {
    "low": "geen actie",
    "medium": "letten",
    "high": "hoog risico",
    "critical": "kritiek",
}
TREND_ARROWS = {"rising": "▲ stijgend", "falling": "▼ dalend", "stable": "▬ stabiel"}


# Officiële benaderingsformule RD → WGS84 (Schreutelkamp & Strang van Hees,
# ~0,25 m accuraat in Nederland) — fallback voor als pyproj ontbreekt.
_RD_X0, _RD_Y0 = 155000.0, 463000.0
_PHI0, _LAM0 = 52.15517440, 5.38720621  # graden
_KP = [0, 2, 0, 2, 0, 2, 1, 4, 2, 4, 1]
_KQ = [1, 0, 2, 1, 3, 2, 0, 0, 3, 1, 1]
_KPQ = [3235.65389, -32.58297, -0.24750, -0.84978, -0.06550,
        -0.01709, -0.00738, 0.00530, -0.00039, 0.00033, -0.00012]
_LP = [1, 1, 1, 3, 1, 3, 0, 3, 1, 0, 2, 5]
_LQ = [0, 1, 2, 0, 3, 1, 1, 2, 4, 2, 0, 0]
_LPQ = [5260.52916, 105.94684, 2.45656, -0.81885, 0.05594,
        -0.05607, 0.01199, -0.00256, 0.00128, 0.00022,
        -0.00022, 0.00026]


def rd_to_wgs84_approx(x: float, y: float) -> tuple[float, float]:
    """RD (EPSG:28992) → (lat, lon) WGS84 via de publicatie-benadering."""
    dx = 1e-5 * (x - _RD_X0)
    dy = 1e-5 * (y - _RD_Y0)
    lat = _PHI0 + sum(c * dx ** p * dy ** q
                      for c, p, q in zip(_KPQ, _KP, _KQ)) / 3600
    lon = _LAM0 + sum(c * dx ** p * dy ** q
                      for c, p, q in zip(_LPQ, _LP, _LQ)) / 3600
    return lat, lon


def _make_rd_transformer():
    """pyproj-transformer als beschikbaar, anders de benaderingsformule."""
    try:
        from pyproj import Transformer
        t = Transformer.from_crs("EPSG:28992", "EPSG:4326", always_xy=True)
        return lambda x, y: tuple(reversed(t.transform(x, y)))  # → (lat, lon)
    except ImportError:
        return rd_to_wgs84_approx


def load_station_coords(archive_path: Path, codes: list[str]) -> dict[str, dict]:
    """{code: {lat, lon, name, polder}} uit het batch-archief."""
    transform = _make_rd_transformer()
    loggers = json.loads(archive_path.read_text(encoding="utf-8")).get("loggers", {})
    coords: dict[str, dict] = {}
    for code in codes:
        entry = loggers.get(code)
        if not entry:
            raise SystemExit(f"logger-code {code} ontbreekt in {archive_path}")
        lat, lon = transform(entry["x"], entry["y"])
        coords[code] = {
            "lat": lat,
            "lon": lon,
            "name": entry.get("name", code),
            "polder": entry.get("polder") or "",
        }
    return coords


class SimulatieState:
    """Verzamelde events per station (metingen + laatste analyse)."""

    def __init__(self):
        self.series: dict[str, list[dict]] = {}
        self.analyses: dict[str, dict] = {}
        self.ronde = 0
        self.rain = 0.0
        self.scenario = "normal"
        self.start_depth = 0.45
        self.started = datetime.now(timezone.utc)


def _sparkline(values: list[float], width: int = 150, height: int = 36,
               color: str = "#0f766e") -> str:
    """Kleine inline SVG van de diepte-reeks (diepte omhoog = droger)."""
    if len(values) < 2:
        return ""
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    step = width / (len(values) - 1)
    pts = [
        f"{i * step:.1f},{height - 4 - (v - lo) / span * (height - 8):.1f}"
        for i, v in enumerate(values)
    ]
    return (f'<svg width="{width}" height="{height}" role="img" '
            f'aria-label="diepteverloop">'
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" '
            f'stroke-width="2"/></svg>')


def _popup_html(code: str, coords: dict, state: SimulatieState) -> str:
    meta = STATION_METADATA.get(code, {})
    surface = meta.get("surface_level", "?")
    series = state.series.get(code) or []
    last = series[-1] if series else None
    analysis = state.analyses.get(code) or {}
    risk = analysis.get("risk_level", "unknown")
    color = RISK_COLORS.get(risk, "#64748b")

    rows = []
    if last:
        rows.append(f"<b>Waterstand:</b> {last['level']:+.3f} m NAP "
                    f"(maaiveld {surface} m NAP)")
        rows.append(f"<b>Diepte:</b> {last['depth']:.3f} m -mv")
        rows.append(f"<b>Moment:</b> {last['t']}")
    if analysis:
        rows.append(f"<b>Trend:</b> {TREND_ARROWS.get(analysis.get('trend'), '?')}")
        rows.append(f"<b>Risico:</b> <span style='color:{color};font-weight:700'>"
                    f"{escape(str(risk))} ({RISK_LABELS.get(risk, '?')})</span>")
        if analysis.get("recommendation"):
            rows.append(f"<b>Advies:</b> {escape(str(analysis['recommendation']))}")
        if analysis.get("reasoning"):
            rows.append(f"<span style='color:#475569'>"
                        f"{escape(str(analysis['reasoning']))}</span>")
    spark = _sparkline([m["depth"] for m in series])
    spark_block = (f"<div style='margin-top:6px'><b>Diepteverloop</b> "
                   f"({len(series)} metingen)<br>{spark}</div>" if spark else "")
    return (f"<div style='min-width:240px;font-family:system-ui'>"
            f"<b>{escape(coords['name'])}</b><br>"
            f"<span style='color:#64748b'>{escape(code)} · "
            f"{escape(coords['polder'])}</span><hr style='margin:4px 0'>"
            + "<br>".join(rows) + spark_block + "</div>")


def render_kaart(path: Path, coords: dict[str, dict], state: SimulatieState,
                 live: bool) -> None:
    stations_js = []
    sidebar_rows = []
    for code, c in coords.items():
        analysis = state.analyses.get(code) or {}
        risk = analysis.get("risk_level", "unknown")
        color = RISK_COLORS.get(risk, "#64748b")
        series = state.series.get(code) or []
        last = series[-1] if series else None
        stations_js.append({
            "code": code, "lat": c["lat"], "lon": c["lon"],
            "name": c["name"], "polder": c["polder"],
            "color": color,
            "popup": _popup_html(code, c, state),
        })
        chip = (f"<span style='background:{color};color:#fff;padding:1px 8px;"
                f"border-radius:10px;font-size:11px'>"
                f"{RISK_LABELS.get(risk, risk)}</span>")
        info = (f"{last['depth']:.2f} m -mv · {TREND_ARROWS.get(analysis.get('trend'), '')}"
                if last else "geen meting")
        sidebar_rows.append(
            f"<div class='row' data-code='{escape(code)}'>"
            f"<span class='dot' style='background:{color}'></span>"
            f"<div><b>{escape(c['name'])}</b><br>"
            f"<span class='sub'>{escape(code)} · {escape(info)}</span></div>"
            f"{chip}</div>")

    now = datetime.now(timezone.utc).strftime("%H:%M:%S")
    refresh = "<meta http-equiv='refresh' content='4'>" if live else ""
    data_json = json.dumps(stations_js, ensure_ascii=False)

    html = f"""<!doctype html>
<html lang="nl"><head>
<meta charset="utf-8">{refresh}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rijnland peil-simulatie — MCP events kaart</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  body {{ margin:0; font-family: system-ui, sans-serif; }}
  header {{ background:#0f172a; color:#fff; padding:10px 16px; }}
  header h1 {{ font-size:16px; margin:0 0 2px; }}
  header .sub {{ color:#94a3b8; font-size:12px; }}
  #wrap {{ display:flex; height: calc(100vh - 58px); }}
  #map {{ flex:1; }}
  #side {{ width:320px; overflow:auto; background:#f8fafc; border-left:1px solid #e2e8f0; }}
  .row {{ display:flex; gap:10px; align-items:center; padding:10px 14px;
          border-bottom:1px solid #e2e8f0; }}
  .dot {{ width:12px; height:12px; border-radius:50%; flex:none; }}
  .row .sub {{ color:#64748b; font-size:12px; }}
  .row div {{ flex:1; font-size:13px; }}
  .legend {{ padding:12px 14px; font-size:12px; color:#334155;
             border-top:2px solid #e2e8f0; }}
  .legend b {{ display:block; margin-bottom:4px; }}
  .leg {{ display:inline-block; width:10px; height:10px; border-radius:50%;
          margin:0 4px 0 10px; }}
</style></head>
<body>
<header>
  <h1>Rijnland peil-simulatie — MCP events op de kaart</h1>
  <span class="sub">scenario: {escape(state.scenario)} · ronde {state.ronde} ·
  regen {state.rain:.1f} mm/u · bijgewerkt {now} UTC ·
  publicatie via ldt.peil.measurement → agent → ldt.peil.analysis</span>
</header>
<div id="wrap"><div id="map"></div>
<div id="side">
  {''.join(sidebar_rows)}
  <div class="legend"><b>Legenda (risico uit ldt.peil.analysis)</b>
    <span class="leg" style="background:{RISK_COLORS['low']}"></span>geen actie
    <span class="leg" style="background:{RISK_COLORS['medium']}"></span>letten
    <span class="leg" style="background:{RISK_COLORS['high']}"></span>hoog risico
    <span class="leg" style="background:{RISK_COLORS['critical']}"></span>kritiek
    <br><span style="color:#64748b">diepte = maaiveld − waterstand (m -mv);
    ≤ 0,4 m → WaterpumpON · ≥ 1,2 m → WaterpumpOFF ·
    demo start op {state.start_depth} m -mv zodat drempels bereikt worden</span>
  </div>
</div></div>
<script>
const stations = {data_json};
const map = L.map('map');
L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',
  {{maxZoom: 19, attribution: '&copy; OpenStreetMap'}}).addTo(map);
const bounds = [];
for (const s of stations) {{
  const m = L.circleMarker([s.lat, s.lon], {{
    radius: 13, color: '#ffffff', weight: 2,
    fillColor: s.color, fillOpacity: 0.92 }}).addTo(map);
  m.bindPopup(s.popup);
  bounds.push([s.lat, s.lon]);
}}
map.fitBounds(bounds, {{padding: [40, 40]}});
</script>
</body></html>
"""
    path.write_text(html, encoding="utf-8")


async def run(rondes: int, interval: float, speed: float, scenario: str,
              stations: list[str], archive: Path, out: Path,
              start_depth: float) -> None:
    set_event_bus(MemoryEventBus())
    bus = get_event_bus()
    coords = load_station_coords(archive, stations)

    sim = PeilSimulator(stations=stations, scenario=WeatherScenario(scenario),
                        speed=speed)
    # Demo-start: dicht boven de ingress-drempel (0.4 m -mv), zodat
    # drempeloverschrijdingen en pomp-adviezen zichtbaar zijn op de kaart.
    for code in stations:
        surface = STATION_METADATA.get(code, {}).get("surface_level", 0.0)
        sim.station_state[code]["current_level"] = round(surface - start_depth, 3)
    agent = LLMEventAgent(llm_provider="local")
    state = SimulatieState()
    state.scenario = scenario
    state.start_depth = start_depth
    cursors: dict[str, str | None] = {"ldt.peil.measurement": None,
                                      "ldt.peil.analysis": None}

    print(f"Kaart-demo: {len(stations)} stations, scenario {scenario}, "
          f"{rondes} rondes (interval {interval} min @ {speed}x), "
          f"startdiepte {start_depth} m -mv → {out}")

    for ronde in range(1, rondes + 1):
        state.ronde = ronde
        state.rain = sim.weather_state["rain_intensity"]

        await sim.generate_measurements()

        # measurements → agent (agent publiceert meteen analyses)
        events, cursors["ldt.peil.measurement"] = await bus.poll(
            "ldt.peil.measurement", cursors["ldt.peil.measurement"], limit=100)
        for event in events:
            data = event.data
            state.series.setdefault(data["station_id"], []).append({
                "t": data["timestamp"][11:19], "level": data["water_level"],
                "depth": data["depth_m_mv"], "rain": state.rain,
            })
            await agent.process_event(event)

        analyses, cursors["ldt.peil.analysis"] = await bus.poll(
            "ldt.peil.analysis", cursors["ldt.peil.analysis"], limit=100)
        for a in analyses:
            state.analyses[a.data["station_id"]] = a.data

        render_kaart(out, coords, state, live=(ronde < rondes))
        risks = {c: (state.analyses.get(c) or {}).get("risk_level", "–")
                 for c in stations}
        print(f"  ronde {ronde:>2}: {len(events)} metingen, regen {state.rain:.1f} mm/u, "
              f"risico: " + ", ".join(f"{c[-4:]}={r}" for c, r in risks.items()))
        if ronde < rondes:
            await asyncio.sleep(interval * 60 / speed)

    print(f"Klaar. Open de kaart: {out}")


def get_event_bus_local():
    from services.mcp_servers.events import get_event_bus
    return get_event_bus()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stations", type=str,
                        default=",".join(REAL_STATIONS),
                        help="comma-separated echte logger-codes")
    parser.add_argument("--scenario", type=str, default="rain",
                        choices=[s.value for s in WeatherScenario])
    parser.add_argument("--rondes", type=int, default=15)
    parser.add_argument("--interval", type=float, default=5.0,
                        help="simulatie-interval in minuten")
    parser.add_argument("--speed", type=float, default=60.0)
    parser.add_argument("--start-depth", type=float, default=0.45,
                        help="startdiepte in m -mv (demo: net boven ingress 0.4)")
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument("--out", type=Path, default=SIM_DIR / "kaart.html")
    args = parser.parse_args()

    asyncio.run(run(args.rondes, args.interval, args.speed, args.scenario,
                    args.stations.split(","), args.archive, args.out,
                    args.start_depth))


if __name__ == "__main__":
    main()
