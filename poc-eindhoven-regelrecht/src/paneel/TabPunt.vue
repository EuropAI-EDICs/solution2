<script setup lang="ts">
/** Tab "Op dit punt": instrument-gelaagdheid en zone-feiten op het gekozen punt. */
import { computed } from "vue";
import { bron } from "../bron/bron.ts";
import { staat } from "../domein/bouwplan.ts";
import { lagenOpPunt, sorteerZones } from "../domein/lagen.ts";
import { artikel } from "../engine/registry.ts";
import { vakOpRd, vakFeiten, rasterStaat } from "../domein/vakken.ts";
import { rdNaarWgs } from "../domein/geo.ts";

const lagen = computed(() => (staat.selectie ? lagenOpPunt(staat.selectie.rd) : null));
const vak = computed(() => {
  if (!staat.selectie) return null;
  const v = vakOpRd(staat.selectie.rd);
  if (v) return v;
  // buiten het huidige raster: feiten direct uit de cache/berekening
  const feiten = vakFeiten(staat.selectie.rd);
  return { rd: [...staat.selectie.rd], feiten, uitkomst: undefined, index: -1, wgs: [0, 0] as [number, number], ring: [] as [number, number][] };
});
const wgs = computed(() => (staat.selectie ? rdNaarWgs(staat.selectie.rd) : null));
const zones = computed(() => (lagen.value ? sorteerZones(lagen.value.zones) : []));
const tijdelijkRef = computed(() => bron.geo().tijdelijkDeelRef);

const fmt = (w: [number, number]) => `${w[0].toFixed(6)}, ${w[1].toFixed(6)}`;

const hitsFormalized = computed(() => {
  if (!lagen.value) return 0;
  return lagen.value.hits.filter((n) => artikel(n)?.artikel.output).length;
});
const hitsSoorten = computed(() => {
  if (!lagen.value) return { limiet: 0, verbod: 0, equivalentie: 0, gelijk: 0, anders: 0 };
  const c = { limiet: 0, verbod: 0, equivalentie: 0, gelijk: 0, anders: 0 };
  for (const n of lagen.value.hits) {
    const a = artikel(n)?.artikel;
    if (!a || !a.output) continue;
    if (a.soort in c) c[a.soort as keyof typeof c]++;
  }
  return c;
});
const vakGrootte = computed(() => rasterStaat.raster?.stap ?? 40);
</script>

<template>
  <div v-if="!staat.selectie">
    <h2>Klik op een plek in Woensel</h2>
    <p class="mat">
      Je ziet dan de instrument-gelaagdheid van het Omgevingsplan gemeente
      Eindhoven: het ambtsgebied, of het tijdelijk deel (bruidschat, hfd 22/23)
      daar nog geldt, welke GIO-zones het punt raken en welke artikelen van het
      plan daarom worden geraakt.
    </p>
    <p class="mat">Of kies een plek onder Testpunten. Verkenning, geen besluit.</p>
  </div>

  <div v-else>
    <p class="mat">Punt</p>
    <h2>RD {{ staat.selectie.rd[0] }}, {{ Math.round(staat.selectie.rd[1]) }}</h2>
    <p class="mat" v-if="wgs">WGS84 {{ fmt(wgs) }} (benadering)</p>
    <p class="mat" v-if="staat.selectie.waarom">{{ staat.selectie.waarom }}</p>

    <h3>Instrument-lagen op dit punt</h3>
    <p><strong>Omgevingsplan gemeente Eindhoven</strong> <span class="mat">· CVDR696400/4, geldend 29-06-2026</span></p>
    <p>
      <strong>Tijdelijk deel (bruidschat):</strong>
      {{ lagen!.tijdelijkDeel ? "geldt hier nog" : "geldt hier niet meer" }}
      <span class="mat">· hfd 22/23, om te zetten naar de doelregeling</span>
    </p>

    <template v-if="zones.length">
      <h3>GIO-zones op dit punt ({{ zones.length }})</h3>
      <p v-for="z in zones" :key="z.id">
        <span v-if="z.id === tijdelijkRef">◆</span><strong>{{ z.naam }}</strong>
      </p>
    </template>
    <template v-else>
      <h3>GIO-zones op dit punt</h3>
      <p class="mat">geen — alleen het ambtsgebied</p>
    </template>

    <h3>Artikelen die hier raken</h3>
    <p><strong>{{ lagen!.hits.length }} artikelen</strong> <span class="mat">· waarvan {{ hitsFormalized }} machine-leesbaar toetsbaar</span></p>
    <p class="mat">
      limiet: {{ hitsSoorten.limiet }} · verbod: {{ hitsSoorten.verbod }} ·
      equivalentie: {{ hitsSoorten.equivalentie }} · gelijk: {{ hitsSoorten.gelijk }} ·
      overig: {{ hitsSoorten.anders }} · tekst-only: {{ lagen!.hits.length - hitsFormalized }}
    </p>
    <p class="mat" v-if="lagen!.nietGeraken">
      {{ lagen!.nietGeraken }} artikelen met expliciet werkingsgebied raken dit punt juist níet.
    </p>

    <template v-if="vak?.feiten">
      <h3>Vak hieromheen ({{ vakGrootte }} m-raster)</h3>
      <p class="mat">
        {{ vak.feiten.hits.length }} artikelen raken dit vak · tijdelijk deel:
        {{ vak.feiten.tijdelijkDeel ? "ja" : "nee" }}
      </p>
    </template>

    <p class="mat">Verkenning, geen besluit.</p>
  </div>
</template>
