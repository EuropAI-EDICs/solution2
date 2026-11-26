<script setup lang="ts">
/**
 * Graaf van het besluit — exacte navolging van het origineel.
 * Kaders (gk-*) met soorten Bron/Keuze/Regel/Oordeel/Besluit/Valt af,
 * rijen met toon-accent, kop-balk met Kolommen/Afvallers/Passend en
 * statistiek, zoom-knoppenbalk linksonder, legenda "Lijnen en rijen"
 * rechtsonder, detail-paneel bij klikken. Lijnen via klassen
 * gl--ok/nee/onbekend/af/neutraal (geen pijlpunten), focus 3,5 px.
 * Maten conform origineel: kader 380 px, kop 60, sectie 22, rij 26,
 * tak 22, tussen 4, onder 10, kolomafstand 140, rijafstand 28.
 */
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { VueFlow, useVueFlow, Handle, Position, type Node, type Edge } from "@vue-flow/core";
import { Background } from "@vue-flow/background";
import "@vue-flow/core/dist/style.css";
import { staat } from "../domein/bouwplan.ts";
import { bron } from "../bron/bron.ts";
import { feitenOpPunt, stapelOpPunt } from "../domein/stapel.ts";
import { artikelVoor } from "../engine/registry.ts";
import type { ToetsResultaat, RegelStap } from "../domein/toets.ts";

const { fitView, setNodes, setEdges, zoomIn, zoomOut } = useVueFlow();

const deel = ref<"beide" | "tijdelijk" | "nieuw">("beide");
const toonAfvallers = ref(true);
const gekozenKader = ref<string | null>(null);

/* ---- soort- en toonwoorden conform origineel ---- */
const SOORT_WOORD: Record<string, string> = {
  bron: "Bron", selectie: "Keuze", artikel: "Regel", hub: "Oordeel",
  besluit: "Besluit", open: "Open", afgevallen: "Valt af", samen: "Samen",
};
const TOON_WOORD: Record<string, string> = { ok: "ja", nee: "nee", onbekend: "open", af: "valt af", neutraal: "" };
const UITKOMST_NAAR_TOON: Record<string, string> = {
  toegestaan: "ok", "niet toegestaan": "nee", onthouding: "onbekend", niet: "nee",
};


/** Deelwaarde (ja/nee/open) van een groep regels uit de stappen van een deel. */
function deelWaarde(stappen: RegelStap[], groep: RegelStap["groep"]): { status: string; toon: string } {
  const relevant = stappen.filter((x) => x.groep === groep);
  if (!relevant.length) return { status: TOON_WOORD.onbekend, toon: "onbekend" };
  let onbekend = false;
  for (const x of relevant) {
    if (x.uitkomst === "niet toegestaan") return { status: "nee", toon: "nee" };
    if (x.uitkomst === null || x.uitkomst === "onthouding") onbekend = true;
  }
  return onbekend ? { status: TOON_WOORD.onbekend, toon: "onbekend" } : { status: "ja", toon: "ok" };
}

const YS = { breedte: 380, kop: 60, sectie: 22, rij: 26, tak: 22, onder: 10, tussen: 4 };
const XS = 140;
const ZS = 28;

interface Rij {
  id: string;
  naam: string;
  waarde?: string;
  toon: string;
  in?: boolean;
  uit?: boolean;
  uitleg?: string;
  takken?: { naam: string; waarde?: string; toon: string }[];
}
interface Sectie { titel: string; rijen: Rij[] }
interface Kader {
  id: string;
  soort: string;
  baan: number;            // 0 gedeeld · 1 tijdelijk · 2 nieuw · 3 besluit
  kop: string;
  sub?: string;
  status?: string;
  toon?: string;
  link?: string;
  secties: Sectie[];
}

/** Hoogte van een kader conform de originele maatvoering. */
function kaderHoogte(k: Kader): number {
  let h = YS.kop;
  for (const s of k.secties) {
    h += YS.sectie;
    for (const r of s.rijen) h += YS.rij + (r.takken?.length ?? 0) * YS.tak;
    h += YS.tussen;
  }
  return h + YS.onder;
}

