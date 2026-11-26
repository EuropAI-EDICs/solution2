# Architectuur — poc-eindhoven-regelrecht

Nabouw van de app-architectuur van [poc-veenendaal-regelrecht](../poc-veenendaal-regelrecht)
(die op zijn beurt het Rijks-POC "Regels op een plek" nabouwt), toegepast op
het **Omgevingsplan gemeente Eindhoven** (CVDR696400/4, geldend 29-06-2026).
Zie [README.md](README.md) voor snelstart en verificatie; dit document
beschrijft lagen, datacontracten, rekenstromen en de bewuste afwijkingen.

---

## 1. Wat er anders is dan in Veenendaal

| | Veenendaal (Rijks-POC) | Eindhoven (deze POC) |
|---|---|---|
| instrument | 39 plannen + 37 gegenereerde DSO-regelingen (schema v0.8.13) | 1 omgevingsplan als full_export-YAML (schema v0.8.11), 12 hoofdstuk-regelingen |
| vraag | "mag dit hier?" op het geldende plan-stapel | dezelfde vraag, nu met tijdelijk deel (bruidschat hfd 22/23) vs. doelregeling (hfd 1–21) |
| zone-feiten | plankaarten (bestemming, bouwvlak, maatvoering) | GIO-geometrieën uit het OW-uitwisselpakket + zonekaart uit `regelsVoorIedereen` |
| toetsbare regels | TOETS-doorgeef + hoogte-regels | 37 limiet- (bouwhoogte/goothoogte), 26 verbod-, 504 conversie-equivalentie-artikelen |
| tweede spoor | "Met en zonder DSO" (twee executiepaden) | "Omzetting" (poc-bp2op: omzettabel + kennisbank, MC-6 jurist) |
| bron-data | 35 MB bundle van de POC-site (login) | 7 MB bundle uit eigen repo-artefacten (offline opbouwbaar) |

De doctrine is ongewijzigd: **AI stelt voor · rekenlaag beslist · mens
beslist**; onbekend → onthouding; scenario ≠ feit; trace naar het artikel.

## 2. Herkomsten van de bouwstenen (alles al in de repo)

| artefact | bron | rol in deze POC |
|---|---|---|
| `eindhoven-cvdr696400.yaml` | `nldt/simulation/regelrecht/full_export/out/` | het instrument als RegelRecht-YAML: 1.074 artikelen, 567 formalized |
| `…woensel-proxy.pakket.zip` | `nldt/simulation/regelrecht/dso_overlap/out/` | OW-uitwisselpakket: 151 GIO-GML's (dekking 13,4 × 10,8 km = hele gemeente) |
| `…woensel-proxy.annotaties.json` | idem | `regelsVoorIedereen`: 1.407 juridische regels (idealisatie `exact`) met volledige `locatieRefs` → de instrument-brede artikel↔zone-mapping (811 artikelen, 35 refs: 34 met GML + ambtsgebied) |
| `…woensel-proxy.toets.json` | idem | build-orakel: de DSO-punt-toets op P1 (457 formalized: 434 scenario + 23 onthouding) |
| `runs/20260830-124515-eindhoven/` | `poc-bp2op/runs/` | omzettabel (311 rijen), bronregels (311), doelregels (762), kennisbank (274) |
| WASM-engine | `poc-veenendaal-regelrecht/public/wasm/pkg/` | dezelfde engine (v0.3.0), via `tools/haal_wasm_op.py` gevendor'd |
| Veenendaal-app-skelet | `poc-veenendaal-regelrecht/src/` | UI-laag, layout, nldd-designsystem-gebruik, engine-laag (`laad.ts` ongewijzigd) |

## 3. De bron-bundle (`public/bron/eindhoven.json`, gitignored)

Gebouwd door `tools/bouw_bron.py` (deterministisch, offline, faalt bij een
gebroken invariant; provenance in `data/manifest.json`):

- **engine-limiet**: de engine capteert één law-YAML op 1 MB; het instrument
  wordt daarom per hoofdstuk gesplitst (12 laadbare regelingen, recursief
  gehalveerd bij overschrijding; grootste ≈ 440 kB). H24 (Bijlage I
  begripsbepalingen, ~1 MB tekst-only, geen executie) wordt bewust niet
  geladen en staat met reden in `regelingen.json`.
