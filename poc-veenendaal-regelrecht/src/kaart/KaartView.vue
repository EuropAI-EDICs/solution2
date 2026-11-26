<script setup lang="ts">
/**
 * Kaart — exacte navolging van het origineel: Leaflet met PDOK BRT grijs
 * (met de originele tile-filters), plankaart-vlakken per thema (Plan/Hoogte/
 * Functie in de originele kleuren), bouwvlakken als zwarte stippellijn,
 * zoekgebied als gestippelde #154273-lijn, vakraster voor Toets/Uitkomst/DSO,
 * testpunten als blauwe P-chips (tp-icoon), gekozen punt als gele stip,
 * weergave-wissel naast de zoomknoppen en de legenda linksonder met de
 * originele indeling (incl. "Overige tekens" als uitklapbare details).
 */
import { computed, onMounted, onBeforeUnmount, ref, watch } from "vue";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { bron, type PlanRecord } from "../bron/bron.ts";
import { staat } from "../domein/bouwplan.ts";
import { vakkenIndex } from "../domein/vakken.ts";
import { bestemmingsvlakken } from "../domein/kaartlagen.ts";
import { rdNaarWgs, treffendeFeatures } from "../domein/geo.ts";
import { stapelOpPunt } from "../domein/stapel.ts";

const emit = defineEmits<{ kies: [p: { rd: [number, number]; naam?: string; waarom?: string }] }>();

const kaartDiv = ref<HTMLDivElement | null>(null);
let kaart: L.Map | null = null;

/* ---- originele kleuren ---- */
const PLAN_KLEUR: Record<string, string> = {
  basisplan: "#01689b", wijzigingsplan: "#01689b", uitwerkingsplan: "#01689b",
  facet: "#d52b1e", tam: "#275937", "tam-ontwerp": "#275937",
  paraplu: "#01689b",
};
const HOOGTE_TRAPPEN = [
  { tot: 9.6, tekst: "tot 9,6 m (3 lagen)", kleur: "#86b6ef" },
  { tot: 12.8, tekst: "9,6 tot 12,8 m (4 lagen)", kleur: "#5598e7" },
  { tot: 16, tekst: "12,8 tot 16 m (5 lagen)", kleur: "#2a78d6" },
  { tot: 22.4, tekst: "16 tot 22,4 m (6 of 7 lagen)", kleur: "#1c5cab" },
  { tot: Infinity, tekst: "meer dan 22,4 m (8 lagen of meer)", kleur: "#104281" },
];
const FUNCTIE_GROEPEN = [
  { groep: "wonen", tekst: "Wonen", kleur: "#2a78d6", hoofdgroepen: ["wonen"] },
  { groep: "gemengd", tekst: "Gemengd of centrum", kleur: "#1baf7a", hoofdgroepen: ["gemengd", "centrum"] },
  { groep: "functie", tekst: "Andere functie: maatschappelijk, bedrijf, horeca, sport en dergelijke", kleur: "#6250d6", hoofdgroepen: ["maatschappelijk", "dienstverlening", "horeca", "kantoor", "detailhandel", "sport", "bedrijf", "bedrijventerrein", "cultuur en ontspanning"] },
  { groep: "open", tekst: "Groen, water, verkeer", kleur: "#8a8a86", hoofdgroepen: ["groen", "water", "verkeer", "tuin", "natuur", "agrarisch"] },
];
const TOETS_KLEUREN: Record<string, string> = { gerekend: "#0ca30c", open: "#8a8a86", "geen-regels": "#8a8a86", scan: "#fab219" };
const UITKOMST_KLEUREN: Record<string, string> = {
  toegestaan: "#0ca30c", onthouding: "#fab219", "niet toegestaan": "#d03b3b", niet: "#d03b3b", open: "#8a8a86",
};
const DSO_KLEUREN: Record<string, string> = {
  voor_toegestaan: "#0ca30c", voor_onthouding: "#fab219", voor_niet: "#d03b3b", voor_open: "#8a8a86",
  met_toegestaan: "#0ca30c", met_onthouding: "#fab219", met_niet: "#d03b3b", met_open: "#8a8a86",
  gelijk: "#b4b4b0", dsoOnthoudt: "#fab219", dsoBeslist: "#01689b",
};