const resultaat = computed(() => staat.toetsResultaat as ToetsResultaat | null);
const stapel = computed(() => (staat.selectie ? stapelOpPunt(staat.selectie.rd) : null));
const feiten = computed(() => (stapel.value ? feitenOpPunt(stapel.value) : null));

const aannamesGeteld = computed(
  () =>
    [staat.aannames.welstand, staat.aannames.bodem, staat.aannames.parkeren, staat.aannames.overigeGegevens].filter((a) => a !== "onbekend").length +
    (staat.aannames.funderingsdiepteM != null ? 1 : 0),
);

const onderschrift = computed(() => {
  const b = staat.bouwplan;
  if (!staat.selectie || !b) return "";
  return `RD ${Math.round(staat.selectie.rd[0])}, ${Math.round(staat.selectie.rd[1])} · ${b.lagen} lagen × ${b.meterPerLaag} m = ${Math.round(b.lagen * b.meterPerLaag * 10) / 10} m, ${b.woningtype}, ${b.woningen} woningen${aannamesGeteld.value ? ` · ${aannamesGeteld.value} aannames` : ""}`;
});

/* ---- kaders opbouwen uit de toets ---- */
interface GebouwdeGraaf { nodes: Node[]; edges: Edge[]; kaders: Kader[] }

