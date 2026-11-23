# Notitie: Datagedreven governance voor PoC Gent

*Het belang van betrouwbare databronconnectie boven Large Language Models*

**Aan:** Bestuurlijk forum PoC Gent  
**Van:** [Naam/Team]  
**Datum:** [Datum invullen]  
**Versie:** 1.0  
**Status:** Concept ter bespreking  
**Referentie:** LDT-Toolbox PoC / SEP-2640 MCP Skills  

---

## Inhoudsopgave

1. [Samenvatting en kernthesis](#1-samenvatting-en-kernthesis)
2. [Context: PoC Gent binnen LDT Toolbox](#2-context-poc-gent-binnen-ldt-toolbox)
3. [Waarom databronconnectie prioriteit heeft](#3-waarom-databronconnectie-prioriteit-heeft)
4. [Architectuur: Databronconnectie als ruggengraat](#4-architectuur-databronconnectie-als-ruggengraat)
5. [Waar LLM's wel waardevol zijn (met MCP)](#5-waar-llms-wel-waardevol-zijn-met-mcp)
   - [5.1 Toegestane use cases voor LLM's](#51-toegestane-use-cases-voor-llms)
   - [5.2 Hoe LLM's de PoC Gent use cases concreet aanvullen](#52-hoe-llms-de-poc-gent-use-cases-concreet-aanvullen)
     - [Use Case 1: Omgevingsvergunningen beoordelen](#use-case-1-omgevingsvergunningen-beoordelen)
     - [Use Case 2: Ruimtelijke scenario-analyse (Wonen/Werken/Groen)](#use-case-2-ruimtelijke-scenario-analyse-wonenwerken-groen)
     - [Use Case 3: Mobiliteitsplanning en verkeersanalyse](#use-case-3-mobiliteitsplanning-en-verkeersanalyse)
     - [Use Case 4: Bodem- en waterbeheer](#use-case-4-bodem--en-waterbeheer)
     - [Use Case 5: Bouw- en ontwikkelingsprojecten](#use-case-5-bouw--en-ontwikkelingsprojecten)
     - [Use Case 6: Burgerparticipatie en communicatie](#use-case-6-burgerparticipatie-en-communicatie)
     - [Use Case 7: Monitoring en evaluatie van beleid](#use-case-7-monitoring-en-evaluatie-van-beleid)
   - [5.3 MCP als governance-laag voor LLM's](#53-mcp-als-governance-laag-voor-llms)
   - [5.4 Skills voor PoC Gent](#54-skills-voor-poc-gent)
6. [Governance en risicobeheer](#6-governance-en-risicobeheer)
7. [Implementatieplan](#7-implementatieplan)
8. [Conclusie en aanbevelingen](#8-conclusie-en-aanbevelingen)
9. [Bijlagen](#9-bijlagen)

---

---

## 1. Samenvatting en kernthesis

De **Proof of Concept (PoC) Gent** moet zich richten op **betrouwbare, herleidbare en realtime toegang tot authentieke databronnen** als fundering voor alle besluitvorming. Large Language Models (LLM's) zijn **secundair** en mogen alleen worden ingezet waar ze **verifieerbare meerwaarde** leveren boven deterministische, bron-gedreven processen.

> **Kernstelling:**
> *"Een model is zo goed als de data waar het op draait. Zonder gegarandeerde kwaliteit, versheid en herleidbaarheid van databronnen, zijn LLM's **onbruikbaar** voor bestuurlijke toepassingen."*

---

## 2. Context: PoC Gent binnen LDT Toolbox

### 2.1 Doelstelling PoC Gent

PoC Gent richt zich op **ruimtelijke ordening, mobiliteit en omgevingsbeleid** binnen de stad, met als doel:

- **Automatisering** van toetsing tegen geldende regelgeving (bv. omgevingsverordeningen, mobiliteitsplannen)
- **Scenario-analyse** voor beleidskeuzes (bv. "Wat als we zone X herbestemmen?")
- **Conflict-detectie** tussen beleidsdoelen (bv. wonen vs. groen vs. mobiliteit)
- **Transparantie** voor burgers, bedrijven en ambtenaren (herleidbare beslissingen)

### 2.2 Huidige uitdagingen

| Uitdaging | Impact | Oorzaak |
|-----------|--------|---------|
| **Fragmentatie databronnen** | Onbetrouwbare resultaten | Data zit versnipperd bij verschillende diensten (Stad Gent, OVAM, De Watergroep, etc.) |
| **Verouderde data** | Foutieve inschattingen | Bronnen worden niet automatisch gesynchroniseerd |
| **Juridische onzekerheid** | Risico op aanvechten | Geen gegarandeerde citeerbaarheid van regelgeving |
| **LLM-hallucinaties** | Besluitvorming op drijfzand | Modellen "verzinnen" data of regelgeving |
| **Vendor lock-in** | Afhankelijkheid | Proprietary LLM-diensten beperken autonomie |

> **Conclusie:** *De grootste risico's voor PoC Gent liggen niet in de LLM-technologie, maar in de **kwaliteit en toegankelijkheid van de onderliggende databronnen**.*

---

## 3. Waarom databronconnectie prioriteit heeft

### 3.1 De hiërarchie van betrouwbaarheid

```
┌───────────────────────────────────────────────────────┐
│                   PYRAMIDE VAN VERTROUWEN                │
├───────────────────────┬───────────────────────┬───────┤
│   🟢 AUTHENTIEKE       │   🟡 LLM (met          │       │
│      DATABRONNEN      │   bronverificatie)    │       │
│   (Primaire waarheid) │                       │       │
├───────────────────────┼───────────────────────┼───────┤
│ • Officiele registers│ • Samenvattingen      │       │
│   (KBO, GRB, URBIS)  │ • Classificatie       │       │
│ • WFS/OGC API's       │ • Hypothetische       │       │
│ • Real-time sensors  │   scenario's          │       │
│ • Juridische documenten (OMGEVINGSVOORDELING) │       │
├───────────────────────┴───────────────────────┴───────┤
│   🔴 LLM ZONDER BRONVERBINDING                      │
│   (Onbruikbaar voor bestuurlijke toepassingen)     │
└───────────────────────────────────────────────────────┘
```

**Toelichting:**
- **Authentieke databronnen** zijn de **enige** betrouwbare basis voor besluitvorming.
- LLM's **mogen alleen** worden gebruikt als ze **expliciet verwijzen naar en verifiëren tegen** deze bronnen.
- LLM's **zonder bronkoppeling** leiden tot **onverantwoorde beslissingen** en zijn **niet toelaatbaar** in een bestuurlijke context.

### 3.2 De 5 principes voor PoC Gent

| Principe | Toepassing | Voorbeeld |
|----------|------------|-----------|
| **Bron-first** | Elke claim moet herleidbaar zijn naar een authentieke bron | Een zone-aanduiding moet refereren naar een specifiek artikel in de omgevingsverordening |
| **Real-time sync** | Data moet up-to-date zijn (max. 24u oud voor kritische bronnen) | Mobiliteitsgegevens (bv. verkeersdrukte) moeten live zijn |
| **Juridische citeerbaarheid** | Elke regel toepassing moet verifieerbaar zijn | "Artikel 5.2 van de Omgevingsverordening Gent 2024" + URL + versie |
| **Interoperabiliteit** | Bronnen moeten machine-leesbaar en gestandaardiseerd zijn | OGC API's, WFS, JSON-LD, SHACL |
| **Audit-trail** | Elke beslissing moet reconstructiebaar zijn | PROV-O metadata voor herleidbaarheid |

### 3.3 Risico's van LLM-first benadering

| Risico | Impact | Oplossing |
|--------|--------|-----------|
| **Hallucinaties** | Verkeerde beslissingen op basis van verzonnen data | **Nooit** LLM's gebruiken zonder bronverificatie |
| **Bias in trainingdata** | Systematische fouten in beleidsadvies | Alleen LLM's trainen/gebruiken op **lokaal geverifieerde datasets** |
| **Juridische aansprakelijkheid** | Beslissingen die niet te verdedigen zijn | Alle LLM-output **altijd** laten valideren door een mens (HITL) |
| **Kosten** | Hoge LLM-kosten voor grote datasets | Deterministische pipelines voor bulkbewerkingen |
| **Vendor lock-in** | Afhankelijkheid van externe partijen | Open-source LLM's + lokale hosting (bv. Ollama, vLLM) |

> **Waarschuwing:**
> *Een LLM die een omgevingsvergunning beoordeelt zonder toegang tot de actuele Omgevingsverordening Gent is **gevaarlijker dan geen LLM gebruiken**.*

---

## 4. Architectuur: Databronconnectie als ruggengraat

### 4.1 De ideale PoC Gent stack

```
┌───────────────────────────────────────────────────────────────────────────────┐
│                            BESTUURLIJKE LAAG                                  │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐  │
│  │  Besluit    │    │  Scenario   │    │  Conflict   │    │  Rapportage │  │
│  │  Ondersteuning│   │  Analyse    │    │  Detectie   │    │             │  │
│  └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘  │
└───────────────────────────────────────────────────────────────────────────────┘
                                  ▲
                                  │ (MCP + Skills)
                                  ▼
┌───────────────────────────────────────────────────────────────────────────────┐
│                         DATAPROCESSING LAAG                                   │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                        Deterministische Pipeline                      │  │
│  │  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐              │  │
│  │  │  Norm       │    │  Geo       │    │  Zone      │              │  │
│  │  │  Analyst    │───▶│  Analyst   │───▶│  Engine    │              │  │
│  │  └─────────────┘    └─────────────┘    └─────────────┘              │  │
│  │        ▲                  ▲                  ▲                        │  │
│  └────────┼──────────────────┼──────────────────┼────────────────────────┘  │
│           │                  │                  │                           │
└───────────┼──────────────────┼──────────────────┼───────────────────────────┘
            │                  │                  │
            ▼                  ▼                  ▼
┌───────────────────────────────────────────────────────────────────────────────┐
│                         DATABRONNEN LAAG                                     │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐              │
│  │  Authentiek     │  │  Cache         │  │  Extern        │              │
│  │  (Live)         │  │  (Gecureerd)   │  │  (API's)        │              │
│  │  - URBIS        │  │  - Bronzen     │  │  - OVAM         │              │
│  │  - GRB          │  │    laag        │  │  - De Watergroep│              │
│  │  - KBO          │  │  - Zilveren    │  │  - VMM          │              │
│  │  - Omgevings-   │  │    laag        │  │  - AGIV         │              │
│  │    verordening  │  │  - Goud        │  │  - ...          │              │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘              │
└───────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Sleutelcomponenten

#### A. Databron Registry (Bron van Waarheid)

- **Doel:** Centrale catalogus van alle databronnen met metadata (versie, frequentie, verantwoordelijke, juridische status).
- **Implementatie:** Gebaseerd op [`poc/data/sources.json`](poc/data/sources.json) uit LDT Toolbox.

- **Voorbeeld entry:**

```json
{
  "id": "gent-omgevingsverordening-2024",
  "title": "Omgevingsverordening Stad Gent 2024",
  "type": "regelgeving",
  "fetchPolicy": "service",  // Live ophalen
  "frequency": "daily",       // Dagelijkse sync
  "provenance": {
    "sourceUrl": "https://overheid.vlaanderen.be/omgevingsverordening-gent",
    "lastChecked": "2024-11-15T08:00:00Z",
    "version": "2024-01-01"
  },
  "roles": ["norm", "exclusion"],  // Gebruik in pipeline
  "juridischBindend": true,       // Cruciaal voor besluitvorming
  "cacheTTL": 86400                // 24u cache
}
```

#### B. Data Quality Gates

Elke databron doorloopt **automatische validatie** vooraleer gebruikt te worden:

| Gate | Controle | Actie bij falen |
|------|----------|-----------------|
| **V0** | Schema-validatie (JSON Schema / SHACL) | Afwijzen + melden |
| **V1** | Geometrische consistentie (bv. geldige GeoJSON) | Afwijzen + melden |
| **V2** | Juridische versheid (versie datum) | Waarschuwen + HITL |
| **V3** | Logische consistentie (bv. geen overlappende zones) | Waarschuwen + HITL |
| **V4** | Menselijke validatie (HITL) | Blokkeren tot goedkeuring |

> **Regel:** *Geen enkele databron mag de pipeline passeren zonder minstens V0-V2.*

#### C. Provenance Tracking

- **Doel:** Elke beslissing moet reconstructiebaar zijn.
- **Implementatie:** PROV-O (W3C standard) voor het bijhouden van:
  - Welke databronnen zijn gebruikt?
  - Welke versies?
  - Welke regels zijn toegepast?
  - Wie heeft de beslissing genomen?

- **Voorbeeld (Turtle syntax):**

```turtle
:decision-123 a prov:Entity ;
    prov:wasGeneratedBy :activity-456 ;
    prov:wasDerivedFrom <https://overheid.vlaanderen.be/omgevingsverordening-gent/art5.2> ;
    prov:generatedAtTime "2024-11-15T10:00:00Z" .
```

---

## 5. Waar LLM's wel waardevol zijn (met MCP)

### 5.1 Toegestane use cases voor LLM's

LLM's mogen **alleen** worden ingezet in de volgende gevallen, **mits:**
- ✅ **Altijd gekoppeld aan authentieke databronnen** (via MCP).
- ✅ **Output wordt geverifieerd door een mens** (HITL).
- ✅ **Geen juridische beslissingen** zonder menselijke goedkeuring.

| Use Case | Mehrwaarde | Voorbeeld | MCP Integratie |
|----------|------------|-----------|-----------------|
| **Samenvatten van complexe regelgeving** | Snelle inzage in lange documenten | Samenvatting van Omgevingsverordening Gent (200p) → 2p | `resources/read` voor document + LLM voor samenvatting |
| **Semantische zoekopdrachten** | Vinden van relevante regels op basis van natuurlijke taal | *"Welke regels gelden voor zonnepanelen op agrarische grond?"* | `tools/call` naar zoek-API + LLM voor interpretatie |
| **Genereren van scenario-beschrijvingen** | Hulp bij het formuleren van beleidsscenario's | *"Wat als we zone X herbestemmen tot groengebied?"* | LLM + `provenance` metadata voor herleidbaarheid |
| **Classificatie van ongestructureerde data** | Automatisch labelen van documenten | Classificeren van inkomende vergunningen | LLM + gestructureerde output (JSON Schema) |
| **Natuurlijke taal interface voor ambtenaren** | Lagere drempel voor niet-technische gebruikers | Chatbot die vragen beantwoordt over ruimtelijke plannen | MCP Tools + LLM voor dialoogbeheer |
| **Vertaling van juridische tekst** | Toegankelijkheid voor meertalige stad | Omgevingsverordening vertalen naar Engels/Frans | LLM + bronverificatie |


### 5.2 Hoe LLM's de PoC Gent use cases **concreet** aanvullen

#### **Use Case 1: Omgevingsvergunningen beoordelen**

**Deterministische pipeline (kern):**
- Haalt actuele regelgeving op uit URBIS, GRB, Omgevingsverordening Gent
- Bepaalt welke zones en regels van toepassing zijn
- Genereert een **juridisch bindend** beslissingsrapport

**LLM toevoeging (ondersteunend):**

| Taak | LLM Rol | Voorbeeld | Technische Implementatie |
|------|---------|-----------|--------------------------|
| **Vergunningstekst analyseren** | Extractie van sleutelinformatie | *"Uit de vergunning: 'Bouwen van 10 woningen op perceel X' → Identificeer type, locatie, schaal"* | LLM + `extraction_schema.json` (gestructureerde output) |
| **Ontbrekende documenten detecteren** | Controle op complete dossier | *"Dit dossier mist een geluidsrapport volgens Artikel 5.17"* | LLM + checklist against `required_documents.json` |
| **Vergelijking met eerdere cases** | Patroonherkenning | *"Deze vergunning lijkt op case #2023-456, die werd goedgekeurd met voorwaarden Y"* | LLM + vector search in `historical_cases_db` |
| **Voorwaarden genereren** | Suggesties voor additionele eisen | *"Overweeg: geluidsnorm 45dB, maximaal 3 verdiepingen"* | LLM + `zone_constraints` uit databronnen |
| **Burgeruitleg genereren** | Vertaal juridisch jargon | *"Uw vergunning is afgehakt omdat uw perceel in een overstroombare zone ligt (Art. 4.23)"* | LLM + `citizen_explanation_template` |

**Workflow:**
```mermaid
flowchart TD
    A[Inkomende vergunning] --> B[LLM: Extractie]
    B --> C[Pipeline: Zone-bepaling]
    C --> D[Pipeline: Regel-toepassing]
    D --> E[LLM: Ontbrekende docs check]
    E --> F[Pipeline: Validatie]
    F --> G[HITL: Ambtenaar review]
    G --> H[LLM: Burgeruitleg genereren]
    H --> I[Beslissing + communicatie]
```

**📌 Waarde:** *Snelheid (70% tijdsbesparing op extractie), consistentie, gebruiksvriendelijkheid*
**⚠️ Limiet:** *LLM suggesties worden **altijd** gecontroleerd tegen authentieke bronnen*

---

#### **Use Case 2: Ruimtelijke scenario-analyse (Wonen/Werken/Groen)**

**Deterministische pipeline (kern):**
- Berekent welke zones geschikt zijn voor specifiek gebruik
- Identificeert conflicts (bv. wonen vs. Natura 2000)
- Genereert kaartlagen met harde exclusies

**LLM toevoeging (ondersteunend):**

| Taak | LLM Rol | Voorbeeld | Technische Implementatie |
|------|---------|-----------|--------------------------|
| **Scenario beschrijving genereren** | Vertaal technische output naar beleidstaal | *"Scenario 'Groen Corridor': Herbestem 15ha agrarische grond tot park, impact: +30% groenindex, -5% woningbouwcapaciteit"* | LLM + `zone_statistics` + `impact_metrics` |
| **Stakeholder impact analyse** | Identificeer betrokken partijen | *"Dit scenario raakt: buurtcomité, landbouwsector, mobiliteitsdienst"* | LLM + `stakeholder_registry.json` |
| **Alternatieven suggesteren** | Genereren van beleidsopties | *"Overweeg: gefaseerde uitvoering, compensatie in zone Y, publiek-private samenwerking"* | LLM + `policy_templates.json` |
| **Visuele verhalen vertellen** | Genereren van narratieven voor besluitvormers | *"Als we zone A herbestemmen, dan..."* (met bronverwijzingen) | LLM + `story_template.md` + `sources.json` |
| **Conflicten uitleggen** | Interpreteren van overlapanalyses | *"Deze 2 zones conflicts omdat: [redenen uit regelgeving]"* | LLM + `conflict_matrix` uit pipeline |

**Workflow:**
```
Stap 1: Ambtenaar vraagt: "Wat als we het industrieterrein aan de Gentse Ring herbestemmen tot woongebied?"
Stap 2: Pipeline → Berekent impact op zones, regelgeving, infrastructurele capaciteit
Stap 3: LLM → Genereert 3 alternatieve scenario's met voor- en nadelen
Stap 4: LLM → Identificeert welke stakeholders betrokken moeten worden
Stap 5: HITL → Ambtenaar selecteert scenario en voegt handmatige aanpassingen toe
Stap 6: Pipeline → Valideert geselecteerd scenario tegen alle regels
Stap 7: LLM → Genereert beleidsnota en presentatie voor college
```

**📌 Waarde:** *Creativiteit, snelheid in verkennen, betere communicatie naar besluitvormers*
**⚠️ Limiet:** *Scenario's zijn **alleen** suggesties; pipeline valideert de haalbaarheid*

---

#### **Use Case 3: Mobiliteitsplanning en verkeersanalyse**

**Deterministische pipeline (kern):**
- Analyseert verkeersdata uit loopfietsers, OV, auto's
- Berekent capaciteitsbehoeften
- Identificeert knelpunten

**LLM toevoeging (ondersteunend):**

| Taak | LLM Rol | Voorbeeld | Technische Implementatie |
|------|---------|-----------|--------------------------|
| **Verkeersincidenten analyseren** | Classificatie van oorzaken | *"Dit fileprobleem komt door: ontoereikende groentijd, slechte wegmarkering, of onvoldoende parkeercapaciteit"* | LLM + `traffic_incident_data` + `infrastructure_data` |
| **Maatregen suggesteren** | Genereren van oplossingsrichtingen | *"Overweeg: dynamische verkeerslichten, fietsstraat, P+R voorziening"* | LLM + `mobility_measures_db` |
| **Impact op omgeving beoordelen** | Voorspellen van neveneffecten | *"Een nieuwe fietsbrug hier zou leiden tot: +15% fietsverkeer, -5% autoverkeer, mogelijke geluidsoverlast voor omwonenden"* | LLM + `environmental_impact_models` |
| **Communicatie naar burgers** | Uitleggen van mobiliteitsplannen | *"Waarom sluiten we straat X? Om de doorstroming in zone Y te verbeteren..."* | LLM + `mobility_plan_data` |
| **Integratie met ruimtelijke plannen** | Koppelen aan omgevingsbeleid | *"Deze mobiliteitsmaatregel beïnvloedt de ruimtelijke ordening in zones A, B, C"* | LLM + `spatial_plan_data` |

**Workflow voor een mobiliteitsstudie:**
```
Input: Verkeersdrukte data + klachten van omwonenden
→ Pipeline: Identificeert knelpunten en capaciteitsissues
→ LLM: Analyseert patronen en suggereert 5 maatregelen
→ Pipeline: Simuleert impact van elke maatregel
→ LLM: Genereert rapport met voor-/nadelen per maatregel
→ HITL: Ambtenaar selecteert maatregelen en voegt context toe
→ LLM: Vertaalt naar begrijpelijke tekst voor burgers
→ Output: Beleidsadvies + communicatieplan
```

**📌 Waarde:** *Snellere analyse, betere maatregelen, transparantie naar burgers*
**⚠️ Limiet:** *Maatregelen worden **altijd** gesimuleerd en gevalideerd door pipeline*

---

#### **Use Case 4: Bodem- en waterbeheer**

**Deterministische pipeline (kern):**
- Analyseert GRB data, overstromingskaarten, grondwaterstanden
- Bepaalt welke activiteiten toegestaan zijn op welke locaties

**LLM toevoeging (ondersteunend):**

| Taak | LLM Rol | Voorbeeld | Technische Implementatie |
|------|---------|-----------|--------------------------|
| **Bodemkwaliteit interpreteren** | Vertaal technische bodemdata | *"Deze grond is geschikt voor: [lijst van toepassingen] met beperkingen: [lijst]"* | LLM + `soil_quality_data` + `land_use_regulations` |
| **Risico's op overstromingen beoordelen** | Analyseer gecombineerde data | *"Perceel X heeft hoog risico door: nabijheid rivier + lage ligging + verouderde afwatering"* | LLM + `flood_risk_layers` + `infrastructure_data` |
| **Compensatiemaatregelen suggesteren** | Genereren van mitigatie-opties | *"Voor bouwen in overstroombaar gebied: verhoog fundering, creëer bufferzone, installeer pompsysteem"* | LLM + `mitigation_measures_db` |
| **Koppeling met klimaatadaptatie** | Integreer met klimaatdoelen | *"Deze locatie draagt bij aan: hittebestendige stad, waterberging, biodiversiteit"* | LLM + `climate_adaptation_goals` |

**📌 Waarde:** *Betere risicobeoordeling, proactieve planning, compliance met milieuwetgeving*

---

#### **Use Case 5: Bouw- en ontwikkelingsprojecten**

**Deterministische pipeline (kern):**
- Checkt of project voldoet aan alle ruimtelijke, bouwtechnische en milieuregels
- Berekent maximaal toelaatbare hoogte, volume, bezetting

**LLM toevoeging (ondersteunend):**

| Taak | LLM Rol | Voorbeeld | Technische Implementatie |
|------|---------|-----------|--------------------------|
| **Projectdocumentatie analyseren** | Extractie van projectparameters | *"Uit de plannen: 25 woningen, 3 etages, 5000m², parkeernorm 1.5/woonunit"* | LLM + `project_document_schema` |
| **Vergunningseisen controleren** | Check tegen alle toepasselijke regels | *"Dit project voldoet niet aan: geluidsnorm, parkeereis, groenpercentage"* | LLM + `permit_requirements` (maar pipeline doet finale check) |
| **Optimalisatie suggesties** | Verbeter voorstellen | *"Vergroot groenpercentage door: dakterrassen, verticale tuinen, compactere indeling"* | LLM + `design_guidelines` |
| **Communicatie met ontwikkelaars** | Feedback in begrijpelijke taal | *"Uw ontwerp overschrijdt de maximaal toelaatbare hoogte met 2m. Pas aan of vraag afwijking aan."* | LLM + `validation_results` |

---

#### **Use Case 6: Burgerparticipatie en communicatie**

**Deterministische pipeline (kern):**
- Verwerkt input van burgers (klachten, suggesties)
- Koppelt aan relevante zones en regelgeving

**LLM toevoeging (primair voor deze use case):**

| Taak | LLM Rol | Voorbeeld | Technische Implementatie |
|------|---------|-----------|--------------------------|
| **Natuurlijke taal vragen beantwoorden** | Directe interactie | Burger: *"Mag ik een zonnepaneel op mijn dak?"* → LLM: *"Ja, mits: [voorwaarden uit regelgeving]"* | LLM + `regulation_qna` + `address_to_zone_mapping` |
| **Klachten categoriseren** | Automatische routing | *"Deze klacht over geluidsoverlast → doorsturen naar Milieudienst"* | LLM + `complaint_categories.json` |
| **Participatie input structureren** | Vertaal vrije tekst naar bruikbare data | Burger: *"Ik wil graag meer groen in mijn buurt"* → LLM: *"Categorie: openbare ruimte, prioriteit: hoog, locatie: [zone X]"* | LLM + `participation_schema.json` |
| **Samenvatten van inspraakrondes** | Analyseer grote hoeveelheden feedback | *"70% van de respondenten wil meer fietsvoorzieningen in zone Y"* | LLM + `public_consultation_data` |
| **Persoonlijke adviezen genereren** | Maatwerk informatie | *"Voor uw perceel in zone A gelden deze regels voor uitbreiding..."* | LLM + `property_data` + `zone_regulations` |

**Workflow voor burgerinteractie:**
```
Burger stelt vraag via chatbot →
LLM begrijpt intentie →
MCP Tool haalt relevante data op (zone, regelgeving) →
LLM genereert antwoord **met bronverwijzingen** →
Burger krijgt transparant antwoord + link naar officiële bron
```

**📌 Waarde:** *24/7 beschikbaarheid, lagere drempel voor burgers, consistentie in antwoorden*
**⚠️ Limiet:** *Altijd met disclaimer: "Dit is een indicatie. Voor officiële informatie, raadpleeg [bron]"*

---

#### **Use Case 7: Monitoring en evaluatie van beleid**

**Deterministische pipeline (kern):**
- Trackt KPI's voor ruimtelijke ontwikkeling
- Vergelijkt actuele situatie met beleidsdoelen

**LLM toevoeging (ondersteunend):**

| Taak | LLM Rol | Voorbeeld | Technische Implementatie |
|------|---------|-----------|--------------------------|
| **Beleidsrapporten genereren** | Automatische samenvatting | *"In Q1 2024: 12 vergunningen goedgekeurd, 3 afgewezen (redenen: [lijst]), gemiddelde doorlooptijd: 28 dagen"* | LLM + `kpi_data` + `policy_goals` |
| **Afwijkingen detecteren** | Identificeer probleemgebieden | *"Doel: 10% meer groen in 2024. Actueel: +3%. Probleem: zone X blijft achter."* | LLM + `progress_tracking_data` |
| **Aanbevelingen voor bijsturing** | Suggesties voor verbetering | *"Om doel te halen: versnel procedures voor zone X, verhoog budget voor zone Y"* | LLM + `policy_instruments_db` |
| **Vergelijking met andere steden** | Benchmarking | *"Gent presteert beter dan Antwerpen op: [metric A], slechter op: [metric B]"* | LLM + `benchmarking_data` |

**📌 Waarde:** *Snellere beleidsevaluatie, proactieve bijsturing, betere rapportage*

> **Samenvatting LLM-toevoegingen:**
> LLM's in PoC Gent **vervangen geen** deterministische pipeline, maar **versterken** deze door:
> - **Snelheid:** Automatiseren van extractie, samenvatting en klassificatie (70-90% tijdsbesparing)
> - **Toegankelijkheid:** Natuurlijke taal interfaces voor ambtenaren en burgers
> - **Creativiteit:** Genereren van scenario's, alternatieven en suggesties
> - **Communicatie:** Vertaal complexe data naar begrijpelijke verhalen
> - **Consistentie:** Zorgen voor uniforme toepassing van regels en procedures
>
> **Kritische voorwaarde:** *Alle LLM-output **moet** verifieerbaar zijn tegen authentieke databronnen en **altijd** een HITL-stap bevatten voor kritische beslissingen.*

---

### 5.3 MCP als governance-laag voor LLM's

**Model Context Protocol (MCP)** zorgt voor:

1. **Gestandaardiseerde toegang** tot databronnen en tools.
2. **Contextuele verrijking** van LLM's met real-time data.
3. **Audit-trail** voor alle LLM-interacties.

#### MCP Architectuur voor PoC Gent

```
┌───────────────────────────────────────────────────────────────────────────────┐
│                           MCP HOST (bv. Vibe Desktop)                          │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                        LLM (Orchestrator)                                 │  │
│  │  ┌─────────────────────────────────────────────────────────────────┐  │  │
│  │  │  "Wat zijn de regels voor een nieuw kantoor in zone Y?"       │  │  │
│  │  └─────────────────────────────────────────────────────────────────┘  │  │
│  │                          ▲                                             │  │
│  │                          │ (MCP Tools)                                │  │
│  └──────────────────────────┼─────────────────────────────────────────────┘  │
│                             │                                             │
│  ┌──────────────────────────▼─────────────────────────────────────────────┐  │
│  │                     MCP SERVER (nldt-poc-mcp)                         │  │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐        │  │
│  │  │  Resources      │  │    Tools        │  │   Skills        │        │  │
│  │  │  - sources.json │  │  - run_opportunity_map│  │  - gent-scenario│        │  │
│  │  │  - evidence-*.json│  │  - propose_scenarios│  │  - gent-lifecycle│        │  │
│  │  │  - normcards.json│  │  - validate_zone│  │                │        │  │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────┘        │  │
│  └─────────────────────────────────────────────────────────────────────────┘  │
│                             │                                             │
└─────────────────────────────┼─────────────────────────────────────────────────┘
                              │
                              ▼
┌───────────────────────────────────────────────────────────────────────────────┐
│                         POC GENT ENGINE                                     │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐              │
│  │  Databronnen    │  │  Pipeline       │  │  Validatie      │              │
│  │  (Authentiek)   │─▶│  (Deterministisch)│─▶│  (Critic V0-V4) │              │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘              │
└───────────────────────────────────────────────────────────────────────────────┘
```


#### 5.3.1 MCP Tool Catalogus voor PoC Gent

Hieronder volgt een **volledige catalogus** van MCP Tools voor de 7 use cases, inclusief JSON Schema's, voorbeelden en integratie met databronnen.

---

**📌 Catalogus Structuur:**
```
┌─────────────────────────────────────────────────────────────────┐
│                    MCP TOOL CATALOGUS                         │
├─────────────────────────────────────────────────────────────────┤
│  📁 CORE TOOLS (Algemeen)                                    │
│  ├─ get_source_data                                          │
│  ├─ list_available_zones                                     │
│  ├─ get_zone_metadata                                        │
│  └─ search_regulations                                       │
│                                                             │
│  📁 USE CASE 1: Vergunningen                               │
│  ├─ extract_permit_data                                      │
│  ├─ check_required_documents                                 │
│  ├─ validate_permit_compliance                               │
│  └─ generate_citizen_explanation                             │
│                                                             │
│  📁 USE CASE 2: Scenario Analyse                            │
│  ├─ get_zone_data                                            │
│  ├─ get_applicable_rules                                     │
│  ├─ propose_scenarios                                       │
│  └─ validate_scenario                                       │
│                                                             │
│  📁 USE CASE 3: Mobiliteit                                  │
│  ├─ analyze_traffic_incident                                │
│  ├─ suggest_mobility_measures                                │
│  └─ assess_environmental_impact                              │
│                                                             │
│  📁 USE CASE 4: Bodem & Water                                │
│  ├─ interpret_soil_quality                                  │
│  ├─ assess_flood_risk                                        │
│  └─ suggest_mitigation_measures                              │
│                                                             │
│  📁 USE CASE 5: Bouwprojecten                               │
│  ├─ extract_project_parameters                              │
│  ├─ check_permit_requirements                                │
│  └─ suggest_design_optimizations                             │
│                                                             │
│  📁 USE CASE 6: Burgerparticipatie                          │
│  ├─ answer_citizen_question                                  │
│  ├─ categorize_complaint                                    │
│  └─ generate_personal_advice                                │
│                                                             │
│  📁 USE CASE 7: Monitoring & Evaluatie                      │
│  ├─ generate_policy_report                                  │
│  ├─ detect_deviations                                        │
│  └─ suggest_course_corrections                              │
└─────────────────────────────────────────────────────────────────┘
```

---

**🔹 CORE TOOLS (Algemeen)**

--- 

##### **`get_source_data`**
**Doel:** Haal raw data op uit een specifieke bron (URBIS, GRB, etc.)

```json
{
  "name": "get_source_data",
  "description": "Retrieve raw data from a registered source by ID. Returns data in native format (GeoJSON, JSON, etc.).",
  "inputSchema": {
    "type": "object",
    "properties": {
      "source_id": {
        "type": "string",
        "description": "ID of the source from sources.json (e.g., 'gent-omgevingsverordening-2024')",
        "enum": ["gent-omgevingsverordening-2024", "urbis-parcels", "grb-soil-data", "flood-risk-maps", "traffic-sensors"]
      },
      "filters": {
        "type": "object",
        "description": "Optional filters (e.g., bounding box, date range)",
        "properties": {
          "bbox": {
            "type": "array",
            "items": {"type": "number"},
            "minItems": 4,
            "maxItems": 4,
            "description": "Bounding box as [minX, minY, maxX, maxY] in EPSG:31370"
          },
          "date_from": {"type": "string", "format": "date-time"},
          "date_to": {"type": "string", "format": "date-time"}
        }
      },
      "format": {
        "type": "string",
        "enum": ["raw", "geojson", "json", "csv"],
        "default": "raw",
        "description": "Output format"
      }
    },
    "required": ["source_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "source_id": {"type": "string"},
      "data": {"type": ["object", "array"]},
      "format": {"type": "string"},
      "metadata": {
        "type": "object",
        "properties": {
          "last_updated": {"type": "string", "format": "date-time"},
          "version": {"type": "string"},
          "provenance": {"type": "string"}
        }
      }
    }
  },
  "examples": [{
    "input": {"source_id": "gent-omgevingsverordening-2024", "format": "json"},
    "output": {
      "source_id": "gent-omgevingsverordening-2024",
      "data": {"articles": [...], "version": "2024-01-01"},
      "metadata": {"last_updated": "2024-11-15T08:00:00Z", "version": "2024-01-01"}
    }
  }]
}
```

**Gerelateerde databronnen:** Alle bronnen in `sources.json`
**Gebruikt in:** Alle use cases

---

##### **`list_available_zones`**
**Doel:** Lijst alle beschikbare zones in Gent met basis metadata

```json
{
  "name": "list_available_zones",
  "description": "List all spatial zones in Gent with basic metadata for filtering.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "zone_type": {
        "type": "string",
        "enum": ["wonen", "werken", "groen", "mobiliteit", "water", "bodem", "agrarisch"],
        "description": "Filter by zone type"
      },
      "status": {
        "type": "string",
        "enum": ["actief", "concept", "verouderd"],
        "description": "Filter by status"
      },
      "limit": {"type": "integer", "default": 50, "maximum": 1000}
    }
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "zones": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "zone_id": {"type": "string"},
            "name": {"type": "string"},
            "type": {"type": "string"},
            "geometry_type": {"type": "string", "enum": ["polygon", "point", "line"]},
            "last_updated": {"type": "string", "format": "date-time"},
            "status": {"type": "string"}
          }
        }
      },
      "total": {"type": "integer"}
    }
  }
}
```

**Gebruikt in:** Use Case 1, 2, 3, 5

---

##### **`get_zone_metadata`**
**Doel:** Haal gedetailleerde metadata op voor een specifieke zone

```json
{
  "name": "get_zone_metadata",
  "description": "Get detailed metadata and relationships for a specific zone.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "zone_id": {"type": "string", "description": "ID of the zone (e.g., 'gent-zone-123')"}
    },
    "required": ["zone_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "zone_id": {"type": "string"},
      "name": {"type": "string"},
      "description": {"type": "string"},
      "type": {"type": "string"},
      "geometry": {"type": "object"},
      "applicable_regulations": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "regulation_id": {"type": "string"},
            "article": {"type": "string"},
            "source": {"type": "string"}
          }
        }
      },
      "related_zones": {"type": "array", "items": {"type": "string"}},
      "statistics": {"type": "object"}
    }
  }
}
```

**Gebruikt in:** Use Case 2, 3, 5

---

##### **`search_regulations`**
**Doel:** Zoek in regelgeving op basis van keyword, zone, of type

```json
{
  "name": "search_regulations",
  "description": "Search regulations by keyword, zone, or regulation type. Supports semantic search.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "query": {"type": "string", "description": "Search query in natural language"},
      "zone_id": {"type": "string", "description": "Filter by zone"},
      "regulation_type": {
        "type": "string",
        "enum": ["exclusion", "inclusion", "conditional", "context"]
      },
      "source_id": {"type": "string", "description": "Filter by specific regulation source"},
      "use_semantic_search": {"type": "boolean", "default": true}
    }
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "results": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "regulation_id": {"type": "string"},
            "article": {"type": "string"},
            "text": {"type": "string"},
            "source": {"type": "string"},
            "applicable_zones": {"type": "array", "items": {"type": "string"}},
            "type": {"type": "string"},
            "relevance_score": {"type": "number", "minimum": 0, "maximum": 1}
          }
        }
      },
      "total": {"type": "integer"}
    }
  }
}
```

**Gebruikt in:** Use Case 1, 2, 4, 5, 6

---

---

**🔹 USE CASE 1: OMGEVINGSVERGUNNINGEN BEOORDELEN**

--- 

##### **`extract_permit_data`**
**Doel:** Extractie van structuurgegevens uit ongestructureerde vergunningsteksten

```json
{
  "name": "extract_permit_data",
  "description": "Extract structured data from unstructured permit documents (PDF, Word, plain text).",
  "inputSchema": {
    "type": "object",
    "properties": {
      "document": {
        "type": "object",
        "properties": {
          "content": {"type": "string", "description": "Text content of the permit document"},
          "format": {"type": "string", "enum": ["text", "pdf", "docx"]},
          "source": {"type": "string", "description": "Original filename or URL"}
        },
        "required": ["content"]
      },
      "extraction_schema": {
        "type": "string",
        "description": "JSON Schema defining what to extract (default: permit_schema.json)",
        "default": "permit_schema_v1"
      }
    },
    "required": ["document"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "extracted_data": {
        "type": "object",
        "properties": {
          "permit_type": {"type": "string", "enum": ["bouw", "sloop", "verbouw", "uitbreiding", "tijdelijke"]},
          "location": {
            "type": "object",
            "properties": {
              "address": {"type": "string"},
              "postal_code": {"type": "string"},
              "municipality": {"type": "string", "default": "Gent"},
              "parcel_id": {"type": "string"},
              "coordinates": {
                "type": "array",
                "items": {"type": "number"},
                "minItems": 2
              }
            }
          },
          "project_details": {
            "type": "object",
            "properties": {
              "description": {"type": "string"},
              "purpose": {"type": "string"},
              "num_units": {"type": "integer"},
              "height_m": {"type": "number"},
              "floors": {"type": "integer"},
              "surface_area_m2": {"type": "number"},
              "volume_m3": {"type": "number"}
            }
          },
          "applicant": {
            "type": "object",
            "properties": {
              "name": {"type": "string"},
              "organization": {"type": "string"},
              "contact": {"type": "string"}
            }
          },
          "documents": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "type": {"type": "string"},
                "required": {"type": "boolean"},
                "present": {"type": "boolean"}
              }
            }
          }
        }
      },
      "confidence_scores": {
        "type": "object",
        "properties": {
          "overall": {"type": "number", "minimum": 0, "maximum": 1},
          "location": {"type": "number", "minimum": 0, "maximum": 1},
          "project_details": {"type": "number", "minimum": 0, "maximum": 1}
        }
      },
      "warnings": {
        "type": "array",
        "items": {"type": "string"}
      }
    }
  },
  "examples": [{
    "input": {
      "document": {
        "content": "Aanvraag tot bouwen van 10 rijwoningen op perceel KAD-2024-00123, gelegen aan de Meir 45, 9000 Gent. Project omvat 3 verdiepingen met een totale vloeroppervlakte van 2500m².",
        "format": "text"
      }
    },
    "output": {
      "extracted_data": {
        "permit_type": "bouw",
        "location": {
          "address": "Meir 45",
          "postal_code": "9000",
          "municipality": "Gent",
          "parcel_id": "KAD-2024-00123"
        },
        "project_details": {
          "num_units": 10,
          "floors": 3,
          "surface_area_m2": 2500,
          "description": "Bouwen van 10 rijwoningen"
        }
      },
      "confidence_scores": {"overall": 0.95, "location": 0.98, "project_details": 0.92}
    }
  }]
}
```

**Input:** Ongestructureerde vergunningstekst (PDF, DOCX, tekst)
**Output:** Gestructureerde data according to JSON Schema
**Gerelateerde databronnen:** `permit_schema.json`, `required_documents.json`
**Gebruikt in:** Use Case 1

---

##### **`check_required_documents`**
**Doel:** Controleer of alle vereiste documenten aanwezig zijn voor een vergunningstype

```json
{
  "name": "check_required_documents",
  "description": "Check if all required documents are present for a given permit type and zone.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "permit_type": {
        "type": "string",
        "enum": ["bouw", "sloop", "verbouw", "uitbreiding", "tijdelijke"]
      },
      "zone_id": {"type": "string", "description": "Zone where the permit applies"},
      "present_documents": {
        "type": "array",
        "items": {"type": "string"},
        "description": "List of documents that are present"
      }
    },
    "required": ["permit_type", "zone_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "required_documents": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "document_type": {"type": "string"},
            "required": {"type": "boolean"},
            "present": {"type": "boolean"},
            "regulation_reference": {"type": "string"}
          }
        }
      },
      "missing_documents": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "document_type": {"type": "string"},
            "required": {"type": "boolean"},
            "regulation_reference": {"type": "string"}
          }
        }
      },
      "completeness_score": {"type": "number", "minimum": 0, "maximum": 1}
    }
  },
  "examples": [{
    "input": {
      "permit_type": "bouw",
      "zone_id": "gent-woonzone-a",
      "present_documents": ["architectural_plans", "structural_calculations"]
    },
    "output": {
      "required_documents": [
        {"document_type": "architectural_plans", "required": true, "present": true, "regulation_reference": "Art. 5.1"},
        {"document_type": "structural_calculations", "required": true, "present": true, "regulation_reference": "Art. 5.2"},
        {"document_type": "environmental_impact_assessment", "required": true, "present": false, "regulation_reference": "Art. 5.3"},
        {"document_type": "noise_report", "required": true, "present": false, "regulation_reference": "Art. 5.17"},
        {"document_type": "energy_performance_certificate", "required": true, "present": false, "regulation_reference": "Art. 5.5"}
      ],
      "missing_documents": [
        {"document_type": "environmental_impact_assessment", "required": true, "regulation_reference": "Art. 5.3"},
        {"document_type": "noise_report", "required": true, "regulation_reference": "Art. 5.17"},
        {"document_type": "energy_performance_certificate", "required": true, "regulation_reference": "Art. 5.5"}
      ],
      "completeness_score": 0.4
    }
  }]
}
```

**Gerelateerde databronnen:** `required_documents.json` (per zone en vergunningstype)
**Gebruikt in:** Use Case 1

---

##### **`validate_permit_compliance`**
**Doel:** Valideer of een vergunning voldoet aan alle toepasselijke regels

```json
{
  "name": "validate_permit_compliance",
  "description": "Validate if a permit complies with all applicable regulations for its zone and type.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "permit_data": {
        "type": "object",
        "description": "Extracted permit data from extract_permit_data",
        "properties": {
          "permit_type": {"type": "string"},
          "location": {"type": "object"},
          "project_details": {"type": "object"}
        }
      },
      "zone_id": {"type": "string"},
      "strict_mode": {
        "type": "boolean",
        "default": true,
        "description": "If true, fails on any violation. If false, returns warnings for minor issues."
      }
    },
    "required": ["permit_data", "zone_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "compliant": {"type": "boolean"},
      "violations": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "regulation_id": {"type": "string"},
            "article": {"type": "string"},
            "description": {"type": "string"},
            "severity": {"type": "string", "enum": ["critical", "major", "minor"]},
            "actual_value": {"type": ["string", "number"]},
            "required_value": {"type": ["string", "number"]}
          }
        }
      },
      "warnings": {
        "type": "array",
        "items": {"type": "string"}
      },
      "compliance_score": {"type": "number", "minimum": 0, "maximum": 1}
    }
  }
}
```

**Gerelateerde databronnen:** `gent-omgevingsverordening-2024`, `zone_constraints.json`
**Gebruikt in:** Use Case 1, 5

---

##### **`generate_citizen_explanation`**
**Doel:** Genereer een begrijpelijke uitleg voor burgers over vergunningsbeslissingen

```json
{
  "name": "generate_citizen_explanation",
  "description": "Generate a citizen-friendly explanation of permit decisions with references to regulations.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "decision": {
        "type": "object",
        "properties": {
          "approved": {"type": "boolean"},
          "violations": {"type": "array"},
          "warnings": {"type": "array"}
        }
      },
      "permit_data": {"type": "object"},
      "zone_id": {"type": "string"},
      "language": {
        "type": "string",
        "enum": ["nl", "fr", "en"],
        "default": "nl"
      },
      "explanation_type": {
        "type": "string",
        "enum": ["full", "summary", "rejection_reasons"],
        "default": "full"
      }
    },
    "required": ["decision", "permit_data", "zone_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "explanation": {"type": "string"},
      "references": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "regulation": {"type": "string"},
            "article": {"type": "string"},
            "url": {"type": "string"}
          }
        }
      },
      "next_steps": {
        "type": "array",
        "items": {"type": "string"}
      }
    }
  },
  "examples": [{
    "input": {
      "decision": {
        "approved": false,
        "violations": [
          {"regulation_id": "art5.23", "article": "5.23", "description": "Perceel ligt in overstroombaar gebied"}
        ]
      },
      "permit_data": {"location": {"parcel_id": "KAD-2024-00123"}},
      "zone_id": "gent-overstromingszone-b",
      "language": "nl"
    },
    "output": {
      "explanation": "Uw aanvraag voor perceel KAD-2024-00123 is afgehakt omdat dit perceel gelegen is in een overstroombaar gebied. Volgens Artikel 5.23 van de Omgevingsverordening Stad Gent 2024 is bouwen in overstroombare zones niet toegestaan zonder speciale toestemming.",
      "references": [
        {"regulation": "Omgevingsverordening Stad Gent 2024", "article": "5.23", "url": "https://overheid.vlaanderen.be/..."}
      ],
      "next_steps": [
        "U kunt een afwijkingsverzoek indienen met een watertoets.",
        "Raadpleeg de dienst Ruimtelijke Ordening voor meer informatie."
      ]
    }
  }]
}
```

**Gerelateerde databronnen:** `citizen_explanation_template.md`
**Gebruikt in:** Use Case 1, 6

---

---

**🔹 USE CASE 2: RUIMTELIJKE SCENARIO-ANALYSE**

--- 

##### **`get_zone_data`**
**Doel:** Haal alle gegevens op voor een specifieke zone (geometrie, regels, statistieken)

```json
{
  "name": "get_zone_data",
  "description": "Retrieve all data for a specific zone including geometry, applicable rules, and statistics.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "zone_id": {"type": "string", "description": "ID of the zone"},
      "include_geometry": {"type": "boolean", "default": true},
      "include_regulations": {"type": "boolean", "default": true},
      "include_statistics": {"type": "boolean", "default": true},
      "include_related_zones": {"type": "boolean", "default": false}
    },
    "required": ["zone_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "zone_id": {"type": "string"},
      "name": {"type": "string"},
      "type": {"type": "string"},
      "geometry": {
        "type": "object",
        "properties": {
          "type": {"type": "string", "enum": ["Polygon", "MultiPolygon"]},
          "coordinates": {"type": "array"}
        }
      },
      "area_ha": {"type": "number"},
      "applicable_regulations": {
        "type": "array",
        "items": {"type": "object"}
      },
      "statistics": {
        "type": "object",
        "properties": {
          "current_land_use": {"type": "object"},
          "population_density": {"type": "number"},
          "green_index": {"type": "number"}
        }
      }
    }
  }
}
```

**Gerelateerde databronnen:** `sources.json`, `zone_statistics.json`
**Gebruikt in:** Use Case 2, 3

---

##### **`get_applicable_rules`**
**Doel:** Haal alle toepasselijke regels op voor een zone en use case

```json
{
  "name": "get_applicable_rules",
  "description": "Get all rules that apply to a specific zone and use case combination.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "zone_id": {"type": "string"},
      "use_case": {
        "type": "string",
        "enum": ["wonen", "werken", "groen", "mobiliteit", "water", "bodem"]
      },
      "rule_type": {
        "type": "array",
        "items": {"type": "string", "enum": ["inclusion", "exclusion", "conditional"]}
      }
    },
    "required": ["zone_id", "use_case"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "rules": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "rule_id": {"type": "string"},
            "article": {"type": "string"},
            "description": {"type": "string"},
            "type": {"type": "string", "enum": ["inclusion", "exclusion", "conditional"]},
            "source": {"type": "string"},
            "parameters": {"type": "object"},
            "geometric_constraint": {"type": "object"}
          }
        }
      },
      "conflicts": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "rule_id_1": {"type": "string"},
            "rule_id_2": {"type": "string"},
            "conflict_type": {"type": "string"}
          }
        }
      }
    }
  }
}
```

**Gerelateerde databronnen:** `gent-omgevingsverordening-2024`
**Gebruikt in:** Use Case 2, 3, 5

---

##### **`propose_scenarios`**
**Doel:** Genereer beleidsscenario's voor een zone en use case

```json
{
  "name": "propose_scenarios",
  "description": "Generate policy scenarios for a given zone and use case. Returns multiple alternatives with impact analysis.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "zone_id": {"type": "string", "description": "ID of the zone"},
      "use_case": {
        "type": "string",
        "enum": ["wonen", "werken", "groen", "mobiliteit"]
      },
      "current_state": {
        "type": "object",
        "description": "Current state of the zone (from get_zone_data)",
        "properties": {
          "land_use": {"type": "string"},
          "density": {"type": "number"}
        }
      },
      "max_scenarios": {"type": "integer", "default": 3, "minimum": 1, "maximum": 5},
      "focus_areas": {
        "type": "array",
        "items": {"type": "string", "enum": ["sustainability", "density", "affordability", "infrastructure"]}
      }
    },
    "required": ["zone_id", "use_case"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "scenarios": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "scenario_id": {"type": "string"},
            "name": {"type": "string"},
            "description": {"type": "string"},
            "changes": {
              "type": "object",
              "properties": {
                "land_use_change": {"type": "string"},
                "density_change": {"type": "number"},
                "area_ha": {"type": "number"}
              }
            },
            "impact_analysis": {
              "type": "object",
              "properties": {
                "green_index_delta": {"type": "number"},
                "housing_capacity_delta": {"type": "number"},
                "traffic_impact": {"type": "string"},
                "conflicts": {"type": "array"}
              }
            },
            "feasibility_score": {"type": "number", "minimum": 0, "maximum": 1},
            "stakeholders": {"type": "array", "items": {"type": "string"}}
          }
        }
      },
      "recommendation": {"type": "string"}
    }
  },
  "examples": [{
    "input": {
      "zone_id": "gent-industrieterrein-ring",
      "use_case": "wonen",
      "max_scenarios": 3
    },
    "output": {
      "scenarios": [
        {
          "scenario_id": "scen-2024-001",
          "name": "Herbestemming tot compact woongebied",
          "description": "Herbestem 50% van het industrieterrein tot hoogwaardig woongebied met gemengd gebruik",
          "changes": {
            "land_use_change": "industry_to_residential",
            "density_change": 0.4,
            "area_ha": 15
          },
          "impact_analysis": {
            "green_index_delta": +0.15,
            "housing_capacity_delta": +500,
            "traffic_impact": "moderate_increase",
            "conflicts": ["existing_industry_contracts"]
          },
          "feasibility_score": 0.85,
          "stakeholders": ["Stad Gent", "Vlaamse Overheid", "Lokale ondernemers"]
        }
      ],
      "recommendation": "scen-2024-001"
    }
  }]
}
```

**Gerelateerde databronnen:** `zone_statistics.json`, `policy_templates.json`
**Gebruikt in:** Use Case 2

---

##### **`validate_scenario`**
**Doel:** Valideer of een scenario haalbaar is tegen alle regels

```json
{
  "name": "validate_scenario",
  "description": "Validate if a proposed scenario is feasible against all applicable regulations and constraints.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "scenario": {
        "type": "object",
        "description": "Scenario to validate (from propose_scenarios)",
        "properties": {
          "scenario_id": {"type": "string"},
          "changes": {"type": "object"}
        }
      },
      "zone_id": {"type": "string"},
      "strict_validation": {"type": "boolean", "default": true}
    },
    "required": ["scenario", "zone_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "valid": {"type": "boolean"},
      "violations": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "rule_id": {"type": "string"},
            "article": {"type": "string"},
            "description": {"type": "string"},
            "severity": {"type": "string", "enum": ["blocking", "warning"]}
          }
        }
      },
      "conflicts": {
        "type": "array",
        "items": {"type": "object"}
      },
      "validation_score": {"type": "number", "minimum": 0, "maximum": 1}
    }
  }
}
```

**Gerelateerde databronnen:** Alle regelgevingsbronnen
**Gebruikt in:** Use Case 2

---

---

**🔹 USE CASE 3: MOBILITEITSPLANNING**

--- 

##### **`analyze_traffic_incident`**
**Doel:** Analyseer verkeersincidenten en identificeer oorzaken

```json
{
  "name": "analyze_traffic_incident",
  "description": "Analyze traffic incident data to identify root causes and patterns.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "incident_id": {"type": "string"},
      "location": {
        "type": "object",
        "properties": {
          "coordinates": {"type": "array", "items": {"type": "number"}},
          "road_id": {"type": "string"}
        }
      },
      "time_range": {
        "type": "object",
        "properties": {
          "start": {"type": "string", "format": "date-time"},
          "end": {"type": "string", "format": "date-time"}
        }
      },
      "data_sources": {
        "type": "array",
        "items": {"type": "string", "enum": ["sensors", "reports", "camera"]}
      }
    },
    "required": ["incident_id", "location"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "incident": {"type": "object"},
      "root_causes": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "cause": {"type": "string", "enum": ["traffic_light_timing", "road_capacity", "accident", "construction", "weather", "special_event"]},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "evidence": {"type": "array", "items": {"type": "string"}}
          }
        }
      },
      "affected_areas": {"type": "array"},
      "recommended_actions": {"type": "array", "items": {"type": "string"}}
    }
  }
}
```

**Gerelateerde databronnen:** `traffic_incident_data`, `traffic_sensor_data`
**Gebruikt in:** Use Case 3

---

##### **`suggest_mobility_measures`**
**Doel:** Suggereer mobiliteitsmaatregelen voor een specifiek probleem

```json
{
  "name": "suggest_mobility_measures",
  "description": "Suggest mobility improvement measures based on traffic analysis and zone data.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "problem_area": {
        "type": "object",
        "properties": {
          "zone_id": {"type": "string"},
          "coordinates": {"type": "array", "items": {"type": "number"}}
        }
      },
      "problem_type": {
        "type": "string",
        "enum": ["congestion", "safety", "accessibility", "pollution", "noise"]
      },
      "budget_range": {
        "type": "string",
        "enum": ["low", "medium", "high", "unlimited"]
      },
      "target_groups": {
        "type": "array",
        "items": {"type": "string", "enum": ["cars", "bikes", "pedestrians", "public_transport"]}
      }
    },
    "required": ["problem_area", "problem_type"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "measures": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "measure_id": {"type": "string"},
            "name": {"type": "string"},
            "description": {"type": "string"},
            "type": {"type": "string", "enum": ["infrastructure", "policy", "technology", "behavioral"]},
            "estimated_cost": {"type": "number"},
            "implementation_time": {"type": "string"},
            "expected_impact": {
              "type": "object",
              "properties": {
                "congestion_reduction": {"type": "number"},
                "safety_improvement": {"type": "number"},
                "emission_reduction": {"type": "number"}
              }
            },
            "feasibility": {"type": "number", "minimum": 0, "maximum": 1}
          }
        }
      },
      "recommendation": {"type": "string"}
    }
  }
}
```

**Gerelateerde databronnen:** `mobility_measures_db.json`
**Gebruikt in:** Use Case 3

---

##### **`assess_environmental_impact`**
**Doel:** Beoordeel milieueffecten van mobiliteitsmaatregelen

```json
{
  "name": "assess_environmental_impact",
  "description": "Assess environmental impact of proposed mobility measures.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "measure_ids": {
        "type": "array",
        "items": {"type": "string"},
        "description": "List of measure IDs from suggest_mobility_measures"
      },
      "zone_id": {"type": "string"},
      "time_horizon": {"type": "integer", "default": 5, "description": "Years to project impact"}
    },
    "required": ["measure_ids", "zone_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "impact_assessment": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "measure_id": {"type": "string"},
            "air_quality": {
              "type": "object",
              "properties": {
                "no2_reduction_pct": {"type": "number"},
                "pm10_reduction_pct": {"type": "number"}
              }
            },
            "noise_reduction_db": {"type": "number"},
            "co2_reduction_tonnes": {"type": "number"},
            "green_space_impact": {"type": "number"},
            "negative_impacts": {"type": "array", "items": {"type": "string"}}
          }
        }
      },
      "overall_impact_score": {"type": "number", "minimum": -1, "maximum": 1}
    }
  }
}
```

**Gerelateerde databronnen:** `environmental_impact_models.json`
**Gebruikt in:** Use Case 3, 4

---

---

**🔹 USE CASE 4: BODEM & WATERBEHEER**

--- 

##### **`interpret_soil_quality`**
**Doel:** Interpreteer bodemkwaliteitsdata voor specifieke toepassingen

```json
{
  "name": "interpret_soil_quality",
  "description": "Interpret soil quality data and determine suitability for various land uses.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "parcel_id": {"type": "string"},
      "soil_data": {
        "type": "object",
        "properties": {
          "soil_type": {"type": "string"},
          "contamination_level": {"type": "string", "enum": ["none", "low", "medium", "high"]},
          "bearing_capacity_kpa": {"type": "number"},
          "drainage_class": {"type": "string", "enum": ["excellent", "good", "moderate", "poor"]},
          "organic_matter_pct": {"type": "number"}
        }
      }
    },
    "required": ["parcel_id", "soil_data"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "suitability": {
        "type": "object",
        "properties": {
          "residential": {
            "type": "object",
            "properties": {
              "suitable": {"type": "boolean"},
              "score": {"type": "number", "minimum": 0, "maximum": 10},
              "requirements": {"type": "array", "items": {"type": "string"}}
            }
          },
          "commercial": {"type": "object"},
          "industrial": {"type": "object"},
          "agricultural": {"type": "object"},
          "green_space": {"type": "object"}
        }
      },
      "constraints": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "constraint_type": {"type": "string"},
            "description": {"type": "string"},
            "mitigation_possible": {"type": "boolean"}
          }
        }
      },
      "recommendations": {"type": "array", "items": {"type": "string"}}
    }
  }
}
```

**Gerelateerde databronnen:** `grb-soil-data`, `land_use_regulations.json`
**Gebruikt in:** Use Case 4, 5

---

##### **`assess_flood_risk`**
**Doel:** Beoordeel overstromingsrisico voor een perceel of zone

```json
{
  "name": "assess_flood_risk",
  "description": "Assess flood risk for a specific parcel or zone based on multiple risk factors.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "parcel_id": {"type": "string"},
      "zone_id": {"type": "string"},
      "include_climate_projections": {"type": "boolean", "default": true},
      "time_horizon": {"type": "integer", "default": 30, "description": "Years for climate projection"}
    },
    "required": ["parcel_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "risk_assessment": {
        "type": "object",
        "properties": {
          "overall_risk_level": {"type": "string", "enum": ["very_low", "low", "medium", "high", "very_high"]},
          "risk_score": {"type": "number", "minimum": 0, "maximum": 100},
          "factors": {
            "type": "object",
            "properties": {
              "proximity_to_river_m": {"type": "number"},
              "elevation_m": {"type": "number"},
              "soil_drainage": {"type": "string"},
              "urban_density": {"type": "string"},
              "historical_floods": {"type": "integer"}
            }
          },
          "climate_projection": {
            "type": "object",
            "properties": {
              "risk_increase_pct": {"type": "number"},
              "confidence": {"type": "string", "enum": ["low", "medium", "high"]}
            }
          }
        }
      },
      "recommendations": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "measure": {"type": "string"},
            "priority": {"type": "string", "enum": ["low", "medium", "high"]},
            "estimated_cost": {"type": "string"}
          }
        }
      },
      "insurance_requirements": {"type": "array", "items": {"type": "string"}}
    }
  }
}
```

**Gerelateerde databronnen:** `flood_risk_maps`, `climate_projections.json`
**Gebruikt in:** Use Case 4

---

##### **`suggest_mitigation_measures`**
**Doel:** Suggereer mitigatiemaatregelen voor bodem- en waterrisico's

```json
{
  "name": "suggest_mitigation_measures",
  "description": "Suggest mitigation measures for soil and water-related risks.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "risk_assessment": {
        "type": "object",
        "description": "Risk assessment from assess_flood_risk or similar"
      },
      "parcel_id": {"type": "string"},
      "budget": {"type": "number", "description": "Available budget in EUR"},
      "constraints": {
        "type": "array",
        "items": {"type": "string"},
        "description": "Any existing constraints (e.g., heritage protection)"
      }
    },
    "required": ["risk_assessment", "parcel_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "measures": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "measure_id": {"type": "string"},
            "name": {"type": "string"},
            "description": {"type": "string"},
            "type": {"type": "string", "enum": ["structural", "non_structural", "nature_based"]},
            "risk_reduction_pct": {"type": "number"},
            "cost_eur": {"type": "number"},
            "implementation_time_months": {"type": "integer"},
            "maintenance_required": {"type": "boolean"}
          }
        }
      },
      "recommended_combination": {
        "type": "array",
        "items": {"type": "string"}
      },
      "total_cost": {"type": "number"},
      "residual_risk": {"type": "string", "enum": ["very_low", "low", "medium", "high", "very_high"]}
    }
  }
}
```

**Gerelateerde databronnen:** `mitigation_measures_db.json`
**Gebruikt in:** Use Case 4

---

---

**🔹 USE CASE 5: BOUW- EN ONTWIKKELINGSPROJECTEN**

--- 

##### **`extract_project_parameters`**
**Doel:** Extractie van projectparameters uit bouwplannen

```json
{
  "name": "extract_project_parameters",
  "description": "Extract key parameters from construction plans and project documentation.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "documents": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "content": {"type": "string"},
            "type": {"type": "string", "enum": ["architectural_plans", "structural_plans", "specification", "budget"]}
          }
        },
        "description": "Array of project documents"
      },
      "extraction_schema": {"type": "string", "default": "construction_schema_v2"}
    },
    "required": ["documents"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "project": {
        "type": "object",
        "properties": {
          "name": {"type": "string"},
          "type": {"type": "string", "enum": ["new_construction", "renovation", "extension", "demolition"]},
          "scale": {"type": "string", "enum": ["small", "medium", "large"]},
          "building_parameters": {
            "type": "object",
            "properties": {
              "num_buildings": {"type": "integer"},
              "num_units": {"type": "integer"},
              "floors": {"type": "integer"},
              "height_m": {"type": "number"},
              "gross_floor_area_m2": {"type": "number"},
              "net_floor_area_m2": {"type": "number"},
              "volume_m3": {"type": "number"},
              "building_depth_m": {"type": "number"}
            }
          },
          "site_parameters": {
            "type": "object",
            "properties": {
              "site_area_m2": {"type": "number"},
              "building_coverage_pct": {"type": "number"},
              "green_space_pct": {"type": "number"},
              "permeable_surface_pct": {"type": "number"}
            }
          },
          "materials": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "material": {"type": "string"},
                "sustainability_score": {"type": "number", "minimum": 0, "maximum": 10}
              }
            }
          }
        }
      },
      "compliance_checklist": {
        "type": "object",
        "properties": {
          "checked": {"type": "array", "items": {"type": "string"}},
          "pending": {"type": "array", "items": {"type": "string"}}
        }
      }
    }
  }
}
```

**Gerelateerde databronnen:** `construction_schema.json`
**Gebruikt in:** Use Case 5

---

##### **`check_permit_requirements`**
**Doel:** Controleer of een project voldoet aan alle vergunningseisen

```json
{
  "name": "check_permit_requirements",
  "description": "Check if a construction project meets all permit requirements for its zone and type.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "project_parameters": {
        "type": "object",
        "description": "Extracted project parameters from extract_project_parameters"
      },
      "zone_id": {"type": "string"},
      "project_type": {"type": "string", "enum": ["new_construction", "renovation", "extension"]}
    },
    "required": ["project_parameters", "zone_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "requirements": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "requirement_id": {"type": "string"},
            "category": {"type": "string", "enum": ["height", "density", "setback", "parking", "green_space", "energy"]},
            "description": {"type": "string"},
            "regulation_reference": {"type": "string"},
            "required_value": {"type": ["string", "number"]},
            "actual_value": {"type": ["string", "number"]},
            "compliant": {"type": "boolean"},
            "deviation_pct": {"type": "number"}
          }
        }
      },
      "compliance_summary": {
        "type": "object",
        "properties": {
          "total_requirements": {"type": "integer"},
          "compliant_count": {"type": "integer"},
          "non_compliant_count": {"type": "integer"},
          "compliance_score": {"type": "number", "minimum": 0, "maximum": 100}
        }
      },
      "recommendations": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "requirement_id": {"type": "string"},
            "suggestion": {"type": "string"},
            "impact": {"type": "string"}
          }
        }
      }
    }
  }
}
```

**Gerelateerde databronnen:** `zone_constraints.json`, `permit_requirements.json`
**Gebruikt in:** Use Case 5

---

##### **`suggest_design_optimizations`**
**Doel:** Suggereer ontwerpoptimalisaties om aan regels te voldoen

```json
{
  "name": "suggest_design_optimizations",
  "description": "Suggest design optimizations to meet regulatory requirements or improve sustainability.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "project_parameters": {"type": "object"},
      "non_compliant_requirements": {
        "type": "array",
        "items": {"type": "object"}
      },
      "optimization_goals": {
        "type": "array",
        "items": {"type": "string", "enum": ["compliance", "sustainability", "cost_reduction", "aesthetics"]}
      }
    },
    "required": ["project_parameters"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "optimizations": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "optimization_id": {"type": "string"},
            "target_requirement": {"type": "string"},
            "description": {"type": "string"},
            "changes": {
              "type": "object",
              "properties": {
                "parameter": {"type": "string"},
                "current_value": {"type": ["string", "number"]},
                "proposed_value": {"type": ["string", "number"]}
              }
            },
            "impact": {
              "type": "object",
              "properties": {
                "compliance_improvement": {"type": "boolean"},
                "cost_impact": {"type": "string", "enum": ["reduce", "increase", "neutral"]},
                "sustainability_improvement": {"type": "boolean"}
              }
            },
            "feasibility": {"type": "number", "minimum": 0, "maximum": 1}
          }
        }
      }
    }
  }
}
```

**Gerelateerde databronnen:** `design_guidelines.json`
**Gebruikt in:** Use Case 5

---

---

**🔹 USE CASE 6: BURGERPARTICIPATIE**

--- 

##### **`answer_citizen_question`**
**Doel:** Beantwoord burgervragen over ruimtelijke planning en regelgeving

```json
{
  "name": "answer_citizen_question",
  "description": "Answer citizen questions about spatial planning, permits, and regulations in natural language.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "question": {"type": "string", "description": "Question in natural language"},
      "context": {
        "type": "object",
        "properties": {
          "address": {"type": "string"},
          "parcel_id": {"type": "string"},
          "zone_id": {"type": "string"}
        }
      },
      "language": {"type": "string", "enum": ["nl", "fr", "en"], "default": "nl"},
      "include_references": {"type": "boolean", "default": true}
    },
    "required": ["question"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "answer": {"type": "string"},
      "confidence": {"type": "number", "minimum": 0, "maximum": 1},
      "references": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "source": {"type": "string"},
            "article": {"type": "string"},
            "url": {"type": "string"},
            "relevance": {"type": "number", "minimum": 0, "maximum": 1}
          }
        }
      },
      "related_information": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "title": {"type": "string"},
            "description": {"type": "string"},
            "url": {"type": "string"}
          }
        }
      },
      "follow_up_questions": {
        "type": "array",
        "items": {"type": "string"}
      },
      "disclaimer": {"type": "string"}
    }
  },
  "examples": [{
    "input": {
      "question": "Mag ik zonnepanelen plaatsen op mijn dak?",
      "context": {"address": "Meir 45, 9000 Gent"},
      "language": "nl",
      "include_references": true
    },
    "output": {
      "answer": "Ja, u mag zonnepanelen plaatsen op uw dak in Gent. Voor woningen in woonzones is dit meestal toegestaan zonder vergunning, mits: (1) de panelen liggen parallel aan het dakvlak, (2) ze steken niet uit boven de dakrand, en (3) ze bedekken niet meer dan 10m². Voor grotere installaties of in beschermde stadsgezichten kan een omgevingsvergunning vereist zijn.",
      "confidence": 0.95,
      "references": [
        {
          "source": "Omgevingsverordening Stad Gent 2024",
          "article": "12.15",
          "url": "https://overheid.vlaanderen.be/...",
          "relevance": 0.98
        }
      ],
      "related_information": [
        {
          "title": "Subsidies voor zonnepanelen",
          "description": "Informatie over Vlaamse en federale subsidies voor zonne-energie",
          "url": "https://energiesparen.be/zonnepanelen"
        }
      ],
      "follow_up_questions": [
        "Hoe vraag ik een omgevingsvergunning aan?",
        "Welke subsidies zijn beschikbaar?"
      ],
      "disclaimer": "Dit antwoord is gebaseerd op de huidige regelgeving. Voor een officiële beoordeling dient u contact op te nemen met de dienst Ruimtelijke Ordening van Stad Gent."
    }
  }]
}
```

**Gerelateerde databronnen:** `regulation_qna.json`, `address_to_zone_mapping.json`
**Gebruikt in:** Use Case 6

---

##### **`categorize_complaint`**
**Doel:** Categoriseer en routeer burgersklachten

```json
{
  "name": "categorize_complaint",
  "description": "Categorize and route citizen complaints to the appropriate department.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "complaint": {
        "type": "object",
        "properties": {
          "text": {"type": "string", "description": "Complaint description in natural language"},
          "location": {
            "type": "object",
            "properties": {
              "address": {"type": "string"},
              "coordinates": {"type": "array", "items": {"type": "number"}}
            }
          },
          "complainant": {
            "type": "object",
            "properties": {
              "name": {"type": "string"},
              "contact": {"type": "string"}
            }
          }
        }
      },
      "language": {"type": "string", "enum": ["nl", "fr", "en"], "default": "nl"}
    },
    "required": ["complaint"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "category": {
        "type": "object",
        "properties": {
          "main_category": {"type": "string", "enum": ["traffic", "noise", "environment", "construction", "parking", "public_space", "other"]},
          "sub_category": {"type": "string"},
          "confidence": {"type": "number", "minimum": 0, "maximum": 1}
        }
      },
      "priority": {"type": "string", "enum": ["low", "medium", "high", "urgent"]},
      "assigned_department": {
        "type": "object",
        "properties": {
          "department": {"type": "string"},
          "team": {"type": "string"},
          "contact": {"type": "string"}
        }
      },
      "related_regulations": {
        "type": "array",
        "items": {"type": "string"}
      },
      "suggested_actions": {
        "type": "array",
        "items": {"type": "string"}
      }
    }
  },
  "examples": [{
    "input": {
      "complaint": {
        "text": "Er staat al weken een bouwdumpster op het trottoir voor mijn huis aan de Meir. Dit blokkeert de doorgang voor voetgangers.",
        "location": {"address": "Meir 45, 9000 Gent"}
      },
      "language": "nl"
    },
    "output": {
      "category": {
        "main_category": "public_space",
        "sub_category": "obstruction",
        "confidence": 0.99
      },
      "priority": "high",
      "assigned_department": {
        "department": "Stadsontwikkeling",
        "team": "Openbare Ruimte",
        "contact": "openbareruimte@gent.be"
      },
      "related_regulations": ["Gemeentelijk reglement op de openbare weg"],
      "suggested_actions": [
        "Direct contact opnemen met aannemer voor verwijdering",
        "Boete opleggen bij niet-naleving",
        "Controle op vergunning"
      ]
    }
  }]
}
```

**Gerelateerde databronnen:** `complaint_categories.json`, `department_routing.json`
**Gebruikt in:** Use Case 6

---

##### **`generate_personal_advice`**
**Doel:** Genereer gepersonaliseerd advies voor burgers

```json
{
  "name": "generate_personal_advice",
  "description": "Generate personalized advice for citizens based on their property and context.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "property_id": {"type": "string"},
      "zone_id": {"type": "string"},
      "user_context": {
        "type": "object",
        "properties": {
          "intent": {"type": "string", "enum": ["build", "extend", "renovate", "sell", "rent"]},
          "budget": {"type": "number"},
          "timeline": {"type": "string"}
        }
      },
      "language": {"type": "string", "enum": ["nl", "fr", "en"], "default": "nl"}
    },
    "required": ["property_id", "zone_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "advice": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "topic": {"type": "string"},
            "advice_text": {"type": "string"},
            "regulation_reference": {"type": "string"},
            "action_required": {"type": "boolean"}
          }
        }
      },
      "checklist": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "item": {"type": "string"},
            "completed": {"type": "boolean"},
            "priority": {"type": "string", "enum": ["high", "medium", "low"]}
          }
        }
      },
      "resources": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "name": {"type": "string"},
            "description": {"type": "string"},
            "url": {"type": "string"}
          }
        }
      },
      "next_steps": {
        "type": "array",
        "items": {"type": "string"}
      }
    }
  }
}
```

**Gerelateerde databronnen:** `property_data.json`, `zone_regulations.json`
**Gebruikt in:** Use Case 6

---

---

**🔹 USE CASE 7: MONITORING & EVALUATIE**

--- 

##### **`generate_policy_report`**
**Doel:** Genereer beleidsrapporten voor monitoring en evaluatie

```json
{
  "name": "generate_policy_report",
  "description": "Generate comprehensive policy reports based on KPIs and progress data.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "report_type": {
        "type": "string",
        "enum": ["quarterly", "annual", "ad_hoc", "evaluation"]
      },
      "policy_goal_id": {"type": "string", "description": "ID of the policy goal to report on"},
      "time_period": {
        "type": "object",
        "properties": {
          "start": {"type": "string", "format": "date"},
          "end": {"type": "string", "format": "date"}
        }
      },
      "kpi_ids": {
        "type": "array",
        "items": {"type": "string"},
        "description": "Specific KPIs to include"
      },
      "comparison_period": {
        "type": "object",
        "properties": {
          "start": {"type": "string", "format": "date"},
          "end": {"type": "string", "format": "date"}
        },
        "description": "Period to compare against"
      }
    },
    "required": ["report_type", "time_period"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "report": {
        "type": "object",
        "properties": {
          "metadata": {
            "type": "object",
            "properties": {
              "report_id": {"type": "string"},
              "title": {"type": "string"},
              "generated_at": {"type": "string", "format": "date-time"},
              "period": {"type": "object"}
            }
          },
          "executive_summary": {"type": "string"},
          "kpi_analysis": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "kpi_id": {"type": "string"},
                "name": {"type": "string"},
                "current_value": {"type": ["number", "string"]},
                "target_value": {"type": ["number", "string"]},
                "achievement_pct": {"type": "number"},
                "trend": {"type": "string", "enum": ["improving", "stable", "declining"]},
                "analysis": {"type": "string"}
              }
            }
          },
          "progress_toward_goals": {
            "type": "object",
            "properties": {
              "overall_score": {"type": "number", "minimum": 0, "maximum": 100},
              "goals": {
                "type": "array",
                "items": {"type": "object"}
              }
            }
          },
          "recommendations": {
            "type": "array",
            "items": {"type": "string"}
          }
        }
      },
      "visualizations": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "chart_type": {"type": "string"},
            "title": {"type": "string"},
            "data": {"type": "object"}
          }
        }
      }
    }
  }
}
```

**Gerelateerde databronnen:** `kpi_data.json`, `policy_goals.json`
**Gebruikt in:** Use Case 7

---

##### **`detect_deviations`**
**Doel:** Detecteer afwijkingen van beleidsdoelen

```json
{
  "name": "detect_deviations",
  "description": "Detect deviations from policy goals and targets.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "policy_goal_id": {"type": "string"},
      "current_data": {
        "type": "object",
        "description": "Current KPI values"
      },
      "threshold": {
        "type": "number",
        "default": 0.1,
        "description": "Deviation threshold (0-1)"
      },
      "time_period": {
        "type": "object",
        "properties": {
          "start": {"type": "string", "format": "date"},
          "end": {"type": "string", "format": "date"}
        }
      }
    },
    "required": ["policy_goal_id", "current_data"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "deviations": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "kpi_id": {"type": "string"},
            "expected_value": {"type": ["number", "string"]},
            "actual_value": {"type": ["number", "string"]},
            "deviation_pct": {"type": "number"},
            "severity": {"type": "string", "enum": ["low", "medium", "high"]},
            "trend": {"type": "string", "enum": ["improving", "stable", "worsening"]},
            "root_cause": {"type": "string"}
          }
        }
      },
      "summary": {
        "type": "object",
        "properties": {
          "total_deviations": {"type": "integer"},
          "critical_deviations": {"type": "integer"},
          "deviation_score": {"type": "number", "minimum": 0, "maximum": 100}
        }
      }
    }
  }
}
```

**Gerelateerde databronnen:** `kpi_data.json`, `policy_goals.json`
**Gebruikt in:** Use Case 7

---

##### **`suggest_course_corrections`**
**Doel:** Suggereer correctieve maatregelen voor afwijkingen

```json
{
  "name": "suggest_course_corrections",
  "description": "Suggest corrective actions to address policy deviations.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "deviations": {
        "type": "array",
        "items": {"type": "object"},
        "description": "Deviations from detect_deviations"
      },
      "policy_goal_id": {"type": "string"},
      "budget_constraints": {
        "type": "object",
        "properties": {
          "max_budget": {"type": "number"},
          "available_budget": {"type": "number"}
        }
      },
      "time_constraints": {
        "type": "object",
        "properties": {
          "deadline": {"type": "string", "format": "date"},
          "max_duration_months": {"type": "integer"}
        }
      }
    },
    "required": ["deviations", "policy_goal_id"]
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "corrections": {
        "type": "array",
        "items": {
          "type": "object",
          "properties": {
            "correction_id": {"type": "string"},
            "target_deviation": {"type": "string"},
            "description": {"type": "string"},
            "actions": {
              "type": "array",
              "items": {
                "type": "object",
                "properties": {
                  "action": {"type": "string"},
                  "responsible_party": {"type": "string"},
                  "timeline": {"type": "string"},
                  "estimated_cost": {"type": "number"}
                }
              }
            },
            "expected_outcome": {
              "type": "object",
              "properties": {
                "kpi_improvement": {"type": "number"},
                "achievement_probability": {"type": "number", "minimum": 0, "maximum": 1}
              }
            },
            "priority": {"type": "string", "enum": ["high", "medium", "low"]}
          }
        }
      },
      "implementation_plan": {
        "type": "object",
        "properties": {
          "phases": {
            "type": "array",
            "items": {
              "type": "object",
              "properties": {
                "phase": {"type": "integer"},
                "actions": {"type": "array"},
                "duration": {"type": "string"},
                "budget": {"type": "number"}
              }
            }
          },
          "total_budget": {"type": "number"},
          "total_duration": {"type": "string"}
        }
      }
    }
  }
}
```

**Gerelateerde databronnen:** `policy_instruments_db.json`
**Gebruikt in:** Use Case 7

---


#### 5.3.2 MCP Server Implementatie

**Stap 1: Registreer tools in `poc_server.py`**

```python
# services/mcp_servers/poc_server.py

