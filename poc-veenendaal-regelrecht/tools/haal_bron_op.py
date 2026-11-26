#!/usr/bin/env python3
"""Haal de bron-bundle en WASM-engine van het originele POC op (cache-first).

Logt in met het wachtwoord uit de omgeving (POC_WACHTWOORD) of de ingebakken
standaardwaarde, downloadt /bron/spoorzone en wasm/pkg/*, verifieert met
sha256 en legt alles in public/ zodat de dev-server ze statisch serveert.
Provenance: data/manifest.json (bevraagtijdstip + hashes).

Gebruik:  python3 tools/haal_bron_op.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASIS = "https://poc.regelrecht.rijks.app"
PAD = "/regels-op-een-plek"
WACHTWOORD = os.environ.get("POC_WACHTWOORD", "ZcpK9-Amuvf-XYcL8-FZB3N")

PROJECT = Path(__file__).resolve().parent.parent
PUBLIC = PROJECT / "public"
DATA = PROJECT / "data"


def _get(url: str, cookie: str | None = None):
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "poc-veenendaal-regelrecht/haal-bron")
    if cookie:
        req.add_header("Cookie", cookie)
    with urllib.request.urlopen(req, timeout=300) as resp:
        return resp.headers, resp.read()


def login() -> str:
    """Formulier-login op de toegangsgate; geeft sessie-cookie terug."""
    headers, _ = _get(f"{BASIS}{PAD}/")
    gate = headers.get("Set-Cookie", "").split(";")[0]
    form = urllib.parse.urlencode({"verder": f"{PAD}/", "wachtwoord": WACHTWOORD}).encode()
    req = urllib.request.Request(f"{BASIS}/_toegang/regels-op-een-plek", data=form)
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    req.add_header("Cookie", gate)
    with urllib.request.urlopen(req, timeout=60) as resp:
        sessie = resp.headers.get("Set-Cookie", "").split(";")[0]
    if not sessie:
        raise SystemExit("login mislukt: geen sessie-cookie")
    return sessie


def download(cookie: str, url: str) -> bytes:
    _, body = _get(url, cookie=cookie)
    return body


def main() -> int:
    (PUBLIC / "bron").mkdir(parents=True, exist_ok=True)
    (PUBLIC / "wasm" / "pkg").mkdir(parents=True, exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)

    cookie = login()
    print("ingelogd op", BASIS)

    doelen = {
        "public/bron/spoorzone.json": f"{BASIS}{PAD}/bron/spoorzone",
        "public/wasm/pkg/regelrecht_engine.js": f"{BASIS}{PAD}/wasm/pkg/regelrecht_engine.js",
        "public/wasm/pkg/regelrecht_engine_bg.wasm": f"{BASIS}{PAD}/wasm/pkg/regelrecht_engine_bg.wasm",
    }
    manifest = {
        "bevraagtijd": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "bron": BASIS,
        "bestanden": {},
    }
    for relatief, url in doelen.items():
        body = download(cookie, url)
        pad = PROJECT / relatief
        pad.write_bytes(body)
        digest = hashlib.sha256(body).hexdigest()
        manifest["bestanden"][relatief] = {
            "url": url,
            "bytes": len(body),
            "sha256": digest,
        }
        print(f"{relatief}: {len(body):,} bytes  sha256 {digest[:12]}…")

    versie = download(cookie, f"{BASIS}{PAD}/versie.json")
    (DATA / "versie_origineel.json").write_bytes(versie)

    (DATA / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("manifest geschreven naar data/manifest.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
