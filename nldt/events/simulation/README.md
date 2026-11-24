# Rijnland PoC Simulation met MCP Events & LLM

Een complete simulatie die demonstreert hoe MCP Events werken in de praktijk voor het **Rijnland Groundwater Table Digital Twin** project. Deze simulatie toont:

1. **Peilmetingen genereren** - Realistische waterstandsdata
2. **MCP Events publiceren** - Events naar de event bus
3. **LLM analyse** - Intelligente verwerking met Large Language Models
4. **Real-time workflow** - Automatische acties gebaseerd op events

---

## 🎯 Wat de Simulatie Doet

```
┌─────────────────────────────────────────────────────────────────┐
│                    Rijnland Peil Simulator                        │
│  Generates realistic water level measurements for Rijnland      │
│  stations based on weather scenarios                            │
└──────────────────────┬──────────────────────────────────────────┘
                       │ publishes MCP Events
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                    MCP Event Bus (Redis)                          │
│  Distributes events to all subscribers                          │
└──────────────────────┬──────────────────────────────────────────┘
                       │ delivers to
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                    LLM Event Agent                                │
│  - Subscribes to peil measurement events                        │
│  - Analyzes water level trends with LLM                         │
│  - Makes predictions about flood/ingress risks                   │
│  - Generates action recommendations                             │
│  - Publishes analysis results as new events                     │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Dashboard (Browser)                            │
│  Real-time visualization of measurements and analyses           │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🗺️ Zelf draaien: simulatie + events op de kaart

**Interactief (aanbevolen):** start de live-server en bedien alles met
knoppen op de kaart — start/pauze, tempo, scenario wisselen en een piekbui:

```bash
cd nldt/events/simulation
./start_kaart.sh --live                 # rain-scenario, tempo 60×
./start_kaart.sh --live --scenario storm --speed 120
```

De pagina op http://localhost:8080 pollt de simulatiestatus elke 2 s;
geen terminal nodig nadat de server draait.

De snelste manier om zelf te starten (alleen Python-stdlib nodig):

```bash
cd nldt/events/simulation
./start_kaart.sh                       # rain-scenario, 15 rondes, ~90 s
./start_kaart.sh --scenario storm --rondes 20
PYTHON=../../venv/bin/python ./start_kaart.sh   # eigen venv kiezen
```

Het script:
1. start de statische server op poort 8080 (als die er nog niet draait),
2. draait de simulator + LLM-agent op de in-memory event bus en schrijft
   `kaart.html` na élke ronde bij,
3. opent de kaart in je browser.

Handmatig kan hetzelfde met:

```bash
cd nldt
python3 events/simulation/kaart_demo.py --help          # opties (scenario, rondes, ...)
python3 events/simulation/kaart_server.py --help        # interactieve live-server
python3 events/simulation/server.py                     # kaart serveren op :8080
open http://localhost:8080/kaart.html                   # kaart bekijken
```

Wat er gebeurt: elke ronde publiceert de simulator `ldt.peil.measurement`-
events op de bus; de agent pollt die, analyseert (drempels in m -mv) en
publiceert `ldt.peil.analysis`-events; de kaart leest beide streams en
kleurt de loggers op risico. De stations zijn echte logger-codes met
coördinaten uit `poc-rijnland-gwt/data/gwt/gwt.json`; met
`--start-depth 0.45` start de demo net boven de ingress-drempel zodat
drempeloverschrijdingen zichtbaar worden.

Extra dependencies zijn pas nodig voor: `--llm ollama` (httpx) en de
webhook-modus van de agent (fastapi).

---

## 🚀 Snelle Start (simulator + agent zonder kaart)

### Option 1: Alles in één (aanbevolen)

```bash
# Navigeer naar nldt directory
cd nldt

# Voer de complete simulatie uit (module-modus, aanbevolen)
python -m events.simulation.run_simulation

# Of als script (werkt ook)
python events/simulation/run_simulation.py
```

Dit start:
- Peilmeting simulator (genereren van data)
- LLM Event Agent (analyseren van events)
- Beide communiceren via de in-memory event bus

De default stations zijn **echte logger-codes** uit het batch-archief
(`data/gwt/gwt.json`, bijv. `026-105-00003_GH1`) — live ingest schrijft
alléén in bestaande loggers. Elke meting bevat `water_level` (m NAP),
`surface_level` (maaiveld) en de afgeleide `depth_m_mv` (m -mv).

### Option 2: Met Redis (voor distributed testing)

```bash
# Start Redis
redis-server