const themas = [
  { id: "plan", kort: "Plan" },
  { id: "hoogte", kort: "Hoogte" },
  { id: "bestemming", kort: "Functie" },
  { id: "dekking", kort: "Toets" },
  { id: "uitkomst", kort: "Uitkomst" },
  { id: "dso", kort: "DSO" },
] as const;
const dsoSub = [
  { id: "voor", tekst: "Vóór DSO" },
  { id: "met", tekst: "Met DSO" },
  { id: "alle", tekst: "Totaal" },
  { id: "verschil", tekst: "Verschil" },
] as const;

const bouwvlakAan = ref(true);
const overigOpen = ref(false);

/* ---- lagen ---- */
let laagPlannen: L.GeoJSON | null = null;
let laagBouwvlakken: L.GeoJSON | null = null;
let laagVakken: L.GeoJSON | null = null;
let laagTestpunten: L.LayerGroup | null = null;
let laagSelectie: L.GeoJSON | null = null;
let markeerPunt: L.CircleMarker | null = null;

function hoogteKleur(h: number | null | undefined): string | null {
  if (h == null) return null;
  return HOOGTE_TRAPPEN.find((t) => h <= t.tot)?.kleur ?? null;
}
function functieKleur(f: string | null | undefined): string | null {
  if (!f) return null;
  const k = f.toLowerCase();
  return FUNCTIE_GROEPEN.find((g) => g.hoofdgroepen.some((h) => k.includes(h)))?.kleur ?? "#8a8a86";
}
function vlakStijl(props: Record<string, unknown>): L.PathOptions {
  let kleur: string | null = null;
  const rol = String(props.planrol ?? "");
  if (staat.thema === "plan") kleur = PLAN_KLEUR[rol] ?? "#01689b";
  else if (staat.thema === "hoogte") kleur = hoogteKleur(props.maxHoogte as number | null);
  else if (staat.thema === "bestemming") kleur = functieKleur(props.functie as string | null);
  if (!kleur) return { stroke: false, fill: false, interactive: false };
  return {
    color: staat.thema === "plan" && rol === "tam-ontwerp" ? kleur : "#fff",
    weight: staat.thema === "plan" ? 0.8 : 0.5,
    opacity: 0.7,
    fillColor: kleur,
    fillOpacity: staat.thema === "plan" ? 0.55 : 0.68,
    dashArray: staat.thema === "plan" && rol === "tam-ontwerp" ? "4 3" : undefined,
  };
}

function vernieuwPlannen(): void {
  if (!kaart) return;
  laagPlannen?.remove();
  const zichtbaar = staat.thema === "plan" || staat.thema === "hoogte" || staat.thema === "bestemming";
  if (!zichtbaar) return;
  const vlakken = bestemmingsvlakken().map((f) => ({
    ...f,
    properties: { ...f.properties, planrol: f.properties.planrol },
  })) as unknown as GeoJSON.Feature[];
  laagPlannen = L.geoJSON(vlakken as never, {
    style: (f) => vlakStijl((f?.properties ?? {}) as Record<string, unknown>),
    interactive: false,
  }).addTo(kaart);
}

function vernieuwBouwvlakken(): void {
  if (!kaart) return;
  laagBouwvlakken?.remove();
  laagBouwvlakken = null;
  if (!bouwvlakAan.value) return;
  const features: GeoJSON.Feature[] = [];
  for (const plan of bron.plannen().plannen) {
    if (plan.alleen_plangrens) continue;
    for (const f of bron.planGeo(plan).features) {
      if (f.properties?.soort === "bouwvlak") features.push(f);
    }
  }
  laagBouwvlakken = L.geoJSON(features as never, {
    style: { color: "#000", weight: 1, dashArray: "3 3", fill: false },
    interactive: false,
  }).addTo(kaart);
}

type Vak = ReturnType<typeof vakkenIndex>["vakken"][number];

/**
 * Vakkleuren conform het originele DSO-thema:
 * vóór = cel.oud.geldend (gemeente, eerste PoC), met = cel.dso.geldend
 * (gemeente via DSO), alle = cel.dso.totaal (vier overheden), verschil =
 * zes klassen (gelijk / dsoOnthoudt / dsoBeslist / dsoRuimer / dsoStrenger /
 * geenPlan). Klassen: toegestaan · onthouding · bron (scan) · niet · open.
 */
