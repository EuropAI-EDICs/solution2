# Wendbare wetsuitvoering: van drie losse vertalingen naar één gebonden artefact

| | |
|---|---|
| **Voor wie** | Bestuur en directie van gemeenten, provincies en waterschappen; GI-beraad / programmaraden |
| **Datum** | 19 november 2026 · concept voor bespreking |
| **Aanleiding** | Position paper *Rules as Executed* (Hotting & Schuth, 2026) en de eigen PoC-resultaten Eindhoven & Utrecht |
| **Kernstukken** | [Bestuurlijke notitie DSO–RegelRecht](POC_DSO_REGELRECHT_BESTUURLIJKE_NOTITIE.md) · [Mapping DSO → RegelRecht](MAPPING_DSO_NAAR_REGELRECHT.md) · [Integratieanalyse RegelRecht](POC_REGELRECHT_INTEGRATION.md) · [Upstream-RFC's](RFC_REGELRECHT_UPSTREAM.md) |

---

## De kern in één alinea

Wetgeving leeft vandaag in drie gescheiden vormen: de gepubliceerde wettekst, de toepasbare regel in het loket en de regel zoals het zaaksysteem van het bevoegd gezag die uitvoert. Drie vertalingen van hetzelfde, met de hand onderhouden, zonder gedeelde bron — niets garandeert dat de burger dezelfde regel tegenkomt als de ambtenaar toetst. Het position paper *Rules as Executed* concludeert dat geen enkele bestaande aanpak — ook de toepasbare regels van de Omgevingswet niet — dit oplost. De oplossingsrichting is niet nog een systeem, maar **binding**: één machine-leesbare specificatie, door het bevoegd gezag geadopteerd als gepubliceerde interpretatie, gebonden aan wat er daadwerkelijk uitvoert. De Omgevingswet-PoC's hebben de eerste, beslissende stap daarvan al gedemonstreerd op echte instrumenten: een deterministische toets met zichtbare onthouding waar regels nog niet rekenbaar zijn. Dit document legt de richting vast en stelt zeven bestuurlijke keuzes voor.

## Het probleem: drie vertalingen, geen binding

- **De wettekst** wordt gepubliceerd en geconsolideerd (STOP/LVBB, BWB/CVDR) — formeel en machine-leesbaar.
- **De toepasbare regel** wordt per activiteit handmatig opgesteld als vragenboom in het loket (STTR/RTR) — vrijwillig, per bevoegd gezag.
- **De regel in het zaaksysteem** wordt door leveranciers en uitvoerende organisaties opnieuw geïmplementeerd.

De Omgevingswet is hierbij hét bewijs én het schoolvoorbeeld: het stelsel heeft machinale, versiebeheerde publicatie op schaal mogelijk gemaakt (tien jaar werk), en negen op de tien gemeenten stelde vrijwillig toepasbare regels op (volgens het position paper). Toch blijven de drie vormen ongebonden: er is geen enkele garantie dat de vragenboom in het loket, de code in het zaaksysteem en de gepubliceerde tekst tot hetzelfde oordeel leiden.

**Bestuurlijk risico.** Uitleg die niet herleidbaar is naar één bron maakt besluiten kwetsbaar bij bezwaar en beroep; elke beleidswijziging moet driemaal doorgevoerd worden; en lokale verschillen blijven onzichtbaar in plaats van toetsbaar.

## De richting: één pijplijn in vijf lagen

Het position paper beschrijft een totaalaanpak die het drie-vormen-probleem vermijdt:

1. **Constitutionele principelaag — de opdracht.** Regels zoals uitgevoerd moeten onafhankelijk verifieerbaar zijn: de rechter kan de zaak reconstrueren, het parlement kan de wet zien functioneren, de burger kan narekenen wat hem is aangedaan. Alle keuzes in de lagen daaronder toetsen aan dat principe.
2. **Interpretatielaag — regelbeheer** (de richting van regels.overheid.nl). De machine-leesbare specificatie is *een interpretatie van de wet, niet de wet zelf*; bij conflict prevaleert de tekst en is correctie een juridische taak. De specificatie is isomorf aan de artikelstructuur — één bepaling, één regel — zodat artikel voor artikel te controleren is. Geen vertaalslagen via bedrijfsprocessen of systeemontwerpen.
3. **Executie- en publicatielaag — RegelRecht** (Nederlandse Digitale Dienst). Een bewust beperkt declaratief formaat (kleine operatieset, gegarandeerde terminatie) dat door gedeelde engines wordt uitgevoerd, met publicatie gebonden aan uitvoering: elk besluit registreert welke versie op welke inputs draaide; afwijken van de berekende uitkomst blijft mogelijk, maar wordt vastgelegd met grond en bevoegdheid (zoals de evenredigheidsafwijking van art. 4:84 Awb).
4. **Raadplegingslaag — georganiseerde lezers.** Publicatie zonder lezers verandert niets. Rechterlijke toets die de specificatie kan draaien, parlementaire ondersteuning die amendementen kan doorrekenen (analoog aan de Franse LexImpact), een Algoritmeregister dat inschrijvingen aan de specificatie koppelt, en burgers die hun eigen geval kunnen nalopen.
5. **Juridische en institutionele werkbalk.** Welke rechtsfiguur krijgt de specificatie (uitgebreide beleidsregel of nieuw instrument), hoe werkt het vertrouwensbeginsel bij correctie, wie is eigenaar van dwarsdoorsnede-wetgeving (voorstel: het verantwoordelijke departement publiceert de canonieke specificatie, uitvoerders attesten, lokale discretie wordt zichtbaar als gepubliceerde variant) — en waar stopt formalisering: de ongeschreven marge blijft bestaan, publicatie herstelt niet alles.

De kernboodschap van het papier: de echte uitdaging is niet meer de techniek, maar **eigendom, lezersschap en juridische inbedding** — de instituties, niet de YAML.

## Voor bestaande wetgeving: retrofit in zes stappen

Voor nieuwe wetgeving begint wendbaar wetgeven bij het ontwerp. Voor bestaande wetgeving — en de Omgevingswet is grotendeels geldend recht — is de aanpak retrofit, in zes stappen:

1. **Vertrek vanuit de gepubliceerde bron, niet vanuit de systemen.** De geconsolideerde instrumenten zijn al machinaal leesbaar in het DSO-register; dat is het vertrekpunt — niet de legacy-vergunningssoftware.
2. **Vertaal op schaal, maar laat modellen alleen vertalen.** Vertaling bepaling-voor-bepaling met terugwaartse controle (elk element herleidbaar naar een zin in de tekst), test-scenario's uit de MvT, een fidelity-audit en een drift-check op versie/datum. Wat niet past — open normen, discretiebepalingen zoals "in redelijkheid" — wordt als onvertaalbaar geannoteerd, nooit ingevuld. De output is een **draft**; er bindt nog niets.
3. **Laat het bevoegd gezag adopteren.** De draft wordt pas operationeel als het bevoegd gezag hem reviewt en aanneemt als zijn **gepubliceerde interpretatie**. Lokale discretie wordt dan zichtbaar als gepubliceerde **variant** op die interpretatie — medebewind blijft bestaan, maar wordt toonbaar en bestrijdbaar.
4. **Bind de drie lagen aan één artefact.** De toepasbare regel in het loket wordt gegenereerd uit de spec in plaats van handmatig parallel getekend; zaaksystemen verbruiken dezelfde spec; elk besluit registreert (attestatie) welke versie op welke inputs draaide.
5. **Gebruik de formalisering als diagnostiek op het bestaande corpus.** Zodra instrumenten gecodeerd zijn, worden volledigheids- en consistentieproblemen machinaal zichtbaar: uiteenlopende invulling van hetzelfde begrip tussen regelingen, onbereikbare regeltakken, volgordegevoeligheid tussen jaargangen. Bevindingen zijn een verbeteragenda voor de tekst — geen uitvoering.
6. **Migreer gefaseerd, op de installed base bouwend.** Begin met de meest-gebruikte activiteiten en algemene regels, niet met de uitzonderingsbepalingen; draai spec en toepasbare regel parallel tot de conformiteits-testen groen zijn. De handgetekende bomen van gemeenten die al toepasbare regels hebben zijn daarbij waardevol: jaren uitvoeringspraktijk als tegenspraak-materiaal vóór adoptie, en hun afwijkingen zijn de metrics van lokale interpretatie.

## Wat de Omgevingswet-PoC's al hebben bewezen

De aanpak is geen blauwdruk maar demonstratie, op twee echte instrumenten — omgevingsplan Eindhoven en omgevingsverordening Utrecht:

- **Keten werkt end-to-end**: DSO-annotatie (plekinfo) → deterministische toets → scorecard met uitlegbare reken-trace. Op de bevroren locaties: 457/457 formalized artikelen getoetst op het fixture-voorstel (Eindhoven) en 7/7 (Utrecht); kantelpunten per artikel machinaal zichtbaar in een variant-sweep.
- **Eerlijke dekking**: op het Eindhovense punt is 56% van de DSO-hit rekenbaar (heel instrument: 567/1.074); Utrecht-Domplein 6,5% (60/427). Waar regels nog niet rekenbaar zijn, staat **onthouding** — nooit een verzonnen ja/nee.
- **Driedeling als doctrine**: AI verkent; de rekenlaag toetst; de mens beslist. Geen autonome goedkeuring, geen AI die rechtsgevolgen verbindt.
- **Registratie-onafhankelijke geo-validatie**: GIO-kruisvalidatie 34/34 (Eindhoven) en 8/8 (Utrecht).
- **Corpus-bijdrage klaar**: beide instrumenten geëxporteerd in het RegelRecht-formaat — de eerste lokale bestanden voor het landelijke corpus, met vier upstream-RFC's klaar (CVDR-identificatie, lokale referenties, geo-feittype, harvester voor lokale regelgeving).
- **Alles herhaalbaar offline** (cache + sha256-provenance) — precies de discipline die binding en attestatie later afdwingbaar maakt.

## Wat we bestuurlijk vragen

1. **Ken de driedeling annotatie / toets / verkenning toe** als uitgangspunt voor AI-inzet rond regeluitvoering.
2. **Accepteer onthouding als volwaardig resultaat** — zichtbaar niet-rekenbaar boven verzonnen zekerheid.
3. **Leg het adoptiebeginsel vast**: een formalisering is een draft totdat het bevoegd gezag hem aanneemt als gepubliceerde interpretatie van het instrument; lokale discretie wordt dan een gepubliceerde variant.
4. **Leg het bindingsprincipe vast**: zodra de toets in echte besluitvorming meeweegt, wordt per besluit geattesteerd welke spec-versie op welke inputs draaide; afwijken kan, uitsluitend met vastgelegde grond en bevoegdheid (art. 4:84 Awb).
5. **Geef mandaat voor de uitbreiding**: meer bestuurlijk herkenbare use-cases en meer instrumenten, plus corpus-diagnostiek (uiteenlopende definities, onbereikbare takken, volgordegevoeligheid).
6. **Regel productie-DSO-toegang** voor vergelijking met wat burgers en ambtenaren in het loket zien.
7. **Blijf bijdragen aan RegelRecht** (Nederlandse Digitale Dienst) en onderhoud de aansluiting met het landelijke regelbeheer-traject (regels.overheid.nl): lokale instrumenten in het landelijke corpus vergroten hergebruik en maken uniformiteit toetsbaar.

## Wat dit bewust níet is

- **Geen vervanging van het Omgevingsloket of van het bevoegd gezag.** Bekendmaking, verzoeken en samenwerking blijven bij het DSO; de toets komt er als rekenlaag naast.
- **Geen AI die beslist.** AI verkent en vertaalt in drafts; de rekenlaag toetst deterministisch; het bevoegd gezag adopteert en beslist.
- **Geen big bang.** Gefaseerd per instrument en per activiteit, parallel draaien tot conformiteit bewezen is; het loket blijft gedurende de hele migratie werken.

## Risico's en beheersing

| Risico | Beheersing |
|---|---|
| Schijnzekerheid (rekenbaar *lijkt*, maar is het niet) | onthouding als volwaardig resultaat; dekkingspercentages per locatie in elk rapport |
| Specificatie drijft weg van de tekst (stille drift) | binding: tekstmutatie markeert de specificatie verouderd tot her-formalisering; periodieke her-export als vangnet |
| Besluit steunt op ongedocumenteerde rekenstap | attestatie per besluit: versie + inputs + afwijkingsgrond |
| Lokale discretie verdwijnt in een landelijke spec | adoptiebeginsel: discretie als gepubliceerde variant, zichtbaar en bestrijdbaar |
| Open normen worden door modellen ingevuld | cite-or-abstain: niet-formaliseerbaar = annotatie, nooit invulling |

## Verwijzingen

- Position paper: *Rules as Executed* (Hotting & Schuth, 2026)
- DSO-architectuur: [iplo.nl architectuurdocumenten](https://iplo.nl/digitaal-stelsel/documenten/architectuurdocumenten/)
- RegelRecht: [docs](https://docs.regelrecht.rijks.app) · [GitHub (Nederlandse Digitale Dienst)](https://github.com/NederlandseDigitaleDienst/regelrecht) · [corpus](https://github.com/NederlandseDigitaleDienst/regelrecht-corpus)
- Eigen kernstukken: zie kopregel — bestuurlijke notitie, mapping, integratieanalyse en upstream-RFC's
