<script setup lang="ts">
/**
 * Graaf van het besluit — zelfde visuele taal als het origineel (kaders met
 * soorten Bron/Keuze/Regel/Oordeel/Besluit, rijen met toon-accent, legenda,
 * detail-paneel). Inhoud: de live toets op het gekozen punt — punt-feiten,
 * bouwplan + aannames, de bepalende artikelen en het deterministisch
 * eindoordeel over de limiet-artikelen.
 */
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { VueFlow, useVueFlow, Handle, Position, type Node, type Edge } from "@vue-flow/core";
import { Background } from "@vue-flow/background";
import "@vue-flow/core/dist/style.css";
import { staat } from "../domein/bouwplan.ts";
import { bron } from "../bron/bron.ts";
import { lagenOpPunt, sorteerZones } from "../domein/lagen.ts";
import type { ToetsResultaat, ArtikelUitslag } from "../domein/toets.ts";

const { fitView, setNodes, setEdges, zoomIn, zoomOut } = useVueFlow();

const toonAfvallers = ref(false);
const gekozenKader = ref<string | null>(null);

const SOORT_WOORD: Record<string, string> = {
  bron: "Bron", selectie: "Keuze", artikel: "Regel", hub: "Oordeel",
  besluit: "Besluit", open: "Open", afgevallen: "Valt af", samen: "Samen",
};
const TOON_WOORD: Record<string, string> = { ok: "ja", nee: "nee", onbekend: "open", af: "valt af", neutraal: "" };
const UITKOMST_NAAR_TOON: Record<string, string> = {
  toegestaan: "ok", "niet toegestaan": "nee", onthouding: "onbekend", niet: "nee",
};
const STATUS_NAAR_TOON: Record<string, string> = {
  toegestaan: "ok", "niet toegestaan": "nee", onthouding: "onbekend", scenario: "onbekend",
  "tekst-only": "af", engineFout: "onbekend",
};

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
  baan: number;            // 0 gedeeld · 1 zones · 2 artikelen · 3 besluit
  kop: string;
  sub?: string;
  status?: string;
  toon?: string;
  link?: string;
  secties: Sectie[];
}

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
const lagen = computed(() => (staat.selectie ? lagenOpPunt(staat.selectie.rd) : null));

const onderschrift = computed(() => {
  const b = staat.bouwplan;
  if (!staat.selectie || !b) return "";
  const a = Object.values(staat.aannames).filter((v) => v !== "onbekend").length;
  return `RD ${Math.round(staat.selectie.rd[0])}, ${Math.round(staat.selectie.rd[1])} · ${b.lagen} lagen × ${b.meterPerLaag} m = ${Math.round(b.lagen * b.meterPerLaag * 10) / 10} m${a ? ` · ${a} aannames` : ""}`;
});

interface GebouwdeGraaf { nodes: Node[]; edges: Edge[]; kaders: Kader[] }

