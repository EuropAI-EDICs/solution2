<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";

/**
 * PresentatieDeck — exacte kopie van het origineel: tien dia's met de
 * originele teksten, navigatiebalk met stippen, teller en pijlknoppen,
 * toetsenbordbediening (pijlen, spatie, Home/End, Esc), URL-state
 * (?presentatie=dia.stap) en focus-teruggave bij sluiten. Dia 6 ("Hoe de
 * fout ontstaat") heeft vier stappen met een interactieve kaartschets en
 * per regeling tegeltjes die per stap van staat wisselen.
 */

interface ArtikelRij {
  nr: string;
  titel: string;
  rol: string;
  via?: string;
  mist?: string;
  sleutel?: boolean;
}
interface Regeling {
  naam: string;
  grond: string;
  breed?: boolean;
  artikelen: ArtikelRij[];
}

const DIAS: { titel: string; stappen?: number }[] = [
  { titel: "Titel" },
  { titel: "Waarom" },
  { titel: "Van plek naar oordeel" },
  { titel: "Wat de tests lieten zien" },
  { titel: "Waar het misgaat" },
  { titel: "Hoe de fout ontstaat", stappen: 4 },
  { titel: "Wat het gemiste artikel doet" },
  { titel: "RFC-057: de plek in de engine" },
  { titel: "De activiteit" },
  { titel: "Elke overheid eigen activiteiten" },
];

const BUNDEL = [
  { naam: "Bouwen", wie: "bouwactiviteit ruimtelijk" },
  { naam: "Technisch bouwen", wie: "bouwactiviteit technisch" },
  { naam: "Wonen", wie: "woonactiviteit, gebruik" },
  { naam: "Woningen toevoegen", wie: "geluid, bodem, parkeren" },
  { naam: "Funderen", wie: "werken, bodem" },
  { naam: "Bouwput bemalen", wie: "grondwater, lozen" },
  { naam: "Aansluiten op riool", wie: "aansluitactiviteit" },
  { naam: "Uitrit maken", wie: "uitritactiviteit" },
];

const REGEUNGEN: Regeling[] = [
  {
    naam: "Omgevingsplan (bruidschat)", grond: "hele gemeente",
    artikelen: [
      { nr: "22.1", titel: "Voorrang bruidschat", rol: "hulp" },
      { nr: "22.26", titel: "Vergunningplicht bouwen", rol: "toets", via: "keten" },
      { nr: "22.27", titel: "Uitzonderingen", rol: "toets", via: "keten" },
      { nr: "22.29", titel: "Beoordelingsregels", rol: "toets", via: "keten" },
      { nr: "22.32", titel: "Wijzigingsbevoegdheid", rol: "route" },
      { nr: "22.33", titel: "Voorbereidingsbesluit", rol: "route" },
      { nr: "22.35", titel: "Aanvraagvereisten", rol: "hulp" },
      { nr: "22.280", titel: "Afwijkingsvergunning", rol: "route" },
      { nr: "22.281", titel: "Afwijkingsvergunning", rol: "route" },
    ],
  },
  {
    naam: "Woongebieden 2018", grond: "basisplan op het punt", breed: true,
    artikelen: [
      { nr: "1", titel: "Begrippen", rol: "hulp" },
      { nr: "2", titel: "Wijze van meten", rol: "hulp" },
      { nr: "5.1", titel: "Gemengd: omschrijving", rol: "toets", via: "kaart" },
      { nr: "5.2", titel: "Gemengd: bouwregels", rol: "toets", via: "kaart" },
      { nr: "20", titel: "Anti-dubbeltelregel", rol: "toets", mist: "plan" },
      { nr: "21.1", titel: "Ondergronds bouwen", rol: "vervangen" },
      { nr: "22.1", titel: "Strijdig gebruik", rol: "toets", mist: "plan" },
      { nr: "23.1", titel: "Grondwaterbescherming", rol: "anders" },
      { nr: "23.5", titel: "Veiligheidszone hoogspanning", rol: "toets", mist: "wonen", sleutel: true },
      { nr: "24.1", titel: "Afwijken: maatvoering", rol: "route" },
      { nr: "24.2", titel: "Afwijken: afbreuk", rol: "route" },
      { nr: "25.1", titel: "Wijzigen", rol: "route" },
      { nr: "26.1", titel: "Parkeren", rol: "vervangen" },
      { nr: "27", titel: "Overgangsrecht", rol: "anders" },
      { nr: "28", titel: "Slotregel", rol: "anders" },
    ],
  },
  {
    naam: "Parapluplan 2022", grond: "via zijn tabellen",
    artikelen: [
      { nr: "2", titel: "Wijze van meten", rol: "hulp" },
      { nr: "3", titel: "Definitie hoofdgebouw", rol: "toets", via: "tabel" },
      { nr: "4", titel: "Bouwen en gebruik", rol: "toets", via: "tabel" },
      { nr: "10", titel: "Algemene bouwregels", rol: "toets", via: "tabel" },
      { nr: "11", titel: "Parkeren e.a.", rol: "toets", via: "tabel" },
      { nr: "12", titel: "Overgangsrecht", rol: "anders" },
      { nr: "13", titel: "Slotregel", rol: "anders" },
    ],
  },
  {
    naam: "Ondergrondse hoogspanning", grond: "leiding op het punt",
    artikelen: [
      { nr: "1", titel: "Begrippen", rol: "hulp" },
      { nr: "4.1", titel: "Leiding: omschrijving", rol: "toets", mist: "vlak" },
      { nr: "4.2", titel: "Wijzigingsbevoegdheid", rol: "route" },
      { nr: "5", titel: "Anti-dubbeltelregel", rol: "toets", mist: "plan" },
      { nr: "6.1", titel: "Sloop masten", rol: "anders" },
      { nr: "7.1", titel: "Van toepassing", rol: "toets", mist: "plan" },
      { nr: "7.2", titel: "Verwijzing", rol: "hulp" },
      { nr: "8", titel: "Overgangsrecht", rol: "anders" },
      { nr: "9", titel: "Slotregel", rol: "anders" },
    ],
  },
];

