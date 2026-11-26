#!/usr/bin/env python3
"""Lokale DSO-proxy: maakt de Presenteren-punt-hits overal beschikbaar.

De app kan niet rechtstreeks tegen het DSO (CORS + sleutels horen nooit in de
browser). Deze kleine server draait op localhost en exposeert één endpoint:

    GET /dso-hit?x=<RD>&y=<RD>       → compacte samenvatting van de DSO-hit
    GET /health                      → {status: "ok", instrument: …}
    GET /cache                       → lijst met gecachte punten

- Hergebruikt `dso_overlap.client.fetch_regeltekstannotaties` (Presenteren
  pre-productie, sleutels uit .env via DSO_API_KEY — nooit in de repo).
- Cachet elke punt-hit op schijf (`data/dso-cache/`, sleutel = 0,1 m-gerond
  RD-punt); ?force=1 haalt opnieuw op.
- Alle endpoints sturen CORS-headers mee (localhost, alleen-lezen).

Start:  python3 tools/dso_proxy.py [--port 8180]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.parse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "nldt" / "simulation" / "regelrecht" / "dso_overlap"))

from nldt.simulation.regelrecht.dso_overlap.client import (  # noqa: E402
    DsoApiError,
    fetch_regeltekstannotaties,
    require_dso_key,
)

AKN = "_akn_nl_act_gm0772_2020_omgevingsplan"
CACHE_DIR = Path(__file__).resolve().parents[1] / "data" / "dso-cache"
_ART = re.compile(r"__art_([0-9]+(?:\.[0-9]+)?)")

# warm de sleutel op bij start; faal vroeg en duidelijk
try:
    API_KEY = require_dso_key()
    KEY_KORTEL = API_KEY[:6] + "…"
except Exception as e:  # pragma: no cover
    print(f"FAAL: {e}", file=sys.stderr)
    sys.exit(1)


def haal_hit(x: float, y: float, *, force: bool = False) -> dict:
    x = round(x, 1)
    y = round(y, 1)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    pad = CACHE_DIR / f"{x}-{y}.json"
    if pad.exists() and not force:
        data = json.loads(pad.read_text(encoding="utf-8"))
        data["uitCache"] = True
        return data

    payload, sha = fetch_regeltekstannotaties(
        AKN, {"type": "Point", "coordinates": [x, y]}, api_key=API_KEY
    )
    regelteksten = payload.get("regelteksten") or []
    rvi = payload.get("regelsVoorIedereen") or []
    artikelen = sorted(
        {m.group(1) for r in regelteksten if (m := _ART.search(r.get("wId", "")))},
        key=lambda s: [int(p) for p in s.split(".")]
    )
    metRefs = sum(1 for r in rvi if r.get("locatieRefs"))
    uit = {
        "punt": {"x": x, "y": y},
        "instrument": AKN,
        "omgeving": "pre-productie (Presenteren v8)",
        "sha256": sha,
        "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tellingen": {
            "regelteksten": len(regelteksten),
            "regelsVoorIedereen": len(rvi),
            "regelsMetLocatieRefs": metRefs,
            "geselecteerdeLocatieRefs": len(payload.get("geselecteerdeLocatieRefs") or []),
            "artikelen": len(artikelen),
        },
        "geselecteerdeLocatieRefs": payload.get("geselecteerdeLocatieRefs") or [],
        "artikelen": artikelen,
    }
    pad.write_text(json.dumps(uit, ensure_ascii=False), encoding="utf-8")
    uit["uitCache"] = False
    return uit


class Proxy(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # rustig houden
        sys.stderr.write("dso-proxy: " + (fmt % args) + "\n")

    def _stuur(self, code: int, body: dict | list) -> None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if parsed.path == "/health":
                self._stuur(200, {
                    "status": "ok",
                    "instrument": AKN,
                    "omgeving": "pre-productie",
                    "sleutel": KEY_KORTEL,
                    "cacheDir": str(CACHE_DIR.relative_to(REPO)),
                })
                return
            if parsed.path == "/cache":
                bestanden = sorted(CACHE_DIR.glob("*.json")) if CACHE_DIR.exists() else []
                self._stuur(200, {"punten": [b.stem for b in bestanden]})
                return
            if parsed.path == "/dso-grid":
                # alle gecachte sweep-/punt-hits compact: voor het stads-thema
                punten = []
                for b in sorted(CACHE_DIR.glob("*.json")) if CACHE_DIR.exists() else []:
                    try:
                        d = json.loads(b.read_text(encoding="utf-8"))
                        punten.append({
                            "x": d["punt"]["x"],
                            "y": d["punt"]["y"],
                            "artikelen": d.get("artikelen") or [],
                            "tellingen": d.get("tellingen") or {},
                            "fetchedAt": d.get("fetchedAt"),
                        })
                    except (json.JSONDecodeError, KeyError):
                        continue
                self._stuur(200, {"aantal": len(punten), "punten": punten})
                return
            if parsed.path == "/dso-hit":
                x = float(query["x"][0])
                y = float(query["y"][0])
                force = query.get("force", ["0"])[0] == "1"
                self._stuur(200, haal_hit(x, y, force=force))
                return
            self._stuur(404, {"fout": "onbekend pad"})
        except (KeyError, ValueError) as e:
            self._stuur(400, {"fout": f"parameters: {e}"})
        except DsoApiError as e:
            self._stuur(502, {"fout": f"DSO API: {e}"})


# --- sweep: de hele kaart bevragen (batch, hervatbaar via de cache) --------

def _gemeente_bbox() -> tuple[float, float, float, float]:
    """RD-bbox van de hele gemeente, uit de geo-bundle van de app."""
    import zipfile
    import xml.etree.ElementTree as ET
    pak = REPO / "nldt" / "simulation" / "regelrecht" / "dso_overlap" / "out" / "eindhoven__eindhoven-woensel-proxy.pakket.zip"
    if not pak.exists():
        raise SystemExit("FAAL: OW-pakket niet gevonden (geo-bron voor de gemeentebbox)")
    z = zipfile.ZipFile(pak)
    minx = miny = float("inf")
    maxx = maxy = float("-inf")
    for naam in z.namelist():
        if not naam.endswith(".gml"):
            continue
        root = ET.fromstring(z.read(naam))
        for el in root.iter():
            if el.tag.rsplit("}", 1)[-1] != "posList":
                continue
            w = (el.text or "").split()
            n = int(el.attrib.get("srsDimension", "2"))
            waarden = [float(v) for v in w]
            for i in range(0, len(waarden) - 1, n):
                x, y = waarden[i], waarden[i + 1]
                minx = min(minx, x); maxx = max(maxx, x)
                miny = min(miny, y); maxy = max(maxy, y)
    return minx, miny, maxx, maxy


def sweep(stap: float, *, delay: float = 0.6, force: bool = False) -> None:
    """Bevraag de hele gemeente op een raster; hervatbaar (cache = overslaan)."""
    x0, y0, x1, y1 = _gemeente_bbox()
    kolommen = int((x1 - x0) // stap) + 1
    rijen = int((y1 - y0) // stap) + 1
    totaal = kolommen * rijen
    print(f"sweep: bbox ({x0:.0f},{y0:.0f})–({x1:.0f},{y1:.0f}), stap {stap:.0f} m → {kolommen}×{rijen} = {totaal} punten")
    gedaan = overgeslagen = fouten = 0
    teller = 0
    import time
    for rij in range(rijen):
        y = round((y0 + rij * stap) * 10) / 10
        for kol in range(kolommen):
            x = round((x0 + kol * stap) * 10) / 10
            teller += 1
            pad = CACHE_DIR / f"{x}-{y}.json"
            if pad.exists() and not force:
                overgeslagen += 1
                continue
            try:
                haal_hit(x, y)
                gedaan += 1
                if gedaan % 25 == 0:
                    print(f"sweep: {teller}/{totaal} punten ({gedaan} nieuw, {overgeslagen} uit cache, {fouten} fouten)")
            except Exception as e:  # timeout, HTTP-fout, netwerk: één punt stopt de sweep niet
                fouten += 1
                print(f"sweep: FOUT op ({x},{y}): {e}", file=sys.stderr)
            time.sleep(delay)
    print(f"sweep klaar: {gedaan} nieuw opgehaald, {overgeslagen} uit cache, {fouten} fouten van {totaal} punten")
    if fouten:
        print(f"sweep: {fouten} punten faalden — draai opnieuw (hervatbaar); met --force alleen de fouten opnieuw")


def hoofd() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8180)
    ap.add_argument("--sweep", action="store_true",
                    help="batch: de hele gemeente bevragen op een raster (hervatbaar), dan stoppen")
    ap.add_argument("--stap", type=float, default=500.0,
                    help="rasterstap voor --sweep in meters (default 500)")
    ap.add_argument("--delay", type=float, default=0.6,
                    help="pauze tussen DSO-calls bij --sweep in seconden")
    ap.add_argument("--force", action="store_true", help="cache negeren")
    args = ap.parse_args()
    if args.sweep:
        sweep(args.stap, delay=args.delay, force=args.force)
        return
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Proxy)
    print(f"dso-proxy: http://127.0.0.1:{args.port}  (instrument {AKN}, PRE, sleutel {KEY_KORTEL})")
    print(f"dso-proxy: cache in {CACHE_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    hoofd()
