# Architectuur — poc-veenendaal-regelrecht

Nabouw van het Rijks-POC **"Regels op een plek"** (Spoorzone Veenendaal):
<https://poc.regelrecht.rijks.app/regels-op-een-plek/>

De vraag van het origineel: *kan er in de Spoorzone van Veenendaal een woontoren
van 5 lagen komen, en zo nee, waarom niet?* Elke uitkomst is terug te volgen naar
het artikel waar hij uit komt — ook een onthouding.

Deze kloon bouwt dezelfde functionaliteit na als zelfstandig project in deze repo,
met dezelfde open data, dezelfde RegelRecht-engine (WASM) en dezelfde doctrine:
**AI stelt voor · rekenlaag beslist · mens beslist** (zie `docs/GENAI_SEAMS.md` en
`docs/POC_DSO_REGELRECHT_BESTUURLIJKE_NOTITIE.md`).

---

## 1. Wat het origineel doet (verkenning 24-11-2026)

Eén SPA (Vue 3 + Vite, NLDD-designsystem, donker thema) met:

| Onderdeel | Inhoud |
|---|---|
| **Kaart** | PDOK BRT Achtergrondkaart grijs; zoekgebied (202,3 ha, afgeleide convex hull); 39 planlagen (bestemmingsplannen, TAM-plannen vastgesteld/ontwerp, parapluplan, ondergrondse hoogspanning); bouwvlakken; testpunten P1–P4 |
| **6 kaartthema's** | Plan (welk plan waar), Hoogte (max bouwhoogte uit maatvoering), Functie, Toets (waar rekent de toets), Uitkomst (per vak van 40 m), DSO (vóór DSO / met DSO / alle overheden / verschil) |
| **Graaf-weergave** | Beslisgraaf (Vue Flow): alle regels, gegevens en verwijzingen achter de uitkomst, incl. afvallers; deelknoppen Beide/Tijdelijk/Nieuw |
| **Paneel: Op dit punt** | Geldend plan (stapel), feiten op het punt (bestemming, bouwvlak, maatvoering, bouwaanduiding, gebiedsaanduiding), daarbovenop (paraplu-artikelen), opzij gezet, nieuw deel |
| **Paneel: Toets** | Bouwplan (lagen 1–15, m/laag, woningen, woningtype); vergunningplicht 22.26/22.27; tijdelijk + nieuw deel naast elkaar; stappen- én trace-weergave |
| **Paneel: Simuleren** | Sweep 1–15 lagen met matrix "waar slaat een regel om"; aannames (gunstig/onbekend/ongunstig); "Toon de uitkomst op de kaart" rekent alle 1.266 vakken live in de browser |
| **Paneel: Testpunten** | P1–P4 + 9 voorbeeldplekken die elk een gelaagdheidsgeval tonen |
| **Paneel: Met en zonder DSO** | Eerste PoC (Vóór DSO) naast DSO-spoor: per overheid gerekende artikelen, plichten, artikellijst met DSO-tekst; subtabs Op dit punt / Simuleren / Scenario's / Kerncijfers |
| **Sheets** | "Over deze PoC" (uitleg + grenzen), "Uitleg"-glossarium (onthouding, tijdelijk/nieuw deel, geldend/beoogd), Presentatiemodus (stapsgewijze rondleiding) |
| **Footer** | Engine-versie, aantal regelingen, data-versie (ee84ec6), disclaimer |

Twee **sporen** rekenen op dezelfde engine:

1. **Eerste PoC (Vóór DSO)** — plannen zelf opgehaald, lagen met de hand gelegd,
   regels per bestemming handgeschreven; alleen de gemeente. Gelaagdheid volgens
   vaste stappen (vastgesteld TAM > nieuwste basisplan; paraplu erbovenop volgens
   vervangingstabellen).
2. **DSO-spoor** — plannen, regels en teksten uit het DSO ( één zoekvraag op het
   gebied, gemeente/provincie/waterschap/rijk tegelijk); lagen afgeleid uit de
   gegevens, regels gegenereerd in vaste vormen (schema RegelRecht v0.8.13),
   met cross-law resolution in de engine.

