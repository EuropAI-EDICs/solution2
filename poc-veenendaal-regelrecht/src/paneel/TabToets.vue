<script setup lang="ts">
/** Tab "Toets": bouwplan instellen (nldd-number-field, segmented) en de live toets. */
import { computed } from "vue";
import { staat, uitkomstKlasse, uitkomstLabel, samenvattingBouwplan } from "../domein/bouwplan.ts";
import type { ToetsResultaat, RegelStap } from "../domein/toets.ts";

const woningtypes = [
  { id: "gestapeld", tekst: "Gestapeld" },
  { id: "aaneen", tekst: "Aaneen" },
  { id: "twee-aaneen", tekst: "Twee-aaneen" },
  { id: "vrijstaand", tekst: "Vrijstaand" },
] as const;

const resultaat = computed(() => staat.toetsResultaat as ToetsResultaat | null);

const volledigeTrace = computed(() => {
  const r = resultaat.value;
  if (!r) return "";
  const allen: RegelStap[] = [...r.tijdelijk.stappen, ...r.nieuw.stappen];
  return allen.map((s) => `— ${s.label}\n${s.trace ?? "(geen trace)"}`).join("\n\n");
});

function num(event: Event): number {
  const d = (event as CustomEvent).detail;
  return Number(d?.value ?? (event.target as HTMLInputElement).value ?? 0);
}

function seg(event: Event): string {
  const d = (event as CustomEvent).detail;
  return String(d?.value ?? (event.target as HTMLElement).getAttribute("value") ?? "");
}
</script>