const KLASSE_KLEUR: Record<string, string> = {
  toegestaan: "#0ca30c", onthouding: "#fab219", bron: "#8c6d1f",
  niet: "#d03b3b", open: "#8a8a86",
};
const VERSCHIL_KLEUR: Record<string, string> = {
  gelijk: "#b4b4b0", dsoOnthoudt: "#fab219", dsoBeslist: "#01689b",
  dsoRuimer: "#a90061", dsoStrenger: "#d03b3b", geenPlan: "#8c6d1f",
};

function klasseVanGeldend(g: string | null | undefined): string {
  if (!g) return "open";
  if (g === "toegestaan" || g === "onthouding" || g === "bron" || g === "open") return g;
  if (g === "niet" || g === "niet toegestaan") return "niet";
  return "open";
}
function klasseVanTotaal(u: string | null | undefined): string {
  if (!u) return "open";
  if (u === "niet toegestaan" || u === "niet") return "niet";
  if (u === "toegestaan" || u === "onthouding") return u;
  return "open";
}
function verschilKlasse(oud: string, dso: string): string {
  if (dso === "open") return "geenPlan";
  if (oud === dso) return "gelijk";
  if (oud === "open" || oud === "bron") return "dsoBeslist";
  if (dso === "onthouding") return "dsoOnthoudt";
  if (oud === "onthouding") return "dsoBeslist";
  if (dso === "toegestaan" && oud === "niet") return "dsoRuimer";
  if (dso === "niet" && oud === "toegestaan") return "dsoStrenger";
  return "gelijk";
}

function vakKenmerken(vak: Vak): { kleur: string | null } {
  if (staat.thema === "dekking") {
    const sim = staat.simulatie?.[vak.index];
    if (sim === "toegestaan" || sim === "niet toegestaan") return { kleur: UITKOMST_KLEUREN[sim] };
    const s = vak.oud?.tijdelijk?.status;
    if (s === "gerekend" || s === "niet-van-toepassing") return { kleur: TOETS_KLEUREN.gerekend };
    if (s === "bron-ontbreekt") return { kleur: "#fab219" };
    return { kleur: TOETS_KLEUREN.open };
  }
  if (staat.thema === "uitkomst") {
    const sim = staat.simulatie?.[vak.index];
    const u = sim ?? vak.oud?.tijdelijk?.uitkomst ?? null;
    return { kleur: u ? UITKOMST_KLEUREN[u] ?? TOETS_KLEUREN.open : TOETS_KLEUREN.open };
  }
  // DSO-thema
  const oud = klasseVanGeldend(vak.oud?.geldend);
  const dso = klasseVanGeldend(vak.dso?.geldend);
  if (staat.dsoThema === "voor") return { kleur: KLASSE_KLEUR[oud] };
  if (staat.dsoThema === "met") return { kleur: KLASSE_KLEUR[dso] };
  if (staat.dsoThema === "alle") return { kleur: KLASSE_KLEURE[klasseVanTotaal(vak.dso?.totaal)] };
  return { kleur: VERSCHIL_KLEUR[verschilKlasse(oud, dso)] };
}

function vernieuwVakken(): void {
  if (!kaart) return;
  laagVakken?.remove();
  laagVakken = null;
  const rasterAan = staat.thema === "dekking" || staat.thema === "uitkomst" || staat.thema === "dso";
  if (!rasterAan) return;
  const idx = vakkenIndex();
  const features: GeoJSON.Feature[] = idx.vakken
    .filter((v) => !v.extra)
    .map((vak) => {
      const { kleur } = vakKenmerken(vak);
      return {
        type: "Feature" as const,
        properties: { index: vak.index },
        geometry: { type: "Polygon" as const, coordinates: [vak.ring] },
      };
    })
    .filter((f) => f.properties.index >= 0);
  laagVakken = L.geoJSON(features as never, {
    style: (f) => {
      const vak = idx.vakken[(f?.properties?.index as number) ?? -1];
      const { kleur } = vakKenmerken(vak);
      // conform origineel: vul 72%, eigen rand 0,6 px
      return kleur ? { color: kleur, weight: 0.6, fillColor: kleur, fillOpacity: 0.72, interactive: false } : { stroke: false, fill: false };
    },
    interactive: false,
  }).addTo(kaart);
}

