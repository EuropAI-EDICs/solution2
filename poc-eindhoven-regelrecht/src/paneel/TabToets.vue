<script setup lang="ts">
/** Tab "Toets": bouwplan + aannames instellen en de live engine-toets op het punt, met optionele live DSO-hit-vergelijking. */
import { computed, ref, watch } from "vue";
import { staat, uitkomstKlasse, uitkomstLabel, samenvattingBouwplan } from "../domein/bouwplan.ts";
import type { ToetsResultaat, ArtikelUitslag } from "../domein/toets.ts";
import { dsoStaat, checkDsoBeschikbaar, dsoHitOpPunt, vergelijkDsoHit, locatieRefNaam, type DsoHit, type DsoVergelijking } from "../domein/dso.ts";

const resultaat = computed(() => staat.toetsResultaat as ToetsResultaat | null);

// live DSO-hit: beschikbaarheid checken en mee bewegen met de puntkeuze
const dsoVergelijking = ref<DsoVergelijking | null>(null);
const dsoHit = ref<DsoHit | null>(null);

watch(dsoStaat.hits, () => {
  herlaadDso();
});
function herlaadDso(): void {
  const rd = staat.selectie?.rd;
  const sleutel = rd ? `${Math.round(rd[0] * 10) / 10},${Math.round(rd[1] * 10) / 10}` : null;
  dsoHit.value = (rd && sleutel ? dsoStaat.hits[sleutel] : null) ?? null;
  dsoVergelijking.value = dsoHit.value && resultaat.value
    ? vergelijkDsoHit(dsoHit.value.artikelen, resultaat.value.lagen.hits)
    : null;
}
watch(() => staat.selectie, () => herlaadDso());
watch(resultaat, () => herlaadDso());

async function vraagDsoHit(): Promise<void> {
  if (!staat.selectie) return;
  await checkDsoBeschikbaar();
  const hit = await dsoHitOpPunt(staat.selectie.rd);
  if (hit) herlaadDso();
}

const tellingTekst = computed(() => {
  const t = resultaat.value?.tellingen;
  if (!t) return "";
  return `${t.hits} artikelen geraakt · ${t.formalized} toetsbaar · ${t.niet} niet toegestaan · ${t.toegestaan} toegestaan · ${t.scenario} scenario · ${t.onthouding} onthouding`;
});

function num(event: Event): number {
  const d = (event as CustomEvent).detail;
  return Number(d?.value ?? (event.target as HTMLInputElement).value ?? 0);
}

function seg(event: Event): string {
  const d = (event as CustomEvent).detail;
  return String(d?.value ?? (event.target as HTMLElement).getAttribute("value") ?? "");
}

function scenarioLabel(v: unknown): string {
  if (v === true) return "ja";
  if (v === false) return "nee";
  return "?";
}

function scenarioKomma(runs: ArtikelUitslag["runs"]): string {
  return runs.map((r) => {
    const delen = Object.entries(r.scenario).map(([k, v]) => `${k === "strijd_met_tijdelijk_deel" ? "strijd met tijdelijk deel" : k === "activiteit_valt_onder_verbod" ? "onder verbod" : k}: ${scenarioLabel(v)}`);
    return `${delen.join(", ")} → ${r.uitslag ?? "onthouding"}`;
  }).join(" · ");
}
</script>

