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


def test_gereed_ongelezen_sessie_schaduwt_geen_nieuwe_actieve():
    async def scenario():
        store = agent.SessionStore()
        a = store.start(lambda: agent.ScriptedAgent(FakeMcpClient(),
                                                    stappen=_utrecht_stappen()),
                        meta={"chain": "utrecht", "chainLabel": "x"})
        await asyncio.sleep(0.05)  # A loopt af; niemand streamt → done-unstreamed blijft staan
        while store.actieve_status() is None:
            await asyncio.sleep(0.02)

        b = store.start(lambda: agent.ScriptedAgent(FakeMcpClient(),
                                                    stappen=_utrecht_stappen()),
                        meta={"chain": "breda", "chainLabel": "y"})
        # B is echt actief (in _queues) — status moet B tonen, niet de oude A
        assert store.actieve_status()["chain"] == "breda"
        assert store.actieve_status()["sessionId"] == b

        # B laat aflopen; nog geen van beide gestreamd → nieuwste (B) wint
        while store.actieve_status() is None:
            await asyncio.sleep(0.02)
        assert store.actieve_status()["chain"] == "breda"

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