function tpIcoon(tekst: string): L.DivIcon {
  return L.divIcon({
    className: "tp-icoon-houder",
    html: `<div class="tp-icoon"><span>${tekst}</span></div>`,
    iconSize: [36, 26], iconAnchor: [18, 13],
  });
}

function bouwTestpunten(): void {
  if (!kaart) return;
  laagTestpunten = L.layerGroup().addTo(kaart);
  for (const p of bron.testpunten().filter((x) => x.toets)) {
    const [lat, lon] = rdNaarWgs(p.rd);
    L.marker([lat, lon], { icon: tpIcoon(p.naam.split(" ")[0]) })
      .addTo(laatLaag())
      .on("click", () => emit("kies", { rd: p.rd, naam: p.naam, waarom: p.waarom }));
  }
  function laatLaag(): L.LayerGroup {
    return laagTestpunten!;
  }
}

onMounted(() => {
  if (!kaartDiv.value) return;
  const [lat, lon] = [52.0165, 5.551];
  kaart = L.map(kaartDiv.value, { zoomControl: true, attributionControl: false }).setView([lat, lon], 14);
  L.tileLayer("https://service.pdok.nl/brt/achtergrondkaart/wmts/v2_0/grijs/EPSG:3857/{z}/{x}/{y}.png", {
    maxZoom: 19,
  }).addTo(kaart);

  // zoekgebied: gestippelde donkerblauwe lijn
  const zg = bron.zoekgebied();
  L.geoJSON(zg as never, { style: { color: "#154273", weight: 2, dashArray: "6 5", fill: false }, interactive: false }).addTo(kaart);

  zetSelectie(staat.selectie);
  bouwTestpunten();
  vernieuwPlannen();
  vernieuwBouwvlakken();
  vernieuwVakken();

  kaart.on("click", (e: L.LeafletMouseEvent) => {
    const rd = (([lat, lon]) => {
      const mPerDegLat = 111132.92 - 559.82 * Math.cos(2 * (52.018722 * Math.PI) / 180);
      const mPerDegLon = 111319.49 * Math.cos((52.018722 * Math.PI) / 180);
      return [166600.0 + (lon - 5.556193) * mPerDegLon, 447832.2 + (lat - 52.018722) * mPerDegLat] as [number, number];
    })([e.latlng.lat, e.latlng.lng]);
    emit("kies", { rd: [Math.round(rd[0]), Math.round(rd[1])] });
  });
});

onBeforeUnmount(() => {
  kaart?.remove();
  kaart = null;
});

watch(() => [staat.thema, staat.dsoThema], () => {
  vernieuwPlannen();
  vernieuwVakken();
});
watch(bouwvlakAan, vernieuwBouwvlakken);
watch(() => staat.simulatie, () => vernieuwVakken());
function zetSelectie(s: { rd: [number, number] } | null): void {
  if (!kaart) return;
  markeerPunt?.remove();
  markeerPunt = null;
  laagSelectie?.remove();
  laagSelectie = null;
  if (!s) return;
  const [lat, lon] = rdNaarWgs(s.rd);

  /* oranje kadertje: enkelbestemming + bouwvlak op het punt, conform origineel
     (bestemming: #e17000 rand 2 px, lichte vul; bouwvlak: zwart gestippeld) */
  const stapel = stapelOpPunt(s.rd);
  const plan = stapel.tam ?? stapel.basisplan;
  if (plan && !plan.alleen_plangrens) {
    const treffers = treffendeFeatures(bron.planGeo(plan), lon, lat)
      .filter((f) => ["enkelbestemming", "bouwvlak"].includes(String(f.properties?.soort)));
    if (treffers.length) {
      laagSelectie = L.geoJSON(treffers as never, {
        style: (f) =>
          f?.properties?.soort === "bouwvlak"
            ? { color: "#000", weight: 1.5, dashArray: "4 3", fillOpacity: 0.05 }
            : { color: "#e17000", weight: 2, fillOpacity: 0.08 },
        interactive: false,
      }).addTo(kaart);
    }
  }

  markeerPunt = L.circleMarker([lat, lon], {
    radius: 7, color: "#000", weight: 2, fillColor: "#ffb612", fillOpacity: 1,
  }).addTo(kaart);

  /* centreren op zoom 17 in het zichtbare deel naast het paneel, zoals het origineel */
  kaart.setView([lat, lon], 17, { animate: false });
  const paneelBreedte = document.querySelector(".kaartkader .paneel")?.getBoundingClientRect().width ?? 0;
  if (paneelBreedte) kaart.panBy([paneelBreedte / 2, 0], { animate: false });
}

