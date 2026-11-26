<script setup lang="ts">
/** Tab "Op dit punt": gelaagdheid en feiten op het gekozen punt. */
import { computed } from "vue";
import { bron } from "../bron/bron.ts";
import { staat, uitkomstKlasse, uitkomstLabel } from "../domein/bouwplan.ts";
import { stapelOpPunt, feitenOpPunt } from "../domein/stapel.ts";
import { vakkenIndex } from "../domein/vakken.ts";
import { rdNaarWgs } from "../domein/geo.ts";

const stapel = computed(() => (staat.selectie ? stapelOpPunt(staat.selectie.rd) : null));
const feiten = computed(() => (stapel.value ? feitenOpPunt(stapel.value) : null));
const vak = computed(() => (staat.selectie ? vakkenIndex().opRd(staat.selectie.rd) : null));
const wgs = computed(() => (staat.selectie ? rdNaarWgs(staat.selectie.rd) : null));

const fmt = (w: [number, number]) => `${w[0].toFixed(6)}, ${w[1].toFixed(6)}`;
const maxHoogteTekst = computed(() => {
  const m = feiten.value?.maatvoering.find((x) => x.type.startsWith("maximum bouwhoogte"));
  return m ? `maximum bouwhoogte (m): ${m.waarde}` : null;
});
</script>

<template>
  <div v-if="!staat.selectie">
    <h2>Klik op een plek in de Spoorzone</h2>
    <p class="mat">
      Je ziet dan welke plannen daar liggen, welk plan ter plaatse de regels geeft,
      wat erbovenop komt en wat opzij gaat, met de reden. Een vastgesteld TAM-plan
      schakelt alles eronder uit. Anders geldt het nieuwste basisplan, met de
      paraplu alleen volgens zijn tabellen.
    </p>
    <p class="mat">Of kies een plek onder Testpunten. Verkenning, geen besluit.</p>
  </div>

  <div v-else>
    <p class="mat">Punt</p>
    <h2>RD {{ stapel!.rd[0] }}, {{ Math.round(stapel!.rd[1]) }}</h2>
    <p class="mat" v-if="wgs">WGS84 {{ fmt(wgs) }} (benadering)</p>

    <template v-if="stapel!.tam">
      <h3>Tijdelijk deel: vastgesteld TAM-plan</h3>
      <p>
        <strong>{{ stapel!.tam.naam }}</strong>
        <span class="mat"> · {{ stapel!.tam.planstatus }} {{ stapel!.tam.datum }}</span>
      </p>
      <p class="mat">Een vastgesteld TAM-plan zet de bestemmingsplannen hier buiten toepassing; alleen de bruidschat blijft, voor zover niet in strijd met het TAM-plan (artikel 2).</p>
      <p v-if="stapel!.tam.viewer"><a :href="stapel!.tam.viewer" target="_blank" rel="noopener">Plan, andere website, opent in nieuw tabblad</a></p>
    </template>

    <template v-else-if="stapel!.basisplan">
      <h3>Tijdelijk deel: wat hier geldt</h3>
      <p>
        <strong>Basisplan · {{ stapel!.basisplan.planstatus }} {{ stapel!.basisplan.datum }}</strong>
      </p>
      <p>{{ stapel!.basisplan.naam }}</p>
      <p class="mat">{{ stapel!.basisplan.grond }}</p>
      <p v-if="stapel!.basisplan.viewer"><a :href="stapel!.basisplan.viewer" target="_blank" rel="noopener">Plan, andere website, opent in nieuw tabblad</a></p>

      <h3>Feiten op het punt</h3>
      <p v-if="feiten!.alleen_plangrens" class="mat">
        Alleen de plangrens van dit plan is digitaal; bestemming en hoogte staan op de pdf-plankaart.
      </p>
      <template v-else>
        <p><strong>Bestemming:</strong> {{ feiten!.bestemming?.naam ?? "onbekend" }}
          <span class="mat" v-if="feiten!.bestemming?.artikel">· artikel {{ feiten!.bestemming.artikel }}</span>
          <a v-if="feiten!.bestemming?.link" :href="feiten!.bestemming.link" target="_blank" rel="noopener"> — regels</a>
        </p>
        <p><strong>Dubbelbestemming:</strong> {{ feiten!.dubbelbestemming?.naam ?? "geen" }}</p>
        <p><strong>Bouwvlak:</strong> {{ feiten!.bouwvlak ? "binnen een bouwvlak" : "niet binnen een bouwvlak" }}</p>
        <p v-if="maxHoogteTekst"><strong>Maatvoering:</strong> {{ maxHoogteTekst }}</p>
        <p v-for="m in feiten!.maatvoering.filter(x => !x.type.startsWith('maximum bouwhoogte'))" :key="m.type"><strong>Maatvoering:</strong> {{ m.type }}: {{ m.waarde ?? "—" }}</p>
        <p><strong>Bouwaanduiding:</strong> {{ feiten!.bouwaanduiding ?? "geen" }}</p>
        <p><strong>Gebiedsaanduiding:</strong> {{ feiten!.gebiedsaanduiding ?? "geen" }}</p>
      </template>

      <template v-if="stapel!.daarbovenop.length">
        <h3>Daarbovenop</h3>
        <p v-for="d in stapel!.daarbovenop" :key="d.bron + d.kop">
          <strong>{{ d.bron }}</strong> — {{ d.kop }}<br />
          <span class="mat">{{ d.sub }}</span>
        </p>
      </template>
    </template>

    <template v-if="stapel!.opzij.length">
      <h3>Op dit punt, maar opzij gezet</h3>
      <p v-for="o in stapel!.opzij" :key="o.plan.id">
        <strong>Basisplan · {{ o.plan.planstatus }} {{ o.plan.datum }}</strong><br />
        {{ o.plan.naam }}<br />
        <span class="mat">{{ o.reden }}</span>
      </p>
    </template>

    <template v-if="stapel!.beoogd">
      <h3>Nieuw deel omgevingsplan</h3>
      <p><strong>Beoogd: {{ stapel!.beoogd.naam }}</strong> <span class="mat">· ontwerp {{ stapel!.beoogd.datum }}</span></p>
      <p class="mat">{{ stapel!.beoogd.grond }}</p>
    </template>
    <template v-else>
      <h3>Nieuw deel omgevingsplan</h3>
      <p class="mat">Geldt overal, naast het tijdelijk deel; beide worden getoond. Afdeling 5.3 Bouwactiviteiten staat op "Gereserveerd": geen hoogteregel.</p>
    </template>

    <template v-if="vak && (vak.oud || vak.dso)">
      <h3>Vak van 40 m hieromheen (vooraf gerekend)</h3>
      <p class="mat">Eerste spoor (Vóór DSO): {{ vak.oud?.tijdelijk?.uitkomst ? uitkomstLabel(vak.oud.tijdelijk.uitkomst) : "rekt hier niet" }} ·
        DSO-spoor: {{ vak.dso?.totaal ? uitkomstLabel(vak.dso.totaal) : "rekt hier niet" }}</p>
      <p class="uik" :class="uitkomstKlasse(vak.oud?.tijdelijk?.uitkomst)">{{ vak.oud?.tijdelijk?.uitkomst ? uitkomstLabel(vak.oud.tijdelijk.uitkomst) : "onbekend" }}</p>
    </template>

    <template v-if="stapel!.melding">
      <p><strong>{{ stapel!.melding }}</strong></p>
    </template>
    <p class="mat">Verkenning, geen besluit.</p>
  </div>
</template>