from mcp.server import Server
from mcp.server.models import Tool

POC_GENT_TOOLS = [
    # Core Tools
    Tool(
        name="get_source_data",
        description="Retrieve raw data from a registered source",
        inputSchema=GET_SOURCE_DATA_SCHEMA,
        outputSchema=GET_SOURCE_DATA_OUTPUT_SCHEMA
    ),
    Tool(
        name="list_available_zones",
        description="List all spatial zones in Gent",
        inputSchema=LIST_ZONES_SCHEMA,
        outputSchema=LIST_ZONES_OUTPUT_SCHEMA
    ),
    # ... andere tools
    
    # Use Case 1: Vergunningen
    Tool(
        name="extract_permit_data",
        description="Extract structured data from permit documents",
        inputSchema=EXTRACT_PERMIT_SCHEMA,
        outputSchema=EXTRACT_PERMIT_OUTPUT_SCHEMA
    ),
    # ... etc
]

server = Server(
    name="nldt-poc-gent-mcp",
    version="1.0.0",
    tools=POC_GENT_TOOLS,
    resources=[
        # Resources voor skills
    ]
)
```

**Stap 2: Implementatie van tool handlers**

```python
# services/mcp_servers/poc_handlers.py

async def handle_get_source_data(source_id: str, filters: dict = None, format: str = "raw") -> dict:
    """Handler voor get_source_data tool"""
    # 1. Valideer input
    if source_id not in SOURCES_REGISTRY:
        raise ValueError(f"Source {source_id} not found")
    
    # 2. Haal data op uit cache of live bron
    source = SOURCES_REGISTRY[source_id]
    data = fetch_source_data(source, filters)
    
    # 3. Converteer naar gevraagde format
    if format != "raw":
        data = convert_data(data, format)
    
    # 4. Voeg provenance metadata toe
    return {
        "source_id": source_id,
        "data": data,
        "format": format,
        "metadata": {
            "last_updated": source.last_checked,
            "version": source.version,
            "provenance": source.provenance
        }
    }

