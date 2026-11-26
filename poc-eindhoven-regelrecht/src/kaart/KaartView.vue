<script setup lang="ts">
/**
 * Kaart — Leaflet met PDOK BRT grijs, het zoekgebied (2×2 km Woensel) als
 * gestippelde lijn, de GIO-zones uit het OW-uitwisselpakket als vlakken,
 * het vakraster van 40 m voor Toets/Uitkomst/Omzetting, testpunten als
 * P-chips en de gekozen punt als gele stip.
 */
import { computed, onMounted, onBeforeUnmount, ref, watch } from "vue";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { bron } from "../bron/bron.ts";
import { staat } from "../domein/bouwplan.ts";
import { rasterStaat, zetRaster, vakFeiten, type Vak } from "../domein/vakken.ts";
import { dsoGridStaat, laadDsoGrid, dsoPuntVoor, vergelijkDsoHit } from "../domein/dso.ts";
import { multipolygonBbox } from "../domein/pip.ts";
import { rdNaarWgs, wgsNaarRd } from "../domein/geo.ts";
import type { GeoJson } from "../bron/bron.ts";

const emit = defineEmits<{ kies: [p: { rd: [number, number]; naam?: string; waarom?: string }] }>();

const kaartDiv = ref<HTMLDivElement | null>(null);
let kaart: L.Map | null = null;

/* ---- kleuren ---- */
const TIJDELIJK_KLEUR = "#275937";
const ZONE_KLEUREN: Record<string, string> = {
  "Attentiezone Waterhuishouding": "#007bc7",
  sportgebied: "#6250d6",
  groengebied: "#2a78d6",
  verkeersgebied: "#8a8a86",
  "maatschappelijk gebied": "#e17000",
  centrumgebied: "#a90061",
  woongebied: "#01689b",
  "beschermingszone archeologie": "#8c6d1f",
  Karakteristiek: "#d52b1e",
};
const UITKOMST_KLEUREN: Record<string, string> = {
  "geen belemmering": "#0ca30c",
  onthouding: "#fab219",
  belemmerd: "#d03b3b",
};
const DSO_KLEUREN = {
  volledig: "#0ca30c",       // extra = 0 en ontbreekt = 0
  klein: "#fab219",          // restant van maximaal 4 artikelen
  groter: "#d03b3b",         // DSO-hit bevat veel niet-geannoteerde regelteksten
  buiten: "#5b7c99",         // DSO kiest geen locaties: buiten het ambtsgebied
  geenPunt: "#8a8a86",       // geen sweep-punt in de buurt
};
const SWEEP_MAX_AFSTAND_M = 450;

const TOETS_TRAPPEN = [
  { tot: 1, tekst: "geen zone-artikelen (alleen ambtsbreed)", kleur: "#b4b4b0" },
  { tot: 4, tekst: "1 tot 3 zone-artikelen", kleur: "#86b6ef" },
  { tot: 8, tekst: "4 tot 7 zone-artikelen", kleur: "#5598e7" },
  { tot: 12, tekst: "8 tot 11 zone-artikelen", kleur: "#2a78d6" },
  { tot: Infinity, tekst: "12 zone-artikelen of meer", kleur: "#104281" },
];

const themas = [
  { id: "plan", kort: "Plan" },
  { id: "toets", kort: "Toets" },
  { id: "uitkomst", kort: "Uitkomst" },
  { id: "omzetting", kort: "Omzetting" },
  { id: "dso", kort: "DSO" },
] as const;

const overigOpen = ref(false);

/* ---- lagen ---- */
let laagZones: L.GeoJSON | null = null;
let laagVakken: L.GeoJSON | null = null;
let laagTestpunten: L.LayerGroup | null = null;
let markeerPunt: L.CircleMarker | null = null;

let _geoCache: { geo: GeoJson; features: GeoJSON.Feature[] } | null = null;