<template>
  <nldd-text size="sm" color="secondary"><p>Toets</p></nldd-text>
  <nldd-title size="display-2" heading-level="2" :text="`Kan hier een woontoren van ${staat.bouwplan.lagen} lagen?`"></nldd-title>
  <nldd-text size="sm" color="secondary">
    <p v-if="staat.selectie">Punt RD {{ staat.selectie.rd[0] }}, {{ Math.round(staat.selectie.rd[1]) }}. Tijdelijk en nieuw deel naast elkaar. Verkenning, geen besluit.</p>
    <p v-else>Kies eerst een plek op de kaart of onder Testpunten.</p>
    <p>Bouwplan, aannames: {{ samenvattingBouwplan(staat.bouwplan) }}.</p>
  </nldd-text>

  <nldd-form-field label="Lagen">
    <nldd-number-field :value="staat.bouwplan.lagen" min="1" max="15" step="1" @input="(e) => (staat.bouwplan.lagen = num(e))"></nldd-number-field>
  </nldd-form-field>
  <nldd-form-field label="Meter per laag">
    <nldd-number-field :value="staat.bouwplan.meterPerLaag" min="1" max="6" step="0.2" @input="(e) => (staat.bouwplan.meterPerLaag = num(e))"></nldd-number-field>
  </nldd-form-field>
  <nldd-form-field label="Woningen">
    <nldd-number-field :value="staat.bouwplan.woningen" min="0" max="500" step="1" @input="(e) => (staat.bouwplan.woningen = num(e))"></nldd-number-field>
  </nldd-form-field>
  <nldd-form-field label="Woningtype">
    <nldd-segmented-control :value="staat.bouwplan.woningtype" @change="(e) => (staat.bouwplan.woningtype = seg(e) as typeof staat.bouwplan.woningtype)">
      <nldd-segmented-control-item v-for="w in woningtypes" :key="w.id" :value="w.id" :text="w.tekst"></nldd-segmented-control-item>
    </nldd-segmented-control>
  </nldd-form-field>

  <nldd-text size="sm">
    <p>
      Vergunningplicht (omgevingsplan 22.26 en 22.27):
      <strong>{{ resultaat ? (resultaat.vergunningplicht === "ja" ? "ja, een omgevingsvergunning is nodig" : resultaat.vergunningplicht === "nee" ? "nee" : "onthouding (gegeven 22.27 ontbreekt)") : "…" }}</strong>.
    </p>
  </nldd-text>

  <nldd-text v-if="staat.toetsBezig" size="sm" color="secondary"><p>Rekenen met de engine…</p></nldd-text>

  <template v-if="resultaat">
    <nldd-title size="display-4" heading-level="3" text="Geldend"></nldd-title>
    <div class="veroordeling" :class="uitkomstKlasse(resultaat.tijdelijk.uitkomst)">
      <nldd-title size="display-5" heading-level="4" text="Tijdelijk deel"></nldd-title>
      <nldd-text v-if="resultaat.tijdelijk.status === 'buiten-toepassing'" size="sm" color="secondary"><p>{{ resultaat.tijdelijk.reden }} — de bestemmingsplannen gelden hier niet; het oordeel komt uit het nieuwe deel.</p></nldd-text>
      <template v-else>
        <span class="uik" :class="uitkomstKlasse(resultaat.tijdelijk.uitkomst)">{{ uitkomstLabel(resultaat.tijdelijk.uitkomst) }}</span>
        <ul class="stappenlijst" v-if="staat.toetsWeergave === 'stappen'">
          <li v-for="s in resultaat.tijdelijk.stappen" :key="s.selector">
            <span class="naam"><strong>{{ s.label }}</strong><br />
              <nldd-text v-if="s.ontbreekt.length" size="sm" color="secondary"><p>Ontbreekt: {{ s.ontbreekt.join(", ") }}</p></nldd-text>
            </span>
            <span class="uik" :class="uitkomstKlasse(s.uitkomst)">{{ s.uitkomst ? (s.uitkomst === 'niet toegestaan' ? 'nee' : s.uitkomst === 'toegestaan' ? 'ja' : '?') : '·' }}</span>
          </li>
        </ul>
        <div v-else>
          <pre style="font-size:11px;white-space:pre-wrap;max-height:280px;overflow:auto;border:1px solid var(--primitives-color-coolgray-150);border-radius:6px;padding:8px">{{ volledigeTrace }}</pre>
        </div>
        <nldd-form-field label="Weergave">
          <nldd-segmented-control :value="staat.toetsWeergave" @change="(e) => (staat.toetsWeergave = seg(e) as 'stappen' | 'trace')">
            <nldd-segmented-control-item value="stappen" text="Stappen"></nldd-segmented-control-item>
            <nldd-segmented-control-item value="trace" text="Trace"></nldd-segmented-control-item>
          </nldd-segmented-control>
        </nldd-form-field>
      </template>
    </div>

    <div class="veroordeling" :class="uitkomstKlasse(resultaat.nieuw.uitkomst)">
      <nldd-title size="display-5" heading-level="4" text="Nieuw deel"></nldd-title>
      <nldd-text v-if="resultaat.nieuw.status === 'geen-regels'" size="sm" color="secondary"><p>{{ resultaat.nieuw.reden }}</p></nldd-text>
      <template v-else>
        <span class="uik" :class="uitkomstKlasse(resultaat.nieuw.uitkomst)">{{ uitkomstLabel(resultaat.nieuw.uitkomst) }}</span>
        <ul class="stappenlijst">
          <li v-for="s in resultaat.nieuw.stappen" :key="s.selector">
            <span class="naam"><strong>{{ s.label }}</strong><br />
              <nldd-text v-if="s.ontbreekt.length" size="sm" color="secondary"><p>Ontbreekt: {{ s.ontbreekt.join(", ") }}</p></nldd-text>
            </span>
            <span class="uik" :class="uitkomstKlasse(s.uitkomst)">{{ s.uitkomst ? (s.uitkomst === 'niet toegestaan' ? 'nee' : s.uitkomst === 'toegestaan' ? 'ja' : '?') : '·' }}</span>
          </li>
        </ul>
      </template>
    </div>

    <nldd-title size="display-4" heading-level="3" text="Andere overheden (live)"></nldd-title>
    <nldd-text size="sm" color="secondary">
      <p v-for="(v, k) in resultaat.andere" :key="k">{{ k === 'ministerie' ? 'Rijk' : k }}: {{ v.gerekend }} artikelen gerekend — {{ uitkomstLabel(v.uitkomst) }}</p>
    </nldd-text>

    <nldd-text size="sm" color="secondary">
      <p>De live toets rekent met het DSO-spoor: de gegenereerde regelingen + de artikelen op dit vak. Wat de kaart niet weet, is onbekend; onbekend geeft een onthouding. Zet aannames onder Simuleren.</p>
    </nldd-text>
  </template>
</template>