async def handle_extract_permit_data(document: dict, extraction_schema: str = "permit_schema_v1") -> dict:
    """Handler voor extract_permit_data tool"""
    # 1. Laad het extractie schema
    schema = load_schema(extraction_schema)
    
    # 2. Gebruik LLM voor extractie (met validity checks)
    extracted = await llm_extract(document["content"], schema)
    
    # 3. Valideer tegen schema
    validation = validate_against_schema(extracted, schema)
    
    # 4. Voeg confidence scores toe
    confidence = calculate_confidence(extracted, document)
    
    return {
        "extracted_data": extracted,
        "confidence_scores": confidence,
        "warnings": validation.get("warnings", [])
    }
```

**Stap 3: Integreer met LDT Toolbox**

```python
# Verbinding met bestaande pipeline
from poc.pipeline.norm_analyst import NormAnalyst
from poc.pipeline.geo_analyst import GeoAnalyst

class MCPBridge:
    """Brug tussen MCP Tools en LDT Toolbox pipeline"""
    
    def __init__(self):
        self.norm_analyst = NormAnalyst()
        self.geo_analyst = GeoAnalyst()
    
    async def validate_scenario(self, scenario: dict, zone_id: str) -> dict:
        """Gebruik de deterministische pipeline voor validatie"""
        # 1. Haal zone data op
        zone_data = self.geo_analyst.get_zone(zone_id)
        
        # 2. Haal toepasselijke regels op
        rules = self.norm_analyst.get_applicable_rules(zone_id, scenario["use_case"])
        
        # 3. Valideer scenario tegen regels
        violations = self.norm_analyst.validate_against_rules(scenario["changes"], rules)
        
        return {
            "valid": len(violations) == 0,
            "violations": violations,
            "validation_score": self._calculate_score(violations)
        }