<template>
  <nldd-text size="sm" color="secondary"><p>Toets</p></nldd-text>
  <nldd-title size="display-2" heading-level="2" :text="`Kan hier een woontoren van ${staat.bouwplan.lagen} lagen?`"></nldd-title>
  <nldd-text size="sm" color="secondary">
    <p v-if="staat.selectie">Punt RD {{ staat.selectie.rd[0] }}, {{ Math.round(staat.selectie.rd[1]) }}. Live toets met de RegelRecht-engine op de geformaliseerde artikelen die dit punt raken. Verkenning, geen besluit.</p>
    <p v-else>Kies eerst een plek op de kaart of onder Testpunten.</p>
    <p>Bouwplan: {{ samenvattingBouwplan(staat.bouwplan) }}.</p>
  </nldd-text>

  <nldd-form-field label="Lagen">
    <nldd-number-field :value="staat.bouwplan.lagen" min="1" max="12" step="1" @input="(e) => (staat.bouwplan.lagen = num(e))"></nldd-number-field>
  </nldd-form-field>
  <nldd-form-field label="Meter per laag">
    <nldd-number-field :value="staat.bouwplan.meterPerLaag" min="1" max="6" step="0.2" @input="(e) => (staat.bouwplan.meterPerLaag = num(e))"></nldd-number-field>
  </nldd-form-field>
  <nldd-form-field label="Woningen">
    <nldd-number-field :value="staat.bouwplan.woningen" min="0" max="500" step="1" @input="(e) => (staat.bouwplan.woningen = num(e))"></nldd-number-field>
  </nldd-form-field>
  <nldd-form-field label="Woningtype">
    <nldd-segmented-control :value="staat.bouwplan.woningtype" @change="(e) => (staat.bouwplan.woningtype = seg(e) as typeof staat.bouwplan.woningtype)">
      <nldd-segmented-control-item value="gestapeld" text="Gestapeld"></nldd-segmented-control-item>
      <nldd-segmented-control-item value="aaneen" text="Aaneen"></nldd-segmented-control-item>
      <nldd-segmented-control-item value="twee-aaneen" text="Twee-aaneen"></nldd-segmented-control-item>
      <nldd-segmented-control-item value="vrijstaand" text="Vrijstaand"></nldd-segmented-control-item>
    </nldd-segmented-control>
  </nldd-form-field>

  <h3>Aannames (scenario-gegevens)</h3>
  <p class="mat">
    Dit zijn geen feiten maar voorstelafhankelijke gegevens. Bij "onbekend" rekent de
    toets alle polariteiten door en toont ze als scenario; de engine verzint niets.
  </p>
  <nldd-form-field label="Strijd met het tijdelijk deel?">
    <nldd-segmented-control :value="staat.aannames.strijdMetTijdelijkDeel" @change="(e) => (staat.aannames.strijdMetTijdelijkDeel = seg(e) as typeof staat.aannames.strijdMetTijdelijkDeel)">
      <nldd-segmented-control-item value="ja" text="Ja"></nldd-segmented-control-item>
      <nldd-segmented-control-item value="onbekend" text="Onbekend"></nldd-segmented-control-item>
      <nldd-segmented-control-item value="nee" text="Nee"></nldd-segmented-control-item>
    </nldd-segmented-control>
  </nldd-form-field>
  <nldd-form-field label="Valt de activiteit onder een verbod?">
    <nldd-segmented-control :value="staat.aannames.activiteitOnderVerbod" @change="(e) => (staat.aannames.activiteitOnderVerbod = seg(e) as typeof staat.aannames.activiteitOnderVerbod)">
      <nldd-segmented-control-item value="ja" text="Ja"></nldd-segmented-control-item>
      <nldd-segmented-control-item value="onbekend" text="Onbekend"></nldd-segmented-control-item>
      <nldd-segmented-control-item value="nee" text="Nee"></nldd-segmented-control-item>
    </nldd-segmented-control>
  </nldd-form-field>

  <nldd-text v-if="staat.toetsBezig" size="sm" color="secondary"><p>Rekenen met de engine…</p></nldd-text>

  <template v-if="resultaat">
    <div class="veroordeling" :class="uitkomstKlasse(resultaat.eindoordeel === 'geen belemmering' ? 'toegestaan' : resultaat.eindoordeel === 'belemmerd' ? 'niet' : 'onthouding')">
      <nldd-title size="display-5" heading-level="3" text="Deterministische limiet-artikelen"></nldd-title>
      <span class="uik" :class="uitkomstKlasse(resultaat.eindoordeel === 'geen belemmering' ? 'toegestaan' : resultaat.eindoordeel === 'belemmerd' ? 'niet' : 'onthouding')">
        {{ resultaat.eindoordeel === "geen belemmering" ? "geen belemmering" : resultaat.eindoordeel === "belemmerd" ? "belemmerd" : "onthouding" }}
      </span>
      <nldd-text v-if="resultaat.belemmerdDoor.length" size="sm" color="secondary"><p>Belemmerd door: {{ resultaat.belemmerdDoor.join(", ") }}</p></nldd-text>
      <nldd-text v-else size="sm" color="secondary"><p>{{ tellingTekst }}</p></nldd-text>
    </div>

    <!-- Live DSO-hit: gouden standaard uit Presenteren (PRE), via de lokale proxy -->
    <div class="veroordeling onbekend">
      <nldd-title size="display-5" heading-level="3" text="DSO-hit (live · pre-productie)"></nldd-title>
      <nldd-text v-if="dsoStaat.beschikbaar === false" size="sm" color="secondary">
        <p>
          De lokale DSO-proxy draait niet; de hit hierboven komt uit het offline
          zonekaart-model (valide op P1 en gecontroleerd op het zuidelijke
          springdoel). Start tools/dso_proxy.py voor de echte Presenteren-hit op
          dit punt.
        </p>
      </nldd-text>
      <template v-else>
        <nldd-button size="sm" appearance="secondary" :disabled="!staat.selectie || dsoStaat.bezig !== null" :text="dsoStaat.bezig !== null ? 'DSO bevragen…' : 'Vraag de DSO-hit op dit punt op'" @click="vraagDsoHit"></nldd-button>
        <nldd-text v-if="dsoStaat.fout" size="sm" color="secondary"><p>Fout: {{ dsoStaat.fout }}</p></nldd-text>
        <template v-if="dsoHit && dsoVergelijking">
          <nldd-text size="sm">
            <p>
              DSO: {{ dsoHit.tellingen.artikelen }} artikelen, {{ dsoHit.tellingen.regelteksten }} regelteksten,
              {{ dsoHit.tellingen.geselecteerdeLocatieRefs }} geselecteerde locaties
              ({{ dsoHit.uitCache ? "uit cache" : "vers opgehaald" }}) ·
              offline model: {{ dsoVergelijking.offline }} artikelen ·
              overeenstemming {{ dsoVergelijking.overeenstemming }}
            </p>
          </nldd-text>
          <nldd-text v-if="dsoHit.geselecteerdeLocatieRefs.length" size="sm" color="secondary">
            <p>Geselecteerd: {{ dsoHit.geselecteerdeLocatieRefs.map(locatieRefNaam).join(", ") }}</p>
          </nldd-text>
          <nldd-text v-if="dsoVergelijking.ontbreekt.length" size="sm">
            <p><strong>In de DSO-hit, niet in het offline model:</strong> {{ dsoVergelijking.ontbreekt.join(", ") }} — de DSO-zoek-hit reikt hier ruimhartiger dan de GIO-geometrie (zelfde gedrag als art. 8.4 op P1).</p>
          </nldd-text>
          <nldd-text v-else size="sm" color="secondary">
            <p>Geen ontbrekende artikelen: het offline model dekt de DSO-hit hier volledig{{ dsoVergelijking.extra.length ? ` (${dsoVergelijking.extra.length} extra offline — het model is ter plaatse ruimhartiger)` : ", beide kanten op" }}.</p>
          </nldd-text>
        </template>
      </template>
    </div>

    <nldd-form-field label="Weergave">
      <nldd-segmented-control :value="staat.toetsWeergave" @change="(e) => (staat.toetsWeergave = seg(e) as 'stappen' | 'trace')">
        <nldd-segmented-control-item value="stappen" text="Per artikel"></nldd-segmented-control-item>
        <nldd-segmented-control-item value="trace" text="Engine-trace"></nldd-segmented-control-item>
      </nldd-segmented-control>
    </nldd-form-field>

    <div v-if="staat.toetsWeergave === 'stappen'">
      <ul class="stappenlijst">
        <li v-for="a in resultaat.artikelen" :key="a.nummer" :title="a.tekst.slice(0, 160)">
          <span class="naam">
            <strong>art. {{ a.nummer }}</strong>
            <span class="tagje" :class="a.soort">{{ a.soort }}</span>
            <span class="mat" v-if="a.zoneNamen.length"> · {{ a.zoneNamen[0] }}</span>
            <span class="mat" v-else-if="a.zoneBron === 'ambtsbreed'"> · ambtsbreed</span><br />
            <nldd-text v-if="a.status === 'scenario' && a.runs.length" size="sm" color="secondary">
              <p>{{ scenarioKomma(a.runs) }}</p>
            </nldd-text>
            <nldd-text v-else-if="a.reden" size="sm" color="secondary"><p>{{ a.reden }}</p></nldd-text>
            <nldd-text v-else-if="a.limietWaarde != null" size="sm" color="secondary">
              <p>limiet {{ a.limietWaarde.toLocaleString("nl-NL") }} m · voorstel {{ a.voorstelWaarde?.toLocaleString("nl-NL") }} m</p>
            </nldd-text>
          </span>
          <span class="uik" :class="uitkomstKlasse(a.status === 'scenario' ? null : a.status)">
            {{ a.status === "scenario" ? "scenario" : a.status === "tekst-only" ? "·" : uitkomstLabel(a.status) === "niet toegestaan" ? "nee" : uitkomstLabel(a.status) === "toegestaan" ? "ja" : "?" }}
          </span>
        </li>
      </ul>
    </div>
    <div v-else>
      <pre class="trace">{{ resultaat.artikelen.filter(a => a.trace).slice(0, 12).map(a => `— art. ${a.nummer}\n${a.trace}`).join("\n\n") }}</pre>
    </div>

    <nldd-text size="sm" color="secondary">
      <p>
        Wat de kaart niet weet, is onbekend; onbekend geeft een onthouding. Elke uitkomst
        volgt via de engine-trace naar het artikel. Scenario-uitkomsten zijn geen besluit.
      </p>
    </nldd-text>
  </template>
</template>