/** GIO-zones als Leaflet-features (RD → WGS84, eenmalig). */
function zoneFeatures(): { geo: GeoJson; features: GeoJSON.Feature[] } {
  if (_geoCache) return _geoCache;
  const geo = bron.geo();
  const namen = bron.locatienaam();
  const features: GeoJSON.Feature[] = [];
  for (const [id, polys] of Object.entries(geo.geometrie)) {
    const coords = polys
      .filter((ringen) => ringen.length)
      .map((ringen) => ringen.map((ring) => ring.map(([x, y]) => { const [lat, lon] = rdNaarWgs([x, y]); return [lon, lat]; })));
    if (!coords.length) continue;
    features.push({
      type: "Feature",
      properties: { id, naam: namen[id] ?? id, tijdelijk: id === geo.tijdelijkDeelRef },
      geometry: coords.length === 1 ? { type: "Polygon", coordinates: coords[0] } : { type: "MultiPolygon", coordinates: coords },
    });
  }
  _geoCache = { geo, features };
  return _geoCache;
}

function zoneKleur(naam: string, tijdelijk: boolean): string {
  if (tijdelijk) return TIJDELIJK_KLEUR;
  const k = naam.toLowerCase();
  for (const [sleutel, kleur] of Object.entries(ZONE_KLEUREN)) {
    if (k.includes(sleutel.toLowerCase())) return kleur;
  }
  return "#8a8a86";
}

function vakKleur(vak: Vak): string | null {
  const f = vak.feiten;
  if (staat.thema === "toets") {
    if (!f) return null;
    return TOETS_TRAPPEN.find((t) => f.zoneHits < t.tot)?.kleur ?? null;
  }
  if (staat.thema === "uitkomst") {
    const label = vak.uitkomst?.label;
    return label ? UITKOMST_KLEUREN[label] : null;
  }
  if (staat.thema === "omzetting") {
    if (!f) return null;
    return f.tijdelijkDeel ? TIJDELIJK_KLEUR : "#b4b4b0";
  }
  if (staat.thema === "dso") {
    if (!f) return null;
    const punt = dsoPuntVoor(vak.rd, SWEEP_MAX_AFSTAND_M);
    if (!punt) return DSO_KLEUREN.geenPunt;
    if ((punt.tellingen?.geselecteerdeLocatieRefs ?? 0) === 0) {
      // de DSO selecteert hier geen enkele locatie: het instrument geldt niet (buiten ambtsgebied)
      return DSO_KLEUREN.buiten;
    }
    // eerlijk vergelijken: offline model op hetzelfde punt als de DSO-hit
    const offlineOpPunt = vakFeiten([punt.x, punt.y]);
    const v = vergelijkDsoHit(punt.artikelen, offlineOpPunt.hits);
    const afwijkend = v.extra.length + v.ontbreekt.length;
    return afwijkend === 0 ? DSO_KLEUREN.volledig : afwijkend <= 4 ? DSO_KLEUREN.klein : DSO_KLEUREN.groter;
  }
  return null;
}

function vernieuwZones(): void {
  if (!kaart) return;
  laagZones?.remove();
  laagZones = null;
  if (staat.thema !== "plan") return;
  const { features } = zoneFeatures();
  laagZones = L.geoJSON(features as never, {
    style: (f) => {
      const p = (f?.properties ?? {}) as { naam?: string; tijdelijk?: boolean };
      const kleur = zoneKleur(p.naam ?? "", Boolean(p.tijdelijk));
      return {
        color: "#fff",
        weight: p.tijdelijk ? 1.6 : 0.6,
        opacity: 0.8,
        fillColor: kleur,
        fillOpacity: p.tijdelijk ? 0.45 : 0.35,
        interactive: false,
      };
    },
    interactive: false,
  }).addTo(kaart);
}

/** Het raster volgt het kaartbeeld: venster uit de viewport, begrensd door de gemeente. */
let _gemeenteBbox: [number, number, number, number] | null = null;
function gemeenteBbox(): [number, number, number, number] {
  if (!_gemeenteBbox) {
    const geo = bron.geo();
    const bxs = Object.values(geo.geometrie).map(multipolygonBbox);
    _gemeenteBbox = [
      Math.min(...bxs.map((b) => b[0])),
      Math.min(...bxs.map((b) => b[1])),
      Math.max(...bxs.map((b) => b[2])),
      Math.max(...bxs.map((b) => b[3])),
    ];
  }
  return _gemeenteBbox;
}