```


#### 5.3.3 Voorbeeld Workflow met MCP Tools

**Use Case: Omgevingsvergunning beoordelen**

```python
# Voorbeeld workflow in Python

async def assess_permitapplication(permit_document: str, address: str):
    # Stap 1: Extractie met LLM
    extraction = await mcp.call_tool(
        "extract_permit_data",
        {"document": {"content": permit_document, "format": "text"}}
    )
    
    # Stap 2: Bepaal zone
    zone = await mcp.call_tool(
        "get_zone_by_address",
        {"address": address}
    )
    
    # Stap 3: Check vereiste documenten
    documents = await mcp.call_tool(
        "check_required_documents",
        {
            "permit_type": extraction["extracted_data"]["permit_type"],
            "zone_id": zone["zone_id"],
            "present_documents": [...]
        }
    )
    
    # Stap 4: Valideer compliance (deterministische pipeline)
    compliance = await mcp.call_tool(
        "validate_permit_compliance",
        {
            "permit_data": extraction["extracted_data"],
            "zone_id": zone["zone_id"]
        }
    )
    
    # Stap 5: Genereer burgeruitleg
    explanation = await mcp.call_tool(
        "generate_citizen_explanation",
        {
            "decision": compliance,
            "permit_data": extraction["extracted_data"],
            "zone_id": zone["zone_id"],
            "language": "nl"
        }
    )
    
    return {
        "extraction": extraction,
        "zone": zone,
        "documents": documents,
        "compliance": compliance,
        "explanation": explanation
    }
