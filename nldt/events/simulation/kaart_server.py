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

# Wordt vervangen door de volledige pagina in de volgende taak. De placeholder
# noemt 'api/state' zodat de smoke-test op de pagina alvast groen is.
LIVE_HTML = "<!doctype html><html><body>live kaart (volgt; data via /api/state)</body></html>"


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
