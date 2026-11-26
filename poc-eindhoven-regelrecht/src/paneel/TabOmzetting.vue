<script setup lang="ts">
/**
 * Tab "Omzetting": het poc-bp2op-spoor op dit punt — welke bronregels uit het
 * tijdelijk deel (bruidschat hfd 22/23) en doelregels (hfd 1–21) hier leven,
 * welke omzettabel-rijen ze koppelen en wat de conversie-gereedheid is.
 * Kerncijfers uit de canonieke run; de jurist blijft altijd op de knoppen (MC-6).
 */
import { computed, ref } from "vue";
import { bron, type OmzetRij } from "../bron/bron.ts";
import { staat, openInfo } from "../domein/bouwplan.ts";
import { lagenOpPunt } from "../domein/lagen.ts";
import { artikel } from "../engine/registry.ts";
import { OMZET_STATUS_LABEL } from "../domein/vergelijk.ts";

const delen = [
  { id: "punt", tekst: "Op dit punt" },
  { id: "kerncijfers", tekst: "Kerncijfers" },
] as const;
const deel = ref<"punt" | "kerncijfers">("punt");

const omzetting = computed(() => bron.omzetting());
const kern = computed(() => omzetting.value.kerncijfers);

const lagen = computed(() => (staat.selectie ? lagenOpPunt(staat.selectie.rd) : null));

const doelregelBijArtikel = computed(() => {
  const map = new Map<string, string>();
  for (const [id, d] of Object.entries(omzetting.value.doelregels)) {
    const a = d.locator?.artikel;
    if (a && !map.has(a)) map.set(a, id);
  }
  return map;
});

const rijPerBron = computed(() => {
  const map = new Map<string, OmzetRij>();
  for (const r of omzetting.value.rijen) map.set(r.bronRegelId, r);
  return map;
});

interface OmzetView {
  bronId: string;
  bronArtikel: string;
  bronLabel: string;
  bronTekst: string;
  status: string;
  needsHumanReden: string | null;
  doelIds: { id: string; band: string; score: number }[];
  rijId: string;
}

/** Omzet-rijen die op dit punt leven: bronregels uit geraakte 22.x-artikelen
 *  plus rijen die naar geraakte doelregels (hfd 1–21) suggereren. */
const rijenOpPunt = computed<OmzetView[]>(() => {
  if (!lagen.value) return [];
  const hits = new Set(lagen.value.hits);
  const uit: OmzetView[] = [];
  const gezien = new Set<string>();
  // 1. geraakte bronregels (tijdelijk deel): hun eigen rij
  for (const b of omzetting.value.bronregels) {
    const art = b.locator?.artikel;
    if (!art || !hits.has(art)) continue;
    const rij = rijPerBron.value.get(b.id);
    if (!rij || gezien.has(rij.id)) continue;
    gezien.add(rij.id);
    uit.push({
      bronId: b.id,
      bronArtikel: art,
      bronLabel: b.locator?.label ?? art,
      bronTekst: b.tekst,
      status: rij.status,
      needsHumanReden: rij.needsHumanReden,
      doelIds: rij.suggesties.map((s) => ({ id: s.doelRegelId, band: s.band, score: s.score })),
      rijId: rij.id,
    });
  }
  // 2. geraakte doelregels: rijen die ernaar verwijzen
  const rijenDoel = new Map<string, OmzetRij[]>();
  for (const r of omzetting.value.rijen) {
    for (const s of r.suggesties) {
      const lijst = rijenDoel.get(s.doelRegelId) ?? [];
      lijst.push(r);
      rijenDoel.set(s.doelRegelId, lijst);
    }
  }
  for (const nummer of lagen.value.hits) {
    if (Number(nummer.split(".")[0]) >= 22) continue;
    const drId = doelregelBijArtikel.value.get(nummer);
    if (!drId) continue;
    for (const rij of rijenDoel.get(drId) ?? []) {
      if (gezien.has(rij.id)) continue;
      gezien.add(rij.id);
      const b = omzetting.value.bronregels.find((x) => x.id === rij.bronRegelId);
      if (!b) continue;
      uit.push({
        bronId: b.id,
        bronArtikel: b.locator?.artikel ?? "",
        bronLabel: b.locator?.label ?? b.id,
        bronTekst: b.tekst,
        status: rij.status,
        needsHumanReden: rij.needsHumanReden,
        doelIds: rij.suggesties.map((s) => ({ id: s.doelRegelId, band: s.band, score: s.score })),
        rijId: rij.id,
      });
    }
  }
  return uit;
});

function statusKlasse(status: string): string {
  if (status === "voorgesteld") return "toegestaan";
  if (status === "nieuwe_regel_voorgesteld") return "scenario";
  return "onthouding";
}

