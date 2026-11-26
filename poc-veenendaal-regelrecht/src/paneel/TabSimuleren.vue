<script setup lang="ts">
/** Tab "Simuleren": sweep per aantal lagen + aannames + "Toon de uitkomst op de kaart". */
import { computed } from "vue";
import { staat, uitkomstLabel, samenvattingBouwplan, type AannameWaarde } from "../domein/bouwplan.ts";
import { sweepLagen, simulatieOverVakken } from "../domein/toets.ts";

const woningtypes = [
  { id: "gestapeld", tekst: "Gestapeld" },
  { id: "aaneen", tekst: "Aaneen" },
  { id: "twee-aaneen", tekst: "Twee-aaneen" },
  { id: "vrijstaand", tekst: "Vrijstaand" },
] as const;

const soorten = [
  { id: "overig", tekst: "Overig" },
  { id: "stadswoning", tekst: "Stadswoning" },
  { id: "parkeerhub", tekst: "Parkeerhub" },
] as const;

const sweep = computed(() => staat.sweepResultaat as Awaited<ReturnType<typeof sweepLagen>> | null);

const aannamesLijst: { id: keyof typeof staat.aannames; label: string }[] = [
  { id: "welstand", label: "Welstandsoordeel" },
  { id: "bodem", label: "Bodemgegevens" },
  { id: "parkeren", label: "Parkeren, laden en lossen" },
  { id: "overigeGegevens", label: "Overige gegeven-artikelen (incl. andere overheden)" },
];

const waardes: AannameWaarde[] = ["gunstig", "onbekend", "ongunstig"];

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
    staat.sweepResultaat = await sweepLagen(staat.selectie.rd, staat.bouwplan, staat.aannames, (n) => {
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
    staat.simulatie = await simulatieOverVakken(staat.bouwplan, staat.aannames, (klaar, totaal) => {
      staat.simulatieVoortgang = { klaar, totaal };
    });
    staat.thema = "uitkomst";
  } finally {
    staat.simulatieBezig = false;
  }
}

const omslagMerk = (uitkomsten: (string | null)[], i: number): boolean =>
  i > 0 && uitkomsten[i] !== uitkomsten[i - 1];
</script>

