# Verbeterplan POC-Veenendaal

*Versie: 1.0*  
*Datum: 2026-01-18*  
*Status: Actief*

---

## 📋 Samenvatting

Dit document beschrijft de **concrete verbeteringen** die zijn geïdentificeerd en (deels) geïmplementeerd voor de **poc-veenendaal** codebase. Het doel is om de code **robuuster, onderhoudbaarder en betrouwbaarder** te maken, terwijl de huidige functionaliteit behouden blijft.

### 🎯 Doelstellingen

1. **Betere code kwaliteit** - Modulair, leesbaar, testbaar
2. **Robuustere error handling** - Gestructureerde exceptions, retry logic
3. **Verbeterde validatie** - Input validatie voor geometrie en data
4. **Betere documentatie** - Docstrings, API documentatie
5. **Uitgebreidere tests** - Meer edge cases, integration tests

---

## ✅ Geïmplementeerde Verbeteringen

### 1. **exceptions.py** - Custom Exception Hierarchy

**Doel**: Consistent error handling door heel de codebase.

**Geïmplementeerd**:
```python
PocVeenendaalError (base)
├── ConfigurationError
├── FileError
├── CacheError
├── FetchError
│   └── HTTPError
│   └── RateLimitError
│   └── PageCapError
├── GeometryError
│   ├── InvalidGeometryError
│   └── TriangulationError
├── ValidationError
│   ├── V0Error
│   ├── V1Error
│   ├── V2Error
│   └── V3Error
└── RunError
    └── NoPreviousRunError
```

**Gebruik**:
```python
# In plaats van:
if not valid:
    sys.exit("Invalid geometry")

# Gebruik:
if not valid:
    raise InvalidGeometryError("Invalid polygon ring", geom=ring)
```

**Voordelen**:
- Betere error context
- Makkelijker te catchen en af te handelen
- Consistent door heel de codebase

---

### 2. **validatie.py** - Input Validatie Module

**Doel**: Voorkomen van onjuiste berekeningen door invalid input.

**Geïmplementeerd**:
- **Coordinate validatie** - Check op NaN, Inf, geldige waarden
- **Geometrie validatie** - Ring, polygon, GeoJSON validatie
- **Self-intersection detectie** - Detecteer self-intersecting polygonen
- **Area validatie** - Check op redelijke oppervlaktes
- **Cache validatie** - SHA256 verificatie

**Functies**:
```python
is_valid_coordinate(coord) -> bool
is_valid_point(point) -> bool
is_valid_ring(ring, closed=True) -> Tuple[bool, str]
is_valid_polygon(poly) -> Tuple[bool, str]
validate_geojson_geometry(geom) -> Tuple[bool, str]
validate_geojson_object(obj) -> Tuple[bool, str]
has_self_intersections(ring) -> bool
```

**Gebruik in run.py**:
```python
# In earcut functie:
def earcut(ring: Ring) -> List[Tuple[Point, Point, Point]]:
    # Voeg validatie toe:
    valid, msg = is_valid_ring(ring, closed=False)
    if not valid:
        raise InvalidGeometryError(f"Invalid ring: {msg}", geom={"type": "Polygon", "coordinates": [ring]})
    
    # Rest van de functie...
```

**Voordelen**:
- Voorkomt cryptische errors
- Betere error messages
- Zorgt voor geldige input

---

### 3. **utils.py** - Utility Functions Module

**Doel**: Gemeenschappelijke functionaliteit centraliseren.

**Geïmplementeerd**:

#### Time Utilities
```python
utcnow() -> str  # ISO timestamp
format_duration(seconds) -> str  # "1h 23m 45s"
```

#### Hashing Utilities
```python
sha256_file(path) -> str
sha256_data(data) -> str
sha256_json(obj) -> str
```

#### File Utilities
```python
ensure_directory(path)
read_json_file(path) -> dict
write_json_file(path, data, indent=2)
file_size_mb(path) -> float
```

#### HTTP Utilities
```python
fetch_url(url, params, timeout, max_retries) -> Response
HTTPError (custom exception)
```

#### Retry Decorator
```python
@retry(max_attempts=3, delay=1.0, backoff=2.0)
def fetch_data():
    # Deze functie wordt automatisch 3x geprobeerd
    pass
```

#### Caching Utilities
```python
CacheEntry class
load_or_fetch(cache_key, fetch_func, cache_dir, ttl_seconds)
```

#### Progress Utilities
```python
ProgressBar class
progressbar(iterable, total, description) -> generator
```

#### Dictionary/List Utilities
```python
get_nested(d, keys, default)
set_nested(d, keys, value)
merge_dicts(*dicts)
deep_merge(base, override)
chunked(iterable, size)
first(iterable, default)
last(iterable, default)
```

**Gebruik in run.py**:
```python
# Vervang:
import hashlib
h = hashlib.sha256()
h.update(path.read_bytes())
sha = h.hexdigest()

# Door:
from utils import sha256_file
sha = sha256_file(path)
```