## 2. Belangrijkste ontdekkingen uit de bron (bepalend voor dit ontwerp)

1. **Eén bron-endpoint**: `GET /bron/spoorzone` → `{naam, versie, bestanden: {pad: inhoud}}`
   (35,6 MB, 120 bestanden). Alles zit daarin: kaartgeo's, plannenmetadata,
   testpunten, het RegelRecht-corpus, de gegenereerde regels én de vooraf
   gerekende uitslagen.
2. **De engine is de echte RegelRecht-engine** als WASM (`wasm/pkg/regelrecht_engine.js`
   + `regelrecht_engine_bg.wasm`, 2,8 MB), geladen via blob-URL. API:
   `loadLaw(yaml)`, `registerDataSourceForLaw(...)`, `execute(law_id, output,
   parameters, calculation_date)`, `executeMultipleWithTrace(...)`,
   `getLawInfo`, `listLaws`, `version()`.
3. **De gegenereerde DSO-regelingen bevatten echte rekenlogica** (IF / LESS_THAN_
   OR_EQUAL op bouwhoogte en bouwlagen, woningtype-checks) mét `legal_basis.explanation`
   die het afgeleide patroon citeert; artikelen zonder leesbare hoogte zijn
   TOETS-doorgeef (`aan_artikel_voldaan`, required: false → onbekend → onthouding).
4. **demo.json** bevat per vak van 40 m (1.298 cellen, waarvan ~32 "extra" voor
   voorbeeldplekken) het volledige vooraf-gerekende resultaat van béide sporen:
   `oud` (eerste PoC: geldend/beoogd, stapel, tijdelijk/nieuw met stappen) en
   `dso` (geldend/beoogd/totaal, tijdelijk.deel{bouwregels,gebruiksregels,aanvullend},
   nieuw, andere overheden, plichten, plannen, artikelen per overheid, telling),
   plus 1.074 artikelteksten, 17 woontoren-scenario's en 19 besluit-scenario's
   (verwacht vs. gerekend, beide sporen) en de 5 uitgesloten regelingen.
5. **De kaartgeo's per plan** dragen de handgelegde lagen: `soort` = plangebied /
   bouwvlak / dubbelbestemming / functieaanduiding / bouwaanduiding, met `naam`,
   `artikel`, `hoofdgroep`, `waarden` (o.a. maximum bouwhoogte (m)) en
   `verwijzing` naar de planregels. Hieruit zijn de feiten-per-punt én de
   feiten-per-vak af te leiden.
6. De 37 DSO-regelingen volgen **RegelRecht-schema v0.8.13** (nieuwer dan de
   v0.8.11-pin in `nldt/simulation/regelrecht/schema/`); velden: `$id`, `name`,
   `regulatory_layer`, `valid_from`, `gemeente_code`, `organisation`,
   `legal_basis`, `articles[]` met `machine_readable.execution`.

## 3. Architectuur van de kloon

Vier lagen, strak gescheiden, in één Vite-project:

```
┌────────────────────────────────────────────────────────────────┐
│ UI-laag (Vue 3 + @nldd/design-system, donker thema)            │
│  banner · header · kaart | graaf · paneel (5 tabs) · sheets    │
├────────────────────────────────────────────────────────────────┤
│ Domein-laag (pure TypeScript, testbaar)                        │
│  stapel/gelaagdheid · vak-feiten (point-in-polygon) ·          │
│  bouwplan · toets-params · sweep · scenario/kerncijfer-lezer   │
├────────────────────────────────────────────────────────────────┤
│ Engine-laag                                                    │
│  wasm-loader (blob-URL) · WasmEngine-wrapper ·                 │
│  regeling-registry (YAML→loadLaw, endpoint/output-mapping)     │
├────────────────────────────────────────────────────────────────┤
│ Data-laag                                                      │
│  bron-client (/bron/spoorzone.json) · YAML-decoder ·           │
│  demo-lezer (cellen, artikelen, scenario's) · versie.json      │
└────────────────────────────────────────────────────────────────┘
        ▲                              ▲
        │ public/bron/spoorzone.json   │ public/wasm/pkg/*
        └── tools/haal_bron_op.py ─────┘  (cache-first download,
             + optionele DSO-refresh met .env-sleutels, sha256-manifest)
```