- **`geo.json`** — 151 GML's → multipolygon's (RD), Douglas–Peucker 3 m
  (1.399.512 → 201.323 punten), met noemers, GA-namen, tijdelijk-deel-ref en
  de P1-verificatie per locatie.
- **`zonekaart.json`** — per artikel `{refs, ambtsbreed, zoneRefs}` uit
  `regelsVoorIedereen`; basis van de offline hit-bepaling.
- **`toets-verwachting.json`** — het P1-orakel: tellingen + per artikel status
  en scenario-runs (input-polariteit → output-boolean).
- **`omzetting.json`** — gecompacteerde poc-bp2op-artefacten (teksten afgekapt
  op 400 tekens; ids en urls behouden traceability).
- **`testpunten.json`** — P1 (canoniek) + P2 (buiten tijdelijk deel) +
  P3 (meeste zones) + P4 (zuiver tijdelijk deel), build-time gekozen op
  zone-onderscheid en met hun zone-feiten vastgelegd.
- **`springdoelen.json`** — centroiden (zwaartepunt grootste ring) van de
  genoemde GIO-zones over de hele gemeente, gededupliceerd per geometrie
  (GA + onderliggende groep delen dezelfde), gesorteerd op oppervlak: de
  springdoelen waarmee de app naar elke wijk/zone kan.

## 4. Architectuur (vier lagen, zelfde scheiding als Veenendaal)

```
┌───────────────────────────────────────────────────────────────┐
│ UI-laag (Vue 3 + @nldd/design-system, donker thema)            │
│  banner · header · kaart | graaf · paneel (5 tabs) · sheets    │
├───────────────────────────────────────────────────────────────┤
│ Domein-laag (pure TypeScript)                                   │
│  lagen (zone-feiten + hits) · vakken (grid + feiten +          │
│  uitkomst) · bouwplan (voorstel + scenario's) · toets (live)   │
│  · vergelijk (P1-verificatie + omzetting)                      │
├───────────────────────────────────────────────────────────────┤
│ Engine-laag                                                     │
│  laad.ts (WASM, ongewijzigd van Veenendaal) ·                   │
│  registry (12 regelingen; artikel → law/output/input/soort)    │
├───────────────────────────────────────────────────────────────┤
│ Data-laag                                                        │
│  bron.ts (bundle-getters) · pip.ts (RD punt-in-polygoon)        │
└───────────────────────────────────────────────────────────────┘
        ▲                                ▲
        │ public/bron/eindhoven.json     │ public/wasm/pkg/*
        └ tools/bouw_bron.py · tools/haal_wasm_op.py (manifest in data/)
```

## 5. Rekenstromen

| stroom | weg |
|---|---|
| Op dit punt | klik (waar dan ook in de gemeente) → `lagenOpPunt` (PIP over GIO-zones + zonekaart-hits) → tonen |
| Toets | bouwplan + aannames → per hit-artikel `executeMultipleWithTrace` → limiet: deterministisch (bouwhoogte_m uit voorstel); verbod/equivalentie: alle scenario-polariteiten; numeriek-onbekend → onthouding |
| Simuleren | sweep lagen 1–12 op het punt; "toon op kaart" → alle vakken van het huidige raster: limiet-artikelen met bouwhoogte → uitkomst-kleur |
| Omzetting | hits → doelregels (hfd 1–21) via artikel-locator + bronregels (hfd 22/23) → omzet-rijen met status/suggesties uit `omzetting.json` |
| Verificatie | "Toets P1 en vergelijk" → volledige toets op P1 → `verifieerP1` tegen `toets-verwachting.json` |
| DSO-hit (live, optioneel) | `tools/dso_proxy.py` (localhost:8180) → Presenteren-zoek per punt (PRE, sleutel uit `.env`, schijf-cache in `data/dso-cache/`) → Toets-tab vergelijkt offline model vs. echte DSO-hit (overeenstemming + extra/ontbreekt per artikel) |
| Raster | viewport → `zetRaster` (adaptieve stap, ~2.200 vakken, snapt op het 40 m-grid) → feiten per vak in chunks (cache per RD-punt); springdoelen = centroiden van de genoemde GIO-zones (`springdoelen.json`) |