watch(() => staat.selectie, (s) => zetSelectie(s));

function naarPunt(p: { rd: [number, number]; naam?: string; waarom?: string }): void {
  emit("kies", p);
}

/* ---- legenda-inhoud per thema, conform origineel ---- */
const legendaItems = computed(() => {
  switch (staat.thema) {
    case "hoogte":
      return [{ kop: "Maximale bouwhoogte", items: HOOGTE_TRAPPEN.map((t) => ({ tekst: t.tekst, vorm: "vlak", kleur: t.kleur })), uitleg: "Maatvoering op de plankaart van het plan dat hier geldt." }];
    case "bestemming":
      return [{ kop: "Bestemming", items: FUNCTIE_GROEPEN.map((g) => ({ tekst: g.tekst, vorm: "vlak", kleur: g.kleur })), uitleg: "Hoofdgroep uit de plankaart van het plan dat hier geldt." }];
    case "dekking":
      return [{ kop: "Dekking van de toets", items: [
        { tekst: "Toets rekent op het geldende recht", vorm: "vlak", kleur: "#0ca30c" },
        { tekst: "Plan of bestemming nog niet in YAML", vorm: "vlak", kleur: "#8a8a86" },
        { tekst: "Bron ontbreekt of alleen een scan (het ontwerp-TAM rekent wel)", vorm: "vlak", kleur: "#fab219" },
      ], uitleg: "Waar de toets nu echt rekent. Raster van 40 meter." }];
    case "uitkomst":
      return [{ kop: staat.simulatie ? "Uitkomst van de toets (live herberekend)" : "Uitkomst van de toets", items: [
        { tekst: "Toegestaan", vorm: "vlak", kleur: "#0ca30c" },
        { tekst: "Onthouding: er ontbreekt een gegeven", vorm: "vlak", kleur: "#fab219" },
        { tekst: "Onthouding: regels alleen als scan (Het Ambacht 2009), niet in te vullen", vorm: "vlak", kleur: "#8c6d1f" },
        { tekst: "Niet toegestaan", vorm: "vlak", kleur: "#d03b3b" },
        { tekst: "Toets rekent hier niet: plan niet in YAML, of geen regels", vorm: "vlak", kleur: "#8a8a86" },
      ], uitleg: "Met het bouwplan en de aannames uit Simuleren. Aantallen in vakken van 40 meter." }];
    case "dso": {
      const basis = [
        { tekst: "Toegestaan", vorm: "vlak", kleur: "#0ca30c" },
        { tekst: "Onthouding: er ontbreekt een gegeven", vorm: "vlak", kleur: "#fab219" },
        { tekst: "Onthouding: regels alleen als scan (Het Ambacht 2009)", vorm: "vlak", kleur: "#8c6d1f" },
        { tekst: "Niet toegestaan", vorm: "vlak", kleur: "#d03b3b" },
        { tekst: "Rekent hier niet: geen plan of geen regels", vorm: "vlak", kleur: "#8a8a86" },
      ];
      if (staat.dsoThema === "voor") return [{ kop: "Vóór DSO: de eerste PoC", items: basis, uitleg: "Eigen downloads van ruimtelijkeplannen.nl, gelaagdheid en regels met de hand. Alleen de gemeente." }];
      if (staat.dsoThema === "met") return [{ kop: "Met DSO: oordeel van de gemeente", items: basis, uitleg: "Plannen, regels en teksten uit het DSO; gelaagdheid afgeleid uit de gegevens; regels gegenereerd in vaste vormen." }];
      if (staat.dsoThema === "alle") return [{ kop: "Met DSO: gemeente, provincie, waterschap en rijk", items: basis, uitleg: "Niet toegestaan zodra één overheid nee zegt. Een vergunningplicht is geen nee." }];
      return [{ kop: "Verschil tussen de sporen (gemeente)", items: [
        { tekst: "Zelfde uitkomst", vorm: "vlak", kleur: "#b4b4b0" },
        { tekst: "DSO-spoor onthoudt zich, eerste PoC beslist", vorm: "vlak", kleur: "#fab219" },
        { tekst: "DSO-spoor beslist, eerste PoC onthoudt zich", vorm: "vlak", kleur: "#01689b" },
        { tekst: "DSO-spoor zegt ja, eerste PoC nee", vorm: "vlak", kleur: "#a90061" },
        { tekst: "DSO-spoor zegt nee, eerste PoC ja", vorm: "vlak", kleur: "#d03b3b" },
        { tekst: "Plan niet in het DSO (Het Ambacht 2009)", vorm: "vlak", kleur: "#8c6d1f" },
      ], uitleg: "Waar het DSO-spoor iets anders zegt dan de eerste PoC." }];
    }
    default:
      return [{ kop: "Welk plan ligt waar", items: [
        { tekst: "Bestemmingsplan", vorm: "vlak", kleur: PLAN_KLEUR.basisplan },
        { tekst: "TAM-plan, vastgesteld", vorm: "vlak", kleur: PLAN_KLEUR.tam },
        { tekst: "TAM-plan, ontwerp", vorm: "vlak", kleur: PLAN_KLEUR["tam-ontwerp"], stippel: true },
        { tekst: "Ondergrondse hoogspanning", vorm: "vlak", kleur: PLAN_KLEUR.facet },
      ], uitleg: "Het plan dat op een plek de regels geeft. Het nieuwste plan ligt bovenop." }];
  }
});