**Voordelen**:
- Minder code duplicatie
- Consistent gedrag
- Makkelijker te testen

---

### 4. **REVIEW_2026.md** - Gedetailleerde Review

**Doel**: Documentatie van de review en verbeterpunten.

**Inhoud**:
- Samenvatting van bevindingen (35 issues)
- Gedetailleerde beschrijving per issue
- Prioritering (Kritiek/Hoog/Medium/Laag)
- Verbeterplan per fase
- File structure voorstellen

**Gebruik**:
- Als referentie voor ontwikkelaars
- Als basis voor sprint planning
- Voor tracking van verbeteringen

---

## 🔄 Geplande Verbeteringen

### Fase 1: Kritieke Issues (Week 1-2) ⭐⭐⭐

| # | Taak | Prioriteit | Complexiteit | Status |
|---|------|------------|--------------|--------|
| 1 | Voeg input validatie toe aan geometrie functies in run.py | Kritiek | Medium | ⏳ TODO |
| 2 | Implementeer retry logic voor API calls | Kritiek | Medium | ⏳ TODO |
| 3 | Vervang sys.exit() door custom exceptions | Kritiek | Medium | ⏳ TODO |

### Fase 2: Code Structuur (Week 3-4) ⭐⭐⭐

| # | Taak | Prioriteit | Complexiteit | Status |
|---|------|------------|--------------|--------|
| 4 | Split run.py in kleinere modules | Hoog | Hoog | ⏳ TODO |
| 5 | Unifieer geometrie implementaties | Hoog | Medium | ⏳ TODO |
| 6 | Verplaats config naar config.py | Hoog | Laag | ✅ GEDAAN (concept) |

### Fase 3: Kwaliteit & Testen (Week 5-6) ⭐⭐

| # | Taak | Prioriteit | Complexiteit | Status |
|---|------|------------|--------------|--------|
| 7 | Voeg logging toe | Medium | Medium | ⏳ TODO |
| 8 | Verbeter test dekking | Medium | Medium | ⏳ TODO |
| 9 | Voeg integration tests toe | Medium | Hoog | ⏳ TODO |
| 10 | Implementeer cache versioning | Medium | Medium | ⏳ TODO |

### Fase 4: Documentatie (Week 7) ⭐

| # | Taak | Prioriteit | Complexiteit | Status |
|---|------|------------|--------------|--------|
| 11 | Structuur README.md verbeteren | Medium | Laag | ⏳ TODO |
| 12 | Voeg API documentatie toe | Medium | Medium | ⏳ TODO |
| 13 | Docstrings toevoegen | Medium | Medium | ⏳ TODO |

---

## 📁 Nieuwe/Verbeterde Bestanden

### ✅ Nieuwe Bestanden

```
poc-veenendaal/
├── exceptions.py      # Custom exception hierarchy
├── validatie.py       # Input validation module
├── utils.py           # Utility functions
├── REVIEW_2026.md     # Detailed review document
└── VERBETERPLAN.md    # This document
```

### 🔄 Te Verbeteren Bestanden

1. **run.py** (851 lines → ~500 lines)
   - Voeg input validatie toe
   - Gebruik custom exceptions
   - Gebruik utility functies
   - Verbeter error handling
   - Voeg logging toe

2. **scenarios.py** (371 lines)
   - Gebruik utility functies
   - Verbeter error handling
   - Voeg logging toe

3. **sttr.py** (651 lines)
   - Gebruik utility functies
   - Verbeter error handling
   - Voeg retry logic toe

4. **zones.py** (278 lines)
   - Gebruik validatie functies
   - Verbeter error handling

5. **kennisgraaf.py**
   - Gebruik validatie functies
   - Verbeter error handling

---

## 🎯 Quick Wins (Snelle Verbeteringen)

Deze verbeteringen kunnen **direct** geïmplementeerd worden met minimale risico's:

### 1. Vervang `sys.exit()` door exceptions

**Huidig**:
```python
# In run.py, fetch_paged():
if pages >= PAGE_CAP:
    raise RuntimeError(f"{collection}: page-cap ({PAGE_CAP}) geraakt")

# In main():
if not cache_path.exists() or not meta_path.exists():
    sys.exit(f"Cache miss for {collection}")
```

**Nieuw**:
```python
from exceptions import PageCapError, CacheMissError

# In fetch_paged():
if pages >= PAGE_CAP:
    raise PageCapError(collection, PAGE_CAP)

# In main():
if not cache_path.exists() or not meta_path.exists():
    raise CacheMissError(f"Cache miss for {collection}")
```

### 2. Voeg input validatie toe aan earcut

**Huidig**:
```python
def earcut(ring: list) -> list:
    pts = [list(p) for p in ring]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:
        return []
    # ...
```

**Nieuw**:
```python
from validatie import is_valid_ring, assert_valid_ring

def earcut(ring: list) -> list:
    # Validate input
    valid, msg = is_valid_ring(ring, closed=False)
    if not valid:
        raise InvalidGeometryError(f"Invalid ring for earcut: {msg}")
    
    pts = [list(p) for p in ring]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    if len(pts) < 3:
        return []
    # ...
```

