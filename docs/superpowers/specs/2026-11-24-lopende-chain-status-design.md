# Ontwerp — Lopende chain zichtbaar na paginavernieuwing (status + her-attach)

| | |
|---|---|
| **Datum** | 24 november 2026 |
| **Status** | goedgekeurd in compacte brainstorm; addendum op de live-sim specs |
| **Scope** | `GET /api/status` (welke chain draait, op welke stap, hoe lang al wacht), event-log per sessie met `?replay=1` op het events-endpoint, UI-statusbanner + automatisch her-attach bij laden en bij 409 |
| **Niet in scope** | Meerdere gelijktijdige sessies; status-persist over server-herstart; voortgangspercentage binnen één stap; inzien van *afgeronde* runs na het sluiten van de stream |
| **Basis** | [2026-11-15-live-sim-alle-pocs-design.md](2026-11-15-live-sim-alle-pocs-design.md) |

## Probleem

De server staat één actieve sessie toe (bewust contract). Vist de gebruiker de pagina tijdens een lange stap (bijv. de utrecht-engine, ~35 s) dan weet de verse pagina niets van de lopende run: start-knop aan, klik → 409 "er draait al een sessie", dood einde.

## Ontwerp

### Server

- `SessionStore` houdt per sessie een **status** bij (`chain`, `chainLabel`, `stepIndex`, `stepLabel`, `startedAt`, `updatedAt` — verspringt bij elk event) en een **volledige event-log** (alle `(event, data)`-paren, gevuld in de emit-wrapper). `SessionStore.start(agent_factory, meta)` krijgt de chain-meta mee; `actieve_status()` geeft de status van de actieve sessie (die in `_queues`) of `None`; de status-entry wordt opgeruimd samen met de done-entry bij een schone stream-sluiting.
- **`GET /api/status`** → `{"active": null | {sessionId, chain, chainLabel, stepIndex, stepLabel, startedAt, updatedAt}}`.
- **`GET /api/session/{sid}/events?replay=1`** → speelt eerst een momentopname van de event-log af (in oorspronkelijke volgorde), daarna live tail zonder duplicatie (replay-aantal wordt van de queue afgetrokken). Zonder `replay` ongewijzigd. Na `run_done`/`error` sluit de stream zoals nu.
- Geen nieuw eventtype; het protocol blijft identiek. De log dupliceert de queue-inhoud in het geheugen (utrecht incl. de 7,4 MB-zonelaag — zelfde orde als de bekende `_JOBS`-retentie; gedocumenteerd in de README).

### UI

- Bij **paginalading**: `GET /api/status`. Actieve sessie → chip van die chain selecteren, start-knop uit, **statusbanner** tonen ("⏳ Chain loopt — stap 3/8: label · wacht N s", tikt via `setInterval` op `updatedAt`) en **EventSource met `replay=1`**: trace en kaart bouwen volledig op uit de historie en lopen daarna live mee tot `run_done` (banner weg, start-knop vrij).
- Bij **409 op Start**: foutmelding tonen én `checkLopend()` — banner + her-attach, zodat de dubbelklik-na-verversing niet dood loopt maar weer meekijkt.
- De EventSource-wiring wordt gedeeld tussen `start()` en het her-attach-pad (één `koppel(es)`-functie).

## Testing

- Store: meta-opslag, `actieve_status` (None bij idle, velden bij actief), replay mid-run (traag-gestubde fake: tweede abonnee met `replay=1` krijgt volledige historie + live tail zonder duplicatie), cleanup-contract ongewijzigd.
- Server: `/api/status` idle → `{"active": null}`; actief tijdens langzame chain; `events?replay=1` replayt historie.
- UI: naalden (`id="status-banner"`, `/api/status`, `replay=1`).
- E2E: chain starten en na afloop opnieuw abonneren met `replay=1` op de done-sessie → volledige historie deterministisch; `/api/status` is dan weer `null`.
