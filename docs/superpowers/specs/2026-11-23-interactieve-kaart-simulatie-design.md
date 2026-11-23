# Ontwerp: interactieve kaart-simulatie (kaart_server)

Datum: 2026-11-23 · Status: akkoord (ontwerpronde)

## Doel

De gebruiker kan de Rijnland peil-simulatie zelf besturen vanuit de
kaartpagina: starten/pauzeren, tempo regelen, live van scenario wisselen
en een eenmalige piekbui injecteren — zonder terminal en zonder
paginarefresh. De kaart (markers, sidebar, sparklines) werkt live bij.

## Componenten

1. **`SimulatieController`** (in `nldt/events/simulation/simulatie_controller.py`)
   — alle bedieningslogica, zonder HTTP:
   - beheert de simulatieloop (ronde-interval = `interval_minuten * 60 / tempo`),
     de gedeelde staat (lock) en de bui-status;
   - hergebruikt ongewijzigd: `PeilSimulator.generate_measurements`,
     `LLMEventAgent.process_event`, de in-memory event bus;
   - publieke API: `start()`, `pause()`, `set_scenario(name)`,
     `set_tempo(value)`, `inject_bui()`, `step()` (één ronde uitvoeren —
     de loop en de tests gebruiken dezelfde stap), `snapshot()` (state-dict
     voor /api/state).
2. **`kaart_server.py`** — `ThreadingHTTPServer` op poort 8080 (config:
   `--port`), serveert de live-pagina en de JSON-API; draait de controller
   in een eigen thread. CLI: `--scenario`, `--speed`, `--interval`,
   `--start-depth`, `--pause`, `--port`. Stdlib-only.
3. **Live-pagina** (inline HTML-template in `kaart_server.py`) — Leaflet-kaart
   + controlebalk (▶/⏸, scenario-select, tempo-slider, 🌧 Piekbui) +
   verbindingswaarschuwing; pollt `/api/state` elke 2 s en rendert
   markers/sidebar/sparklines client-side uit de state-JSON.
4. **`start_kaart.sh --live`** — start `kaart_server.py` i.p.v. statisch +
   demo (`NO_OPEN=1`-gedrag blijft). Bestaande batch-modus (`kaart_demo.py`)
   en statische server blijven ongewijzigd werken.

## API-contract

| Endpoint | Methode | Body | Antwoord |
|----------|---------|------|----------|
| `/api/state` | GET | — | `{"ronde", "draait", "scenario", "tempo", "interval_min", "regen_mm_u", "bui_actief", "stations": [{code, naam, polder, lat, lon, serie: [{t, level, depth}], laatste: {level, depth, trend, risk, advies, reden, tijdstip}}]}` |
| `/api/start` | POST | — | `{"ok": true}` |
| `/api/pause` | POST | — | `{"ok": true}` |
| `/api/scenario` | POST | `{"name": "storm"}` | `{"ok": true, "scenario": "storm"}`; 400 bij onbekende naam |
| `/api/tempo` | POST | `{"value": 120}` | `{"ok": true, "tempo": 120}`; 400 buiten 1–600 |
| `/api/bui` | POST | — | `{"ok": true, "bui": {"rondes": 6, "piek_mm_u": 10}}`; 409 als er al een bui actief is |

### State & threading

- De controller draait de loop in een eigen thread; alle mutaties en
  `snapshot()` gaan via één `threading.Lock`.
- Scenario-wissel en tempo gelden vanaf de volgende ronde; een actieve
  bui loopt altijd uit.
- Pauze stopt de loop; series en analyses blijven staan; start hervat.

### Piekbui

`inject_bui()` activeert een vaste curve van 6 rondes: 0 → 4 → 8 → 10 mm/u
(piek in ronde 4) → 6 → 2 mm/u; daarna neemt het gekozen scenario het weer
over. Een scenario-wissel tijdens een bui wordt toegepast zodra de bui
afloopt (en toont direct als keuze in de knoppenbalk).

## Foutafhandeling

- Ongeldige API-input → 400 met `{"error": "..."}`; bui tijdens actieve
  bui → 409.
- Poll-fouten in de pagina (server weg) → rode statusbalk "server niet
  bereikbaar — probeer opnieuw"; polling blijft doorlopen.
- Uitzonderingen in een simulatieronde worden gelogd en tellen als
  mislukte ronde; de server blijft draaien.

## Teststrategie (TDD)

- `SimulatieController`: pytest — start/pauze/snapshot, scenario-wissel
  vanaf volgende ronde, tempo beïnvloedt slaaptijd, bui-curve (regenwaarden
  per ronde), 409-voorwaarde; alle rondes in tests via `step()`
  (geen echte slaap).
- HTTP-laag: integratietest — server op poort 0, urllib-calls tegen alle
  endpoints incl. 400/409-paden.
- Handmatige acceptatie: pagina in browser (knoppen → markers kleuren mee).

## Buiten scope

- Eigen metingen handmatig invoeren (bewust weggeadeemd).
- WebSocket/SSE-push (polling van 2 s is genoeg voor dit tempo).
- Wijzigingen aan events.py, gwt-modules of de batch-modus.
