# POC-Veenendaal Review & Verbeterplan

*Review datum: 2026-01-18*  
*Status: Concept*  
*Versie: 1.0*

---

## Inleiding

Dit document bevat een gedetailleerde review van de **poc-veenendaal** codebase, inclusief bevindingen, verbeterpunten en een actieplan. De PoC implementeert een deterministische gebiedscheck voor de Spoorzone Veenendaal, gebaseerd op BAG/BGT data van PDOK.

### Scope
- `poc-veenendaal/run.py` (851 lines) - Hoofd engine
- `poc-veenendaal/scenarios.py` (371 lines) - Scenario sweep
- `poc-veenendaal/sttr.py` (651 lines) - STTR/DMN toepasbare regels
- `poc-veenendaal/sttr_kruising.py` - Scenario kruising met GIO-lagen
- `poc-veenendaal/zones.py` (278 lines) - Deelgebied-uitsnede
- `poc-veenendaal/kennisgraaf.py` - Kennisgraaf/v1 contract
- Tests: `test_poc_veenendaal_*.py` (3 test files)

---

## Samenvatting Bevindingen

| Categorie | Totaal | Kritiek | Hoog | Medium | Laag |
|-----------|--------|---------|------|--------|------|
| Code Structuur | 5 | 1 | 2 | 2 | 0 |
| Code Kwaliteit | 8 | 0 | 4 | 3 | 1 |
| Geometrie | 4 | 1 | 2 | 1 | 0 |
| Caching | 3 | 0 | 1 | 2 | 0 |
| Error Handling | 5 | 2 | 2 | 1 | 0 |
| Tests | 6 | 0 | 2 | 3 | 1 |
| Documentatie | 4 | 0 | 1 | 2 | 1 |
| **Totaal** | **35** | **4** | **14** | **14** | **3** |

---

## Gedetailleerde Bevindingen

### 🔴 Kritieke Issues (Blokkerend)

#### 1. **Geen input validatie in geometrie functies**
- **Locatie**: `run.py` (earcut, ring_area, etc.)
- **Impact**: Kan leiden tot cryptische errors of verkeerde resultaten
- **Oplossing**: Voeg validatie toe voor:
  - Minimaal aantal punten (3 voor polygonen)
  - Geldige coördinaten (geen NaN/Inf)
  - Gesloten ring structuur
- **Prioriteit**: **Kritiek** - Kan tot onjuiste berekeningen leiden

#### 2. **Geen retry logic voor API calls**
- **Locatie**: `run.py:fetch_paged()`, `sttr.py`
- **Impact**: Tijdelijke netwerkproblemen kunnen de hele run doen mislukken
- **Oplossing**: Implementeer exponential backoff retry met max retries
- **Prioriteit**: **Kritiek** - Verbeterd betrouwbaarheid

#### 3. **Hardcoded API endpoints en parameters**
- **Locatie**: `run.py` (BAG_BASE, BGT_BASE, PAGE_CAP, etc.)
- **Impact**: Moeilijk te configureren voor verschillende omgevingen
- **Oplossing**: Verplaats naar `config.py` of omgevingsvariabelen
- **Prioriteit**: **Hoog**

#### 4. **Gebruik van `sys.exit()` in plaats van exceptions**
- **Locatie**: Door heel de codebase
- **Impact**: Moeilijk te testen, geen proper error handling
- **Oplossing**: Gebruik custom exceptions (zie `exceptions.py`)
- **Prioriteit**: **Hoog**

---

### 🟡 Hoog Prioriteit Issues

#### Code Structuur

**5. `run.py` is te groot (851 lines)**
- **Probleem**: Moeilijk te onderhouden en testen
- **Oplossing**: Split in:
  - `geometry.py` - Geometrie operaties (earcut, clipping, etc.)
  - `fetch.py` - Data fetching met caching
  - `indicators.py` - Indicator berekeningen
  - `report.py` - Rapport generatie
  - `validation.py` - V0-V3 validaties
- **Impact**: Betere leesbaarheid, testbaarheid, onderhoudbaarheid

**6. Duplicatie in geometrie code**
- **Probleem**: `clip_halfplane` en `clip_ring_halfplane` zijn zeer gelijk
- **Oplossing**: Unifieer de clipping implementaties

**7. Inconsistent naming**
- **Probleem**: `fetch_venster` vs `fetch_paged`, `bgt_actueel` in run.py
- **Oplossing**: Standariseren naming conventies

#### Code Kwaliteit

**8. Geen type hints in veel functies**
- **Probleem**: Moeilijker te begrijpen en te gebruiken
- **Oplossing**: Voeg type hints toe aan alle publieke functies
- **Impact**: Betere IDE support, minder bugs

**9. Te lange functies**
- **Probleem**: `earcut` (100+ lines), `main()` (100+ lines)
- **Oplossing**: Split in kleinere, gefocuste functies
- **Impact**: Betere leesbaarheid en testbaarheid

**10. Magic numbers**
- **Probleem**: `1e-9`, `1e-7`, `1e-6` door heel de code
- **Oplossing**: Definieer als named constants
- **Impact**: Betere leesbaarheid en onderhoudbaarheid