# In een aparte terminal: start simulator
NLDT_EVENT_BUS=redis python -m events.simulation.run_simulation --simulator-only

# In een aparte terminal: start agent
NLDT_EVENT_BUS=redis python -m events.simulation.run_simulation --agent-only
```

### Option 3: Met Web Dashboard

```bash
# Dashboard draait naast simulator + agent op dezelfde event bus
python -m events.simulation.run_simulation --dashboard

# Open in browser: http://localhost:8003
```

---

## 📋 Componenten

### 1. Peil Simulator (`rijnland_peil_simulator.py`)

**Functies:**
- Genereert realistische peilmetingen voor Rijnland stations
- Ondersteunt verschillende weerscenario's:
  - `normal` - Normale omstandigheden
  - `rain` - Regenachtig weer
  - `drought` - Droogte
  - `storm` - Stormweer
  - `heatwave` - Hittestress
- Publiceert events naar de MCP Event Bus

**Gebruik:**
```bash
# Normale simulatie (10x snelheid)
python events/simulation/rijnland_peil_simulator.py --speed 10

# Specifiek scenario
python events/simulation/rijnland_peil_simulator.py --scenario rain

# Specifieke stations (echte logger-codes)
python events/simulation/rijnland_peil_simulator.py --stations 026-105-00003_GH1,026-105-00007_GH1

# beperkte duur
python events/simulation/rijnland_peil_simulator.py --duration 10m
```

### 2. LLM Event Agent (`llm_event_agent.py`)

**Functies:**
- Luistert naar `ldt.peil.measurement` events
- Analyseert waterstandstrends
- Gebruikt LLM (of rule-based fallback) voor:
  - Risico beoordeling (low, medium, high, critical)
  - Trend analyse (rising, falling, stable)
  - Actie aanbevelingen
- Publiceert analyse resultaten als nieuwe events

**Ondersteunde LLM Providers:**
- `ollama` - Lokale Ollama server (aanbevolen)
- `openai` - OpenAI API
- `local` - Rule-based fallback (geen LLM nodig)

**Gebruik:**
```bash
# Met Ollama (aanbevolen)
NLDT_LLM_PROVIDER=ollama NLDT_LLM_MODEL=qwen3:8b \
  python events/simulation/llm_event_agent.py

# Met OpenAI
export OPENAI_API_KEY=your-key
NLDT_LLM_PROVIDER=openai NLDT_LLM_MODEL=gpt-4 \
  python events/simulation/llm_event_agent.py

# Rule-based (geen LLM nodig)
python events/simulation/llm_event_agent.py --llm local

# Als webhook server
python events/simulation/llm_event_agent.py --mode webhook --port 8002
```

### 3. Dashboard (`static/dashboard.html`)

**Functies:**
- Real-time visualisatie van:
  - Recente metingen
  - LLM analyses
  - Actieve waarschuwingen
  - Waterstand trends (grafiek)
- WebSocket connectie voor live updates
- Responsief design

**Gebruik:**
```bash
# Start dashboard server
python events/simulation/run_simulation.py --dashboard

# Open in browser: http://localhost:8003
```

---

## 🎯 Scenario's

### Scenario 1: Normale Dag

```bash
python events/simulation/run_simulation.py \
  --scenario normal \
  --speed 10 \
  --duration 5m
```

**Wat gebeurt:**
- Waterstanden fluctueren licht
- LLM detecteert normale patronen
- Geen waarschuwingen gegenereerd

### Scenario 2: Zware Regenbui

```bash
python events/simulation/run_simulation.py \
  --scenario rain \
  --speed 20 \
  --duration 10m
```

**Wat gebeurt:**
- Waterstanden stijgen snel
- LLM detecteert risico op overstroming
- Waarschuwingen voor waterpomp actie
- Risiconiveau: HIGH → CRITICAL

### Scenario 3: Storm (Piek Intensiteit)

```bash
python events/simulation/rijnland_peil_simulator.py \
  --scenario storm \
  --speed 30
