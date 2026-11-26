<script setup lang="ts">
/** Tab "Simuleren": sweep per aantal lagen + "Toon de uitkomst op de kaart". */
import { computed } from "vue";
import { staat, uitkomstLabel, samenvattingBouwplan, type ScenarioWaarde } from "../domein/bouwplan.ts";
import { sweepLagen, type SweepRij } from "../domein/toets.ts";
import { berekenVakUitkomsten } from "../domein/vakken.ts";

const sweep = computed(() => staat.sweepResultaat as SweepRij[] | null);

const scenarioLijst: { id: keyof typeof staat.aannames; label: string }[] = [
  { id: "strijdMetTijdelijkDeel", label: "Strijd met het tijdelijk deel (equivalentie-artikelen)" },
  { id: "activiteitOnderVerbod", label: "Activiteit valt onder een verbod (verbod-artikelen)" },
];

const waardes: ScenarioWaarde[] = ["ja", "onbekend", "nee"];

function num(event: Event): number {
  const d = (event as CustomEvent).detail;
  return Number(d?.value ?? (event.target as HTMLInputElement).value ?? 0);
}
function seg(event: Event): string {
  const d = (event as CustomEvent).detail;
  return String(d?.value ?? (event.target as HTMLElement).getAttribute("value") ?? "");
}

async function startSweep(): Promise<void> {
  if (!staat.selectie) return;
  staat.sweepBezig = true;
  staat.sweepResultaat = null;
  try {
    staat.sweepResultaat = await sweepLagen(staat.selectie.rd, staat.bouwplan, staat.aannames, 12, (n) => {
      staat.sweepVoortgang = n;
    });
  } finally {
    staat.sweepBezig = false;
  }
}

async function toonOpKaart(): Promise<void> {
  staat.simulatieBezig = true;
  staat.simulatie = null;
  try {
    await berekenVakUitkomsten(staat.bouwplan, (klaar, totaal) => {
      staat.simulatieVoortgang = { klaar, totaal };
    });
    const samenvatting: Record<string, string> = {};
    const { rasterStaat } = await import("../domein/vakken.ts");
    for (const vak of rasterStaat.raster?.vakken ?? []) {
      if (vak.uitkomst) samenvatting[`${vak.rd[0]},${vak.rd[1]}`] = vak.uitkomst.label;
    }
    staat.simulatie = samenvatting;
    staat.thema = "uitkomst";
  } finally {
    staat.simulatieBezig = false;
  }
}

const cel = (r: SweepRij): { achtergrond: string; teken: string } => {
  if (r.eindoordeel === "belemmerd") return { achtergrond: "#6e2f2f", teken: "nee" };
  if (r.eindoordeel === "geen belemmering") return { achtergrond: "#2e5c35", teken: "ja" };
  return { achtergrond: "#6e5a2f", teken: "?" };
};
</script>

<template>
  <nldd-text size="sm" color="secondary"><p>Simuleren</p></nldd-text>
  <nldd-title size="display-2" heading-level="2" text="Bouwplan en scenario's variëren"></nldd-title>
  <nldd-text size="sm" color="secondary">
    <p v-if="staat.selectie">Punt RD {{ staat.selectie.rd[0] }}, {{ Math.round(staat.selectie.rd[1]) }}. Verkenning, geen besluit.</p>
    <p v-else>Kies eerst een plek op de kaart of onder Testpunten.</p>
    <p>Situatie: het bouwplan — {{ samenvattingBouwplan(staat.bouwplan) }}.</p>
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

  <nldd-title size="display-4" heading-level="3" text="Scenario-gegevens"></nldd-title>
  <nldd-text size="sm" color="secondary"><p>Wat de kaart niet weet, is onbekend; onbekend rekent alle polariteiten door als scenario. De engine verzint niets.</p></nldd-text>
  <nldd-form-field v-for="a in scenarioLijst" :key="a.id" :label="a.label">
    <nldd-segmented-control :value="staat.aannames[a.id]" @change="(e) => (staat.aannames[a.id] = seg(e) as ScenarioWaarde)">
      <nldd-segmented-control-item v-for="w in waardes" :key="w" :value="w" :text="w"></nldd-segmented-control-item>
    </nldd-segmented-control>
  </nldd-form-field>

  <nldd-spacer size="16"></nldd-spacer>
  <nldd-button-group>
    <nldd-button appearance="primary" :disabled="!staat.selectie || staat.sweepBezig" :text="staat.sweepBezig ? `Rekenen… laag ${staat.sweepVoortgang}/12` : 'Toon de uitkomst per aantal lagen'" @click="startSweep"></nldd-button>
    <nldd-button appearance="secondary" :disabled="staat.simulatieBezig" :text="staat.simulatieBezig ? `Alle vakken rekenen… ${staat.simulatieVoortgang.klaar}/${staat.simulatieVoortgang.totaal}` : 'Toon de uitkomst op de kaart'" @click="toonOpKaart"></nldd-button>
  </nldd-button-group>

  <nldd-text v-if="staat.simulatie" size="sm" color="secondary">
    <p>De kaartlaag Uitkomst toont nu de live herberekende uitkomst van dit bouwplan ({{ Object.keys(staat.simulatie).length }} vakken). Verander daarna iets, dan rekent de laag opnieuw.</p>
  </nldd-text>

  <template v-if="sweep">
    <nldd-title size="display-4" heading-level="3" text="Uitkomst per aantal lagen"></nldd-title>
    <nldd-text size="sm" color="secondary">
      <p>
        Deterministisch eindoordeel over de limiet-artikelen: bij hoeveel lagen slaat een
        hoogte-regel om? ja = geen belemmering, nee = belemmerd (artikel erbij in Toets),
        ? = alleen scenario's/onthoudingen.
      </p>
    </nldd-text>
    <div style="overflow-x:auto">
      <table class="sweep-tabel">
        <tbody>
          <tr>
            <th>Lagen</th>
            <td v-for="r in sweep!" :key="`l${r.lagen}`">{{ r.lagen }}</td>
          </tr>
          <tr>
            <th>Hoogte (m)</th>
            <td v-for="r in sweep!" :key="`h${r.lagen}`">{{ r.hoogte.toLocaleString("nl-NL") }}</td>
          </tr>
          <tr>
            <th><strong>Eindoordeel limiet-artikelen</strong></th>
            <td v-for="r in sweep!" :key="`u${r.lagen}`"
              :style="{ background: cel(r).achtergrond }"
              :title="r.belemmerdDoor.length ? r.belemmerdDoor.join(', ') : ''">
              {{ cel(r).teken }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <nldd-spacer size="12"></nldd-spacer>
    <nldd-text size="sm" color="secondary"><p>De sweep rekent live met de RegelRecht-engine in je browser; er gaat niets naar een server.</p></nldd-text>
  </template>
</template>