const STAPNAMEN = ["Op het punt", "Zo zochten we", "De checklist", "Het verschil"];

const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ "update:open": [boolean]; close: [] }>();

const dia = ref(0);
const stap = ref(0);
const laatste = DIAS.length - 1;
const stappenPerDia = (d: number): number => DIAS[d].stappen ?? 1;
const deckEl = ref();
let vorigeFocus = null as HTMLElement | null;

function gaNaar(d: number, s = 0): void {
  dia.value = Math.min(laatste, Math.max(0, d));
  stap.value = Math.min(Math.max(0, s), stappenPerDia(dia.value) - 1);
}
function verder(): void {
  if (stap.value < stappenPerDia(dia.value) - 1) stap.value++;
  else if (dia.value < laatste) gaNaar(dia.value + 1);
}
function terug(): void {
  if (stap.value > 0) stap.value--;
  else if (dia.value > 0) gaNaar(dia.value - 1, stappenPerDia(dia.value - 1) - 1);
}

const opLaatste = computed(() => dia.value === laatste && stap.value === stappenPerDia(laatste) - 1);
const teller = computed(() => `${dia.value + 1} / ${DIAS.length}`);
const stapteller = computed(() => (stappenPerDia(dia.value) > 1 ? `stap ${stap.value + 1} van ${stappenPerDia(dia.value)}` : ""));

/** Tegeltje-toestand per stap, conform origineel. */
function tegeltjeStaat(a: ArtikelRij): string {
  const s = stap.value;
  if (s === 0) return "neutraal";
  if (s === 1) return a.via ? "gevonden" : "stil";
  if (s === 2) return a.rol === "toets" ? "telt" : "nvt";
  return a.rol === "toets" ? (a.via ? "gedekt" : a.sleutel ? "gemist sleutel" : "gemist") : "nvt";
}
function tegeltjeTag(a: ArtikelRij): string {
  const s = stap.value;
  if (s === 1) return a.via ?? "";
  if (s >= 2 && a.rol !== "toets") return a.rol;
  if (s === 2) return "telt mee";
  if (s === 3) return a.via ? "gerekend" : "gemist";
  return "";
}

function sluit(): void {
  emit("update:open", false);
  emit("close");
}