function toonRij(v: OmzetView): void {
  const rij = rijPerBron.value.get(v.bronId);
  const secties: { kop: string; tekst: string; mat?: boolean }[] = [];
  secties.push({ kop: "Bronregel (tijdelijk deel)", tekst: v.bronTekst || "(zie bron)" });
  secties.push({
    kop: "Suggesties",
    tekst: v.doelIds
      .map((d) => {
        const dr = omzetting.value.doelregels[d.id];
        return `${d.id} (art. ${dr?.locator?.artikel ?? "?"}, band ${d.band}, score ${d.score.toFixed(3)})\n${dr?.tekst?.slice(0, 300) ?? ""}`;
      })
      .join("\n\n") || "geen suggesties",
    mat: true,
  });
  if (v.needsHumanReden) secties.push({ kop: "Waarom de jurist dit moet beslissen", tekst: v.needsHumanReden, mat: true });
  secties.push({ kop: "Status", tekst: OMZET_STATUS_LABEL[v.status] ?? v.status, mat: true });
  if (rij?.methodTrace?.length) secties.push({ kop: "Method cards", tekst: rij.methodTrace.join(", "), mat: true });
  openInfo(`${v.rijId} · bron ${v.bronArtikel}`, secties);
}
</script>

<template>
  <nldd-text size="sm" color="secondary"><p>Omzetting</p></nldd-text>
  <nldd-title size="display-2" heading-level="2" text="Van bestemmingsplan naar omgevingsplan op dit punt"></nldd-title>
  <nldd-text size="sm" color="secondary">
    <p>
      De omzettabel en kennisbank komen uit de canonieke run van poc-bp2op
      ({{ kern.omzettabelRijen }} rijen, {{ kern.kennisbankRelaties }} kennisbank-relaties).
      Elke rij blijft "voorgesteld" totdat de jurist hem koppelt — de AI koppelt nooit.
    </p>
  </nldd-text>

  <nldd-tab-bar accessible-label="Omzetting" style="min-width:0;flex:1">
    <nldd-tab-bar-item
      v-for="d in delen"
      :key="d.id"
      :text="d.tekst"
      :current="deel === d.id"
      @select="deel = d.id"
    ></nldd-tab-bar-item>
  </nldd-tab-bar>

  <template v-if="deel === 'punt'">
    <div v-if="!staat.selectie">
      <p class="mat">Kies eerst een plek op de kaart of onder Testpunten.</p>
    </div>
    <div v-else>
      <p>
        <strong>Tijdelijk deel op dit punt:</strong>
        {{ lagen?.tijdelijkDeel ? "geldt hier nog — de bruidschat regels (hfd 22/23) leven hier" : "geldt hier niet meer — omzetting hier afgerond of TAM voorop" }}
      </p>

      <template v-if="rijenOpPunt.length">
        <h3>Omzet-rijen op dit punt ({{ rijenOpPunt.length }})</h3>
        <ul class="stappenlijst">
          <li v-for="v in rijenOpPunt.slice(0, 60)" :key="v.rijId" button @click="toonRij(v)">
            <span class="naam">
              <strong>{{ v.rijId }} · {{ v.bronLabel }}</strong><br />
              <span class="mat">{{ v.bronTekst.slice(0, 140) }}…</span><br />
              <span class="mat" v-if="v.doelIds.length">
                → {{ v.doelIds.map(d => `${d.id} (${d.band} ${d.score.toFixed(2)})`).join(", ") }}
              </span>
              <span class="mat" v-else>→ geen suggesties</span>
            </span>
            <span class="uik" :class="statusKlasse(v.status)">{{ v.status === "voorgesteld" ? "voorgesteld" : v.status === "nieuwe_regel_voorgesteld" ? "nieuwe regel" : "jurist" }}</span>
          </li>
        </ul>
        <p class="mat" v-if="rijenOpPunt.length > 60">Eerste 60 van {{ rijenOpPunt.length }} rijen getoond.</p>
      </template>
      <template v-else>
        <p class="mat">Geen omzet-rijen gevonden bij de artikelen op dit punt.</p>
      </template>
      <p class="mat">Verkenning, geen besluit. De status "voorgesteld" is het maximum: koppelen doet de jurist.</p>
    </div>
  </template>

  <template v-else>
    <nldd-title size="display-4" heading-level="3" text="Kerncijfers van de canonieke run"></nldd-title>
    <nldd-text size="sm" color="secondary"><p>{{ omzetting.run }} · verdict {{ kern.verdict }} (V4 jurist blijft pending)</p></nldd-text>
    <ul class="stappenlijst">
      <li><span class="naam"><strong>Bronregels (bruidschat hfd 22/23)</strong></span><span class="uik onbekend">{{ kern.bronregels }}</span></li>
      <li><span class="naam"><strong>Doelregels (hfd 1–21)</strong></span><span class="uik onbekend">{{ kern.doelregels }}</span></li>
      <li><span class="naam"><strong>Kennisbank-relaties (officieel vastgesteld)</strong></span><span class="uik onbekend">{{ kern.kennisbankRelaties }}</span></li>
      <li><span class="naam"><strong>Omzettabel-rijen</strong></span><span class="uik onbekend">{{ kern.omzettabelRijen }}</span></li>
      <li v-for="(n, s) in kern.status" :key="s">
        <span class="naam"><strong>{{ OMZET_STATUS_LABEL[s] ?? s }}</strong></span><span class="uik" :class="statusKlasse(String(s))">{{ n }}</span>
      </li>
    </ul>
    <nldd-text size="sm" color="secondary">
      <p>
        Methode: elke rij draagt zijn methodTrace (MC-1…MC-12 uit de VNG-netwerksessie).
        Validatie V0–V3 draait in poc-bp2op; V4 (de juristtoets) blijft per ontwerp pending.
      </p>
    </nldd-text>
  </template>
</template>