```

**Wat gebeurt:**
- Extreem zware regen (5-10 mm/uur)
- Waterstanden stijgen zeer snel
- CRITICAL risico niveau
- Directe actie aanbevolen

### Scenario 4: Droogte

```bash
python events/simulation/run_simulation.py \
  --scenario drought \
  --speed 5 \
  --duration 15m
```

**Wat gebeurt:**
- Waterstanden dalen langzaam
- LLM detecteert droogte risico
- Waarschuwing voor waterpomp UIT
- Risiconiveau: MEDIUM

---

## 🔧 Configuratie

### Environment Variables

| Variable | Beschrijving | Default | Vereist |
|----------|--------------|---------|---------|
| `NLDT_EVENT_BUS` | Event bus type | `memory` | Nee |
| `NLDT_REDIS_URL` | Redis URL | `redis://localhost:6379/0` | Nee |
| `NLDT_LLM_PROVIDER` | LLM provider | `local` | Nee |
| `NLDT_LLM_MODEL` | LLM model | `qwen3:8b` | Nee |
| `OLLAMA_BASE_URL` | Ollama server | `http://localhost:11434` | Nee |
| `OPENAI_API_KEY` | OpenAI key | - | Alleen voor OpenAI |

### Voorbeeld Configuratie (Ollama)

```bash
# Start Ollama (als je het nog niet hebt)
ollama pull qwen3:8b
ollama serve

# Start simulatie met Ollama
export NLDT_LLM_PROVIDER=ollama
export NLDT_LLM_MODEL=qwen3:8b
export OLLAMA_BASE_URL=http://localhost:11434

python events/simulation/run_simulation.py
```

---

## 📊 Wat de LLM Doet

Wanneer een peilmeting event binnenkomt:

### 1. Data Verzamelen
```json
{
  "station_id": "B01H01",
  "water_level": -0.25,
  "timestamp": "2026-01-15T10:30:00Z",
  "quality": "validated"
}
```

### 2. Context Toevoegen
- Voegt historische metingen toe (laatste 5 metingen)
- Berekent trend (stijgend, dalend, stabiel)
- Voegt weerinformatie toe (indien beschikbaar)

### 3. Prompt naar LLM
```
Je bent een waterbeheer expert voor Hoogheemraadschap Rijnland.
Analyseer de volgende waterstandsmetingen voor station B01H01 en geef een advies.

Huidige meting:
- Waterstand: -0.250m (ten opzichte van NAP)
- Trend: rising

Recent verloop:
  2026-01-15T10:15:00Z: -0.300m (+0.050m)
  2026-01-15T10:00:00Z: -0.350m (+0.050m)
  2026-01-15T09:45:00Z: -0.400m (+0.050m)

Drempels:
- Ingress (Waterpump ON): 0.4m
- Droogte (Waterpump OFF): 1.2m

Geef je analyse in JSON formaat...
```

### 4. LLM Response
```json
{
  "trend": "rising",
  "risk_level": "high",
  "confidence": 0.95,
  "recommendation": "Waterpomp AAN, nauwlettend monitoren. Waterstand stijgt snel door recent regenval.",
  "reasoning": "Waterstand is in 45 minuten met 0.15m gestegen. Bij deze snelheid wordt de ingress drempel (0.4m) binnen 1 uur bereikt."
}
```

### 5. Actie
- Publiceert analyse als nieuw event (`ldt.peil.analysis`)
- Kan automatisch acties triggeren (bijv. pompen inschakelen)

---

## 🎨 Dashboard Features

Het dashboard toont:

### 1. Statistische Overzicht
- ✅ Actieve stations
- ✅ Totaal events
- ✅ Totaal analyses
- ✅ Hoogste risiconiveau

### 2. Recente Metingen
- Station ID en tijdstempel
- Waterstand in meters NAP
- Trend indicator (↑ ↗ ↘)
- Risiconiveau badge
- Samenvatting van LLM advies

### 3. LLM Analyses
- Volledige analyse details
- Risiconiveau
- Trend
- Aanbevelingen
- Redenering

### 4. Waterstand Trends
- Interactieve grafiek
- Meerdere stations tegelijk
- Tijdseries visualisatie

### 5. Actieve Waarschuwingen
- Alleen HIGH en CRITICAL risico's
- Sorteerbaar op tijd
- Direct zichtbaar

---

## 🔌 Integratie met Echte Systemen