const graaf = computed<GebouwdeGraaf | null>(() => {
  const r = resultaat.value;
  const st = stapel.value;
  const f = feiten.value;
  if (!r || !st || !f || !staat.selectie) return null;

  const kaders: Kader[] = [];
  const edges: { van: { kader: string; rij?: string }; naar: { kader: string; rij?: string }; toon: string }[] = [];
  const demoArt = bron.demo().artikelen;
  const rij = (id: string, naam: string, waarde: string | undefined, toon: string, extra: Partial<Rij> = {}): Rij => ({ id, naam, waarde, toon, ...extra });

  /* Bron: kaart */
  const maxHoogte = f.maatvoering.find((m) => m.type.startsWith("maximum bouwhoogte"));
  const kaart: Kader = {
    id: "kaart", soort: "bron", baan: 0,
    kop: "Kaart op dit punt",
    sub: `RD ${Math.round(staat.selectie.rd[0])}, ${Math.round(staat.selectie.rd[1])}`,
    secties: [{
      titel: "Gelezen op het punt",
      rijen: [
        rij("bestemming", "Bestemming", f.bestemming ? `${f.bestemming.naam}${f.bestemming.artikel ? ` (art. ${f.bestemming.artikel})` : ""}` : "–", "neutraal"),
        rij("bouwvlak", "Bouwvlak", f.bouwvlak ? "binnen" : "erbuiten", f.bouwvlak ? "ok" : "nee"),
        rij("hoogte", "Max. bouwhoogte", maxHoogte?.waarde != null ? `${maxHoogte.waarde} m` : undefined, maxHoogte?.waarde != null ? "ok" : "onbekend", { takken: maxHoogte?.waarde == null ? [{ naam: "geen maatvoering op de kaart", toon: "onbekend" }] : undefined }),
        rij("aanduiding", "Bouwaanduiding", f.bouwaanduiding ?? undefined, f.bouwaanduiding ? "ok" : "onbekend"),
        rij("gebied", "Gebiedsaanduiding", f.gebiedsaanduiding ?? "geen", "neutraal"),
      ],
    }],
  };
  kaders.push(kaart);

  /* Bron: bouwplan + aannames */
  const b = staat.bouwplan;
  const aannameToon = (v: string) => (v === "gunstig" ? "ok" : v === "ongunstig" ? "nee" : "onbekend");
  const bouwplan: Kader = {
    id: "bouwplan", soort: "bron", baan: 0,
    kop: "Bouwplan",
    sub: "wat de aanvrager voorstelt",
    secties: [
      {
        titel: "Gelezen uit het bouwplan",
        rijen: [
          rij("lagen", "Lagen", String(b.lagen), "neutraal", { uit: true }),
          rij("hoogte", "Hoogte", `${Math.round(b.lagen * b.meterPerLaag * 10) / 10} m`, "neutraal", { uit: true }),
          rij("woningen", "Woningen", String(b.woningen), "neutraal"),
          rij("type", "Woningtype", b.woningtype, "neutraal"),
        ],
      },
      {
        titel: "Aannames",
        rijen: [
          rij("welstand", "Welstand", staat.aannames.welstand === "onbekend" ? TOON_WOORD.onbekend : staat.aannames.welstand, aannameToon(staat.aannames.welstand), { uit: true }),
          rij("bodem", "Bodem", staat.aannames.bodem === "onbekend" ? TOON_WOORD.onbekend : staat.aannames.bodem, aannameToon(staat.aannames.bodem), { uit: true }),
          rij("parkeren", "Parkeren", staat.aannames.parkeren === "onbekend" ? TOON_WOORD.onbekend : staat.aannames.parkeren, aannameToon(staat.aannames.parkeren), { uit: true }),
          rij("overig", "Overige gegeven-artikelen", staat.aannames.overigeGegevens === "onbekend" ? TOON_WOORD.onbekend : staat.aannames.overigeGegevens, aannameToon(staat.aannames.overigeGegevens), { uit: true }),
          ...(staat.aannames.funderingsdiepteM != null ? [rij("fundering", "Funderingsdiepte", `${staat.aannames.funderingsdiepteM} m`, staat.aannames.funderingsdiepteM >= 30 ? "nee" : "ok", { uit: true })] : []),
        ],
      },
    ],
  };
  kaders.push(bouwplan);

  /* Keuze: plannen op dit punt */
  const plannenRijen: Rij[] = [];
  if (st.tam) plannenRijen.push(rij("tam", st.tam.naam, "vastgesteld TAM", "neutraal", { uit: true }));
  if (st.basisplan) plannenRijen.push(rij("basis", st.basisplan.naam, "basisplan", "neutraal", { uit: true }));
  for (const d of st.daarbovenop.slice(0, 4)) plannenRijen.push(rij(`op${d.kop.slice(0, 12)}`, d.bron, d.kop, "neutraal"));
  if (st.beoogd) plannenRijen.push(rij("beoogd", st.beoogd.naam, "beoogd", "onbekend", { uit: true }));
  const plannen: Kader = { id: "plannen", soort: "selectie", baan: 0, kop: "Plannen op dit punt", sub: `${st.tam ? st.tam.naam : st.basisplan?.naam ?? "—"}`, secties: [{ titel: "Gelaagdheid", rijen: plannenRijen.length ? plannenRijen : [rij("geen", "geen plannen op dit punt", "–", "neutraal")] }] };
  kaders.push(plannen);

  /* Regels: tijdelijk deel (paraplu + bestemming + 22.29) */
  const toonTijdelijk = deel.value !== "nieuw";
  const toonNieuw = deel.value !== "tijdelijk";

  const maakArtikelKader = (stap: RegelStap, baan: number): Kader | null => {
    const [regelingSelector, nummer] = stap.selector.split("|");
    const info = demoArt[stap.selector];
    const treffer = artikelVoor(regelingSelector, nummer);
    const toon = stap.uitkomst ? UITKOMST_NAAR_TOON[stap.uitkomst] ?? "onbekend" : "onbekend";
    const isEindoordeel = stap.selector.includes("22.29");
    const kaderId = isEindoordeel ? "hub" : `${baan === 1 ? "t" : "n"}-${stap.selector}`;
    const k: Kader = {
      id: kaderId,
      soort: isEindoordeel ? "hub" : "artikel",
      baan,
      kop: info?.rt ?? regelingSelector,
      sub: `artikel ${nummer}${info?.t ? ` — ${info.t}` : ""}`,
      status: stap.uitkomst ?? "onbekend",
      toon,
      link: treffer?.artikel.url ?? info ? treffer?.artikel.url ?? undefined : undefined,
      secties: [
        {
          titel: "Regel",
          rijen: [
            rij(`${kaderId}:regel`, info?.t ?? "regel", stap.uitkomst ?? TOON_WOORD.onbekend, toon, {
              takken: stap.ontbreekt.length ? [{ naam: `Ontbreekt: ${stap.ontbreekt.join(", ")}`, toon }] : undefined,
            }),
          ],
        },
      ],
    };
    if (isEindoordeel) {
      k.secties = [
        {
          titel: "Invoer",
          rijen: [
            (() => { const d = deelWaarde(r.tijdelijk.stappen, "bouwregels"); return rij("hub:in:bouwregels_ter_plaatse_voldaan", "bouwregels ter plaatse voldaan", d.status, d.toon, { in: true }); })(),
            (() => { const d = deelWaarde(r.tijdelijk.stappen, "gebruiksregels"); return rij("hub:in:gebruiksregels_ter_plaatse_voldaan", "gebruiksregels ter plaatse voldaan", d.status, d.toon, { in: true }); })(),
            (() => { const d = deelWaarde(r.tijdelijk.stappen, "aanvullend"); return rij("hub:in:aanvullende_regels_ter_plaatse_voldaan", "aanvullende regels ter plaatse voldaan", d.status, d.toon, { in: true }); })(),
            rij("hub:in:welstand", "welstandsoordeel", staat.aannames.welstand === "onbekend" ? TOON_WOORD.onbekend : staat.aannames.welstand, aannameToon(staat.aannames.welstand), { in: true }),
            rij("hub:in:bodem", "bodemgegevens", staat.aannames.bodem === "onbekend" ? TOON_WOORD.onbekend : staat.aannames.bodem, aannameToon(staat.aannames.bodem), { in: true }),
          ],
        },
        {
          titel: "Oordeel",
          rijen: [rij("hub:uit", "omgevingsvergunning wordt verleend", r.tijdelijk.uitkomst ?? TOON_WOORD.onbekend, r.tijdelijk.uitkomst ? UITKOMST_NAAR_TOON[r.tijdelijk.uitkomst] ?? "onbekend" : "onbekend", { uit: true })],
        },
      ];
    }
    return k;
  };

  const tijdelijkKaders: Kader[] = [];
  if (toonTijdelijk) {
    for (const stap of r.tijdelijk.stappen) {
      if (stap.uitkomst === null && !toonAfvallers.value) continue;
      const k = maakArtikelKader(stap, 1);
      if (k) tijdelijkKaders.push(k);
    }
    if (r.tijdelijk.status === "buiten-toepassing") {
      tijdelijkKaders.push({
        id: "t-uit", soort: "afgevallen", baan: 1,
        kop: "Tijdelijk deel buiten toepassing", sub: r.tijdelijk.reden ?? "",
        secties: [{ titel: "Reden", rijen: [rij("t-uit:r", "bestemmingsplannen gelden hier niet", "valt af", "af")] }],
      });
    }
  }
  const nieuwKaders: Kader[] = [];
  if (toonNieuw) {
    for (const stap of r.nieuw.stappen) {
      if (stap.uitkomst === null && !toonAfvallers.value) continue;
      const k = maakArtikelKader(stap, 2);
      if (k) nieuwKaders.push(k);
    }
    if (!r.nieuw.stappen.length) {
      nieuwKaders.push({
        id: "n-geen", soort: "afgevallen", baan: 2,
        kop: "Nieuw deel: geen regels over bouwen",
        sub: r.nieuw.reden ?? "",
        secties: [{ titel: "Reden", rijen: [rij("n-geen:r", "afdeling 5.3 gereserveerd / geen TAM", "valt af", "af")] }],
      });
    }
  }
  kaders.push(...tijdelijkKaders, ...nieuwKaders);

  /* Besluit */
  const besluit: Kader = {
    id: "besluit", soort: "besluit", baan: 3,
    kop: "Besluit omgevingsvergunning bouwen",
    sub: toonTijdelijk ? "omgevingsplan, artikel 22.29" : "nieuw deel (TAM)",
    status: (toonTijdelijk ? r.tijdelijk.uitkomst : r.nieuw.uitkomst) ?? "onbekend",
    toon: (toonTijdelijk ? r.tijdelijk.uitkomst : r.nieuw.uitkomst) ? UITKOMST_NAAR_TOON[(toonTijdelijk ? r.tijdelijk.uitkomst : r.nieuw.uitkomst)!] ?? "onbekend" : "onbekend",
    secties: [{
      titel: "Oordeel",
      rijen: [
        rij("besluit:t", "tijdelijk deel", r.tijdelijk.uitkomst ?? "–", r.tijdelijk.uitkomst ? UITKOMST_NAAR_TOON[r.tijdelijk.uitkomst] ?? "onbekend" : "neutraal", { in: true }),
        rij("besluit:n", "nieuw deel", r.nieuw.uitkomst ?? "–", r.nieuw.uitkomst ? UITKOMST_NAAR_TOON[r.nieuw.uitkomst] ?? "onbekend" : "neutraal", { in: true }),
        rij("besluit:uit", "eindoordeel", (toonTijdelijk ? r.tijdelijk.uitkomst : r.nieuw.uitkomst) ?? TOON_WOORD.onbekend, (toonTijdelijk ? r.tijdelijk.uitkomst : r.nieuw.uitkomst) ? UITKOMST_NAAR_TOON[(toonTijdelijk ? r.tijdelijk.uitkomst : r.nieuw.uitkomst)!] ?? "onbekend" : "onbekend", { uit: true }),
      ],
    }],
  };
  kaders.push(besluit);

  /* Lijnen */
  const L = (van: { kader: string; rij?: string }, naar: { kader: string; rij?: string }, toon: string) => edges.push({ van, naar, toon });
  L({ kader: "kaart" }, { kader: "bouwplan" }, "neutraal");
  L({ kader: "kaart" }, { kader: "plannen" }, "neutraal");
  for (const k of tijdelijkKaders) {
    if (k.soort === "artikel") {
      L({ kader: "bouwplan", rij: "hoogte" }, { kader: k.id }, k.toon ?? "onbekend");
      L({ kader: k.id }, { kader: "hub", rij: "hub:in:bouwregels_ter_plaatse_voldaan" }, k.toon ?? "onbekend");
    } else if (k.soort === "hub") {
      // hub zelf
    } else {
      L({ kader: "bouwplan" }, { kader: k.id }, "af");
    }
  }
  for (const k of nieuwKaders) {
    if (k.soort === "artikel") L({ kader: "bouwplan", rij: "hoogte" }, { kader: k.id }, k.toon ?? "onbekend");
    else L({ kader: "bouwplan" }, { kader: k.id }, "af");
    L({ kader: k.id }, { kader: "besluit", rij: "besluit:n" }, k.soort === "artikel" ? k.toon ?? "onbekend" : "af");
  }
  if (toonTijdelijk && tijdelijkKaders.some((k) => k.id === "hub")) {
    L({ kader: "hub", rij: "hub:uit" }, { kader: "besluit", rij: "besluit:t" }, r.tijdelijk.uitkomst ? UITKOMST_NAAR_TOON[r.tijdelijk.uitkomst] ?? "onbekend" : "onbekend");
  }
  L({ kader: "bouwplan", rij: "welstand" }, { kader: "hub", rij: "hub:in:welstand" }, aannameToon(staat.aannames.welstand));
  L({ kader: "bouwplan", rij: "bodem" }, { kader: "hub", rij: "hub:in:bodem" }, aannameToon(staat.aannames.bodem));

  /* Kolommen: gedeeld 0 · tijdelijk 1 · nieuw 2 · besluit 3, verticaal gecentreerd */
  const kolommen = new Map<number, Kader[]>();
  for (const k of kaders) {
    if (!kolommen.has(k.baan)) kolommen.set(k.baan, []);
    kolommen.get(k.baan)!.push(k);
  }
  const kolomHoogten = [...kolommen.values()].map((ks) => ks.reduce((som, k) => som + kaderHoogte(k) + ZS, 0));
  const langste = Math.max(...kolomHoogten);
  const nodes: Node[] = [];
  for (const [kolom, ks] of [...kolommen.entries()].sort((a, b) => a[0] - b[0])) {
    const hoogte = ks.reduce((som, k) => som + kaderHoogte(k) + ZS, 0);
    let y = (langste - hoogte) / 2;
    for (const k of ks) {
      const h = kaderHoogte(k);
      nodes.push({
        id: k.id, type: "kader", position: { x: kolom * (YS.breedte + XS), y }, data: k,
        style: { width: `${YS.breedte}px`, height: `${h}px` }, draggable: true,
      });
      y += h + ZS;
    }
  }
  const edgeLijst: Edge[] = edges.map((e, i) => ({
    id: `l${i}`,
    source: e.van.kader, target: e.naar.kader,
    sourceHandle: e.van.rij ? `uit:${e.van.rij}` : "kop-uit",
    targetHandle: e.naar.rij ? `in:${e.naar.rij}` : "kop-in",
    class: `gl gl--${e.toon}${gekozenKader.value && (e.van.kader === gekozenKader.value || e.naar.kader === gekozenKader.value) ? " gl--focus" : ""}`,
  }));
  return { nodes, edges: edgeLijst, kaders };
});

