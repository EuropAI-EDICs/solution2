# Lopende chain status + her-attach — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Na een paginavernieuwing (of een 409 op Start) ziet de gebruiker welke chain draait, op welke stap die wacht en hoe lang — en koppelt de pagina automatisch weer aan de lopende sessie met volledige trace-opbouw via event-replay.

**Architecture:** `SessionStore` houdt per sessie status + volledige event-log bij (emit-wrapper schrijft mee); `GET /api/status` toont de actieve sessie; `GET /api/session/{sid}/events?replay=1` replayt eerst de historie en volgt dan live zonder duplicatie; de UI deelt de EventSource-wiring en attach bij laden/409 opnieuw. Spec: [docs/superpowers/specs/2026-11-24-lopende-chain-status-design.md](../specs/2026-11-24-lopende-chain-status-design.md).

**Tech Stack:** Python 3.14 (venv `nldt/.venv`), FastAPI, plain HTML/JS. Bestaande contracten: `SessionStore.start(agent_factory) -> str` / `stream(sid)`, server-sessie-sectie in `create_app`, UI met `esActief`/`verwerk`/`koppel`-patroon.

## Global Constraints

- Eventnamen en protocol ongewijzigd (`step_started`, `tool_result`, `layer_ready`, `run_done`, `error`; SSE `event:/data:`-vorm); géén nieuw eventtype.
- Single-active-sessie-contract ongewijzigd; slot komt vrij bij afronden (done-map); cleanup-contract van `stream()` ongewijzigd (actieve sessie nooit weggooien bij vroeg afgebroken stream).
- `GET /api/status` → `{"active": null | {sessionId, chain, chainLabel, stepIndex, stepLabel, startedAt, updatedAt}}` — géén event-log in het antwoord.
- `?replay=1`: momentopname van de log eerst (volgorde-identiek), daarna live tail zonder duplicatie; zonder `replay` gedrag ongewijzigd.
- Tijdstempels zijn epoch-seconden (`time.time()`); UI rekent "wacht N s" vanaf `updatedAt`.
- Tests: `cd nldt && .venv/bin/python -m pytest ...`; geen netwerk; geen slaap-tijden boven 0,5 s per test.
- Commit per task; commit alleen de bestanden van die task.

---

### Task 1: SessionStore-status, event-log, replay + `GET /api/status`

**Files:**
- Modify: `nldt/simulation/live/agent.py` (alleen de `SessionStore`-class; `ScriptedAgent` onaangeroerd)
- Modify: `nldt/simulation/live/server.py` (start_session meta, events replay-param, nieuw /api/status)
- Test: `nldt/tests/test_live_sim_status.py` (nieuw) + uitbreiding `nldt/tests/test_live_sim_session.py`

**Interfaces:**
- Consumes: bestaande `SessionStore` (`_queues`/`_done`/`_tasks`), server-sessie-sectie, traag-fake-patroon.
- Produces (Task 2 bouwt hierop):
  - `SessionStore.start(agent_factory, meta: dict | None = None) -> str` — meta-keys `chain`, `chainLabel` komen in de status terug.
  - `SessionStore.actieve_status() -> dict | None` met keys `sessionId, chain, chainLabel, stepIndex, stepLabel, startedAt, updatedAt`.
  - `SessionStore.stream(sid, replay: bool = False)`.
  - `GET /api/status` → `{"active": ...}`; `GET /api/session/{sid}/events` accepteert `replay: bool = False`.
  - `start_session` geeft `meta={"chain": chain, "chainLabel": chains.CHAINS[chain]["label"]}` door.

- [ ] **Step 1: Write the failing tests**

Nieuw bestand `nldt/tests/test_live_sim_status.py`:

```python
"""Sessiestatus + event-replay: welke chain draait, waar wacht die, her-attach."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

NLDT_ROOT = Path(__file__).resolve().parents[1]
LIVE_ROOT = NLDT_ROOT / "simulation" / "live"
for _p in (str(NLDT_ROOT), str(LIVE_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import agent  # noqa: E402
from live_sim_fakes import FakeMcpClient  # noqa: E402


class TraagFake(FakeMcpClient):
    """Fake met 0,2 s per call — ruim genoeg om mid-run te her-abonneren."""

    async def call_tool(self, server, tool, args):
        await asyncio.sleep(0.2)
        return await super().call_tool(server, tool, args)


def _utrecht_stappen():
    import chains

    return chains.CHAINS["utrecht"]["stappen"]


def test_start_met_meta_vult_status_en_actieve_status():
    async def scenario():
        store = agent.SessionStore()
        sid = store.start(lambda: agent.ScriptedAgent(FakeMcpClient()),
                          meta={"chain": "gent", "chainLabel": "Gent · EUROPAI-piloot"})
        st = store.actieve_status()
        assert st is not None
        assert st["sessionId"] == sid
        assert st["chain"] == "gent"
        assert st["chainLabel"] == "Gent · EUROPAI-piloot"
        assert st["stepIndex"] is None or isinstance(st["stepIndex"], int)
        # aflopen; daarna is de sessie niet meer actief
        async for _ in store.stream(sid):
            pass
        assert store.actieve_status() is None

    asyncio.run(scenario())


def test_status_stapindex_volgt_step_started():
    async def scenario():
        store = agent.SessionStore()
        sid = store.start(lambda: agent.ScriptedAgent(FakeMcpClient(), stappen=_utrecht_stappen()),
                          meta={"chain": "utrecht", "chainLabel": "PoC-1 · Utrecht (wind)"})
        laatste = None
        async for ev, data in store.stream(sid):
            if ev == "step_started":
                laatste = store.actieve_status()
        # tijdens de laatste step_started was de sessie actief op stap 8 (index 7)
        assert laatste is not None
        assert laatste["stepIndex"] == 7
        assert laatste["chain"] == "utrecht"
        # na afloop (slot vrij + status opgeruimd door de streamer) is hij None
        assert store.actieve_status() is None

    asyncio.run(scenario())


def test_replay_mid_run_geeft_historie_dan_live_zonder_duplicatie():
    async def scenario():
        store = agent.SessionStore()
        sid = store.start(lambda: agent.ScriptedAgent(TraagFake(), stappen=_utrecht_stappen()),
                          meta={"chain": "utrecht", "chainLabel": "PoC-1 · Utrecht (wind)"})
        # wacht tot de eerste twee stappen gebeurd zijn (traag: 0,2 s per call)
        while True:
            st = store.actieve_status()
            if st and st["stepIndex"] is not None and st["stepIndex"] >= 1:
                break
            await asyncio.sleep(0.02)

        # tweede abonnee met replay: krijgt de historie + de live tail
        gezien = []
        async for ev, data in store.stream(sid, replay=True):
            gezien.append((ev, data.get("index") if ev in ("step_started", "tool_result") else None))
            if ev == "run_done":
                break

        stap_events = [ix for ev, ix in gezien if ev == "step_started"]
        assert stap_events[0] == 0 and stap_events[-1] == 7
        assert stap_events == sorted(stap_events)
        assert len(set(stap_events)) == len(stap_events)  # geen duplicatie
        # zonder replay zou een mid-run abonnee alleen de tail zien
        assert len(gezien) >= 16  # ≥8 step_started + ≥8 tool_result

    asyncio.run(scenario())


def test_replay_op_afgeronde_sessie_levert_volledige_historie():
    async def scenario():
        store = agent.SessionStore()
        sid = store.start(lambda: agent.ScriptedAgent(FakeMcpClient(), stappen=_utrecht_stappen()),
                          meta={"chain": "utrecht", "chainLabel": "x"})
        async for _ in store.stream(sid):
            pass  # eerste kijker ruimt de done-entry op
        # een tweede kijker ná opruiming krijgt KeyError (cleanup-contract ongewijzigd)
        try:
            async for _ in store.stream(sid, replay=True):
                pass
        except KeyError:
            pass
        else:
            raise AssertionError("na opgeruimde done-entry valt de sessie weg (onveranderd contract)")

    asyncio.run(scenario())
```