/* URL-state ?presentatie=dia.stap, conform origineel */
function schrijfUrl(): void {
  if (herstelt && !props.open) return;
  const url = new URL(window.location.href);
  if (props.open) url.searchParams.set("presentatie", stappenPerDia(dia.value) > 1 ? `${dia.value + 1}.${stap.value + 1}` : String(dia.value + 1));
  else url.searchParams.delete("presentatie");
  window.history.replaceState(null, "", url);
}

function opSleutel(e: KeyboardEvent): void {
  if (!props.open) return;
  let af = true;
  if (e.key === "ArrowRight" || e.key === "PageDown" || e.key === " ") verder();
  else if (e.key === "ArrowLeft" || e.key === "PageUp") terug();
  else if (e.key === "Home") gaNaar(0);
  else if (e.key === "End") gaNaar(laatste);
  else if (e.key === "Escape") sluit();
  else af = false;
  if (af) { e.preventDefault(); e.stopPropagation(); }
}

watch(() => props.open, async (open) => {
  schrijfUrl();
  if (open) {
    vorigeFocus = document.activeElement as HTMLElement | null;
    window.addEventListener("keydown", opSleutel, true);
    await nextTick();
    deckEl.value?.focus();
  } else {
    window.removeEventListener("keydown", opSleutel, true);
    vorigeFocus?.focus?.();
  }
}, { immediate: true });

watch([dia, stap], schrijfUrl);
onBeforeUnmount(() => window.removeEventListener("keydown", opSleutel, true));

/* herstel uit URL bij eerste load — vóór de immediate-watch de parameter
   weer uit de URL haalt */
const uitUrl = new URLSearchParams(window.location.search).get("presentatie");
const herstelt = uitUrl !== null;
if (herstelt) {
  const [d, s2] = uitUrl.split(".").map((x) => parseInt(x, 10));
  gaNaar((d || 1) - 1, (s2 || 1) - 1);
  queueMicrotask(() => {
    emit("update:open", true);
  });
}
</script>