<template>
  <nldd-text size="sm" color="secondary"><p>Simuleren</p></nldd-text>
  <nldd-title size="display-2" heading-level="2" text="Wat als het bouwplan anders is?"></nldd-title>
  <nldd-text size="sm" color="secondary">
    <p v-if="staat.selectie">Punt RD {{ staat.selectie.rd[0] }}, {{ Math.round(staat.selectie.rd[1]) }}. Verkenning, geen besluit.</p>
    <p v-else>Kies eerst een plek op de kaart of onder Testpunten.</p>
    <p>Situatie: het bouwplan — {{ samenvattingBouwplan(staat.bouwplan) }}.</p>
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
  <nldd-form-field label="Soort gebouw (telt in Het Ambacht, artikel 54)">
    <nldd-segmented-control :value="staat.bouwplan.soortGebouw" @change="(e) => (staat.bouwplan.soortGebouw = seg(e) as typeof staat.bouwplan.soortGebouw)">
      <nldd-segmented-control-item v-for="s in soorten" :key="s.id" :value="s.id" :text="s.tekst"></nldd-segmented-control-item>
    </nldd-segmented-control>
  </nldd-form-field>
  <nldd-switch-field label="Het bouwplan voegt woningen toe" :checked="staat.bouwplan.voegtWoningenToe" @change="(e) => (staat.bouwplan.voegtWoningenToe = Boolean((e as CustomEvent).detail?.checked ?? (e.target as HTMLInputElement).checked))"></nldd-switch-field>

  <nldd-title size="display-4" heading-level="3" text="Gegevens invullen"></nldd-title>
  <nldd-text size="sm" color="secondary"><p>Wat de kaart niet weet, is onbekend; onbekend geeft een onthouding. De engine verzint niets.</p></nldd-text>
  <nldd-form-field v-for="a in aannamesLijst" :key="a.id" :label="a.label">
    <nldd-segmented-control :value="staat.aannames[a.id]" @change="(e) => (staat.aannames[a.id] = seg(e) as AannameWaarde)">
      <nldd-segmented-control-item v-for="w in waardes" :key="w" :value="w" :text="w"></nldd-segmented-control-item>
    </nldd-segmented-control>
  </nldd-form-field>
  <nldd-form-field label="Funderingsdiepte (m)">
    <nldd-number-field :value="staat.aannames.funderingsdiepteM ?? undefined" min="0" max="60" step="1" @input="(e) => (staat.aannames.funderingsdiepteM = num(e) || null)"></nldd-number-field>
  </nldd-form-field>
  <nldd-text size="sm" color="secondary"><p>De diepte van de fundering telt bij het verbod van de provincie vanaf 30 m.</p></nldd-text>

  <nldd-spacer size="16"></nldd-spacer>
  <nldd-button-group>
    <nldd-button appearance="primary" :disabled="!staat.selectie || staat.sweepBezig" :text="staat.sweepBezig ? `Rekenen… laag ${staat.sweepVoortgang}/15` : 'Toon de uitkomst per aantal lagen'" @click="startSweep"></nldd-button>
    <nldd-button appearance="secondary" :disabled="staat.simulatieBezig" :text="staat.simulatieBezig ? `Alle vakken opnieuw rekenen… ${staat.simulatieVoortgang.klaar}/${staat.simulatieVoortgang.totaal}` : 'Toon de uitkomst op de kaart'" @click="toonOpKaart"></nldd-button>
  </nldd-button-group>

  <nldd-text v-if="staat.simulatie" size="sm" color="secondary">
    <p>De kaartlaag Uitkomst toont nu de live herberekende uitkomst van dit bouwplan ({{ Object.keys(staat.simulatie).length }} vakken). Verander daarna iets, dan rekent de laag opnieuw.</p>
  </nldd-text>

  <template v-if="sweep">
    <nldd-title size="display-4" heading-level="3" text="Uitkomst per aantal lagen"></nldd-title>
    <nldd-text size="sm" color="secondary"><p>De toets voor 1 tot en met 15 lagen: bij hoeveel lagen slaat een regel om? Streep = regel slaat om.</p></nldd-text>
    <div style="overflow-x:auto">
      <table class="sweep-tabel">
        <caption class="sr-only" style="position:absolute;width:1px;height:1px;overflow:hidden">Tijdelijk deel: uitkomst per aantal lagen</caption>
        <thead>
          <tr>
            <th>Lagen</th>
            <th v-for="(n, i) in sweep!.lagen" :key="n">
              <div>{{ n }}</div>
              <nldd-text size="sm" color="secondary"><span>{{ (n * staat.bouwplan.meterPerLaag).toLocaleString('nl-NL') }}</span></nldd-text>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="rij in sweep!.rijen" :key="rij.label">
            <th>{{ rij.label }}</th>
            <td v-for="(u, i) in rij.uitkomsten" :key="i"
              :style="{ background: u === 'toegestaan' ? '#2e5c35' : u === 'niet toegestaan' ? '#6e2f2f' : u === 'onthouding' ? '#6e5a2f' : 'transparent', fontWeight: omslagMerk(rij.uitkomsten, i) ? 800 : 400 }">
              {{ u === 'toegestaan' ? 'ja' : u === 'niet toegestaan' ? 'nee' : u === 'onthouding' ? '?' : '·' }}
            </td>
          </tr>
          <tr>
            <th><strong>Omgevingsplan, artikel 22.29 — eindoordeel</strong></th>
            <td v-for="(u, i) in sweep!.eindoordeel" :key="i"
              :style="{ background: u === 'toegestaan' ? '#2e5c35' : u === 'niet toegestaan' ? '#6e2f2f' : u === 'onthouding' ? '#6e5a2f' : 'transparent' }">
              {{ u ? uitkomstLabel(u) : '·' }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <nldd-spacer size="12"></nldd-spacer>
    <nldd-text size="sm" color="secondary"><p>De sweep rekent live met de RegelRecht-engine in je browser; er gaat niets naar een server.</p></nldd-text>
  </template>
</template>