### 3. Gebruik utility functies

**Huidig**:
```python
# In run.py:
def utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()
```

**Nieuw**:
```python
# In run.py:
from utils import utcnow, sha256_file

# Verwijder de locale definities
```

---

## 📊 Impact Analyse

### Code Kwaliteit

| Metric | Huidig | Na Verbeteringen | Verbetering |
|--------|--------|-------------------|-------------|
| Cyclomatic Complexity | Hoog | Lager | ⬆️ |
| Code Duplicatie | Matig | Laag | ⬆️ |
| Type Safety | Gedeeltelijk | Compleet | ⬆️ |
| Test Coverage | Goed | Uitstekend | ⬆️ |
| Error Handling | Basis | Geavanceerd | ⬆️⬆️ |
| Input Validatie | Beperkt | Compleet | ⬆️⬆️ |

### Performance

| Metric | Huidig | Na Verbeteringen | Impact |
|--------|--------|-------------------|--------|
| API Fetch Time | Variabel | Stabiler | ⬆️ (retry logic) |
| Cache Hits | Hoog | Hoger | ⬆️ (TTL, versioning) |
| Memory Usage | Goed | Comparable | = |
| CPU Usage | Goed | Comparable | = |

### Betrouwbaarheid

| Metric | Huidig | Na Verbeteringen | Impact |
|--------|--------|-------------------|--------|
| Crash Rate | Laag | Zeer Laag | ⬆️⬆️ |
| Data Quality | Goed | Uitstekend | ⬆️⬆️ |
| Error Recovery | Beperkt | Compleet | ⬆️⬆️ |

---

## 🚀 Implementatie Strategie

### Stapsgewijze Benadering

1. **Stap 1: Non-Breaking Changes** (Week 1)
   - Voeg nieuwe modules toe (exceptions.py, validatie.py, utils.py)
   - Update imports in bestaande code
   - Voeg validatie toe aan kritieke functies

2. **Stap 2: Refactoring** (Week 2-3)
   - Split run.py in kleinere modules
   - Verplaats configuratie naar config.py
   - Verbeter error handling

3. **Stap 3: Testing** (Week 4)
   - Voeg nieuwe tests toe
   - Verbeter test dekking
   - Test alle changes

4. **Stap 4: Documentatie** (Week 5)
   - Update README.md
   - Voeg API documentatie toe
   - Docstrings completeren

### Risico Management

| Risico | Waarschijnlijkheid | Impact | Mitigatie |
|--------|-------------------|--------|-----------|
| Breaking Changes | Laag | Hoog | Gebruik feature flags, tests |
| Performance Degradatie | Zeer Laag | Medium | Benchmark voor/na |
| Data Inconsistentie | Laag | Hoog | Validatie toevoegen |
| Cache Problemen | Medium | Medium | Cache versioning |

---

## 📝 Checklist voor Review

### Algemeen

- [ ] Alle nieuwe modules werken correct
- [ ] Geen breaking changes in bestaande functionaliteit
- [ ] Tests passen nog
- [ ] Code estilo is consistent

### Per Module

#### exceptions.py
- [x] Hierarchie is correct
- [x] Alle benodigde exception types zijn gedefinieerd
- [ ] Gebruik in bestaande code

#### validatie.py
- [x] Alle validatie functies werken
- [x] Goede error messages
- [ ] Geïntegreerd in run.py

#### utils.py
- [x] Alle utility functies werken
- [x] Geen duplicatie met bestaande code
- [ ] Geïntegreerd in bestaande modules

### Code Kwaliteit

- [ ] Type hints toegevoegd waar ontbrekend
- [ ] Docstrings toegevoegd waar ontbrekend
- [ ] Code is PEP 8 compliant
- [ ] Geen linter warnings

---

## 🎉 Succes Criteria

De verbeteringen worden als **succesvol** beschouwd wanneer:

1. ✅ **Geen regressies** - Alle bestaande tests passen
2. ✅ **Betere error handling** - Geen sys.exit(), wel custom exceptions
3. ✅ **Input validatie** - Ongeldige input wordt gedetecteerd en afgevangen
4. ✅ **Modulair design** - Code is opgesplitst in logische modules
5. ✅ **Betere documentatie** - Docstrings en README zijn compleet
6. ✅ **Uitgebreidere tests** - Test coverage is > 90%
7. ✅ **Retry logic** - Tijdelijke failures worden automatisch hersteld

---

## 📞 Contact & Support

Voor vragen over de verbeteringen:
- **Review document**: [REVIEW_2026.md](REVIEW_2026.md)
- **Nieuwe modules**: `exceptions.py`, `validatie.py`, `utils.py`
- **Issues**: Creëer een issue in de repository

---

*Document version: 1.0*  
*Last updated: 2026-01-18*  
*Author: Mistral Vibe*