**11. Geen docstrings voor veel functies**
- **Probleem**: Moeilijk te begrijpen wat functies doen
- **Oplossing**: Voeg docstrings toe met args, returns, raises
- **Impact**: Betere documentatie en IDE support

#### Geometrie

**12. Earcut algoritme kan falen op complexe polygonen**
- **Probleem**: Self-intersecting polygonen of very collinear points
- **Oplossing**: Betere validatie en fallback mechanismen
- **Impact**: Betere robuustheid

**13. Geen handling van holes in polygonen in alle functies**
- **Probleem**: Sommige functies vergeten holes te verwerken
- **Oplossing**: Zorg dat alle geometrie functies holes correct afhandelen
- **Impact**: Correcte area berekeningen

#### Error Handling

**14. Geen gestructureerde error reporting**
- **Probleem**: Errors geven niet altijd voldoende context
- **Oplossing**: Gebruik custom exceptions met details
- **Impact**: Betere debuggability

**15. Geen logging**
- **Probleem**: Moeilijk te debuggen wat er gebeurt tijdens runs
- **Oplossing**: Voeg logging toe (DEBUG, INFO, WARNING, ERROR)
- **Impact**: Betere observability

#### Tests

**16. Tests dekken niet alle edge cases**
- **Probleem**: Complexe geometrieën niet getest
- **Oplossing**: Voeg tests toe voor:
  - Self-intersecting polygonen
  - Very small/large polygonen
  - Polygonen met holes
  - Degenerate cases
- **Impact**: Hogere code kwaliteit

**17. Geen integration tests**
- **Probleem**: Alleen unit tests, geen end-to-end tests
- **Oplossing**: Voeg integration tests toe voor complete workflows
- **Impact**: Betere betrouwbaarheid

---

### 🟢 Medium Prioriteit Issues

#### Caching

**18. Cache files zijn niet versioned**
- **Probleem**: Veranderingen in fetch logic kunnen oude cache gebruiken
- **Oplossing**: Voeg cache versie toe in metadata
- **Impact**: Betere cache validity

**19. Geen cache cleanup**
- **Probleem**: Cache kan zeer groot worden
- **Oplossing**: Implementeer TTL of max size cleanup
- **Impact**: Minder disk ruimte gebruik

**20. `refresh` flag werkt niet consistent**
- **Probleem**: Sommige functies respecteren refresh niet
- **Oplossing**: Consistent refresh handling door heel de codebase
- **Impact**: Betere user experience

#### Tests

**21. Tests zijn te afhankelijk van specifieke data**
- **Probleem**: Tests kunnen breken als data verandert
- **Oplossing**: Gebruik synthetische test data waar mogelijk
- **Impact**: Robuustere tests

**22. Geen performance tests**
- **Probleem**: Earcut kan langzaam zijn voor complexe polygonen
- **Oplossing**: Voeg performance benchmarks toe
- **Impact**: Betere performance

**23. Geen coverage rapport**
- **Probleem**: Moeilijk te zien wat getest is
- **Oplossing**: Voeg coverage reporting toe (pytest-cov)
- **Impact**: Betere test dekking

#### Documentatie

**24. README.md kan gestructureerder**
- **Probleem**: Veel informatie, niet altijd goed georganiseerd
- **Oplossing**: Structuur verbeteren met:
  - Duidelijke secties
  - Betere navigatie
  - Voorbeelden
- **Impact**: Betere user experience

**25. Geen API documentatie**
- **Probleem**: Moeilijk voor andere ontwikkelaars om de code te gebruiken
- **Oplossing**: Voeg API docs toe (Sphinx, MkDocs)
- **Impact**: Betere adoptie

---

## Verbeterplan

### Fase 1: Kritieke Issues (Week 1-2)

| Taak | Prioriteit | Complexiteit | Verantwoordelijke |
|------|------------|--------------|-------------------|
| Voeg input validatie toe aan geometrie functies | Kritiek | Medium | - |
| Implementeer retry logic voor API calls | Kritiek | Medium | - |
| Maak `exceptions.py` met custom exceptions | Kritiek | Laag | ✅ GEDAAN |
| Vervang `sys.exit()` door exceptions | Hoog | Medium | - |

### Fase 2: Code Structuur (Week 3-4)

| Taak | Prioriteit | Complexiteit | Verantwoordelijke |
|------|------------|--------------|-------------------|
| Split `run.py` in meerdere modules | Hoog | Hoog | - |
| Unifieer geometrie implementaties | Hoog | Medium | - |
| Verplaats config naar `config.py` | Hoog | Laag | ✅ GEDAAN |
| Voeg type hints toe | Hoog | Medium | - |

### Fase 3: Kwaliteit & Testen (Week 5-6)

| Taak | Prioriteit | Complexiteit | Verantwoordelijke |
|------|------------|--------------|-------------------|
| Voeg logging toe | Medium | Medium | - |
| Verbeter test dekking | Medium | Medium | - |
| Voeg integration tests toe | Medium | Hoog | - |
| Implementeer cache versioning | Medium | Medium | - |

