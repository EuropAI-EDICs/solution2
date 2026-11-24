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

let verbindingsfout = false, foutTimer = null;
async function tick() {
  try {
    const resp = await fetch('/api/state');
    const s = await resp.json();
    const fout = document.getElementById('fout');
    if (verbindingsfout) {
      fout.textContent = FOUT_DEFAULT;
      fout.style.display = 'none';
      verbindingsfout = false;
    }
    render(s);
  } catch (e) {
    verbindingsfout = true;
    const fout = document.getElementById('fout');
    fout.textContent = FOUT_DEFAULT;
    fout.style.display = 'block';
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
    clearTimeout(foutTimer);
    foutTimer = setTimeout(() => {
      document.getElementById('fout').style.display = 'none';
    }, 4000);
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
        length_raw = self.headers.get("Content-Length", "0")
        length = int(length_raw) if str(length_raw).isdigit() else 0
        if length == 0:
            return {}
        parsed = json.loads(self.rfile.read(length).decode())
        if not isinstance(parsed, dict):
            raise FoutArgument("body moet een JSON-object zijn")
        return parsed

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
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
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