```

**Equivalente MCP Tool aanroep in een LLM context:**

```json
{
  "tool_call_id": "call_1",
  "name": "extract_permit_data",
  "arguments": {
    "document": {
      "content": "Aanvraag tot bouwen van 10 rijwoningen...",
      "format": "text"
    }
  }
}
```


---


#### 5.3.4 Best Practices voor MCP Tool Ontwikkeling

1. **Idempotentie:** Tools moeten idempotent zijn (herhaalde aanroep met dezelfde input geeft dezelfde output)
2. **Validatie:** Alle inputs worden gevalideerd tegen het schema
3. **Error Handling:** Duidelijke foutmeldingen met HTTP status codes
4. **Logging:** Alle tool calls worden gelogd voor audit-trails
5. **Rate Limiting:** Beperk frequentie voor zware operaties
6. **Caching:** Cache resultaten waar mogelijk (met TTL)
7. **Pagination:** Ondersteun paginatie voor grote datasets
8. **Metadata:** Voeg altijd provenance metadata toe

**Voorbeeld Error Response:**
```json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "zone_id 'gent-zone-999' not found in registry",
    "details": {
      "parameter": "zone_id",
      "valid_values": ["gent-zone-001", "gent-zone-002", ...]
    },
    "suggestions": ["Use list_available_zones to see all zones"]
  }
}
```

### 5.4 Skills voor PoC Gent

Skills zijn **playbooks** die uitleggen **hoe** en **wanneer** MCP Tools te gebruiken.

| Skill | Doel | MCP Tools | Risiconiveau |
|-------|------|-----------|--------------|
| **`gent-lifecycle`** | End-to-end workflow voor PoC Gent | `discover_sources`, `run_pipeline`, `validate` | **High** (HITL vereist) |
| **`gent-scenario`** | Genereren en valideren van scenario's | `propose_scenarios`, `run_scenario_sweep` | **High** |
| **`gent-compliance`** | Checken of plannen voldoen aan regelgeving | `get_applicable_rules`, `validate_compliance` | **Medium** |
| **`gent-explainer`** | Uitleggen van beslissingen aan burgers | `generate_report`, `summarize_rules` | **Low** |

**Voorbeeld Skill (`gent-scenario/SKILL.md`):**

```markdown
---
name: gent-scenario
description: "Leidt gebruikers door het genereren en valideren van ruimtelijke scenario's voor Stad Gent."
version: 1.0
---