const graaf = computed<GebouwdeGraaf | null>(() => {
  const r = resultaat.value;
  const lg = lagen.value;
  if (!r || !lg || !staat.selectie) return null;

  const kaders: Kader[] = [];
  const edges: { van: { kader: string; rij?: string }; naar: { kader: string; rij?: string }; toon: string }[] = [];
  const rij = (id: string, naam: string, waarde: string | undefined, toon: string, extra: Partial<Rij> = {}): Rij => ({ id, naam, waarde, toon, ...extra });

  /* Bron: punt + zones */
  const zones = sorteerZones(lg.zones).slice(0, 6);
  const punt: Kader = {
    id: "punt", soort: "bron", baan: 0,
    kop: "Kaart op dit punt",
    sub: `RD ${Math.round(staat.selectie.rd[0])}, ${Math.round(staat.selectie.rd[1])}`,
    secties: [{
      titel: "Gelezen op het punt",
      rijen: [
        rij("tijdelijk", "Tijdelijk deel (bruidschat)", lg.tijdelijkDeel ? "geldt hier" : "geldt hier niet", lg.tijdelijkDeel ? "neutraal" : "neutraal", { uit: true }),
        ...zones.map((z, i) => rij(`zone${i}`, z.naam, "GIO-zone", "neutraal")),
        rij("hits", "Artikelen geraakt", `${r.tellingen.hits} (${r.tellingen.formalized} toetsbaar)`, "neutraal"),
      ],
    }],
  };
  kaders.push(punt);

  /* Bron: bouwplan + aannames */
  const b = staat.bouwplan;
  const scenToon = (v: string) => (v === "ja" ? "nee" : v === "nee" ? "ok" : "onbekend");
  const bouwplan: Kader = {
    id: "bouwplan", soort: "bron", baan: 0,
    kop: "Bouwplan",
    sub: "wat de aanvrager voorstelt",
    secties: [
      {
        titel: "Gelezen uit het bouwplan",
        rijen: [
          rij("lagen", "Lagen", String(b.lagen), "neutraal", { uit: true }),
          rij("hoogte", "Bouwhoogte", `${Math.round(b.lagen * b.meterPerLaag * 10) / 10} m`, "neutraal", { uit: true }),
          rij("woningen", "Woningen", String(b.woningen), "neutraal"),
          rij("type", "Woningtype", b.woningtype, "neutraal"),
        ],
      },
      {
        titel: "Scenario-aannames",
        rijen: [
          rij("strijd", "Strijd met tijdelijk deel", staat.aannames.strijdMetTijdelijkDeel, scenToon(staat.aannames.strijdMetTijdelijkDeel), { uit: true }),
          rij("verbod", "Activiteit onder verbod", staat.aannames.activiteitOnderVerbod, scenToon(staat.aannames.activiteitOnderVerbod), { uit: true }),
        ],
      },
    ],
  };
  kaders.push(bouwplan);

  /* Keuze: zones */
  const zonesKader: Kader = {
    id: "zones", soort: "selectie", baan: 0,
    kop: "Zones en werkingsgebieden",
    sub: `${lg.zones.length} zones raken het punt`,
    secties: [{ titel: "Gelaagdheid", rijen: [
      rij("z-tijdelijk", "Omgevingsplan Eindhoven", "ambtsgebied", "neutraal", { uit: true }),
      ...zones.map((z, i) => rij(`zk${i}`, z.naam, "zone", "neutraal")),
    ] }],
  };
  kaders.push(zonesKader);

  /* Regels: de bepalende artikelen */
  const bepalend = (u: ArtikelUitslag): boolean =>
    ["niet toegestaan", "toegestaan", "onthouding"].includes(u.status) ||
    (u.status === "scenario" && u.soort === "verbod");
  const geselecteerd = r.artikelen.filter(bepalend);
  const limieten = geselecteerd.filter((u) => u.soort === "limiet").slice(0, 8);
  const verboden = geselecteerd.filter((u) => u.soort === "verbod").slice(0, 4);
  const onthoudingen = geselecteerd.filter((u) => u.status === "onthouding").slice(0, 4);

  const artikelKader = (u: ArtikelUitslag): Kader => {
    const toon = STATUS_NAAR_TOON[u.status] ?? "onbekend";
    const takken: NonNullable<Rij["takken"]> = [];
    if (u.status === "scenario") {
      for (const run of u.runs.slice(0, 2)) {
        const velden = Object.entries(run.scenario).map(([k, v]) => `${k.replace(/_/g, " ")}=${v ? "ja" : "nee"}`).join(", ");
        takken.push({ naam: velden, waarde: run.uitslag ?? "open", toon: run.uitslag === "toegestaan" ? "ok" : run.uitslag === "niet toegestaan" ? "nee" : "onbekend" });
      }
    } else if (u.ontbreekt.length) {
      takken.push({ naam: `Ontbreekt: ${u.ontbreekt.join(", ")}`, waarde: "", toon: "onbekend" });
    }
    return {
      id: `art-${u.nummer}`, soort: "artikel", baan: 2,
      kop: "Omgevingsplan Eindhoven",
      sub: `artikel ${u.nummer} — ${u.soort}`,
      status: u.status,
      toon,
      link: u.url,
      secties: [{
        titel: "Regel",
        rijen: [rij(`art-${u.nummer}:regel`, `art. ${u.nummer}`, u.status, toon, { in: true, uit: true, takken: toonAfvallers.value ? takken : undefined })],
      }],
    };
  };

  const regelKaders: Kader[] = [];
  for (const u of [...limieten, ...verboden, ...onthoudingen]) regelKaders.push(artikelKader(u));
  const scenarioTelling = r.tellingen.scenario;
  if (scenarioTelling) {
    regelKaders.push({
      id: "eq-samen", soort: "samen", baan: 2,
      kop: "Equivalentie-artikelen",
      sub: `${scenarioTelling} scenario's doorgerekend`,
      secties: [{
        titel: "Conversie (poc-bp2op)",
        rijen: [rij("eq:regel", "strijd met tijdelijk deel = ja/nee", "scenario", "onbekend", { in: true, uit: true })],
      }],
    });
  }
  kaders.push(...regelKaders);

  /* Besluit */
  const eindToon = r.eindoordeel === "geen belemmering" ? "ok" : r.eindoordeel === "belemmerd" ? "nee" : "onbekend";
  const besluit: Kader = {
    id: "besluit", soort: "besluit", baan: 3,
    kop: "Eindoordeel deterministische artikelen",
    sub: "limiet-artikelen van het omgevingsplan",
    status: r.eindoordeel ?? "onbekend",
    toon: eindToon,
    secties: [{
      titel: "Oordeel",
      rijen: [
        rij("besluit:limiet", "limiet-artikelen", r.eindoordeel ?? "–", eindToon, { in: true, uit: true }),
        rij("besluit:niet", "belemmerd door", r.belemmerdDoor.join(", ") || "—", r.belemmerdDoor.length ? "nee" : "neutraal"),
        rij("besluit:scenario", "scenario's (geen besluit)", `${r.tellingen.scenario} open`, "onbekend", { in: true }),
      ],
    }],
  };
  kaders.push(besluit);

  /* Lijnen */
  const L = (van: { kader: string; rij?: string }, naar: { kader: string; rij?: string }, toon: string) => edges.push({ van, naar, toon });
  L({ kader: "punt" }, { kader: "bouwplan" }, "neutraal");
  L({ kader: "punt" }, { kader: "zones" }, "neutraal");
  for (const k of regelKaders) {
    L({ kader: "zones" }, { kader: k.id }, k.toon ?? "onbekend");
    L({ kader: "bouwplan", rij: k.id.startsWith("eq") ? "strijd" : "hoogte" }, { kader: k.id }, k.toon ?? "onbekend");
    L({ kader: k.id }, { kader: "besluit", rij: k.id.startsWith("eq") ? "besluit:scenario" : "besluit:limiet" }, k.toon ?? "onbekend");
  }

  /* Kolommen */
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
  const artikelen = g.kaders.filter((k) => k.soort === "artikel" || k.soort === "samen").length;
  return `${artikelen} bepalende regels, ${g.edges.length} verwijzingen`;
});

