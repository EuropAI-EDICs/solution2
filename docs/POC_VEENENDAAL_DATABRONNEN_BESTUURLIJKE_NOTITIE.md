# Bestuurlijke notitie — Databronnen en bevraging in de Spoorzone Veenendaal-simulatie

| | |
|---|---|
| **Voor wie** | College van B&W, directie, programmamanagers Spoorzone Veenendaal |
| **Datum** | 17 november 2026 · concept voor bespreking |
| **Onderwerp** | Hoe de simulatie van de Spoorzone Veenendaal werkt: welke databronnen worden gebruikt, hoe deze worden verzameld, en hoe ze later worden bevraagd |
| **Technische basis** | [poc-veenendaal/README.md](../poc-veenendaal/README.md), run-artefacten in `poc-veenendaal/runs/` en `poc-veenendaal/sttr-runs/` |

---

## De kern in één alinea

De Spoorzone-simulatie combineert **open data van het Kadaster en PDOK** (BAG, BGT) met **officiële regels uit het Omgevingsloket** (STTR/DSO) om het Toekomstbeeld Spoorzone (juni 2025) toetsbaar te maken. Elke bron wordt eerst opgehaald en vastgezet met een digitale vingerafdruk (sha256), zodat elke uitkomst in de simulatie altijd herleidbaar is naar de exacte bronversie. De simulatie rekent scenario's door — tempo, bouwvoorkeur, dichtheid — tegen de gemeten nulmeting, en kruist de scenario-uitkomsten met officiële regel-lagen. **De rekenlaag beslist, de mens beslist over de beleidsimpasse.** Geen AI in de rekenketen.

---

## 1. Welke databronnen worden gebruikt?

De simulatie gebruikt drie lagen van databronnen, elk met een eigen rol:

