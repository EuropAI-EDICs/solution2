# poc-veenendaal-regelrecht

Nabouw van het Rijks-POC **"Regels op een plek"** (Spoorzone Veenendaal):
*kan hier een woontoren van 5 lagen komen, en zo nee, waarom niet?*

Zie **[ARCHITECTUUR.md](ARCHITECTUUR.md)** voor het volledige ontwerp: lagen,
datacontracten, rekenstromen en de bewuste afwijkingen van het origineel.

## Snelstart

```bash
# 1. data vendoren (bron-bundle 35 MB + WASM-engine, eenmalig)
python3 tools/haal_bron_op.py

# 2. draaien
npm install
npm run dev            # http://localhost:5177
```

Werkt offline na de eerste load, behalve de PDOK-achtergrondkaart (raster van
`service.pdok.nl`); zonder internet blijven alle lagen en toetsen werken.

## Wat er staat

- **Kaart** met zes thema's (Plan, Hoogte, Functie, Toets, Uitkomst, DSO) op het
  vakraster van 40 m, plangebieden, bouwvlakken en de testpunten P1–P4.
- **Paneel** met de vijf tabbladen van het origineel: Op dit punt (gelaagdheid +
  feiten, live uit de kaartlagen), Toets (live engine-toets met stappen en
  trace), Simuleren (lagen-sweep 1–15 + aannames), Testpunten, Met en zonder
  DSO (op dit punt / simuleren / scenario's / kerncijfers).
- **Graaf** van het besluit (live toets-trace als knopen/lijnen).
- **Sheets**: Over deze PoC, Uitleg-glossarium en de presentatiemodus.
- **RegelRecht-engine (WASM)** in de browser: 37 gegenereerde DSO-regelingen
  (schema v0.8.13) + het ontwerp-TAM Het Ambacht als variant; echte
  berekening, geen server.

## Doctrine

*AI stelt voor · rekenlaag beslist · mens beslist.* Wat de kaart niet weet, is
onbekend; onbekend geeft een **onthouding**; de engine verzint niets. Elke
uitkomst is terug te volgen naar het artikel waar hij uit komt.

## Verificatie

- `npm run build` (vite) moet slagen.
- Verkenning tegen het origineel: dezelfde vragen moeten dezelfde antwoorden
  geven (P1: onthouding met onbekende gegevens; met gunstige aannames:
  toegestaan; P3 TAM: niet toegestaan bij 16 m > 10 m).
- data/manifest.json bevat sha256-provenance van de vendored bestanden.