const statistiek = computed(() => {
  const g = graaf.value;
  if (!g) return "";
  const artikelen = g.kaders.filter((k) => k.soort === "artikel" || k.soort === "hub").length;
  const afgevallen = g.kaders.filter((k) => k.soort === "afgevallen").length;
  return `${artikelen} artikelen, ${g.edges.length} verwijzingen${toonAfvallers.value && afgevallen ? `, ${afgevallen} afgevallen opties` : ""}`;
});

const gekozen = computed(() => graaf.value?.kaders.find((k) => k.id === gekozenKader.value) ?? null);

/* ---- lifecycle: store-vervanging + betrouwbare fitView ---- */
async function passendNu(): Promise<void> {
  await nextTick();
  fitView({ padding: 0.06, duration: 200 });
  setTimeout(() => fitView({ padding: 0.06, duration: 0 }), 450);
}
onMounted(() => {
  passendNu();
  setTimeout(passendNu, 900);
});
watch(graaf, (g) => {
  if (!g) return;
  setNodes(g.nodes.map((n) => ({ ...n })));
  setEdges(g.edges.map((e) => ({ ...e })));
  setTimeout(passendNu, 120);
});

function opKaderKlik(data: Kader): void {
  gekozenKader.value = gekozenKader.value === data.id ? null : data.id;
}
function opVlakKlik(): void {
  gekozenKader.value = null;
}