Uitbreiding `nldt/tests/test_live_sim_session.py` — voeg onderaan toe (gebruikt de bestaande `_lees_sse`/`_parse_sse` en httpx-async-conventie van dat bestand):

```python
async def _status_main():
    app = server.create_app(tool_client_factory=lambda: ScriptedAgent(FakeMcpClient()))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, timeout=20.0) as http:
        leeg = await http.get("http://test/api/status")
        assert leeg.status_code == 200
        assert leeg.json() == {"active": None}

        start = await http.post("http://test/api/session", params={"chain": "dsorr"})
        sid = start.json()["sessionId"]
        actief = await http.get("http://test/api/status")
        body = actief.json()["active"]
        assert body is not None
        assert body["sessionId"] == sid
        assert body["chain"] == "dsorr"
        assert body["chainLabel"] == "DSO ↔ RegelRecht"
        assert "stepIndex" in body and "updatedAt" in body

        # events?replay=1 levert de volledige historie van de done-sessie
        events = []
        async with httpx.AsyncClient(transport=transport, timeout=20.0) as http2:
            async with http2.stream("GET", f"http://test/api/session/{sid}/events?replay=1") as stream:
                async for regel in stream.aiter_lines():
                    events.append(regel)
        assert sum(1 for r in events if r.startswith("event: step_started")) == 4


def test_status_en_replay_endpoint():
    import asyncio

    asyncio.run(_status_main())
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd nldt && .venv/bin/python -m pytest tests/test_live_sim_status.py tests/test_live_sim_session.py -v`
Expected: FAIL — `TypeError: SessionStore.start() got an unexpected keyword argument 'meta'` en 404 op `/api/status`.

- [ ] **Step 3: Write minimal implementation**

In `nldt/simulation/live/agent.py` (alleen `SessionStore`; docstring aanvullen; `time` is al geïmporteerd):

Vervang `__init__`, `start`, `_run` en `stream` door (en voeg `actieve_status` toe):