### 3.1 Data-laag

- **Bron-bundle wordt gevendor** (niet opnieuw gegenereerd): `tools/haal_bron_op.py`
  logt in op de POC-site (formulier-login, zelfde pad als de browser), downloadt
  `/bron/spoorzone` + `wasm/pkg/*`, schrijft sha256 + bevraagtijdstip naar
  `data/manifest.json` (zelfde discipline als `poc-veenendaal/`), en legt de
  bestanden in `public/bron/spoorzone.json` en `public/wasm/pkg/`. Beide paden
  staan in `.gitignore` (groot + afgeleid); het manifest en de haalscripten
  wél in git.
- `bron.ts` decodeert de bundle: bestanden eindigend op `.yaml` zijn YAML
  (js-yaml), de rest JSON/GeoJSON. Toegang via kleine getters
  (`plannen()`, `zoekgebied()`, `testpunten()`, `demo()`, `regelingen()`,
  `artikelen()`, `varianten()`), zodat de rest van de app niets van de
  bundle-indeling hoeft te weten.
- **Optionele DSO-refresh**: `tools/dso_refresh.py` gebruikt `DSO_API_KEY` /
  `RP_API_KEY` uit de repo-`.env` (pre-productie) om plannen/regels/teksten
  opnieuw te trekken en een nieuwe bron-bundle te bouwen. Voor de kloon is dit
  een fase-2-pad; de vendored bundle is de primaire bron.

### 3.2 Engine-laag

- `engine/laad.ts`: haalt `wasm/pkg/regelrecht_engine.js` op als tekst → blob-URL
  → dynamische import (zoals het origineel; om CORS/ESM-problemen te vermijden),
  initialiseert met `regelrecht_engine_bg.wasm`, één `WasmEngine`-instantie.
- `engine/registry.ts`: laadt de 37 regelingen (`regels/lijst.json`) met
  `loadLaw(yaml)` en bouwt een index: regeling-id → {naam, artikelen:
  nummer → {endpoint, rol, overheid, tekst-url}} uit de geparsde YAML.
- Toetsen gaan via `executeMultipleWithTrace(law_id, outputs, parameters, date)`
  zodat het paneel zowel **stappen** (samengevat) als **trace** (volledige boom)
  kan tonen, en de graaf zijn knopen/relaties krijgt.

### 3.3 Domein-laag

- **Gelaagdheid (`stapel.ts`)**: implementeert de stappen uit `plannen.json.rule`:
  1. intersectie punt↔plangebieden (ray-casting, stdlib-wiskunde);
  2. vastgesteld TAM-plan → alles eronder uit (bruidschat blijft);
  3. anders nieuwste basis-/wijzigings-/uitwerkingsplan = basisplan, oudere opzij;
  4. paraplu-artikelen erbovenop volgens de vervangingstabellen van het
     basisplan (plannen.json `paraplu` per plan), plus archeologie en hoogspanning;
  5. beoogd: ontwerp-TAM als kolom "nieuw".
- **Vak-feiten (`vakken.ts`)**: vaste 40 m-grid over het zoekgebied (RD → celmidden);
  feiten per vak door point-in-polygon over de geo-lagen van het geldende plan:
  bestemming, bouwvlak, bouwaanduiding, maatvoering (max hoogte/lagen),
  gebiedsaanduiding, dubbelbestemming. Precompute in een web worker bij opstart;
  het origineel doet dezelfde afleiding ("lagen afgeleid uit de gegevens").
  Invariant: Σ vakken dekt het zoekgebied; testpunten vallen op celmidden-afstand.
- **Bouwplan (`bouwplan.ts`)**: {lagen, mPerLaag, woningen, woningtype,
  soortGebouw, voegtWoningenToe} → hoogte = lagen × m/laag; afgeleide booleans
  (gestapeld, aaneen, …) als engine-parameters.
- **Toets-params (`toets.ts`)**: bouwplan + vak-feiten + aannames
  (welstand/bodem/overige-artikelen: gunstig|onbekend|ongunstig; funderingsdiepte)
  → parameter-object per regeling; **onthoudingdoctrine**: ontbreekt een gegeven,
  dan parameter niet zetten (engine geeft dan onbekend → onthouding), nooit een
  waarde verzinnen.
