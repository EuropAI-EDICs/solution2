#!/usr/bin/env python3
"""Vendor de RegelRecht-engine (WASM) uit poc-veenendaal-regelrecht.

De engine is hetzelfde openbare artefact dat ook het Rijks-POC
"Regels op een plek" levert (wasm/pkg/regelrecht_engine.js + _bg.wasm).
poc-veenendaal-regelrecht heeft hem al gevendor'd met provenance; deze POC
hergebruikt die kopie en legt zijn eigen sha256-manifest bij.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BRON = REPO / "poc-veenendaal-regelrecht" / "public" / "wasm" / "pkg"
DOEL = Path(__file__).resolve().parents[1] / "public" / "wasm" / "pkg"
BESTANDEN = ["regelrecht_engine.js", "regelrecht_engine_bg.wasm"]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def hoofd() -> int:
    if not BRON.exists():
        print(f"FAAL: {BRON} ontbreekt — draai eerst poc-veenendaal-regelrecht/tools/haal_bron_op.py")
        return 1
    DOEL.mkdir(parents=True, exist_ok=True)
    manifest = {
        "gegenereerd": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bron": "poc-veenendaal-regelrecht/public/wasm/pkg (origineel: poc.regelrecht.rijks.app)",
        "bestanden": {},
    }
    for naam in BESTANDEN:
        src = BRON / naam
        if not src.exists():
            print(f"FAAL: {src} ontbreekt")
            return 1
        dst = DOEL / naam
        shutil.copyfile(src, dst)
        manifest["bestanden"][naam] = {"sha256": sha256(dst), "bytes": dst.stat().st_size}
        print(f"  {naam}: {dst.stat().st_size / 1e6:.1f} MB  sha256 {sha256(dst)[:12]}…")
    (Path(__file__).resolve().parents[1] / "data" / "wasm-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print("wasm gevendor'd; manifest in data/wasm-manifest.json")
    return 0


if __name__ == "__main__":
    sys.exit(hoofd())