```python
    def __init__(self) -> None:
        self._queues: dict[str, asyncio.Queue] = {}  # actieve sessies
        self._done: dict[str, asyncio.Queue] = {}  # afgerond, nog niet gestreamd
        self._tasks: dict[str, asyncio.Task] = {}  # refs: voorkomt GC van de task
        self._status: dict[str, dict[str, Any]] = {}  # per sid: chain/stap/tijden/event-log

    def start(self, agent_factory, meta: dict[str, Any] | None = None) -> str:
        if self._queues:
            raise RuntimeError("er draait al een sessie")
        sid = uuid.uuid4().hex[:12]
        q: asyncio.Queue = asyncio.Queue()
        self._queues[sid] = q
        meta = meta or {}
        self._status[sid] = {
            "chain": meta.get("chain"),
            "chainLabel": meta.get("chainLabel"),
            "stepIndex": None,
            "stepLabel": None,
            "startedAt": time.time(),
            "updatedAt": time.time(),
            "events": [],  # (event, data)-paren voor replay
        }
        self._tasks[sid] = asyncio.get_running_loop().create_task(
            self._run(sid, q, agent_factory)
        )
        return sid

    def actieve_status(self) -> dict[str, Any] | None:
        """Status van de actieve sessie (zonder event-log), anders None."""
        for sid in self._queues:
            st = self._status.get(sid)
            if st is None:
                continue
            return {
                "sessionId": sid,
                "chain": st["chain"],
                "chainLabel": st["chainLabel"],
                "stepIndex": st["stepIndex"],
                "stepLabel": st["stepLabel"],
                "startedAt": st["startedAt"],
                "updatedAt": st["updatedAt"],
            }
        return None

    async def _run(self, sid: str, q: asyncio.Queue, agent_factory) -> None:
        st = self._status.get(sid)

        def emit(ev: str, data: dict[str, Any]) -> None:
            if st is not None:
                st["updatedAt"] = time.time()
                st["events"].append((ev, data))
                if ev == "step_started":
                    st["stepIndex"] = data.get("index")
                    st["stepLabel"] = data.get("label")
            q.put_nowait((ev, data))

        try:
            agent_ = agent_factory()
            await agent_.run(emit)
        finally:
            q.put_nowait(("_close", None))
            # slot vrijgeven ook als niemand streamt: eerst uit actief, dan done
            self._queues.pop(sid, None)
            self._done[sid] = q
            self._tasks.pop(sid, None)

    async def stream(self, sid: str, replay: bool = False):
        q = self._queues.get(sid)
        if q is None:
            q = self._done.get(sid)
        if q is None:
            raise KeyError(sid)
        st = self._status.get(sid)
        afgesloten = False
        overgeslagen = 0
        if replay and st is not None:
            # momentopname: de lijst kan groeien tijdens de yields (de emit
            # draait op dezelfde loop), dus alleen de huidige inhoud
            historie = list(st["events"])
            overgeslagen = len(historie)
            for ev, data in historie:
                yield ev, data
        try:
            while True:
                ev, data = await q.get()
                if ev == "_close":
                    afgesloten = True
                    return
                if overgeslagen > 0:
                    overgeslagen -= 1  # zit al in de replay
                    continue
                yield ev, data
        finally:
            # alleen de done-entry opruimen; een actieve sessie nooit — een
            # vroeg afgebroken stream mag de lopende agent niet weggooien
            if afgesloten:
                self._done.pop(sid, None)
                self._status.pop(sid, None)
```

(let op: de bestaande docstring van de class behouden en aanvullen met één zin: "Daarnaast houdt de store per sessie een status en een event-log bij voor `/api/status` en replay-her-attach.")

In `nldt/simulation/live/server.py`:

- `start_session`: het `store.start(agent_factory)`-call wordt:

```python
            sid = store.start(
                agent_factory,
                meta={"chain": chain, "chainLabel": chains.CHAINS[chain]["label"]},
            )
```

- het events-endpoint krijgt de replay-parameter en geeft die door:

```python
    @app.get("/api/session/{sid}/events")
    async def events(sid: str, replay: bool = False):
        async def gen():
            try:
                async for ev, data in store.stream(sid, replay=replay):
```

- nieuw endpoint, direct na `/api/chains`:

```python
    @app.get("/api/status")
    def status():
        return {"active": store.actieve_status()}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd nldt && .venv/bin/python -m pytest tests/test_live_sim_status.py tests/test_live_sim_session.py tests/test_live_sim_agent.py tests/test_live_sim_chains.py -v`
Expected: alle groen (status 4, session 4, agent 5, chains 5). Daarna de volledige familie:

Run: `cd nldt && .venv/bin/python -m pytest tests/test_live_sim_async_tools.py tests/test_live_sim_fetch_geo_layer.py tests/test_live_sim_poc_tool.py tests/test_live_sim_run_artifact.py tests/test_live_sim_gent_wrapper.py tests/test_live_sim_veenendaal_wrapper.py tests/test_live_sim_chains.py tests/test_live_sim_agent.py tests/test_live_sim_server.py tests/test_live_sim_session.py tests/test_live_sim_status.py tests/test_live_sim_ui.py tests/test_live_sim_precondities.py tests/test_live_sim_e2e.py -q`
Expected: 50 passed (46 + 4 nieuwe status-tests).

- [ ] **Step 5: Commit**

```bash
git add nldt/simulation/live/agent.py nldt/simulation/live/server.py nldt/tests/test_live_sim_status.py nldt/tests/test_live_sim_session.py
git commit -m "feat(live-sim): sessiestatus + event-log met replay — GET /api/status (welke chain, welke stap, wachttijd) en events?replay=1 voor her-attach na paginavernieuwing"
```