const LEGENDA = [
  { toon: "ok", tekst: "waar, toegestaan" },
  { toon: "nee", tekst: "onwaar, niet toegestaan" },
  { toon: "onbekend", tekst: "onbekend, onthouding" },
  { toon: "af", tekst: "valt af" },
  { toon: "neutraal", tekst: "gegevens of verwijzing, zonder eigen uitkomst" },
];

function seg(event: Event): string {
  const d = (event as CustomEvent).detail;
  return String(d?.value ?? (event.target as HTMLElement).getAttribute("value") ?? (event.target as HTMLInputElement).value ?? "");
}
</script>

<template>
  <div class="graaftab">
    <div class="graaf-balk">
      <nldd-container layout="row" gap="16" vertical-alignment="center" padding-inline="16" padding-block="8">
        <nldd-title size="display-5" heading-level="2" text="Graaf van het besluit" :supporting-text="onderschrift || 'Kies eerst een plek op de kaart'"></nldd-title>
        <nldd-segmented-control size="sm" :value="deel" accessible-label="Kolommen" @change="(e) => (deel = seg(e) as 'beide' | 'tijdelijk' | 'nieuw')">
          <nldd-segmented-control-item value="beide" text="Beide"></nldd-segmented-control-item>
          <nldd-segmented-control-item value="tijdelijk" text="Tijdelijk"></nldd-segmented-control-item>
          <nldd-segmented-control-item value="nieuw" text="Nieuw"></nldd-segmented-control-item>
        </nldd-segmented-control>
        <nldd-checkbox-field label="Afvallers tonen" :checked="toonAfvallers" @change="(e) => (toonAfvallers = Boolean((e as CustomEvent).detail?.checked ?? (e.target as HTMLInputElement).checked))"></nldd-checkbox-field>
        <nldd-button size="sm" appearance="neutral-tinted" start-icon="fit-to-view" text="Passend" @click="passendNu"></nldd-button>
        <nldd-text size="xs" color="secondary"><p>{{ resultaat ? statistiek : "" }}</p></nldd-text>
      </nldd-container>
    </div>

    <div class="weergave-wissel">
      <nldd-segmented-control :value="staat.weergave" accessible-label="Weergave" @change="(e) => (staat.weergave = seg(e) as 'kaart' | 'graaf')">
        <nldd-segmented-control-item value="kaart" text="Kaart" icon="map"></nldd-segmented-control-item>
        <nldd-segmented-control-item value="graaf" text="Graaf" icon="graph"></nldd-segmented-control-item>
      </nldd-segmented-control>
    </div>

    <div class="graaf-vlak">
      <template v-if="stapel">
        <VueFlow
          v-if="graaf"
          id="spoorzone-graaf"
          :nodes="graaf.nodes"
          :edges="graaf.edges"
          :min-zoom="0.08"
          :max-zoom="2"
          :nodes-connectable="false"
          :elevate-edges-on-select="false"
          fit-view-on-init
          @node-click="({ node }) => opKaderKlik(node.data as Kader)"
          @pane-click="opVlakKlik"
        >
          <Background :gap="20" :size="1" pattern-color="light-dark(#d8d8d8, #81818a)"></Background>
          <template #node-kader="{ data }">
            <div :class="['gk', `gk--${data.soort}`, data.toon ? `gk--toon-${data.toon}` : '']">
              <Handle id="kop-in" type="target" :position="Position.Left" class="gk-kophandle" />
              <div class="gk-kop" :title="data.kop">
                <div class="gk-kopregel">
                  <span class="gk-soort">{{ SOORT_WOORD[data.soort] ?? data.soort }}</span>
                  <span v-if="data.status" :class="['gk-status', `gk-toon-${data.toon}`]">{{ data.status }}</span>
                  <a v-if="data.link" class="gk-link" :href="data.link" target="_blank" rel="noopener" title="Bron openen" @click.stop>bron ↗</a>
                </div>
                <div class="gk-titel">{{ data.kop }}</div>
                <div v-if="data.sub" class="gk-sub">{{ data.sub }}</div>
              </div>
              <Handle id="kop-uit" type="source" :position="Position.Right" class="gk-kophandle" />
              <div v-for="s in data.secties" :key="s.titel" class="gk-sectie">
                <div class="gk-sectietitel">{{ s.titel }}</div>
                <template v-for="r in s.rijen" :key="r.id">
                  <div :class="['gk-rij', `gk-rij--${r.toon}`]" :title="[r.naam, r.uitleg].filter(Boolean).join(' — ')">
                    <Handle v-if="r.in" :id="`in:${r.id}`" type="target" :position="Position.Left" />
                    <span class="gk-naam">{{ r.naam }}</span>
                    <span v-if="r.waarde !== '' && r.waarde != null" :class="['gk-waarde', `gk-toon-${r.toon}`]">{{ r.waarde || TOON_WOORD[r.toon] }}</span>
                    <Handle v-if="r.uit" :id="`uit:${r.id}`" type="source" :position="Position.Right" />
                  </div>
                  <div v-for="(t, ti) in r.takken ?? []" :key="`${r.id}-t${ti}`" :class="['gk-tak', `gk-rij--${t.toon}`]" :title="t.naam">
                    <span class="gk-naam">↳ {{ t.naam }}</span>
                    <span :class="['gk-waarde', `gk-toon-${t.toon}`]">{{ t.waarde }}</span>
                  </div>
                </template>
              </div>
            </div>
          </template>
        </VueFlow>

        <nldd-button-bar class="graaf-zoom" appearance="neutral-tinted">
          <nldd-icon-button icon="add" text="Inzoomen" @click="zoomIn()"></nldd-icon-button>
          <nldd-icon-button icon="remove" text="Uitzoomen" @click="zoomOut()"></nldd-icon-button>
          <nldd-button-bar-divider></nldd-button-bar-divider>
          <nldd-icon-button icon="fit-to-view" text="Alles in beeld" @click="passendNu"></nldd-icon-button>
        </nldd-button-bar>

        <div class="graaf-legenda" aria-label="Legenda van de graaf">
          <nldd-text size="xs"><p><strong>Lijnen en rijen</strong></p></nldd-text>
          <span v-for="l in LEGENDA" :key="l.toon" class="lg">
            <svg :class="['lg-lijn', `lg--${l.toon}`]" width="26" height="8" aria-hidden="true"><line x1="1" y1="4" x2="25" y2="4"></line></svg>
            <nldd-text size="xs"><p>{{ l.tekst }}</p></nldd-text>
          </span>
          <nldd-text size="xs" color="secondary"><p>Klik op een kader voor de volledige tekst.</p></nldd-text>
        </div>

        <aside v-if="gekozen" class="graaf-detail" aria-label="Details van het gekozen kader">
          <nldd-container padding="16" layout="stack" gap="12">
            <nldd-text size="xs" color="secondary"><p>{{ SOORT_WOORD[gekozen.soort] ?? gekozen.soort }}</p></nldd-text>
            <nldd-title size="display-5" heading-level="3" :text="gekozen.kop" :supporting-text="gekozen.sub"></nldd-title>
            <div v-for="s in gekozen.secties" :key="s.titel" class="gk-sectie gk-detail-sectie">
              <div class="gk-sectietitel">{{ s.titel }}</div>
              <div v-for="r in s.rijen" :key="r.id" :class="['gk-rij', `gk-rij--${r.toon}`]">
                <span class="gk-naam">{{ r.naam }}</span>
                <span v-if="r.waarde" :class="['gk-waarde', `gk-toon-${r.toon}`]">{{ r.waarde }}</span>
              </div>
              <div v-for="(r, ri) in s.rijen.filter(x => x.takken?.length)" :key="'t' + ri">
                <div v-for="(t, ti) in r.takken" :key="ti" class="gk-tak" :class="`gk-rij--${t.toon}`">↳ {{ t.naam }}</div>
              </div>
            </div>
            <nldd-link v-if="gekozen.link" :href="gekozen.link" target="_blank" rel="noopener">Bron openen</nldd-link>
            <nldd-button appearance="secondary" size="sm" text="Sluiten" @click="gekozenKader = null"></nldd-button>
          </nldd-container>
        </aside>
      </template>
      <nldd-container v-else padding="24" layout="stack" gap="8">
        <nldd-title size="display-4" heading-level="2" text="Nog geen plek gekozen"></nldd-title>
        <nldd-text><p>Ga terug naar de kaart en klik op een plek, of kies een testpunt. De graaf toont dan alle regels die het besluit daar bepalen.</p></nldd-text>
      </nldd-container>
    </div>
  </div>
</template>