**Zone-semantiek** (spiegel van `tpod/toets.py`): `in_werkingsgebied` is per
constructie waar voor hit-artikelen; het orakel bevestigt dat de offline PIP
de DSO-puntselectie exact reproduceert. Scenario-velden
(`strijd_met_tijdelijk_deel`, `activiteit_valt_onder_verbod`) zijn
voorstelafhankelijk: vastgesteld → één run; onbekend → alle polariteiten,
altijd gelabeld als scenario.

## 6. Bewuste afwijkingen en grenzen

1. **Stads-brede divergentiemeting (594 sweep-punten, Presenteren PRE)** — het
   offline model vs. de echte DSO-hit, beide op hetzelfde punt: 237 punten
   buiten het ambtsgebied (DSO kiest nul locaties); van de 357 binnen-gebied
   punten zijn er 317 (89%) identiek behalve twee structurele afwijkingen —
   **art. 22.271** (extra offline: de bruidschat-annotatie spannt het hele
   tijdelijk-deel-gebied, de DSO levert de regel daar niet) en **art. 8.4**
   (ontbreekt offline: de DSO reikt ruimhartiger dan de "vervallen"-geometrie);
   39 punten (11%) tonen rood omdat de DSO-hit daar veel regelteksten bevat
   die géén `regelsVoorIedereen`-annotatie hebben (88% van alle ontbrekende
   artikel-referenties) — die kan het offline model principieel niet
   bevestigen en de toets behandelt ze als tekst-only/onthouding. Alle
   klassen zijn zichtbaar in het DSO-thema en per punt in de Toets-tab.
2. **Voorstel-verbetering t.o.v. het orakel** — het build-orakel rekende
   zonder voorstel, dus numerieke inputs (bouwhoogte_m) waren daar onbekend
   (23 onthoudingen). Met het bouwplan beslist de engine over 4 artikelen
   (5.21, 6.44, 6.47, 6.56) wél: andere categorie in het verificatierapport,
   geen divergentie.
3. **Formaliserings-dekking** — alleen de 567 formalized artikelen rekenen;
   open normen en niet-geannoteerde regels zijn tekst-only of onthouding
   ("carried as text only"). De 263 artikelen buiten `regelsVoorIedereen`
   (o.a. pons-achtige regels) hebben geen zone-informatie en worden niet
   geannoteerd getoetst.
4. **Limiet-waarden uit templates** — de grenswaarden in de limiet-artikelen
   komen uit de deterministische formalisering (`eindhoven_templates.py`);
   bij meer-lidse artikelen kan de eerste match niet de strekkende zijn
   (zichtbaar in het paneel: limiet + voorstel + letterlijke tekst staan
   altijd samen getoond). Diagnostiek op het corpus, geen executie claims.
5. **Geen oude-plankaarten** — de per-bestemmingsplan hoogte-regels van de
   bruidschat zitten in de oude plannen, niet in deze data; het tijdelijk
   deel verschijnt als één gebiedengroep (het werkingsgebied van hfd 22/23),
   niet als planlagen (MC-11-discipline: werkingsgebied van oude plannen is
   placeholder).
6. **PDOK-tiles** vereisen internet; offline draait de app met lege
   achtergrond (lagen en toetsen blijven werken).
7. **RD→WGS84** lineair geijkt op P1 (meter-klein in het zoekgebied); alle
   rekenwiskunde (PIP, raster) loopt in RD.
8. **Presentatiemodus en DSO-live-spoor** uit Veenendaal zijn hier bewust
   weggelaten (scope); de DSO-gegevens zijn als build-cache ingefroren
   (pre-productie, fetchedAt in de manifests).

## 7. Risico's & beheersing

| Risico | Beheersing |
|---|---|
| Engine-limiet 1 MB per law | splitsing per hoofdstuk met assert in de builder; laadbaar-vlag in de index |
| Overclaim van zone-feiten | hit alleen via expliciete annotatie (regelsVoorIedereen, idealisatie exact) + PIP; 121/121-assert op P1 |
| Scenario als feit verkocht | scenario-polariteiten altijd gelabeld; nooit een besluitkleur |
| Omzet-status overdrijven | status `voorgesteld` is het maximum; geen `gekoppeld`; jurist altijd pending (MC-6) |
| Versiedrift schema v0.8.11 vs engine | de engine leest de YAML's alleen (geen valideer-op-claim); pin en sync-script bestaan in `nldt/simulation/regelrecht/schema/` |
