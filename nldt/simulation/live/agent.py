"""Gescripte agent: doorloopt de stappen van de gekozen chain (chains.CHAINS),
elke stap één echte MCP-toolcall.

emit(event, data) is de sink (SessionStore-queue in de server; list in tests).
Deterministisch: geen condities, geen LLM — "no invented numbers".
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from typing import Any, Callable

from chains import CHAINS

Emit = Callable[[str, dict], None]


def _json_object(raw: str) -> Any:
    return json.loads(raw) if isinstance(raw, str) else raw


class ScriptedAgent:
    def __init__(self, client, stappen: list[dict[str, Any]] | None = None):
        self.client = client
        self.stappen = stappen if stappen is not None else CHAINS["utrecht"]["stappen"]

    async def run(self, emit: Emit) -> dict[str, Any]:
        per_stap: list[dict[str, Any]] = []
        vorige_raw: str | None = None
        for i, stap in enumerate(self.stappen):
            t0 = time.perf_counter()
            try:
                args = stap["args_uit_vorige"](vorige_raw) if "args_uit_vorige" in stap else stap["args"]
            except Exception as exc:  # resolver-fout → zelfde afhandeling als mislukte stap
                duur_ms = int((time.perf_counter() - t0) * 1000)
                emit(
                    "tool_result",
                    {"index": i, "ok": False, "duration_ms": duur_ms, "summary": str(exc)[:300]},
                )
                emit("error", {"stap": i, "label": stap["label"], "melding": str(exc)[:300]})
                return {"status": "error", "stap": i, "per_stap": per_stap}
            emit(
                "step_started",
                {
                    "index": i,
                    "label": stap["label"],
                    "server": stap["server"],
                    "tool": stap["tool"],
                    "args": args,
                },
            )
            try:
                raw = await self.client.call_tool(stap["server"], stap["tool"], args)
                vorige_raw = raw
                duur_ms = int((time.perf_counter() - t0) * 1000)
                samenvatting = stap["samenvatting"](raw)
                # laag-extractie binnen dezelfde bewaakte try: een succesvol-
                # ogende payload zonder verwachte vorm mag de run niet zonder
                # error-event laten afsluiten (de stream zou anders gewoon
                # dichtvallen — zelfde faalfamilie als de resolver-fix)
                laag_event = None
                laag = stap.get("laag")
                if laag:
                    event: dict[str, Any] = {"laagtype": laag["laagtype"], "source_id": laag["source_id"]}
                    if laag.get("inline"):
                        obj = _json_object(raw)
                        if laag.get("inline_uit") == "artifact_content":
                            obj = obj["outputs"]["artifact"]["content"]
                        event["geojson"] = obj
                    laag_event = event
            except Exception as exc:  # stap faalt → run stopt (spec: foutafhandeling)
                duur_ms = int((time.perf_counter() - t0) * 1000)
                emit(
                    "tool_result",
                    {"index": i, "ok": False, "duration_ms": duur_ms, "summary": str(exc)[:300]},
                )
                emit("error", {"stap": i, "label": stap["label"], "melding": str(exc)[:300]})
                return {"status": "error", "stap": i, "per_stap": per_stap}
            emit(
                "tool_result",
                {"index": i, "ok": True, "duration_ms": duur_ms, "summary": samenvatting},
            )
            per_stap.append({"index": i, "ok": True})
            if laag_event is not None:
                emit("layer_ready", laag_event)
        emit("run_done", {"per_stap": per_stap, "totaal": len(per_stap)})
        return {"status": "ok", "per_stap": per_stap}


def run_sync(agent_: ScriptedAgent, emit: Emit) -> dict[str, Any]:
    return asyncio.run(agent_.run(emit))


class SessionStore:
    """Eén actieve sessie; events via asyncio.Queue tot sluiting.

    Het sessie-slot komt vrij zodra de agent klaar is — ook als niemand de
    events ophaalt (een POST /api/session zonder verbindende EventSource
    blokkeert de demo dus niet met 409's). De queue verhuist dan van
    `_queues` (actief) naar `_done` (afgerond, ongelezen): een late streamer
    leest de gebufferde events alsnog en ruimt die done-entry pas op als hij
    het sluit-sentinel (`_close`) zelf heeft gezien. De task-referentie
    (`_tasks`) gaat pas weg als de task klaar is, zodat asyncio die niet
    voortijdig opschoont. Daarnaast houdt de store per sessie een status en een
    event-log bij voor `/api/status` en replay-her-attach.
    """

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
        """Status van de actieve sessie; bij geen actieve de nieuwste
        afgeronde-maar-ongelezen sessie (her-attach-venster), anders None.

        Eerst `_queues` (echt actief), zodat een achtergebleven done-unstreamed
        sessie een nieuwe chain niet kan schaduwen. Daarna, voor het
        her-attach-venster, de nieuwste done-unstreamed sessie op `startedAt`
        (niet de insertion-first): met een non-yieldende fake (en ook in
        productie bij een instantaan afgeronde run) is de sessie bij het
        eerste aflezen al verhuisd naar `_done` — de status blijft bestaan
        tot de streamer-cleanup hem weghaalt, zodat een her-attach de
        net-afgeronde run nog kan vinden.
        """
        for sid in self._queues:
            st = self._status.get(sid)
            if st is None:
                continue
            return self._status_weergave(sid, st)
        kandidaten = [
            (st["startedAt"], sid)
            for sid, st in self._status.items()
            if sid in self._done and sid not in self._queues
        ]
        if kandidaten:
            _, sid = max(kandidaten)
            return self._status_weergave(sid, self._status[sid])
        return None

    def _status_weergave(self, sid: str, st: dict[str, Any]) -> dict[str, Any]:
        return {
            "sessionId": sid,
            "chain": st["chain"],
            "chainLabel": st["chainLabel"],
            "stepIndex": st["stepIndex"],
            "stepLabel": st["stepLabel"],
            "startedAt": st["startedAt"],
            "updatedAt": st["updatedAt"],
        }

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