- **Scenario/kerncijfers (`vergelijk.ts`)**: leest demo.json scenario's
  (verwacht vs. vóór/met DSO) en bouwt de kerncijfer-kaarten + overgangsmatrix
  na; de live DSO-herberekening (Simuleren) moet bij standaardinstellingen de
  vooraf gerekende uitkomst reproduceren — een bewaakte test in de app
  (vergelijking op een vaste steekproef van vakken) laat het afwijkend zien.

### 3.4 UI-laag

- **Layout**: banner (waarschuwing + link naar overzicht) · header (Rijkswapen,
  titel, vraag) · main = kaart-of-graaflinks + paneel rechts (minimaal 1280 px,
  resp. gestapeld smal) · footer met engine-/data-versies.
- **Kaart (`kaart/`)**: MapLibre GL met PDOK BRT-A grijze rastertiles
  (WMTS, `service.pdok.nl`), GeoJSON-bronnen voor zoekgebied, planvlakken
  (kleur per thema, dezelfde kleurtrapljes als het origineel), bouwvlaklijnen,
  vakkenlaag (fill per thema-uitkomst), testpunten en gekozen punt.
  Thema-switch herkleurt alleen de layers (geen nieuwe data).
- **Graaf (`graaf/`)**: @vue-flow/core; knopen = bouwplan/aannames/plannen/
  artikelen/uitkomsten, relatiekleuren: toegestaan (groen), niet toegestaan
  (rood), onthouding (oranje gestreept), valt af (gestippeld), gegeven (blauw);
  afvallers aan/uit, fit-knop. Invoer = trace van de live toets + de feiten.