const testpunten = computed(() => bron.testpunten().filter((p) => p.toets));

function seg(event: Event): string {
  const d = (event as CustomEvent).detail;
  return String(d?.value ?? (event.target as HTMLElement).getAttribute("value") ?? (event.target as HTMLInputElement).value ?? "");
}
</script>

<template>
  <div class="kaart" ref="kaartDiv" aria-label="Kaart van de Spoorzone. Klik op een plek om te zien welke regels daar gelden."></div>

  <!-- weergave-wissel staat naast de zoomknoppen, conform origineel (top 10, left 56) -->
  <div class="weergave-wissel">
    <nldd-segmented-control :value="staat.weergave" accessible-label="Weergave" @change="(e) => (staat.weergave = seg(e) as 'kaart' | 'graaf')">
      <nldd-segmented-control-item value="kaart" text="Kaart" icon="map"></nldd-segmented-control-item>
      <nldd-segmented-control-item value="graaf" text="Graaf" icon="graph"></nldd-segmented-control-item>
    </nldd-segmented-control>
  </div>

  <aside class="legenda" aria-label="Kaartlagen en legenda">
    <nldd-text size="xs"><p><strong>Kaartlagen</strong></p></nldd-text>
    <nldd-segmented-control class="thema" size="sm" :value="staat.thema" accessible-label="Thema op de kaart" @change="(e) => (staat.thema = seg(e) as typeof staat.thema)">
      <nldd-segmented-control-item v-for="t in themas" :key="t.id" :value="t.id" :text="t.kort"></nldd-segmented-control-item>
    </nldd-segmented-control>
    <nldd-segmented-control
      v-if="staat.thema === 'dso'"
      class="thema" size="sm" :value="staat.dsoThema" accessible-label="DSO-weergave"
      @change="(e) => (staat.dsoThema = seg(e) as typeof staat.dsoThema)"
    >
      <nldd-segmented-control-item v-for="d in dsoSub" :key="d.id" :value="d.id" :text="d.tekst"></nldd-segmented-control-item>
    </nldd-segmented-control>

    <template v-for="groep of legendaItems" :key="groep.kop">
      <nldd-text size="xs"><p>{{ groep.kop }}</p></nldd-text>
      <nldd-text v-if="groep.uitleg" size="xs" color="secondary"><p>{{ groep.uitleg }}</p></nldd-text>
      <div class="legenda-groep">
        <span v-for="(item, i) in groep.items" :key="i" class="legenda-item">
          <i v-if="item.vorm === 'vlak'" class="lg-vlak" :class="{ sc: item.kleur === '#42145f' }"
             :style="{ background: item.stippel ? 'transparent' : item.kleur, borderColor: item.kleur, borderStyle: item.stippel ? 'dashed' : 'solid' }"></i>
          <i v-else-if="item.vorm === 'lijn'" class="lg-lijn" :style="{ borderTopColor: item.kleur, borderTopStyle: item.stippel ? 'dashed' : 'solid' }"></i>
          <i v-else-if="item.vorm === 'punt'" class="lg-punt"></i>
          <i v-else-if="item.vorm === 'nummer'" class="lg-nummer">1</i>
          <nldd-text size="xs" :text="item.tekst"></nldd-text>
        </span>
      </div>
    </template>

    <nldd-spacer size="4"></nldd-spacer>
    <nldd-checkbox-field
      label="Bouwvlakken (waar een hoofdgebouw mag)"
      :checked="bouwvlakAan"
      @change="(e) => (bouwvlakAan = Boolean((e as CustomEvent).detail?.checked ?? (e.target as HTMLInputElement).checked))"
    ></nldd-checkbox-field>

    <details class="overig" :open="overigOpen" @toggle="(e) => (overigOpen = (e.target as HTMLDetailsElement).open)">
      <summary>
        <nldd-text size="xs" text="Overige tekens"></nldd-text>
      </summary>
      <nldd-text size="xs"><p>Gebied</p></nldd-text>
      <div class="legenda-groep">
        <span class="legenda-item"><i class="lg-lijn" style="borderTop: 2px dashed #154273"></i><nldd-text size="xs" text="Zoekgebied (afgeleid, geen officiële grens)"></nldd-text></span>
      </div>
      <nldd-text size="xs"><p>Plannen</p></nldd-text>
      <div class="legenda-groep">
        <span class="legenda-item"><i class="lg-vlak" :style="{ background: PLAN_KLEUR.basisplan, borderColor: PLAN_KLEUR.basisplan }"></i><nldd-text size="xs" text="Bestemmingsplan"></nldd-text></span>
        <span class="legenda-item"><i class="lg-vlak" :style="{ background: PLAN_KLEUR.tam, borderColor: PLAN_KLEUR.tam }"></i><nldd-text size="xs" text="TAM-plan, vastgesteld"></nldd-text></span>
        <span class="legenda-item"><i class="lg-vlak" :style="{ background: 'transparent', borderColor: PLAN_KLEUR['tam-ontwerp'], borderStyle: 'dashed' }"></i><nldd-text size="xs" text="TAM-plan, ontwerp"></nldd-text></span>
        <span class="legenda-item"><i class="lg-vlak" :style="{ background: PLAN_KLEUR.facet, borderColor: PLAN_KLEUR.facet }"></i><nldd-text size="xs" text="Ondergrondse hoogspanning"></nldd-text></span>
      </div>
      <nldd-text size="xs"><p>Op het gekozen punt</p></nldd-text>
      <div class="legenda-groep">
        <span class="legenda-item"><i class="lg-punt"></i><nldd-text size="xs" text="Gekozen punt"></nldd-text></span>
        <span class="legenda-item"><i class="lg-vlak" :style="{ background: '#e17000', borderColor: '#e17000' }"></i><nldd-text size="xs" text="Bestemming of locatie"></nldd-text></span>
        <span class="legenda-item"><i class="lg-vlak" style="background: transparent; borderColor: #000; borderStyle: dashed"></i><nldd-text size="xs" text="Bouwvlak"></nldd-text></span>
        <span class="legenda-item"><i class="lg-nummer">1</i><nldd-text size="xs" text="Testpunt"></nldd-text></span>
      </div>
    </details>

    <nldd-text v-if="staat.vakFeitenVoortgang.klaar < staat.vakFeitenVoortgang.totaal" size="xs" color="secondary">
      <p>Kaartfeiten afleiden: {{ staat.vakFeitenVoortgang.klaar }}/{{ staat.vakFeitenVoortgang.totaal }} vakken…</p>
    </nldd-text>
  </aside>

  <!-- attributie conform origineel onderin de kaart -->
  <div class="kaart-attributie">
    Kaart: <a href="https://www.pdok.nl" target="_blank" rel="noopener">PDOK</a>, BRT Achtergrondkaart grijs (Kadaster)
  </div>
</template>
