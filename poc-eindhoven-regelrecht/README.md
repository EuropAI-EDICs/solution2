# poc-eindhoven-regelrecht

"Regels op een plek" voor het **Omgevingsplan gemeente Eindhoven** (CVDR696400):
*kan hier een woontoren van 5 lagen komen, en zo nee, waarom niet?* — met echte
regels, echte zone-geometrieën en de echte RegelRecht-engine, plus het
omzettingsverhaal van poc-bp2op.

De app past de architectuur van
[poc-veenendaal-regelrecht](../poc-veenendaal-regelrecht) (nabouw van het
Rijks-POC) toe op een ander instrument: Veenendaal had gegenereerde
DSO-regelingen op plankaarten, Eindhoven heeft de full_export-YAML van het hele
omgevingsplan, de GIO-zones uit het officiële OW-uitwisselpakket en de
omzettabel van ["van bestemmingsplan naar omgevingsplan met
AI"](../poc-bp2op).

## Snelstart

```bash
# 1. bron-bundle bouwen uit de repo-artefacten (offline, eenmalig)
python3 tools/bouw_bron.py

# 2. WASM-engine vendoren uit poc-veenendaal-regelrecht (eenmalig)
python3 tools/haal_wasm_op.py

# 3. draaien
npm install
npm run dev            # http://localhost:5178
```

Werkt offline na de eerste load, behalve de PDOK-achtergrondkaart; zonder
internet blijven alle lagen en toetsen werken.

## Wat er staat

- **Kaart over de hele gemeente** — de toets, de GIO-zones, de zonekaart en de
  omzettabel gelden instrument-breed: klik op een willekeurig punt in
  Eindhoven. Het vakraster (40 m, adaptieve stap bij uitzoomen) volgt het
  kaartbeeld; 24 springdoelen (centrum van genoemde GIO-zones) brengen je met
  één klik in een andere wijk. Vier thema's: Plan (GIO-zones + tijdelijk
  deel), Toets (zone-artikelen per vak), Uitkomst (deterministische toets op
  het bouwplan, via Simuleren) en Omzetting (waar de bruidschat nog geldt);
  testpunten P1–P4 in Woensel.
- **Paneel** met vijf tabs: Op dit punt (instrument-gelaagdheid), Toets (live
  engine-toets met per-artikel uitkomsten en engine-trace), Simuleren
  (lagen-sweep 1–12 + "toon de uitkomst op de kaart"), Testpunten (incl.
  springdoelen en live **verificatie op P1** tegen het build-orakel) en
  Omzetting (omzet-rijen en kerncijfers uit poc-bp2op).
- **Graaf** van de toets: punt-feiten, bouwplan, bepalende artikelen en
  eindoordeel als beslisgraaf.
- **RegelRecht-engine (WASM)** in de browser met 12 hoofdstuk-regelingen:
  1.073 artikelen waarvan 567 geformaliseerd (37 limiet-, 26 verbod-,
  504 equivalentie-artikelen); echte berekening, geen server.

## Doctrine

*AI stelt voor · rekenlaag beslist · mens beslist.* Wat de kaart niet weet, is
onbekend; onbekend geeft een **onthouding**; scenario's (strijd met het
tijdelijk deel, verbodsaard) worden nooit als feit verkocht; de omzet-rijen
blijven `voorgesteld` — koppelen doet de jurist. Elke uitkomst is terug te
volgen naar het artikel waar hij uit komt.

## Verificatie

- `npm run build` (vite) moet slagen.
- **Geo:** punt-in-polygoon op de gebundlede GIO-geometrieën reproduceert de
  DSO-puntselectie op P1 **121/121** (assert in `bouw_bron.py`).
- **Hit:** de zonekaart (regelsVoorIedereen) reproduceert de gecachte
  DSO-toets-hit voor **456 van de 457** toets-artikelen; het verschil
  (art. 8.4, 168 m buiten de "tijdelijk deel vervallen"-geometrie) is een
  gedocumenteerde DSO-divergentie die de app als onthouding toont.
- **Toets:** in de app onder Testpunten → "Toets P1 en vergelijk" herrekent de
  browser de volledige P1-toets en vergelijkt die met het orakel: alle 456
  gezamenlijke artikelen dezelfde status of een verwachte voorstel-verbetering
  (het orakel rekende zonder bouwplan), **0 afwijkende scenario-uitkomsten**.
- `data/manifest.json` en `data/wasm-manifest.json` bevatten sha256-provenance
  van alle gevendor'de bestanden.

## Uitbreiden naar andere wijken

Dat kan omdat bijna alles instrument-breed is: de regels, GIO-zones,
zonekaart en omzettabel gelden over de hele gemeente. Woensel-bepaald zijn
alleen het beginvenster van het raster en de vier testpunten. Het raster
volgt het kaartbeeld (adaptieve stap, begrensd op ~2.200 vakken, feiten in
een cache), en `springdoelen.json` (door `bouw_bron.py` afgeleid uit de
centroiden van de genoemde GIO-zones) biedt springdoelen over de hele stad —
onder Testpunten en via "Ga naar zone of wijk" op de kaart. Nieuwe wijken
toevoegen = nieuwe springdoelen of testpunten in de builder; er komt geen
nieuwe data aan te pas.

## DSO-hits overal (live, optioneel)

De offline zonekaart-model leidt de hit zelf af uit de annotatielaag. Voor de
**echte DSO-hit** op een willekeurig punt draait een kleine lokale proxy die
de Presenteren-API (pre-productie) bevraagt, met de sleutels uit de
repo-`.env` (nooit in de browser):

```bash
../nldt/.venv/bin/python tools/dso_proxy.py     # http://127.0.0.1:8180
```

In de Toets-tab verschijnt dan de kaart "DSO-hit (live · pre-productie)":
tellingen, geselecteerde locaties en een per-artikel vergelijking met het
offline model (overeenstemming + extra/ontbreekt). Zonder proxy blijft alles
offline werken. Punt-hits worden op schijf gecachet (`data/dso-cache/`,
gitignored) — herhaalbaar en provenance-vast (sha256 per hit).

**De hele kaart bevragen** kan met de batch-sweep (hervatbaar; de cache
maakt een herhaling gratis):

```bash
../nldt/.venv/bin/python tools/dso_proxy.py --sweep --stap 500   # 594 punten, ~15 min
```

Daarna toont het kaartthema **DSO** de overeenstemming per vak: het offline
zonekaart-model wordt op hetzelfde sweep-punt naast de echte DSO-hit gelegd
(groen = volledig gelijk, geel = klein restant, rood = groter verschil,
blauwgrijs = buiten ambtsgebied (de DSO kiest daar geen locaties), grijs =
geen sweep-punt). Meer dekking = kleinere `--stap`; twee keer draaien vult
alleen de ontbrekende punten aan.

**Bevinding bij uitrol:** de enige structurele afwijking is **artikel 8.4**
(zone "ruimtelijke regels tijdelijk deel vervallen"): de DSO-hit bevat hem op
géén van beide geteste punten conform de GIO-geometrie (168 m buiten de rand
op P1, eveneens buiten op het zuidelijke springdoel). De divergentie is dus
systematisch gedrag van de DSO-zoek-hit, geen toeval — het verificatierapport
benoemt hem overal expliciet.