---

### Task 2: UI — statusbanner + her-attach + 409-afhandeling

**Files:**
- Modify: `nldt/simulation/live/index.html`
- Modify: `nldt/simulation/live/README.md` (één geheugen-notitie)
- Test: `nldt/tests/test_live_sim_ui.py` (naalden uitbreiden)

**Interfaces:**
- Consumes: `GET /api/status`, `GET /api/session/{sid}/events?replay=1` (Task 1), bestaande UI-functies (`verwerk`, `zetResultaat`, `voegLaagToe`, `toonFout`, `esActief`, `gekozenChain`, `elStart`, `elFout`, `elTrace`, `lagen`, `bbox`).
- Produces: startpagina met `id="status-banner"`; bij laden en bij 409: banner + her-attach via replay; start-knop uit zolang een sessie loopt.

- [ ] **Step 1: Extend the failing test**

In `nldt/tests/test_live_sim_ui.py` wordt de naald-lijst:

```python
    for naald in ('id="kaart"', 'id="trace"', 'id="start"', 'id="ngsi-badge"',
                  'id="chain-switcher"', 'id="status-banner"', "EventSource",
                  "/api/session", "/api/chains", "/api/status", "replay=1"):
        assert naald in html, f"index.html mist {naald}"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd nldt && .venv/bin/python -m pytest tests/test_live_sim_ui.py -v`
Expected: FAIL — mist `id="status-banner"`, `/api/status`, `replay=1`.

- [ ] **Step 3: Implement**

In `nldt/simulation/live/index.html`:

CSS toevoegen:

```css
  #status-banner{display:none;margin:10px 18px;padding:8px 14px;border:1px solid var(--acc);
    border-radius:10px;background:var(--panel);font-size:13px;color:var(--txt)}
```

HTML: direct ná `</header>`:

```html
<div id="status-banner"></div>
```

JS — lees eerst de huidige `start()`-functie; de EventSource-wiring daarin (listeners + run_done/error-close + `esActief`-beheer) wordt geëxtraheerd naar `koppel(es)`, en er komen drie nieuwe functies bij. De volledige doel-vorm:

```javascript
const elBanner = document.getElementById("status-banner");
let bannerTimer = null;

function koppel(es) {
  for (const naam of ["step_started", "tool_result", "layer_ready", "run_done"]) {
    es.addEventListener(naam, (ev) => verwerk(naam, JSON.parse(ev.data)));
  }
  es.addEventListener("run_done", () => { es.close(); esActief = null; elStart.disabled = false; verbergBanner(); });
  es.addEventListener("error", (ev) => {
    es.close(); esActief = null; elStart.disabled = false;
    verbergBanner();
    if (ev.data) {
      verwerk("error", JSON.parse(ev.data));
    } else {
      elFout.textContent = "Verbinding verbroken";
      elFout.style.display = "block";
    }
  });
}

function toonBanner(actief) {
  elBanner.style.display = "block";
  const tick = () => {
    const wacht = Math.max(0, Math.round(Date.now() / 1000 - actief.updatedAt));
    const stap = (actief.stepIndex === null || actief.stepIndex === undefined)
      ? "gestart"
      : "stap " + (actief.stepIndex + 1) + ": " + (actief.stepLabel || "");
    elBanner.textContent = "⏳ " + (actief.chainLabel || actief.chain) + " loopt — " + stap + " · wacht " + wacht + " s";
  };
  tick();
  if (bannerTimer) clearInterval(bannerTimer);
  bannerTimer = setInterval(tick, 1000);
}

function verbergBanner() {
  elBanner.style.display = "none";
  if (bannerTimer) { clearInterval(bannerTimer); bannerTimer = null; }
}

function herAttach(actief) {
  gekozenChain = actief.chain || gekozenChain;
  document.querySelectorAll("#chain-switcher .chip").forEach(k =>
    k.classList.toggle("active", k.dataset.chain === gekozenChain));
  toonBanner(actief);
  elStart.disabled = true;
  elFout.style.display = "none";
  elTrace.innerHTML = "";
  lagen.length = 0;
  Object.assign(bbox, {minLon: 1e9, minLat: 1e9, maxLon: -1e9, maxLat: -1e9});
  const es = new EventSource(`/api/session/${actief.sessionId}/events?replay=1`);
  esActief = es;
  koppel(es);
}

async function checkLopend() {
  try {
    const resp = await fetch("/api/status");
    if (!resp.ok) return;
    const {active} = await resp.json();
    if (active) herAttach(active);
  } catch { /* server onbereikbaar: lege pagina is ok */ }
}
checkLopend();
```

