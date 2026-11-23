# MCP Events Implementatie Samenvatting

## Status (november 2026): **WERKEND — getest op memory bus + fakeredis**

De MCP Events-keten is gerepareerd en getest na de review van 23 november
2026. Wat nu werkt:

- `MemoryEventBus` en `RedisEventBus` (streams, cursors, webhook-bezorging
  op publicatiemoment) — `python events/test_events.py`: **13/13**.
- HTTP-routes `events/list`, `events/poll`, `events/subscribe`,
  `events/unsubscribe` en `GET /health` op beide MCP-servers via de
  gedeelde `register_events_routes` — `pytest events/test_server_routes.py`: **7/7**.
- Webhook-handler PoC-6 met echte gwt-API's (`archive.load/save`,
  `predict.forecast_logger`, `triggers.evaluate`) en m-NAP→m-mv-conversie —
  `pytest tests` in `poc-rijnland-gwt`: **30/30**.
- In-process demo: simulator → event bus → LLM/rule-based agent →
  `ldt.peil.analysis`-events (met `--dashboard` live op :8003).

## Wat er gerepareerd is (review-bevindingen)

| # | Bevinding | Fix |
|---|-----------|-----|
| 1 | Webhook riep niet-bestaande gwt-API's aan (`load_archive`, `predict_depths`, `generate_trigger`, `update_hex_map`) | Nieuw `gwt/live.py` gebruikt `archive.load/save`, `forecast_logger`, `evaluate`; geen nep-`h3_updated` meer |
| 2 | `uuid` niet geïmporteerd in poc_server → NameError op élke tool-call | `import uuid` toegevoegd + regression-test |
| 3 | `mcp.custom_route` als methode aangeroepen → routes bestonden niet | Gedeelde `register_events_routes(mcp)` met correcte decorator + Starlette Request/Response-handlers |
| 4 | `verify_webhook_signature` crashte (`hmac` scope) | `hmac`/`hashlib` op module-niveau; round-trip getest |
| 5 | Drie verschillende secret-defaults; env-var nergens gelezen | `get_webhook_secret()` leest `NLDT_WEBHOOK_SECRET`; zelfde default (`default-secret-change-me`) in events.py, webhook.py en agent |
| 6 | Webhook-bezorging was een `pass`-stub | Bezorging op publicatiemoment (snapshot) in beide bussen, HMAC-gesigned |
| 7 | Archief-format en eenheden verkeerd (m NAP vs m -mv) | Conversie in `gwt.live.resolve_depth`; archief in bestaand loggers/days-formaat; onbekende stations geweigerd |
| 8 | `docker-compose.events.yml` was ongeldige YAML zonder deps/healthchecks | Geldige YAML, pip-install in command, python-healthchecks tegen `/health`, relatieve mounts |
| 9 | `run_simulation.py` crashte als script (relatieve import) | Dual-mode import (script én `python -m`) |
| 10 | `await uvicorn.run(...)` in agent en dashboard | `uvicorn.Server(...).serve()` |
| 11 | Redis-bus: ongeldig stream-ID + blokkerende poll | Auto stream-ids van Redis, exclusieve cursor-hervatting, niet-blokkerend |
| 12 | `ldt.peil.analysis` nooit geregistreerd | Geregistreerd in data_server (payload-schema in README) |
| 13 | Simulator: verzonnen station-codes, geen eenheid-velden | Echte logger-codes + `surface_level`/`depth_m_mv`; `--speed` werkt in rain-event |

## Eenheden (belangrijk!)

Peilmetingen: **water_level in m NAP** (kan negatief zijn). GWT-keten:
**diepte in m -mv** (positief; ≤ 0.4 → WaterpumpON, ≥ 1.2 → WaterpumpOFF).
Conversie: `depth = surface_level − water_level`; stuur `depth_m_mv` direct
mee óf `water_level` + `surface_level`.

## Hoe te gebruiken

```bash
# Demo in één proces (memory bus)
cd nldt && python -m events.simulation.run_simulation

# Infrastructuur (Redis + servers + webhook)
cd nldt && docker-compose -f docker-compose.events.yml up -d

# Tests
cd nldt && python events/test_events.py && python -m pytest events/ -q
cd poc-rijnland-gwt && python -m pytest tests -q
```

## Bekende beperkingen

- STREAM delivery: gedeclareerd, niet geïmplementeerd.
- RedisEventBus: getest tegen fakeredis (streams-compatibel), niet tegen
  live Redis — verifieer in de compose-stack.
- Webhook-bezorging: door publicerend proces, geen retry/backoff-wachtrij.
- Live ingest: dagniveau (laatste event per dag wint); regen ontbreekt in
  het live-pad (forecast persistence/CART met rain=0).
- Hexmap/H3: hoort bij de batch-run, niet per event.