| Laag | Bron | Wat levert het? | Voorbeeld |
|------|------|-----------------|-----------|
| **Gebiedsdefinitie** | `data/gebied.json` (handmatig, uit Toekomstbeeld) | Werkgrens (161,6 ha polygon), 7 deelgebieden, programmadoelen (4.500 woningen, >30 ha groen, 250 woningen/jaar) | Zandloper-vormige grens op assen uit het Toekomstbeeld |
| **Nulmeting (feitelijke stand)** | PDOK BAG + BGT (open data, gratis, geen sleutel) | Panden, woningen, bouwjaar, groen/verhard/water, spoor, bomen | 7 PDOK-collections: `pand`, `begroeidterreindeel`, `onbegroeidterreindeel`, `waterdeel`, `spoorbaandeel`, `vegetatieobject_punt`, `vegetatieobject_vlak` |
| **Regel-lagen (officiële regels)** | DSO/Omgevingsloket (STTR, GIO's uit omgevingsplan) | Welke officiële regels gelden waar in het gebied? (boringsvrije zone, archeologie, beschermde bomen, etc.) | 83 GIO-lagen uit het omgevingsplan-pakket Veenendaal, waarvan 27 de werkgrens snijden |

### Waarom deze bronnen?

- **BAG en BGT zijn open en gratis** — geen API-sleutel nodig, wel herhaalbaar want het Kadaster publiceert versies met vaste identifiers.
- **PDOK is de officiële bron** voor deze registraties in Nederland; als het Kadaster het publiceert, is het de te gebruiken versie.
- **DSO/STTR is de officiële regel-bron** — dezelfde data die het Omgevingsloket gebruikt. De simulatie gebruikt deze als *vragen*, niet als besluit.

---

## 2. Hoe worden de databronnen verzameld?

### Cache-first met digitale vingerafdruk

Bij de eerste run haalt de simulatie alle data op van PDOK en zet deze vast in een lokale cache (`poc-veenendaal/data/cache/`). Bij elke volgende run wordt eerst de cache geraadpleegd — pas bij `--refresh` wordt opnieuw opgehaald.

Elke bron krijgt een **sidecar-bestand** met:
- `sha256`: digitale vingerafdruk van het opgehaalde bestand (wie dit bestand heeft, kan het exact verifiëren)
- `fetchedAt`: het exacte tijdstip van ophalen
- `url` + `params`: welke API-endpoint met welke parameters is bevraagd
- `featureCount`: hoeveel objecten zijn opgehaald
- `pages`: hoeveel pagina's

**Voorbeeld uit een manifest:**
```json
{
  "collection": "pand",
  "url": "https://api.pdok.nl/kadaster/bag/ogc/v2/collections/pand/items",
  "params": {"bbox": "147000,452000,150000,455000", "limit": 400},
  "featureCount": 1847,
  "sha256": "a3f5c8...",
  "fetchedAt": "2026-11-12T20:41:00Z"
}
```

### Geografische vensters (tegelen)

Omdat PDOK bij grote gebieden vastloopt in de paginering, wordt het zoekgebied in **4 tegels** (2×2) opgehaald. Elke tegel heeft zijn eigen cache-bestand (`pand.tile00.geojson`, etc.) en de samengevoegde, ontdubbelde set wordt opgeslagen als `pand.geojson`. Dubbele objecten op de tegelnaden verdwijnen automatisch via hun unieke identificatie.

### Officiele regels (DSO/STTR)

De regel-lagen worden opgehaald via de **Presenteren-API** van het DSO (pre-productie) en de **downloaden-API** voor het uitwisselpakket van het omgevingsplan. Dit vereist een `DSO_API_KEY` (beveiligd opgeslagen in `.env`). Bij `--skip-live` worden alleen de lokale caches gebruikt.

Het omgevingsplan-pakket (een ZIP van 2,6 MB) bevat 83 GIO-lagen (officiële gebiedsinformatie-objecten) met geometrie, geldigheid en bronverwijzing (STOP-FRBRWork).

---

## 3. Hoe worden de bronnen bevraagd in de simulatie?

### Stap 1: Nulmeting (run.py)

De simulatie berekent eerst de **huidige stand** binnen de werkgrens:

| Indicator | Bron | Hoe bevraagd? |
|-----------|------|---------------|
| Panden bestand | BAG `pand` | Zwaartepunt van elk pand moet binnen de werkgrens liggen; gesloopte panden tellen niet mee |
| Woningen (proxy) | BAG `pand` | Som van `aantal_verblijfsobjecten` op panden met woonfunctie |
| Groen/verhard/water | BGT vlakken | Oppervlakte per vlak binnen de werkgrens (geclipt via driehoeks-triangulatie voor concave grenzen) |
| Bomen | BGT `vegetatieobject_punt` | Aantal punten binnen de werkgrens |
| Spoorlijn | BGT `spoorbaandeel` | Lengte binnen de werkgrens |

De werkgrens is een **concave polygon** (zandloper-vorm). De simulatie trianguleert deze naar binnen-disjuncte driehoeken (earcut) en clipt elk bron-vlak per driehoek — meetkundig exact, ook bij concave grenzen.

### Stap 2: Scenario-sweep (scenarios.py)

Vanuit de nulmeting rekent de simulatie **6 programmavarianten** door:

| Scenario | Wat verandert? | Voorbeeld uitkomst |
|----------|---------------|---------------------|
| CONTROL | Nulmeting, geen mutaties | Referentie |
| TEMPO-150 | 150 woningen/jaar ipv 250 | +10 jaar uitloop (doel pas 2050) |
| TEMPO-350 | 350 woningen/jaar | Sneller binnen planperiode |
| BOUW-OP-VERHARD | Nieuwbouw op verhard terrein | Groen onaangetast |
| BOUW-OP-GROEN | Nieuwbouw op groen | Groen daalt verder (slechtste geval) |
| DICHT-15 | 15-lagen accenten (25 m²/woning ipv 40 m²) | 26,4 ha verhard (−11 ha t.o.v. basis) |

Elke variant krijgt een **provenance-basis** (`baseline`, `policy_variant`, of `hypothetical`) en de uitkomsten worden gerapporteerd met delta's ten opzichte van de control.

### Stap 3: STTR-kruising (sttr_kruising.py)

De scenario-toedeling (welke BGT-vlakken worden "genomen" voor bouwen) wordt gekruist met de **officiële GIO-lagen**: een geometrisch feit, geen juridische toets. Bijvoorbeeld: bouw-op-groen raakt 90 beschermde bomen-objecten; de 18,3-ha-verhard-varianten liggen vrijwel volledig in de boringsvrije zone + grondwaterbeschermingszone (18,34 ha).

### Stap 4: Deelgebied-uitsnede (zones.py)

Per deelgebied (7 zones uit `gebied.json`) worden twee kanten gecombineerd: de nulmeting (BAG/BGT) en de regel-lagen (welke GIO's snijden deze zone, met overlap in ha en dekking%).

### Stap 5: Kennisgraaf (kennisgraaf.py)

Alle data wordt samengebracht in een herbouwbare graaf: 380 knopen (gebied, zones, regelingen, GIO-lagen, activiteiten, programma-feiten) en 408 relaties, alles herleidbaar naar sha256-vaste bron-runs.

---

## 4. Kwaliteitscontrole: vier poorten

Elke run doorloopt vier kwaliteitspoorten voordat de rapportage wordt vrijgegeven:

| Poort | Wat wordt gecontroleerd? | Wat gebeurt er bij een fout? |
|-------|--------------------------|------------------------------|
| **V0 structuur** | Alle API-responses zijn geldige FeatureCollections | Run stopt met foutmelding |
| **V1 geometrie-sanity** | Geclipte vlaktotalen mogen de werkgrens niet overschrijden (+5% marge) | Waarschuwing in rapport |
| **V2 bronherleidbaarheid** | Elke indicator verwijst naar een bron-URL + sha256 in het manifest | Run wordt gemarkeerd als onvolledig |
| **V3 herberekening** | Tweede, onafhankelijke implementatie herberekent alle kerngetallen vanuit de cache | Run krijgt status FAIL en wordt niet gepubliceerd |

---

## 5. Wat betekent dit bestuurlijk?

### Wat de simulatie WEL doet
- Toont de **huidige stand** op basis van officiële registraties (BAG/BGT), niet op basis van schattingen
- Rekent **beleidsvarianten door** met expliciete aannames (tempo, bouwvoorkeur, dichtheid)
- Maakt **conflicten zichtbaar**: waar raakt een scenario officiële regel-lagen (grondwaterbeschermingszone, beschermde bomen, archeologie)?
- Is **volledig herhaalbaar**: elke uitkomst is herleidbaar naar een bron-URL + sha256 + tijdstip

### Wat de simulatie NIET doet
- Geeft **geen juridisch oordeel** ("raakt ≠ verboden" — de kruising is een geometrisch feit)
- Vervangt **het Omgevingsloket niet** — het gebruikt dezelfde bronnen, maar de simulatie is een analyse-instrument
- Beslist **niet** — de mens beslist over de beleidsimpasse op basis van de gerapporteerde feiten

### Concrete inzichten uit de canonieke run (12 november 2026)

1. **Het groen staat er slechter voor dan gedacht**: op de gecorrigeerde zandloper-grens staat het groen al op 25,96 ha — de >30 ha-belofte is een echte opgave (≈ +4 ha), niet alleen "behouden".
2. **De spoorzone zit in het grondwaterbeschermingsgebied**: 90,6 ha (56% van het gebied) valt in de boringsvrije zone + grondwaterbeschermingszone.
3. **Tempo 150/jaar kost 10 jaar**: het doel van 4.500 woningen wordt pas in 2050 gehaald in plaats van 2040.
4. **Compact bouwen (15-lagen) is het zuinigst**: 26,4 ha verhard (−11 ha ten opzichte van de 5-lagen-basis) en raakt de minste beschermde bomen (24 ipv 90 bij bouw-op-groen).

---

## 6. Beperkingen (eerlijk benoemd)

| Beperking | Gevolg | Wanneer opgelost? |
|-----------|--------|-------------------|
| Werkgrens is een benadering op assengrenzen uit het Toekomstbeeld, geen juridische plangrens | Cijfers zijn indicatief | Zodra de officiële gebiedsgrens is gepubliceerd |
| Panden horen bij het gebied als hun zwaartepunt binnen de grens ligt | Panden die de rand snijden tellen niet mee | Door per-pandpercelen te gebruiken (mogelijk bij officiële grens) |
| Woningen zijn een proxy (som verblijfsobjecten op woonpanden) | Panden ≠ woningen; kan afwijken van CBS-cijfers | Door CBS- of WOZ-bron te koppelen |
| Bouwjaar ≥ 2020 omvat ook vervangingsbouw | Geen uitsplitsing sloop/nieuw | Met historische BAG-versies |
| STTR-geoVerwijzingen zijn niet hard koppelbaar aan GIO's | 20 vragen uit de RTR kunnen niet automatisch aan lagen worden gekoppeld | Zodra leveranciers-identificaties aan het omgevingsplan hangen |

---

## 7. Vervolg

- **Eerste verdieping**: echte gebiedsgrens publiceren en de polygon in `gebied.json` vervangen
- **Tweede verdieping**: RCE-monumentenlaag toevoegen (nu alleen gemeentelijke monumenten)
- **Derde verdieping**: koppeling STTR-vragen ↔ GIO's zodra de identificaties beschikbaar zijn
- **Plane B/D**: ontwerpvarianten en gebiedsafweging (wonen/groen/werken) als volwaardige scenario's

---

*Technische documentatie: [poc-veenendaal/README.md](../poc-veenendaal/README.md) · Use case canvas: [docs/USE_CASE_VEENENDAAL_SPOORZONE.md](USE_CASE_VEENENDAAL_SPOORZONE.md) · Canonieke runs: `poc-veenendaal/sttr-runs/20261112T*/`*