- **Paneel (`paneel/`)**: tabs Op dit punt · Toets · Simuleren · Testpunten ·
  Met en zonder DSO (subtabs Op dit punt/Simuleren/Scenario's/Kerncijfers),
  uitleg-knop, minimaliseren; "Meer tabs"-menu bij smal paneel.
- **Sheets**: Over deze PoC (zelfde zeven stappen), Uitleg-glossarium,
  Presentatiemodus (gestapelde uitleg-stappen boven de app).
- **Toegankelijkheid/teksten**: NLDD-componenten; teksten zoveel mogelijk
  woordelijk overgenomen uit het origineel (bronnen: domSnapshot-verkenning).

### 3.5 Componenten → bestanden

```
src/
  main.ts  App.vue  stijl.css
  bron/bron.ts            data-laag: fetch + decode + getters
  engine/laad.ts          wasm-loader + WasmEngine-wrapper
  engine/registry.ts      regeling-registry + output-mapping
  domein/stapel.ts        gelaagdheid Op dit punt
  domein/vakken.ts        grid + feiten per vak (worker)
  domein/bouwplan.ts      bouwplan-state + params
  domein/toets.ts         live toets (tijdelijk/nieuw, sweep)
  domein/vergelijk.ts     scenario's + kerncijfers + DSO-live
  kaart/KaartView.vue     MapLibre + thema's + legenda
  graaf/GraafView.vue     Vue Flow beslisgraaf
  paneel/PaneelView.vue   tablist + alle tab-componenten
  sheets/OverSheet.vue    UitlegSheet.vue  Presentatie.vue
tools/
  haal_bron_op.py         cache-first download + sha256-manifest
  dso_refresh.py          (fase 2) DSO-refresh met .env-sleutels
public/
  bron/spoorzone.json     (gitignored, gevendor'd)
  wasm/pkg/…              (gitignored, gevendor'd)
data/manifest.json        provenance (wel in git)
```

## 4. Rekenstromen

| Strom | Weg | Bron |
|---|---|---|
| Op dit punt | klik → stapel + feiten → tonen | plannen.json + geojson (live) |
| Toets (paneel) | params → `executeMultipleWithTrace` → tijdelijk/nieuw + eindoordeel 22.29, stappen/trace | engine + DSO-regelingen, live |
| Simuleren | sweep lagen 1–15 → matrix; "Toon op kaart" → alle vakken via worker → thema-laag | engine, live |
| Kaartthema's Toets/Uitkomst/DSO | kleur per vak uit demo.json | precomputed |
| Met en zonder DSO: Op dit punt | vak zoeken → `cel.oud` vs `cel.dso`, artikelen + teksten | precomputed |
| Met en zonder DSO: Simuleren | zelfde engine-pad als Toets, met DSO-parameter-set + vergelijkingstest | engine, live |
| Scenario's / Kerncijfers | demo.json + (optioneel) live nakijken | precomputed |

## 5. Bewuste afwijkingen van het origineel

1. **Eerste spoor niet live**: het origineel rekent de Vóór-DSO-toets live met
   handgeschreven regels die in zijn minified bundle zitten (niet openbaar
   extracteerbaar). De kloon toont het eerste spoor uit de vooraf gerekende
   `demo.json` (zoals het origineel ook doet voor alle kaartthema's) en rekent
   de live toets/simulatie met de openbare DSO-regelingen. Effect: het paneel-
   tabblad Toets toont DSO-spoor-argumentatie; de Vóór-DSO-kolommen blijven
   uit demo.json.
2. **Login-gate achterwege** (host-functie van rijks.app, niet van de PoC).
3. **PDOK-tiles** vereisen internet; offline draait de app met lege achtergrond
   (lagen blijven werken).
4. Teksten zijn overgenomen uit de verkenning; kleine formulieringsverschillen
   zijn mogelijk.
5. **Thema's Hoogte en Functie kleuren het vakraster** op basis van per vak
   afgeleide kaartfeiten; het origineel kleurt de bestemmingsvlakken van de
   plankaart. De inhoud (max hoogte, functie) is dezelfde, de presentatie is
   grover.
6. **Passthrough-artikelen** (TOETS met enkel `aan_artikel_voldaan`) worden
   direct op de aanname gerekend in plaats van per artikel via de engine —
   identieke semantiek, zonder honderden losse engine-calls per toets.
7. **Andere overheden** worden live op de artikel-lijst van het vak gerekend
   (in de vendored demo-lijsten is die lijst beperkt; het origineel toont
   vooraf gerekende aantallen zoals Rijk 426).
8. **RD→WGS84** is een lineaire benadering geijkt op P1 (meter-klein in het
   gebied); het origineel gebruikt exactere omrekening.
9. **22.26-vergunningplicht** gaat uit van de aanname "geen vergunningvrij
   bouwwerk onder 22.27" (de vraag 22.27 hoort bij de aanvrager; het paneel
   toont dit als "ja, een omgevingsvergunning is nodig").

## 6. Bouwvolgorde

1. Scaffold Vite+Vue+TS; tooling; dark theme-basis; banner/header/footer.
2. Datapijplijn: `haal_bron_op.py` + bron-client + versie.json.
3. Kaart + thema's Plan/Hoogte/Functie + testpunten + puntkeuze (Op dit punt).
4. Engine-laag + registry; Toets-tab (tijdelijk/nieuw, stappen/trace).
5. Simuleren (sweep + kaartlaag) en vak-feiten-worker.
6. Met en zonder DSO (precomputed + live + scenario's + kerncijfers).
7. Graaf, sheets, presentatiemodus.
8. Verificatie: dev-server, vergelijking met origineel per scherm (screenshots),
   reproduktietest DSO-simulatie vs. demo.json, `nldd lint` op markup.

## 7. Risico's & beheersing

| Risico | Beheersing |
|---|---|
| WASM-engine-API wijkt af (blob-URL, ESM) | api gekopieerd van origineel-patroon; smoke-test bij opstart (versie + 1 execute) |
| Vak-feiten wijken af van origineel | vergelijkingstest t.a.g. demo.json-uitkomsten (steekproef + overgangsmatrix) |
| 35 MB bundle traag bij eerste load | gzip via dev-server; laadbanner; cache van de browser |
| Overclaim van uitkomsten | disclaimer overal; onthouding blijft volwaardig resultaat; geen vergunning/advies |
| Schema-versie v0.8.13 vs repo-pin v0.8.11 | kloon leest v0.8.13-YAML's alleen (geen valideer-op-claim); sync-script bestaat al in repo |