const gekozen = computed(() => graaf.value?.kaders.find((k) => k.id === gekozenKader.value) ?? null);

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
  { toon: "onbekend", tekst: "onbekend, onthouding of scenario" },
  { toon: "af", tekst: "valt af (tekst-only)" },
  { toon: "neutraal", tekst: "gegevens of verwijzing, zonder eigen uitkomst" },
];

function seg(event: Event): string {
  const d = (event as CustomEvent).detail;
  return String(d?.value ?? (event.target as HTMLElement).getAttribute("value") ?? "");
}
</script>

<template>
  <div class="graaftab">
    <div class="graaf-balk">
      <nldd-container layout="row" gap="16" vertical-alignment="center" padding-inline="16" padding-block="8">
        <nldd-title size="display-5" heading-level="2" text="Graaf van de toets" :supporting-text="onderschrift || 'Kies eerst een plek op de kaart'"></nldd-title>
        <nldd-checkbox-field label="Scenario-uitkomsten tonen" :checked="toonAfvallers" @change="(e) => (toonAfvallers = Boolean((e as CustomEvent).detail?.checked ?? (e.target as HTMLInputElement).checked))"></nldd-checkbox-field>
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
      <template v-if="lagen">
        <VueFlow
          v-if="graaf"
          id="eindhoven-graaf"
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
          <nldd-text size="xs" color="secondary"><p>Klik op een kader voor details.</p></nldd-text>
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
            </div>
            <nldd-link v-if="gekozen.link" :href="gekozen.link" target="_blank" rel="noopener">Bron openen</nldd-link>
            <nldd-button appearance="secondary" size="sm" text="Sluiten" @click="gekozenKader = null"></nldd-button>
          </nldd-container>
        </aside>
      </template>
      <nldd-container v-else padding="24" layout="stack" gap="8">
        <nldd-title size="display-4" heading-level="2" text="Nog geen plek gekozen"></nldd-title>
        <nldd-text><p>Ga terug naar de kaart en klik op een plek, of kies een testpunt. De graaf toont dan alle regels die het oordeel daar bepalen.</p></nldd-text>
      </nldd-container>
    </div>
  </div>
</template>