<template>
  <div
    v-if="open"
    ref="deckEl"
    class="deck"
    role="dialog"
    aria-modal="true"
    aria-label="Presentatie over de PoC"
    tabindex="-1"
  >
    <header class="balk">
      <span class="balk-titel">Presentatie · PoC Spoorzone</span>
      <nav class="stippen" aria-label="Dia's">
        <button
          v-for="(d, i) in DIAS"
          :key="d.titel"
          type="button"
          class="stip"
          :class="{ actief: i === dia }"
          :aria-label="`Dia ${i + 1}: ${d.titel}`"
          :aria-current="i === dia ? 'step' : undefined"
          :title="d.titel"
          @click="gaNaar(i)"
        ></button>
      </nav>
      <div class="balk-rechts">
        <nldd-icon-button size="sm" icon="chevron-left" text="Vorige" appearance="neutral-tinted" :disabled="dia === 0 && stap === 0" @click="terug"></nldd-icon-button>
        <span class="teller">{{ teller }}<template v-if="stapteller"> · {{ stapteller }}</template></span>
        <nldd-icon-button size="sm" icon="chevron-right" text="Volgende" appearance="neutral-tinted" :disabled="opLaatste" @click="verder"></nldd-icon-button>
        <nldd-icon-button size="sm" icon="close" text="Sluiten" appearance="neutral-tinted" @click="sluit"></nldd-icon-button>
      </div>
    </header>

    <div class="podium">
      <!-- Dia 1: Titel -->
      <section v-if="dia === 0" class="dia dia-titel">
        <p class="kicker">PoC Spoorzone Veenendaal · RegelRecht in de fysieke leefomgeving</p>
        <h2 class="groot">Kan hier een woontoren<br />van 5 lagen?</h2>
        <p class="lead"> Wat we bouwden, hoe we het toetsten, waar het misgaat en hoe RegelRecht verder kan met regels die van de plek afhangen. </p>
        <p class="voet">Verkenning, geen besluit · stand 17 november 2026</p>
      </section>

      <!-- Dia 2: Waarom -->
      <section v-else-if="dia === 1" class="dia">
        <p class="kicker">Waarom</p>
        <h2>Bij bouwen is de eenheid geen wet, maar een plek</h2>
        <div class="twee">
          <div class="kolom">
            <p> RegelRecht maakt wetten uitvoerbaar. Een wet is één tekst, met verwijzingen naar andere wetten. </p>
            <p> Bij bouwen hangt het antwoord af van waar je staat. Welke regels gelden, verschilt per meter, en een deel van de norm staat op de kaart, niet in de tekst. </p>
            <p class="nadruk"> De vraag van deze PoC: werkt de werkwijze van RegelRecht ook hier? </p>
          </div>
          <div class="kolom">
            <dl class="cijfers">
              <div><dt>circa 160 ha</dt><dd>rond station Veenendaal-Centrum</dd></div>
              <div><dt>circa 4.500</dt><dd>woningen tot ongeveer 2040</dd></div>
              <div><dt>35 plannen</dt><dd>bestemmingsplannen met de bruidschat erbovenop: het tijdelijk deel</dd></div>
              <div><dt>3 TAM-plannen</dt><dd>per locatie, het nieuwe deel; één nog in ontwerp</dd></div>
            </dl>
          </div>
        </div>
        <p class="voet">Het doel is niet de Spoorzone zelf, maar leren wat RegelRecht nodig heeft.</p>
      </section>

      <!-- Dia 3: Van plek naar oordeel -->
      <section v-else-if="dia === 2" class="dia">
        <p class="kicker">Hoe de toets werkt</p>
        <h2>Van plek naar oordeel</h2>
        <ol class="keten">
          <li><strong>Plek</strong><span>klik op de kaart</span></li>
          <li><strong>Stapel plannen</strong><span>basisplan, lagen erboven, wat opzij gaat</span></li>
          <li><strong>Regels in YAML</strong><span>elke regel met een letterlijk citaat</span></li>
          <li><strong>RegelRecht-engine</strong><span>de echte engine, in de browser</span></li>
          <li><strong>Artikel 22.29</strong><span>“niet in strijd met de regels over het bouwen”</span></li>
          <li><strong>Oordeel</strong><span>per kolom, met de artikelen waar het uit komt</span></li>
        </ol>
        <div class="twee onder">
          <div class="kolom">
            <h3>Twee kolommen naast elkaar</h3>
            <p> Het tijdelijk deel (bestemmingsplannen) en het nieuwe deel (TAM-plannen) rekenen apart. Er is geen voorrangsregel tussen die twee: we tonen beide. </p>
          </div>
          <div class="kolom">
            <h3>Drie uitkomsten</h3>
            <p class="oordelen"><span class="chip niet">niet toegestaan</span><span class="pijl">gaat voor</span><span class="chip onth">onthouding</span><span class="pijl">gaat voor</span><span class="chip ja">toegestaan</span></p>
            <p class="klein">Ontbreekt een gegeven, dan onthoudt de toets zich en zegt hij wat ontbreekt.</p>
          </div>
        </div>
      </section>

      <!-- Dia 4: Wat de tests lieten zien -->
      <section v-else-if="dia === 3" class="dia">
        <p class="kicker">Uitslag</p>
        <h2>Een nee klopt bijna altijd. Een ja nooit helemaal.</h2>
        <div class="tegels">
          <div class="tegel"><span class="getal">4 van 5</span><span>scenario’s met “niet toegestaan” uit de toelichting kloppen</span></div>
          <div class="tegel rood"><span class="getal">0 van 85</span><span>punten met “toegestaan” hebben alle artikelen gerekend die daar gelden</span></div>
          <div class="tegel"><span class="getal">13 van 17</span><span>blinde scenario’s goed, in beide sporen</span></div>
          <div class="tegel"><span class="getal">0</span><span>keer “toegestaan” waar de gemeente buitenplans moest afwijken</span></div>
        </div>
        <div class="twee onder">
          <div class="kolom">
            <h3>Waarom een nee sterker is</h3>
            <p> De engine rekent met drie waarden en 22.29 is een EN over alle voorwaarden. Een nee uit één artikel blijft staan, wat er verder ook ontbreekt. </p>
          </div>
          <div class="kolom">
            <h3>Waarom een ja zwakker is</h3>
            <p> Een ja zegt: alle gerekende voorwaarden zijn waar. Over de artikelen die niet gerekend zijn, zegt het niets. Een ja is een lijst van wat is nagekeken, geen vergunning. </p>
          </div>
        </div>
      </section>

      <!-- Dia 5: Waar het misgaat -->
      <section v-else-if="dia === 4" class="dia">
        <p class="kicker">Waar het misgaat</p>
        <h2>Niet bij het rekenen, maar bij het kiezen van de artikelen</h2>
        <p class="lead klein-lead"> Artikel 22.29 zegt “niet in strijd met de regels over het bouwen”, maar niet welke. De engine deed wat de YAML zei. De YAML was niet volledig, en niets in de keten kon dat zien. </p>
        <div class="kaarten">
          <div class="kaartje">
            <strong>Verwijzingen lopen achterstevoren</strong>
            <span>“In aanvulling op artikel 22.29 …” Het plan wijst naar de spil, de spil niet naar het plan. Zo misten we TAM Het Ambacht 53.4 en 68.</span>
            <q>De omgevingsvergunning als bedoeld in artikel 22.26 van het plan wordt alleen verleend als: a. wordt voldaan aan de ontwikkelprincipes van een bouwveld …</q>
            <span class="klein">TAM Het Ambacht (ontwerp), 53.4. Geldt op alle 70 punten waar de toets ja zei. Het hangt aan geen enkel vlak op de kaart.</span>
          </div>
          <div class="kaartje"><strong>Algemene regels liggen over alles heen</strong><span>Een verbod in een zone geldt voor elke bestemming. Wij modelleerden het via één bestemming.</span></div>
          <div class="kaartje"><strong>De maat telde plekken, geen artikelen</strong><span>“Elk punt heeft een antwoord” zegt niets over een artikel dat ontbreekt en het antwoord omdraait.</span></div>
          <div class="kaartje"><strong>Kaart en tekst lopen uiteen</strong><span>Verschoven artikelnummers in vijf plannen. Eén plan bestaat alleen als scan: 239 punten zonder antwoord.</span></div>
          <div class="kaartje"><strong>De activiteit bestaat niet als gegeven</strong><span>Ook het DSO kent geen “woongebouw bouwen”. Van 866 activiteitnamen in het gebied kozen we er 35, met de hand.</span></div>
        </div>
      </section>

      <!-- Dia 6: Hoe de fout ontstaat (4 stappen) -->
      <section v-else-if="dia === 5" class="dia dia-cel">
        <div class="cel-kop">
          <div>
            <p class="kicker">Hoe de fout ontstaat</p>
            <h2>Eén punt, twee manieren van zoeken</h2>
          </div>
          <div class="stapknoppen">
            <button
              v-for="(naam, i) in STAPNAMEN"
              :key="naam"
              type="button"
              :class="{ actief: i === stap, gedaan: i < stap }"
              :aria-pressed="i === stap"
              @click="stap = i"
            ><span>{{ i + 1 }}</span>{{ naam }}</button>
          </div>
        </div>
        <div class="cel-body">
          <div class="cel-links">
            <svg class="kaartje-svg" viewBox="0 0 300 220" role="img" aria-label="Schets van het punt met bestemming, zone en leiding">
              <defs>
                <pattern id="arcering" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                  <line x1="0" y1="0" x2="0" y2="8" class="arceer" />
                </pattern>
              </defs>
              <rect x="4" y="4" width="292" height="212" rx="6" class="svg-grond" />
              <rect x="20" y="28" width="190" height="164" rx="3" class="svg-gemengd" :class="{ licht: stap === 1 }" />
              <rect x="36" y="58" width="150" height="104" class="svg-bouwvlak" />
              <polygon points="30,4 90,4 220,216 160,216" class="svg-zone" :class="{ dof: stap === 1, rood: stap === 3 }" />
              <polygon points="30,4 90,4 220,216 160,216" fill="url(#arcering)" :class="{ dof: stap === 1 }" />
              <line x1="60" y1="4" x2="190" y2="216" class="svg-leiding" :class="{ dof: stap === 1 }" />
              <circle cx="121" cy="109" r="6" class="svg-punt" />
              <text x="122" y="46" class="svg-tekst sterk">Gemengd · art. 5</text>
              <text x="40" y="154" class="svg-tekst">bouwvlak 18 m</text>
              <text x="222" y="104" class="svg-tekst" :class="{ dof: stap === 1, rood: stap === 3 }">veiligheids-</text>
              <text x="222" y="116" class="svg-tekst" :class="{ dof: stap === 1, rood: stap === 3 }">zone · 23.5</text>
              <text x="222" y="140" class="svg-tekst" :class="{ dof: stap === 1 }">leiding ·</text>
              <text x="222" y="152" class="svg-tekst" :class="{ dof: stap === 1 }">OH art. 4</text>
              <text x="10" y="210" class="svg-tekst klein">grondwater · 23.1</text>
            </svg>
            <p class="kaart-onder">Schets, niet op schaal. De stip is het punt (RD 166380, 448060). Bouwplan: 5 lagen, 16 m.</p>
            <div class="uitleg">
              <p v-if="stap === 0"><strong>Op dit punt</strong> gelden vier regelingen met samen 40 artikelen. De kaart toont drie vlakken: de bestemming Gemengd, de veiligheidszone en de leiding.</p>
              <template v-else-if="stap === 1">
                <p><strong>Een artikel kwam in YAML als iets ernaar wees:</strong> de keten vanaf de vergunningplicht, het vlak van de bestemming, of de tabel van het Parapluplan.</p>
                <p class="resultaat">9 artikelen gerekend. Toets: <span class="chip ja">toegestaan</span></p>
              </template>
              <template v-else-if="stap === 2">
                <p><strong>De checklist loopt elk artikel af.</strong> Het telt mee, tenzij de titel zegt dat het over iets anders gaat: begrippen, afwijken, overgangsrecht.</p>
                <p class="resultaat">15 van de 40 artikelen tellen mee voor bouwen.</p>
              </template>
              <template v-else>
                <p><strong>9 gerekend, 6 gemist.</strong></p>
                <ul class="waarom-lijst">
                  <li><b>20, 22.1, OH 5, OH 7.1</b> gelden in het hele plan. Geen vlak wees ernaar.</li>
                  <li><b>OH 4.1</b>: het vlak van de leiding ligt er, het artikel stond niet in YAML.</li>
                  <li class="sleutel-regel"><b>23.5</b>: de zone ligt er, maar het verbod zat alleen in de regels voor Wonen (13.2.2). Het verbiedt hier nieuwe woningen.</li>
                </ul>
                <p class="resultaat">Toets: <span class="chip ja">toegestaan</span> Juist: <span class="chip niet">niet toegestaan</span></p>
              </template>
            </div>
          </div>
          <div class="cel-rechts">
            <div v-for="reg in REGEUNGEN" :key="reg.naam" class="regeling" :class="{ breed: reg.breed }">
              <p class="regeling-kop">{{ reg.naam }}<span>{{ reg.grond }}</span></p>
              <ul class="tegeltjes">
                <li
                  v-for="a in reg.artikelen"
                  :key="a.nr"
                  class="tegeltje"
                  :class="tegeltjeStaat(a)"
                  :title="`${a.nr} ${a.titel} (${a.rol})`"
                >
                  <span class="boven"><b>{{ a.nr }}</b><span v-if="tegeltjeTag(a)" class="tag">{{ tegeltjeTag(a) }}</span></span>
                  <span class="t">{{ a.titel }}</span>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      <!-- Dia 7: Wat het gemiste artikel doet -->
      <section v-else-if="dia === 6" class="dia">
        <p class="kicker">Wat het gemiste artikel doet</p>
        <h2>Gemengd in de veiligheidszone van de hoogspanning</h2>
        <div class="twee">
          <div class="kolom">
            <p> Een punt in Woongebieden 2018, bestemming Gemengd, maximaal 18 meter. Het bouwplan is 16 meter. De toets zei: toegestaan. </p>
            <blockquote> “Ter plaatse van de aanduiding ‘Veiligheidszone - leiding hoogspanningsverbinding’ is het, onverminderd het elders in dit plan bepaalde, verboden nieuwe kwetsbare functies (bijvoorbeeld woningen …) op te richten.” <cite>Woongebieden 2018, artikel 23.5.1</cite></blockquote>
            <p class="klein"> Hetzelfde verbod staat voor Wonen nog eens in 13.2.2. Alleen die versie hadden we gemodelleerd. </p>
            <p class="klein"> Het klassieke RegelRecht-proces had dit wel gevonden: dat leest het hele plan en geeft elk artikel een antwoord. Wij lazen alleen wat de vraag op de plek raakte. </p>
          </div>
          <div class="kolom">
            <table class="proef">
              <caption>Zelfde zone, drie keer gerekend. Is de oude leiding buiten gebruik?</caption>
              <thead><tr><th scope="col">Bestemming</th><th scope="col">ja</th><th scope="col">nee</th><th scope="col">onbekend</th></tr></thead>
              <tbody>
                <tr><th scope="row">Wonen</th><td><span class="chip ja">toegestaan</span></td><td><span class="chip niet">niet</span></td><td><span class="chip onth">onthouding</span></td></tr>
                <tr><th scope="row">Gemengd</th><td><span class="chip ja">toegestaan</span></td><td><span class="chip ja fout">toegestaan</span></td><td><span class="chip ja fout">toegestaan</span></td></tr>
              </tbody>
            </table>
            <p class="nadruk"> Zelfde verbod, zelfde zone. Alleen de bestemming verschilt, en daarmee of wij het artikel hadden. </p>
          </div>
        </div>
      </section>

      <!-- Dia 8: RFC-057 -->
      <section v-else-if="dia === 7" class="dia">
        <div class="rfc-kop">
          <div>
            <p class="kicker">Het voorstel</p>
            <h2>De plek wordt een waarde in de wet, en de engine kiest zelf de regeling</h2>
          </div>
          <div class="rfc-badge">
            <span class="rfc-nr">RFC-057</span>
            <span class="rfc-sub">voorstel in behandeling</span>
            <span class="rfc-sub">pull request #1997</span>
          </div>
        </div>
        <ol class="keten vier">
          <li><strong>Locatie als vorm</strong><span>Wie de vraag stelt, geeft een punt of een vlak mee. Geen gemeente, geen lijst van gebieden.</span></li>
          <li><strong>Gebied als uitkomst</strong><span>Het artikel of de bijlage die een gebied aanwijst, geeft de vorm van dat gebied als uitkomst.</span></li>
          <li><strong>Overlapt het?</strong><span>Een artikel toetst zelf of de locatie zijn gebied raakt, met de nieuwe operatie OVERLAPS.</span></li>
          <li><strong>Welke gemeente</strong><span>De engine legt de locatie tegen de gemeentegrens uit de Kadasterwet en vraagt het plan van die gemeente, artikel voor artikel.</span></li>
        </ol>
        <div class="vakken">
          <div class="vak neutraal">
            <h3>Wat we aanpassen</h3>
            <ul>
              <li>In het schema: het type <code>shape</code>, de operatie <code>OVERLAPS</code>, en op een open term <code>location</code>, <code>territory</code> en <code>combine</code>.</li>
              <li>In de PoC: de vlakken van de kaart als vorm in de YAML, en de toets op de plek van de app naar de engine.</li>
            </ul>
          </div>
          <div class="vak idee">
            <h3>Welk probleem dit oplost</h3>
            <ul>
              <li>Nu kiest de app welke regels op een punt gelden, en die keuze wordt nergens vastgelegd. Straks staat de toets op de plek in de uitleg van de engine.</li>
              <li>“Er is hier geen plan” en “het plan verbiedt dit niet” blijven twee verschillende antwoorden.</li>
            </ul>
          </div>
          <div class="vak">
            <h3>Wat open blijft</h3>
            <ul>
              <li>“Geheel binnen het bouwvlak” kan nog niet: de toets is “raakt het gebied”.</li>
              <li>Grote kaarten: Woongebieden 2018 heeft duizenden vlakken.</li>
              <li>Welke artikelen bij de activiteit horen, en welk plan een ander opzij zet.</li>
            </ul>
          </div>
        </div>
      </section>

      <!-- Dia 9: De activiteit -->
      <section v-else-if="dia === 8" class="dia">
        <p class="kicker">De activiteit</p>
        <h2>Geen bron kent “woongebouw bouwen”: het werd een bundel</h2>
        <div class="bundel">
          <div class="bouwplan"><strong>Het bouwplan</strong><span>Gestapeld woongebouw, 5 lagen, 20 woningen</span></div>
          <span class="bundel-pijl" aria-hidden="true">→</span>
          <ul class="bundel-lijst" aria-label="De acht activiteiten in de bundel">
            <li v-for="a in BUNDEL" :key="a.naam"><b>{{ a.naam }}</b><span>{{ a.wie }}</span></li>
          </ul>
        </div>
        <p class="klein bundel-onder"> Acht activiteiten, met de hand gekozen. Een regel telt alleen mee als hij bij een van de acht hoort. Dat is een keuze, geen bron. </p>
        <div class="vakken">
          <div class="vak">
            <h3>Nieuw deel: de activiteit is een gegeven</h3>
            <ul>
              <li>866 namen in het gebied, 35 gekozen.</li>
              <li>Te ruim: het Bbl hangt 804 regels aan één activiteit.</li>
              <li>Te krap: bouwen bij het spoor (Bal 9.31) viel buiten de bundel.</li>
              <li>Wat de regel doet, staat er niet: 96 % is “anders geduid”.</li>
            </ul>
          </div>
          <div class="vak">
            <h3>Oude plannen: de activiteit is een kopje</h3>
            <ul>
              <li>“Bouwregels” en “Specifieke gebruiksregels” zijn te herkennen.</li>
              <li>“Algemeen” en “Toepassingsregel” niet: 123 van de 3.812 artikelen bleven zonder.</li>
            </ul>
          </div>
          <div class="vak idee">
            <h3>Idee: de activiteit als open term</h3>
            <p> Artikel 22.29 noemt “de regels over het bouwen”. Die open term bakent de activiteit al af. Elk artikel dat erbij hoort, zegt dat zelf. </p>
            <p class="klein"> Dan is er geen aparte lijst van activiteiten nodig. Nog niet nagelopen: of gebruiken en funderen ook zo’n artikel hebben. </p>
          </div>
        </div>
      </section>

      <!-- Dia 10: Elke overheid eigen activiteiten -->
      <section v-else class="dia">
        <p class="kicker">De activiteit</p>
        <h2>Elke overheid benoemt haar eigen activiteiten</h2>
        <div class="namen">
          <p class="namen-kop"> Landelijk liggen alleen de groepen vast. Zo heet bouwen bij de vier overheden rond de Spoorzone: </p>
          <ul class="namen-lijst" aria-label="Vier namen voor bouwen, elk met de groep">
            <li><span>Gemeente Veenendaal</span><b>Gebouw bouwen</b><i>groep: bouwactiviteit ruimtelijk</i></li>
            <li><span>Rijk</span><b>Bouwactiviteit (technisch)</b><i>groep: bouwactiviteit technisch</i></li>
            <li><span>Provincie Utrecht</span><b>Bouwen van een bodemgevoelig gebouw</b><i>groep: gebruiken-van-bouwwerkenactiviteit</i></li>
            <li><span>Waterschap Vallei en Veluwe</span><b>Bouwwerk aanleggen, wijzigen of verwijderen bij een niet verholen waterkering</b><i>groep: beperkingengebiedactiviteit m.b.t. een waterkering</i></li>
          </ul>
          <p class="namen-band">Vier namen in vier groepen. Wie zoekt op de groep “bouwactiviteit” vindt alleen de eerste twee.</p>
        </div>
        <div class="vakken">
          <div class="vak">
            <h3>Zelfde handeling, andere naam</h3>
            <ul>
              <li>De naam is vrije tekst. Elke overheid geeft haar activiteit een eigen identificatie.</li>
              <li>De boom van activiteiten helpt alleen binnen één regeling.</li>
              <li>Bouwen bij het spoor staat bij het rijk in weer een andere groep.</li>
            </ul>
          </div>
          <div class="vak">
            <h3>Zelfde woord, andere betekenis</h3>
            <p> Een bouwlaag is in Woongebieden 2018 “met uitsluiting van onderbouw en zolder”, in het ontwerp-TAM Het Ambacht “met inbegrip van de begane grond en de kap”. </p>
            <p class="klein"> Vier verdiepingen met een kap: vier bouwlagen in het ene plan, vijf in het andere. </p>
          </div>
          <div class="vak idee">
            <h3>Wat dit vraagt</h3>
            <p> Zoeken op activiteit vindt regels die erover kunnen gaan. Of een regel geldt, volgt uit de tekst en de definities van die regeling. </p>
            <p class="klein"> Dus: de feiten van het bouwplan als invoer, en elke regeling telt en benoemt zelf. </p>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