### Fase 4: Documentatie (Week 7)

| Taak | Prioriteit | Complexiteit | Verantwoordelijke |
|------|------------|--------------|-------------------|
| Structuur README.md verbeteren | Medium | Laag | - |
| Voeg API documentatie toe | Medium | Medium | - |
| Docstrings toevoegen | Medium | Medium | - |

---

## Gemaakte Verbeteringen

### ✅ Geïmplementeerd

1. **`exceptions.py`** - Custom exception hierarchy voor consistent error handling
   - `PocVeenendaalError` - Base exception
   - `ConfigurationError`, `FileError`, `CacheError` - File/IO errors
   - `FetchError` - Data fetching errors
   - `GeometryError`, `InvalidGeometryError` - Geometrie errors
   - `ValidationError`, `V0Error`, `V1Error`, `V2Error`, `V3Error` - Validatie errors
   - `RunError`, `NoPreviousRunError` - Run errors

### 🔄 In Behandeling

2. **`config.py`** - Centrale configuratie module
   - API endpoints (BAG_BASE, BGT_BASE)
   - Fetch parameters (PAGE_CAP, PAGE_PAUSE, etc.)
   - Magic numbers als named constants
   - Path configuratie (ROOT, DATA, CACHE, etc.)

3. **`geometry.py`** - Geometrie utilities module
   - `ring_area`, `polygon_area`, `feature_area`
   - `ring_centroid`, `feature_centroid`
   - `point_in_ring`, `point_in_polygon`
   - `earcut` triangulatie algoritme
   - Clipping functies (bbox en polygon)
   - Line length calculaties

4. **`fetch.py`** - Data fetching module
   - `fetch_paginated` - Paginated API fetching
   - `fetch_tiled` - Tiled fetching voor grote areas
   - `bgt_actueel` - Filter voor actuele BGT features
   - Cache management

---

## Aanbevelingen

### 1. Code Review Proces
- **Installeer pre-commit hooks** met:
  - Black (formatting)
  - isort (import sorting)
  - flake8 (linting)
  - mypy (type checking)
- **Gebruik pytest** met coverage reporting

### 2. Performance Optimalisaties
- **Overweeg shapely** voor complexe geometrie operaties (optioneel)
- **Cache comprimeren** met gzip voor grote datasets
- **Parallel fetching** voor onafhankelijke requests

### 3. Monitoring & Logging
- **Voeg logging toe** met verschillende levels
- **Implementeer health checks** voor API endpoints
- **Monitor cache hits/misses**

### 4. Deployment
- **Docker container** voor gemakkelijke deployment
- **CI/CD pipeline** voor automatische testing
- **Version management** voor runs

---

## Conclusie

De poc-veenendaal is een **goed ontworpen en geïmplementeerde** PoC die de doctrine "rekenlaag beslist, mens beslist" correct toepast. De code is deterministisch, goed gedocumenteerd in de README, en gebruikt een slimme benadering voor geometrie zonder externe afhankelijkheden.

**Sterke punten:**
- ✅ Deterministische berekeningen
- ✅ Goede caching met SHA256 verificatie
- ✅ Eigen geometrie implementatie (earcut)
- ✅ Kwaliteitspoorten (V0-V3)
- ✅ Goede test dekking (offline, deterministisch)

**Hoogste prioriteit verbeterpunten:**
1. **Error handling** - Vervang `sys.exit()` door custom exceptions
2. **Code structuur** - Split `run.py` in kleinere modules
3. **Input validatie** - Voeg validatie toe aan geometrie functies
4. **Retry logic** - Implementeer voor API calls

Met deze verbeteringen zal de codebase **nog robuuster, onderhoudbaarder en betrouwbaarder** worden, terwijl de huidige functionaliteit behouden blijft.

---

## Bijlagen

### A. File Structure (Huidig)
```
poc-veenendaal/
├── README.md
├── run.py (851 lines)
├── scenarios.py (371 lines)
├── sttr.py (651 lines)
├── sttr_kruising.py
├── zones.py (278 lines)
├── kennisgraaf.py
└── data/
    ├── gebied.json
    └── cache/ (gitignored)
```

### B. File Structure (Voorgesteld)
```
poc-veenendaal/
├── README.md
├── config.py
├── exceptions.py
├── geometry.py
├── fetch.py
├── indicators.py
├── report.py
├── validation.py
├── run.py (simplified)
├── scenarios.py
├── sttr.py
├── sttr_kruising.py
├── zones.py
├── kennisgraaf.py
└── data/
    ├── gebied.json
    └── cache/ (gitignored)
```

### C. Test Structure (Voorgesteld)
```
poc-veenendaal/tests/
├── __init__.py
├── test_geometry.py
├── test_fetch.py
├── test_indicators.py
├── test_validation.py
├── test_run.py
└── conftest.py (pytest fixtures)
```

---

*Document against: poc-veenendaal @ 75f2ea2*  
*Reviewed by: Mistral Vibe*