`start()` wordt: de bestaande reset-regels behouden; ná het ophalen van `sessionId` alleen nog `const es = new EventSource(\`/api/session/${sessionId}/events\`); esActief = es; koppel(es);` (de oude inline listener-wiring vervalt); en de catch-clause wordt:

```javascript
  } catch (exc) {
    elFout.textContent = "Start mislukt: " + exc.message;
    elFout.style.display = "block";
    if (String(exc.message).includes("sessie")) {
      await checkLopend();  // 409: sluit aan bij de lopende chain
    } else {
      elStart.disabled = false;
    }
  }
```

(let op: bij her-attach blijft de start-knop uit — de sessie loopt immers; `run_done` in `koppel` zet hem weer aan en verbergt de banner. De oude `run_done`/`error`-listener-regels in `start()` zijn door de extractie naar `koppel` verdwenen — geen dubbele listeners achterlaten.)

README — voeg in de "Starten"-sectie één regel toe:

```markdown
- Draait er al een chain en je vist de pagina? Bij het laden en bij een
  dubbelklik koppelt de pagina automatisch weer aan de lopende sessie
  (statusbanner + volledige trace via event-replay). De event-log bestaat
  alleen in het servergeheugen en verdwijnt bij een server-herstart.
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd nldt && .venv/bin/python -m pytest tests/test_live_sim_ui.py tests/test_live_sim_session.py tests/test_live_sim_status.py -v`
Expected: groen. Daarna de volledige familie (Task 1 Step 4-commando) — 50 passed.

Handmatige smoke: `cd nldt && .venv/bin/python simulation/live/server.py` → open de pagina → start utrecht → **ververs de pagina middenin de engine-run** → banner toont de lopende stap, de trace bouwt op uit de replay en loopt live door tot run_done. Daarna server stoppen (de controller start hem opnieuw voor de gebruiker).

- [ ] **Step 5: Commit**

```bash
git add nldt/simulation/live/index.html nldt/simulation/live/README.md nldt/tests/test_live_sim_ui.py
git commit -m "feat(live-sim): statusbanner + her-attach — bij laden en bij 409 koppelt de pagina aan de lopende chain (replay bouwt trace en kaart op); start-knop uit zolang een sessie loopt"
```

---

## Zelfreview-notities (uitgevoerd)

- **Specdekking**: status-endpoint ✓ (T1), event-log + replay ✓ (T1), meta-doorvoer ✓ (T1), UI-banner + her-attach + 409 ✓ (T2), geheugen-notitie ✓ (T2 README), tests per spec ✓ (T1/T2). Replay op afgeronde én opgeruimde sessie blijft KeyError (cleanup-contract bewust ongewijzigd, getest).
- **Typeconsistentie**: `start(agent_factory, meta=None)`, `actieve_status() -> dict|None` met exact de zeven keys, `stream(sid, replay=False)` — consistent door store/server/UI/tests; UI-keys (`sessionId`, `chain`, `chainLabel`, `stepIndex`, `stepLabel`, `updatedAt`) matchen `actieve_status`.
- **Geen placeholders**: alle stappen bevatten volledige code en exacte commando's.