/** Heel Eindhoven in beeld (overzicht voor de raster-thema's zonder puntkeuze). */
function fitGemeente(): void {
  if (!kaart) return;
  const [x0, y0, x1, y1] = gemeenteBbox();
  const hoekLA = rdNaarWgs([x0, y1]);
  const hoekLO = rdNaarWgs([x1, y0]);
  kaart.fitBounds([hoekLA, hoekLO], { padding: [12, 12], animate: false });
}

async function vernieuwRaster(): Promise<void> {
  if (!kaart || !isRasterThema()) return;
  const b = kaart.getBounds();
  const [gx0, gy0, gx1, gy1] = gemeenteBbox();
  const min = wgsNaarRd([b.getSouth(), b.getWest()]);
  const max = wgsNaarRd([b.getNorth(), b.getEast()]);
  await zetRaster([
    Math.max(gx0, min[0]), Math.max(gy0, min[1]),
    Math.min(gx1, max[0]), Math.min(gy1, max[1]),
  ]);
  vernieuwRasterKader();
  vernieuwVakken();
}

function isRasterThema(): boolean {
  return staat.thema === "toets" || staat.thema === "uitkomst" || staat.thema === "omzetting" || staat.thema === "dso";
}

let _rasterKader: L.Polygon | null = null;
function vernieuwRasterKader(): void {
  if (!kaart) return;
  _rasterKader?.remove();
  _rasterKader = null;
  const r = rasterStaat.raster;
  if (!r) return;
  const [x0, y0, x1, y1] = r.bbox;
  const hoeken = [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]].map(([x, y]) => {
    const [la, lo] = rdNaarWgs([x, y]);
    return [la, lo] as [number, number];
  });
  _rasterKader = L.polygon(hoeken, { color: "#154273", weight: 2, dashArray: "6 5", fill: false, interactive: false }).addTo(kaart);
}

