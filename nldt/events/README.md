# nLDT MCP Events Infrastructure

Event-driven workflows voor de LDT Toolbox, naar het patroon van de
[MCP Events extension](https://modelcontextprotocol.io/extensions/events/overview) (SEP-3415):
een event bus (memory / Redis), een getypeerd event-registry, HTTP-routes
op de MCP-servers en HMAC-gesignede webhook-bezorging.

## Status (november 2026) — wat werkt en wat niet

| Onderdeel | Status |
|-----------|--------|
| `MemoryEventBus` (publish/poll/subscribe, webhook-bezorging) | ✅ werkend, getest |
| `RedisEventBus` (streams, cursor-hervatting, niet-blokkerende poll) | ✅ werkend, getest tegen fakeredis (streams-compatibel); nog niet tegen een live Redis-server |
| HTTP-routes `events/list`, `events/poll`, `events/subscribe`, `events/unsubscribe`, `GET /health` | ✅ werkend op beide MCP-servers (`register_events_routes`) |
| Webhook-handler PoC-6 Rijnland (`gwt/live`) | ✅ werkend: m-NAP→m-mv-conversie, archief-update, `triggers.evaluate`, `predict.forecast_logger` |
| Simulator + LLM-agent demo (in-process, memory bus) | ✅ werkend |
| STREAM delivery mode | ⚠️ gedeclareerd maar niet geïmplementeerd |
| Hexmap/H3-update per event | ❌ bewust niet: hexmap wordt gegenereerd door de volledige batch-run (`run.py`), niet per event |
| Regenkoppeling in het live-pad | ⚠️ forecast werkt met rain=0 en persistence bij korte reeksen; regen komt uit de batch-run |

Tests: `python events/test_events.py` (13 checks, script-suite) en
`python -m pytest events/test_server_routes.py` (7 checks) in `nldt/`,
`python -m pytest tests` (30 checks) in `poc-rijnland-gwt/`.

## Architectuur

```
┌─────────────────────────────────────────────────────────────┐
│                    MCP EVENT BUS (Redis / memory)             │
└─────────────────┬───────────────────────┬───────────────────┘
                  │                       │
        ┌─────────▼─────────┐    ┌────────▼─────────┐
        │  nldt-data-mcp     │    │  nldt-poc-mcp     │
        │  (data events)     │    │  (process events) │
        │  POST /events/*    │    │  POST /events/*   │
        └─────────┬─────────┘    └─────────┬─────────┘
                  │ webhook (HMAC-signed)  │
        ┌─────────▼─────────┐    ┌────────▼─────────┐
        │  Webhook Handler   │    │  MCP Clients      │
        │  poc-rijnland-gwt  │    │  (agents, CLI)    │
        │  → gwt/live ingest │    │                   │
        └────────────────────┘    └───────────────────┘
```

Webhook-subscriptions worden bezorgd op het moment van publiceren
(snapshot-semantiek) door het publicerende proces; de ontvanger verifieert
de `mcp-signature` header (`sha256=<hex>`).

## Event Types

### Data events (nldt-data-mcp)

| Event Type | Beschrijving | Delivery | Belangrijkste payload |
|------------|-------------|----------|----------------------|
| `ldt.peil.measurement` | Peilmeting | POLL, WEBHOOK | `station_id`, `timestamp`, `water_level` (m NAP), `surface_level` (m NAP, optioneel), `depth_m_mv` (m -mv, optioneel), `quality`, `source` |
| `ldt.peil.analysis` | LLM/rule-based analyse | POLL, WEBHOOK | `station_id`, `risk_level`, `depth_m_mv`, `trend`, `recommendation` |
| `ldt.norm.updated` | Normwijziging | POLL, WEBHOOK | `norm_id`, `document_id`, `change_type` |
| `ldt.process.completed` | Procesvoltooiing | POLL, STREAM | `job_id`, `process_type`, `status` |

### Process events (nldt-poc-mcp)

| Event Type | Beschrijving | Delivery |
|------------|-------------|----------|
| `ldt.poc.process.completed` | PoC-tool voltooid | POLL, STREAM |

**Eenheden:** peilmetingen zijn waterstanden in **m NAP**; de GWT-keten
rekt in **diepte (m onder maaiveld)**. De conversie gebeurt op de
webhook-grens: stuur `depth_m_mv` mee óf `water_level` + `surface_level`
(maaiveld). Zonder beide wordt het event geweigerd (HTTP 400).

## Quick Start

### 1. Alles lokaal (memory bus, één proces)

```bash
cd nldt
python -m events.simulation.run_simulation          # simulator + agent
python -m events.simulation.run_simulation --dashboard  # + dashboard op :8003
```

Of het script-pad (werkt ook): `python events/simulation/run_simulation.py`.
LLM-analyse gebruikt `--llm ollama --model <model>` (default: rule-based).

### 2. Events publishen (sync én async context werkt)

```python
from services.mcp_servers.events import publish_peil_measurement

publish_peil_measurement(
    station_id="026-105-00003_GH1",   # echte logger-code uit het archief
    water_level=-0.45,                # m NAP
    surface_level=0.3,                # maaiveld m NAP → depth = 0.75 m -mv
)
```

### 3. Infrastructuur met Docker

```bash
cd nldt
docker-compose -f docker-compose.events.yml up -d
curl -f http://localhost:8092/health       # data-mcp
curl -f http://localhost:8001/health       # webhook handler
```

De servers kiezen hun bus via `NLDT_EVENT_BUS` (memory|redis) op de eerste
`get_event_bus()`-aanroep; compose zet redis met `redis://redis:6379/0`.

### 4. Events routes (HTTP)

```bash
curl -X POST http://localhost:8092/events/list
curl -X POST http://localhost:8092/events/poll \
  -H 'content-type: application/json' \
  -d '{"name": "ldt.peil.measurement", "cursor": null}'
```

Antwoord poll: `{"events": [...], "cursor": "<stream/cursor-id>", "nextPollMs": 5000}`.
Poll met een onbekende cursor geeft HTTP 400 (bewust: geen stille herlevering).

### 5. Webhook-subscription

```python
# callback moet https:// zijn; http://localhost/127.0.0.1 is toegestaan voor dev
result = await handle_events_subscribe("ldt.peil.measurement",
                                       "http://127.0.0.1:8001/events/peil")
```

### 6. Webhook-handler direct testen

```bash
cd poc-rijnland-gwt
NLDT_WEBHOOK_SECRET=dev-secret uvicorn webhook:app --port 8001

python - <<'EOF'
import json, hashlib, hmac, urllib.request
secret = b"dev-secret"
body = json.dumps({
    "eventId": "test-1", "name": "ldt.peil.measurement",
    "timestamp": "2026-11-23T10:30:00+00:00",
    "data": {"station_id": "026-105-00003_GH1", "water_level": -0.45,
             "surface_level": 0.3, "timestamp": "2026-11-23T10:30:00+00:00",
             "quality": "validated"},
}).encode()
sig = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
req = urllib.request.Request("http://localhost:8001/events/peil", data=body,
    headers={"content-type": "application/json", "mcp-signature": sig})
print(urllib.request.urlopen(req).read().decode())
EOF
```

Live ingest schrijft alléén in loggers die al in `data/gwt/gwt.json` staan
(draai eerst de batch-poc); een live dag overschrijft de gesimuleerde dag
en markeert de logger `measured` — het merge_real-patroon.

## Configuratie

| Variable | Beschrijving | Default |
|----------|-------------|---------|
| `NLDT_MCP_TRANSPORT` | MCP transport (`stdio` / `streamable-http`) | `stdio` |
| `NLDT_EVENT_BUS` | Bus (`memory` / `redis`), gelezen door `get_event_bus()` | `memory` |
| `NLDT_REDIS_URL` | Redis-URL | `redis://localhost:6379/0` |
| `NLDT_WEBHOOK_SECRET` | HMAC-secret voor webhooks | `default-secret-change-me` |
| `NLDT_OFFLINE` | Offline mode (geen remote calls) | `0` |
| `NLDT_GWT_ARCHIVE` | Archiefpad voor de webhook | `poc-rijnland-gwt/data/gwt/gwt.json` |

## Security

- Webhooks zijn HMAC-SHA256-gesigned (`mcp-signature: sha256=<hex>`);
  zender en ontvanger moeten dezelfde `NLDT_WEBHOOK_SECRET` hebben.
- Het default secret is alleen voor dev; zet in productie:
  `export NLDT_WEBHOOK_SECRET=$(openssl rand -hex 32)`.
- `events/subscribe` vereist `https://`-callbacks; `http://localhost` en
  `http://127.0.0.1` zijn uitgezonderd voor lokale poc's.

## Bekende beperkingen

- **STREAM** is gedeclareerd maar niet geïmplementeerd; gebruik POLL of WEBHOOK.
- **RedisEventBus** is getest tegen fakeredis; zet `NLDT_EVENT_BUS=redis` in de
  compose-stack en verifieer met `events/poll` tegen een live Redis.
- **Webhook-bezorging** gebeurt door het publicerende proces (geen aparte
  delivery-wachtrij, geen retries met backoff).
- **Live ingest** schrijft op dagniveau: meerdere events per dag = laatste wint.
- **Hexmap/H3** en regenkoppeling horen bij de batch-run, niet bij het live-pad.

## References

- [MCP Events Specification](https://modelcontextprotocol.io/extensions/events/overview)
- [Standard Webhooks](https://www.standardwebhooks.com/)
- PoC-workflow: [poc-rijnland-gwt/README.md](../../poc-rijnland-gwt/README.md)