## Wanneer te gebruiken?
- Je wilt **wat-if analyses** uitvoeren voor ruimtelijke planning.
- Je hebt een **specifieke zone** in Gent en wilt weten welke regels gelden.
- Je wilt **alternatieve bestemmingen** verkennen.

## Stappenplan
1. **Zone selecteren**: Gebruik `tools.list_zones` om beschikbare zones op te vragen.
2. **Regels ophalen**: Gebruik `tools.get_applicable_rules` met de zone-ID.
3. **Scenario's genereren**: Gebruik `tools.propose_scenarios` met de zone en use case.
4. **Validatie**: Gebruik `tools.validate_scenario` om consistentie te checken.
5. **HITL**: Laat een mens de scenario's beoordelen.

## Belangrijk!
- **Altijd** de output verifiëren tegen de authentieke databronnen.
- **Nooit** juridische beslissingen baseren op ongevalideerde LLM-output.
```

---

## 6. Governance en risicobeheer

### 6.1 Rollen en verantwoordelijkheden

| Rol | Verantwoordelijkheid | Toegang |
|-----|----------------------|---------|
| **Data Owner** | Verantwoordelijk voor kwaliteit en versheid van databronnen | Schrijftoegang tot databron registry |
| **Pipeline Engineer** | Onderhoudt de deterministische pipeline | Lees/toegang tot bronnen + pipeline |
| **LLM Orchestrator** | Beheert LLM-integraties (prompts, fine-tuning) | Alleen via MCP Tools |
| **HITL Validator** | Valideert kritische beslissingen | Toegang tot validatie-dashboard |
| **Bestuurder** | Neemt finale beslissingen | Alleen leesrechten + goedkeuringsworkflow |

### 6.2 Risicomatrix

| Risico | Waarschijnlijkheid | Impact | Mitigatie |
|--------|-------------------|--------|-----------|
| **Foutieve databron** | Laag | **Hoog** | Automatische V0-V3 gates + HITL |
| **LLM hallucinatie** | Middel | **Hoog** | Altijd bronverificatie + HITL |
| **Datalek** | Laag | **Hoog** | Encryptie, toegangcontrole, audit logs |
| **Vendor lock-in** | Middel | Middel | Open-source LLM's + lokale hosting |
| **Performance issues** | Middel | Laag | Caching, load balancing |

### 6.3 Compliance en juridische kaders

| Kader | Toepassing | Verplichtingen |
|-------|------------|----------------|
| **AVG/GDPR** | Persoonsgegevens in databronnen | Anonimisering, toestemming, recht op vergetelheid |
| **Omgevingswet** | Ruimtelijke planning | Juridische citeerbaarheid van regels |
| **Open Data Richtlijn** | Publieke databronnen | Open formaten, hergebruik |
| **AI Act (EU)** | LLM-toepassingen | Transparantie, risicoclassificatie, menselijk toezicht |

> **Belangrijk:**
> *PoC Gent valt onder **hoog-risico AI** volgens de EU AI Act (bij besluitvorming over ruimtelijke ordening). Dit betekent:*
> 
> - **Verplichte menselijke controle** (HITL) voor alle LLM-beslissingen.
> - **Transparantie** over hoe beslissingen zijn genomen.
> - **Documentatie** van alle databronnen en algoritmes.

---

## 7. Implementatieplan

### 7.1 Fase 1: Databronconnectie (Maand 1-3)

| Taak | Verantwoordelijke | Deadline | Status |
|------|-------------------|----------|--------|
| Inventarisatie alle relevante databronnen voor Gent | Data Owner | Week 4 | ⬜ |
| Opzetten databron registry (gebaseerd op LDT Toolbox) | Pipeline Engineer | Week 8 | ⬜ |
| Implementeren V0-V3 validatie gates | Pipeline Engineer | Week 10 | ⬜ |
| Provenance tracking (PROV-O) integreren | Pipeline Engineer | Week 12 | ⬜ |

### 7.2 Fase 2: Deterministische Pipeline (Maand 4-6)

| Taak | Verantwoordelijke | Deadline | Status |
|------|-------------------|----------|--------|
| Bouwen Norm Analyst (cite-or-abstain) | Pipeline Engineer | Week 16 | ⬜ |
| Bouwen Geo Analyst (ArcGIS/OGC API integratie) | Pipeline Engineer | Week 18 | ⬜ |
| Bouwen Zone Engine (inclusion/exclusion) | Pipeline Engineer | Week 20 | ⬜ |
| Integreren met Gent-specifieke databronnen | Data Owner + Pipeline Engineer | Week 24 | ⬜ |

### 7.3 Fase 3: LLM Integratie (Maand 7-9)

| Taak | Verantwoordelijke | Deadline | Status |
|------|-------------------|----------|--------|
| MCP Server opzetten (`nldt-poc-mcp`) | LLM Orchestrator | Week 28 | ⬜ |
| MCP Tools implementeren (`get_zone_data`, `propose_scenarios`) | LLM Orchestrator | Week 30 | ⬜ |
| Skills ontwikkelen (`gent-scenario`, `gent-lifecycle`) | LLM Orchestrator | Week 32 | ⬜ |
| HITL workflow integreren | Bestuurder + LLM Orchestrator | Week 36 | ⬜ |

### 7.4 Fase 4: Pilots en Validatie (Maand 10-12)

| Taak | Verantwoordelijke | Deadline | Status |
|------|-------------------|----------|--------|
| Pilot 1: Omgevingsvergunning beoordelen | Alle teams | Week 40 | ⬜ |
| Pilot 2: Scenario-analyse voor nieuwbouwproject | Alle teams | Week 44 | ⬜ |
| Validatie tegen juridische kaders | Juridisch Team | Week 48 | ⬜ |
| Rapportage en lessen geleerd | Bestuurder | Week 52 | ⬜ |

---

## 8. Conclusie en aanbevelingen

### 8.1 Samenvatting van inzichten

1. **Databronconnectie is de kern** – Zonder betrouwbare, authentieke databronnen zijn LLM's onbruikbaar voor bestuurlijke toepassingen.
2. **LLM's zijn een hulpmiddel, geen oplossing** – Ze mogen alleen worden ingezet waar ze **verifieerbare meerwaarde** leveren boven deterministische processen.
3. **MCP biedt de governance** – MCP zorgt voor gestandaardiseerde toegang, contextuele verrijking en audit-trails voor LLM's.
4. **HITL is niet-onderhandelbaar** – Voor alle kritische beslissingen is menselijke validatie vereist.

### 8.2 Aanbevelingen voor PoC Gent

| Aanbeveling | Prioriteit | Actie |
|-------------|------------|-------|
| **Investeer eerst in databronconnectie** | **Hoog** | Zorg voor een complete, up-to-date databron registry voordat LLM's worden ingezet. |
| **Gebruik deterministische pipelines voor kernfunctionaliteit** | **Hoog** | Zone-bepaling, regel-toepassing en validatie moeten **altijd** deterministisch zijn. |
| **Limiteer LLM's tot ondersteunende taken** | **Middel** | Alleen inzetten voor samenvatten, zoeken, scenario-generatie en uitleg. |
| **Implementeer MCP als governance-laag** | **Hoog** | Zorgt voor transparantie, audit-trails en gestandaardiseerde toegang. |
| **Zorg voor HITL in alle kritische workflows** | **Hoog** | Menselijke validatie is verplicht voor juridische en ruimtelijke beslissingen. |
| **Documentatie en transparantie** | **Middel** | Alle beslissingen moeten herleidbaar en verifieerbaar zijn. |
| **Pilot met lage risico's eerst** | **Middel** | Begin met niet-kritische toepassingen (bv. uitleg aan burgers) voordat je overgaat op besluitvorming. |

### 8.3 Succescriteria voor PoC Gent

| Criterium | Meetbaar? | Doel |
|-----------|-----------|------|
| **95% van de databronnen is up-to-date** | Ja (automatische checks) | < 24u vertraging |
| **100% van de beslissingen is herleidbaar** | Ja (PROV-O logs) | Vollledige audit-trail |
| **Geen LLM-output zonder bronverificatie** | Ja (MCP logs) | 100% compliance |
| **HITL validatie voor alle kritische beslissingen** | Ja (workflow logs) | 100% dekking |
| **Gebruikerstevredenheid > 8/10** | Ja (enquêtes) | NPS score |
| **Kosten LLM's < 10% van totale PoC budget** | Ja (financiële rapportage) | Efficiëntie |

---

## 9. Bijlagen

### Bijlage A: Voorbeeld databron registry voor Gent

*(Zie [`poc/data/sources.json`](poc/data/sources.json) in LDT Toolbox voor template)*

### Bijlage B: MCP Tool specificaties

*(Zie [`nldt/20-poc-mcp-skills.md`](nldt/20-poc-mcp-skills.md) voor gedetailleerde MCP integratie)*

### Bijlage C: Risicoanalyse en mitigatiestrategieën

*(Uitgebreide versie op aanvraag)*

### Bijlage D: Referentie-implementatie in LDT Toolbox

De LDT Toolbox bevat al een **vollledige implementatie** van de hier beschreven principes:

- Deterministische pipeline: [`poc/run.py`](poc/run.py)
- Databron registry: [`poc/data/sources.json`](poc/data/sources.json)
- MCP Server: [`services/mcp_servers/poc_server.py`](services/mcp_servers/poc_server.py)
- Skills: [`nldt/skills/poc/`](nldt/skills/poc/)

> **Tip:** *Gebruik de LDT Toolbox als basis voor PoC Gent en pas deze aan voor lokale behoeften.*

---

## 10. Volgende stappen

1. **Akkoord gaan met deze notitie** – Bespreken in bestuurlijk overleg.
2. **Databronnen inventariseren** – Start met Fase 1 (Maand 1-3).
3. **Pilot-team samenstellen** – Data Owner, Pipeline Engineer, LLM Orchestrator, HITL Validator.
4. **MCP Server opzetten** – Gebaseerd op `nldt-poc-mcp`.
5. **Eerste deterministische pipeline bouwen** – Begin met een eenvoudige use case (bv. zone-bepaling).

---

*Dit document is opgesteld in opdracht van het bestuurlijk forum PoC Gent en kan worden bijgesteld op basis van feedback.*