function vernieuwVakken(): void {
  if (!kaart) return;
  laagVakken?.remove();
  laagVakken = null;
  if (!isRasterThema()) return;
  const r = rasterStaat.raster;
  if (!r) return;
  const features: GeoJSON.Feature[] = r.vakken
    .map((vak) => ({
      type: "Feature" as const,
      properties: { index: vak.index },
      geometry: { type: "Polygon" as const, coordinates: [vak.ring] },
    }));
  laagVakken = L.geoJSON(features as never, {
    style: (f) => {
      const vak = r.vakken[(f?.properties?.index as number) ?? -1];
      const kleur = vakKleur(vak);
      return kleur
        ? { color: kleur, weight: 0.6, fillColor: kleur, fillOpacity: 0.72, interactive: false }
        : { stroke: false, fill: false };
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
  for (const p of bron.testpunten()) {
    const [lat, lon] = rdNaarWgs(p.rd);
    L.marker([lat, lon], { icon: tpIcoon(p.naam.split(" ")[0]) })
      .addTo(laagTestpunten)
      .on("click", () => emit("kies", { rd: p.rd, naam: p.naam, waarom: p.waarom }));
  }
}

onMounted(() => {
  if (!kaartDiv.value) return;
  const p1 = bron.testpunten().find((p) => p.naam.startsWith("P1"));
  const [lat, lon] = rdNaarWgs(p1?.rd ?? [161132, 386680]);
  kaart = L.map(kaartDiv.value, { zoomControl: true, attributionControl: false }).setView([lat, lon], 15);
  L.tileLayer("https://service.pdok.nl/brt/achtergrondkaart/wmts/v2_0/grijs/EPSG:3857/{z}/{x}/{y}.png", {
    maxZoom: 19,
  }).addTo(kaart);

  bouwTestpunten();
  vernieuwZones();
  if (isRasterThema() && !staat.selectie) {
    // geen punt gekozen: het stadsbeeld is het startbeeld
    fitGemeente();
  }
  if (isRasterThema()) {
    if (staat.thema === "dso") {
      void (async () => {
        await laadDsoGrid();
        await vernieuwRaster();
        vernieuwVakken();
      })();
    } else {
      void vernieuwRaster();
    }
  } else {
    // beginvenster op het zoekgebied: het raster-kader staat er al klaar voor
    const zg = bron.zoekgebied();
    const [x0, y0, x1, y1] = zg.bbox;
    rasterStaat.raster = {
      bbox: [x0, y0, x1, y1],
      stap: zg.vakGrootteM,
      vakken: [],
      versie: 0,
    };
    vernieuwRasterKader();
  }
  zetSelectie(staat.selectie);

  kaart.on("click", (e: L.LeafletMouseEvent) => {
    const rd = wgsNaarRd([e.latlng.lat, e.latlng.lng]);
    emit("kies", { rd: [Math.round(rd[0]), Math.round(rd[1])] });
  });

  // raster volgt het kaartbeeld (gedebounct)
  let timer: ReturnType<typeof setTimeout> | null = null;
  kaart.on("moveend zoomend", () => {
    if (!isRasterThema()) return;
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => void vernieuwRaster(), 450);
  });
});

onBeforeUnmount(() => {
  kaart?.remove();
  kaart = null;
});

watch(() => staat.thema, () => {
  vernieuwZones();
  if (isRasterThema()) {
    if (!staat.selectie) fitGemeente();
    if (staat.thema === "dso") {
      void (async () => {
        await laadDsoGrid();
        await vernieuwRaster();
        vernieuwVakken();
      })();
    } else {
      void vernieuwRaster();
    }
  } else {
    vernieuwVakken();
    vernieuwRasterKader();
  }
});
// zodra het sweep-grid binnen is (na de ophaal), het raster opnieuw kleuren
watch(() => dsoGridStaat.geladen, (v) => {
  if (v) vernieuwVakken();
});
watch(() => staat.simulatie, () => vernieuwVakken());
// bij elke feiten-chunk het raster opnieuw kleuren (progressief opbouwen)
watch(() => rasterStaat.voortgang, () => {
  if (rasterStaat.voortgang.totaal > 0 && rasterStaat.voortgang.klaar % 120 === 0) vernieuwVakken();
  if (rasterStaat.voortgang.klaar >= rasterStaat.voortgang.totaal && rasterStaat.voortgang.totaal > 0) vernieuwVakken();
}, { deep: true });

function zetSelectie(s: { rd: [number, number] } | null): void {
  if (!kaart) return;
  markeerPunt?.remove();
  markeerPunt = null;
  if (!s) return;
  const [lat, lon] = rdNaarWgs(s.rd);
  markeerPunt = L.circleMarker([lat, lon], {
    radius: 7, color: "#000", weight: 2, fillColor: "#ffb612", fillOpacity: 1,
  }).addTo(kaart);
  kaart.setView([lat, lon], 16, { animate: false });
  const paneelBreedte = document.querySelector(".kaartkader .paneel")?.getBoundingClientRect().width ?? 0;
  if (paneelBreedte) kaart.panBy([paneelBreedte / 2, 0], { animate: false });
}

watch(() => staat.selectie, (s) => zetSelectie(s));

/* ---- legenda per thema ---- */
const legendaItems = computed(() => {
  switch (staat.thema) {
    case "toets":
      return [{ kop: "Zone-artikelen die het vak raken", items: TOETS_TRAPPEN.map((t) => ({ tekst: t.tekst, vorm: "vlak", kleur: t.kleur })), uitleg: "Artikelen met expliciet werkingsgebied die hier raken (ambtsbrede artikelen raken bijna elk vak). Raster van 40 m." }];
    case "uitkomst":
      return [{ kop: staat.simulatie ? "Uitkomst van de toets (live herberekend)" : "Uitkomst van de toets", items: [
        { tekst: "Geen belemmering: limiet-artikelen staan het bouwplan toe", vorm: "vlak", kleur: "#0ca30c" },
        { tekst: "Belemmerd: een limiet-artikel zegt nee", vorm: "vlak", kleur: "#d03b3b" },
        { tekst: "Onthouding: alleen scenario's of onbekende gegevens", vorm: "vlak", kleur: "#fab219" },
        { tekst: "Nog niet berekend (start onder Simuleren)", vorm: "vlak", kleur: "#8a8a86" },
      ], uitleg: "Met het bouwplan uit Toets/Simuleren. Deterministische artikelen kleuren; scenario's nooit." }];
    case "omzetting":
      return [{ kop: "Conversie-relevantie (poc-bp2op)", items: [
        { tekst: "Tijdelijk deel geldt hier: bruidschat regels leven, omzet-rijen relevant", vorm: "vlak", kleur: TIJDELIJK_KLEUR },
        { tekst: "Tijdelijk deel geldt hier niet: omzetting ter plaatse afgerond", vorm: "vlak", kleur: "#b4b4b0" },
      ], uitleg: "Waar de gebiedengroep 'ruimtelijke regels tijdelijk deel nog in werking' ligt." }];
    case "dso":
      return [{ kop: "DSO-overeenstemming (live · pre-productie)", items: [
        { tekst: "Volledig: het offline model = de echte DSO-hit op het sweep-punt", vorm: "vlak", kleur: DSO_KLEUREN.volledig },
        { tekst: "Klein restant (max 4 artikelen verschillend)", vorm: "vlak", kleur: DSO_KLEUREN.klein },
        { tekst: "DSO reikt verder dan de geannoteerde regels (ponzachtige tekst zonder zone-annotatie)", vorm: "vlak", kleur: DSO_KLEUREN.groter },
        { tekst: "Buiten ambtsgebied: de DSO kiest hier geen enkele locatie", vorm: "vlak", kleur: DSO_KLEUREN.buiten },
        { tekst: "Geen sweep-punt in de buurt (draai --sweep voor meer dekking)", vorm: "vlak", kleur: DSO_KLEUREN.geenPunt },
      ], uitleg: "De gemeente is met tools/dso_proxy.py --sweep op een raster uitgevraagd bij de DSO (Presenteren, pre-productie); het offline zonekaart-model wordt op hetzelfde sweep-punt vergeleken. Detail: art. 8.4 verschilt structureel (zie Toets-tab)." }];
    default:
      return [{ kop: "Welke zones liggen waar", items: [
        { tekst: "Tijdelijk deel nog in werking (bruidschat hfd 22/23)", vorm: "vlak", kleur: TIJDELIJK_KLEUR },
        { tekst: "Gebiedsaanwijzing of themazone (sport, groen, water, …)", vorm: "vlak", kleur: "#6250d6" },
      ], uitleg: "GIO-zones uit het OW-uitwisselpakket van het omgevingsplan. Het plan geldt overal binnen de gemeente, tenzij het werkingsgebied beperkt is." }];
  }
});

const testpunten = computed(() => bron.testpunten());
const springdoelen = computed(() => bron.springdoelen());

/** Spring naar een zone/wijk: alleen het kaartbeeld verplaatsen, geen punt selecteren. */
function gaNaar(event: Event): void {
  const naam = (event.target as HTMLSelectElement).value;
  const doel = springdoelen.value.find((d) => d.naam === naam);
  if (!doel || !kaart) return;
  const [lat, lon] = rdNaarWgs(doel.rd);
  kaart.setView([lat, lon], 15, { animate: true });
  (event.target as HTMLSelectElement).value = "";
}

async function herlaadGrid(): Promise<void> {
  await laadDsoGrid(true);
  if (isRasterThema()) {
    await vernieuwRaster();
    vernieuwVakken();
  }
}

function seg(event: Event): string {
  const d = (event as CustomEvent).detail;
  return String(d?.value ?? (event.target as HTMLElement).getAttribute("value") ?? (event.target as HTMLInputElement).value ?? "");
}
</script>

<template>
  <div class="kaart" ref="kaartDiv" aria-label="Kaart van Woensel, Eindhoven. Klik op een plek om te zien welke regels daar gelden."></div>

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

    <template v-for="groep of legendaItems" :key="groep.kop">
      <nldd-text size="xs"><p>{{ groep.kop }}</p></nldd-text>
      <nldd-text v-if="groep.uitleg" size="xs" color="secondary"><p>{{ groep.uitleg }}</p></nldd-text>
      <div class="legenda-groep">
        <span v-for="(item, i) in groep.items" :key="i" class="legenda-item">
          <i class="lg-vlak" :style="{ background: item.kleur, borderColor: item.kleur }"></i>
          <nldd-text size="xs" :text="item.tekst"></nldd-text>
        </span>
      </div>
    </template>

    <nldd-spacer size="4"></nldd-spacer>
    <nldd-form-field label="Ga naar zone of wijk">
      <select class="ga-naar" aria-label="Ga naar zone of wijk" @change="gaNaar($event)">
        <option value="">— kies —</option>
        <option v-for="d in springdoelen" :key="d.naam" :value="d.naam">
          {{ d.naam }} ({{ (d.oppervlakM2 / 1e6).toLocaleString("nl-NL", { maximumFractionDigits: 1 }) }} km²)
        </option>
      </select>
    </nldd-form-field>
    <nldd-button size="sm" appearance="secondary" text="Heel Eindhoven (overzicht)" @click="fitGemeente"></nldd-button>
    <nldd-text size="xs" color="secondary">
      <p>
        De toets werkt overal in de gemeente: klik op een willekeurig punt, of spring naar een
        zone. Het raster (thema's Toets, Uitkomst en Omzetting) volgt het kaartbeeld.
      </p>
    </nldd-text>

    <nldd-spacer size="4"></nldd-spacer>
    <details class="overig" :open="overigOpen" @toggle="(e) => (overigOpen = (e.target as HTMLDetailsElement).open)">
      <summary><nldd-text size="xs" text="Overige tekens"></nldd-text></summary>
      <nldd-text size="xs"><p>Gebied</p></nldd-text>
      <div class="legenda-groep">
        <span class="legenda-item"><i class="lg-lijn" style="borderTop: 2px dashed #154273"></i><nldd-text size="xs" text="Rastergebied (volgt het kaartbeeld)"></nldd-text></span>
      </div>
      <nldd-text size="xs"><p>Op het gekozen punt</p></nldd-text>
      <div class="legenda-groep">
        <span class="legenda-item"><i class="lg-punt"></i><nldd-text size="xs" text="Gekozen punt"></nldd-text></span>
        <span class="legenda-item"><i class="lg-nummer">1</i><nldd-text size="xs" text="Testpunt"></nldd-text></span>
      </div>
    </details>

    <nldd-text v-if="rasterStaat.voortgang.klaar < rasterStaat.voortgang.totaal" size="xs" color="secondary">
      <p>Kaartfeiten afleiden: {{ rasterStaat.voortgang.klaar }}/{{ rasterStaat.voortgang.totaal }} vakken ({{ rasterStaat.raster?.stap ?? 40 }} m-raster)…</p>
    </nldd-text>
    <nldd-text v-if="staat.thema === 'dso' && !dsoGridStaat.geladen" size="xs" color="secondary">
      <p>Sweep-grid laden uit de DSO-proxy…</p>
    </nldd-text>
    <template v-if="staat.thema === 'dso' && dsoGridStaat.geladen">
      <nldd-text size="xs" color="secondary">
        <p>Sweep-grid: {{ dsoGridStaat.aantal }} DSO-punten in de cache (vol = 594 bij 500 m-stap). De sweep loopt zuidwest → noordoost; herlaad het grid om nieuwe dekking te zien.</p>
      </nldd-text>
      <nldd-button size="sm" appearance="secondary" :disabled="dsoGridStaat.bezig" :text="dsoGridStaat.bezig ? 'Grid laden…' : 'Sweep-grid herladen'" @click="herlaadGrid"></nldd-button>
    </template>
    <nldd-text size="xs" color="secondary">
      <p>{{ testpunten.length }} testpunten · {{ springdoelen.length }} springdoelen · {{ zoneFeatures().features.length }} GIO-zones geladen</p>
    </nldd-text>
  </aside>

  <div class="kaart-attributie">
    Kaart: <a href="https://www.pdok.nl" target="_blank" rel="noopener">PDOK</a>, BRT Achtergrondkaart grijs (Kadaster)
  </div>
</template>