### 1. Echte Peilmetingen

Vervang de simulator met echte data:

```python
from services.mcp_servers.events import publish_peil_measurement

# Bij ontvangst van echte meting
publish_peil_measurement(
    station_id="B01H01",
    water_level=-0.25,
    timestamp=datetime.now(timezone.utc).isoformat(),
    quality="validated",
    source="rijnland_live"
)
```

### 2. Echte LLM (Ollama)

```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Pull model
ollama pull qwen3:8b

# Start server
ollama serve
```

### 3. Productie Deployment

```bash
# Start Redis
docker run -d -p 6379:6379 redis

# Start services met Docker
docker-compose -f nldt/docker-compose.events.yml up -d

# Start simulator (in container)
docker exec -it nldt-poc-mcp python events/simulation/rijnland_peil_simulator.py --scenario rain

# Start agent (in container)
docker exec -it nldt-poc-mcp python events/simulation/llm_event_agent.py --llm ollama
```

---

## 🐛 Troubleshooting

### Probleem: LLM reageert niet

**Oplossingen:**
- Controleer of Ollama server draait: `ollama ps`
- Controleer model: `ollama list`
- Test connectie: `curl http://localhost:11434/api/tags`

### Probleem: Geen events zichtbaar

**Oplossingen:**
- Controleer event bus: `NLDT_EVENT_BUS=memory` voor testing
- Check logs van simulator en agent
- Test met: `python events/test_events.py`

### Probleem: Dashboard verbindt niet

**Oplossingen:**
- Controleer of dashboard server draait
- Check WebSocket URL in browser console
- Test API: `curl http://localhost:8003/events`

---

## 📚 Voorbeeld Workflow

### Stap 1: Start de Simulatie

```bash
# Terminal 1: Start simulator
python events/simulation/run_simulation.py --scenario rain --speed 20

# Terminal 2: Start agent
python events/simulation/llm_event_agent.py --llm local

# Terminal 3: Start dashboard
python events/simulation/run_simulation.py --dashboard
```

### Stap 2: Open Dashboard

Open je browser en ga naar: **http://localhost:8003**

### Stap 3: Observeer de Simulatie

Je zult zien:
1. **Metingen** verschijnen in de linkerboven panel
2. **LLM Analyses** verschijnen in de rechterboven panel
3. **Waterstand grafiek** toont de trends
4. **Waarschuwingen** verschijnen als het risiconiveau hoog wordt

### Stap 4: Experimenteer

Probeer verschillende scenario's:
- `--scenario storm` - voor extreme regen
- `--scenario drought` - voor droogte
- `--speed 1` - voor real-time simulatie

---

## 🎯 Leerdoelen

Deze simulatie demonstreert:

1. **MCP Events in de Praktijk**
   - Hoe events gepubliceerd worden
   - Hoe agents naar events luisteren
   - Hoe events data door het systeem bewegen

2. **Real-time Data Processing**
   - Geen polling nodig
   - Directe reactie op data wijzigingen
   - Schaalbaar architectuur

3. **LLM Integratie**
   - Hoe LLM's kunnen helpen met data analyse
   - Hoe LLM's context kunnen begrijpen
   - Hoe LLM's acties kunnen aanbevelen

4. **LDT Toolbox Architectuur**
   - Hoe PoCs met elkaar communiceren
   - Hoe events de "lijm" zijn tussen systemen
   - Hoe real-time beslissingen genomen kunnen worden

---

## 🚀 Volgende Stappen

Na het uitproberen van de simulatie, kun je:

1. **Echte data integreren** - Vervang de simulator met echte peilmetingen
2. **Meer LLM modellen testen** - Probeer verschillende modellen en providers
3. **Automatische acties implementeren** - Koppel de analyses aan echte pompen
4. **Uitbreiden naar andere PoCs** - Voeg PoC-1 (Utrecht) toe
5. **Monitoring en alerting** - Voeg e-mail/SMS notificaties toe

---

## 📖 Verwante Documentatie

- [MCP Events Overview](../../README.md)
- [nLDT Architecture](../../00-architecture.md)
- [PoC-6 Rijnland GWT](../../poc-rijnland-gwt/README.md)
- [MCP Events Specification](https://modelcontextprotocol.io/extensions/events/overview)

---

**Veel plezier met de simulatie!** 🌊💡
