<script setup lang="ts">
/**
 * Tab "Met en zonder DSO": subtabs Op dit punt / Simuleren / Scenario's /
 * Kerncijfers. Op dit punt zet het eerste spoor (vooraf gerekend) naast het
 * DSO-spoor, met klikbare artikelen (volledige tekst) en de plichten.
 */
import { computed, ref } from "vue";
import { bron, type ArtikelInfo } from "../bron/bron.ts";
import { staat, uitkomstLabel, openInfo } from "../domein/bouwplan.ts";
import { vakkenIndex } from "../domein/vakken.ts";
import { regelingVoorSelector } from "../engine/registry.ts";
import { scenarioRijen, kerncijfers, type ScenarioRij } from "../domein/vergelijk.ts";

const delen = [
  { id: "punt", tekst: "Op dit punt" },
  { id: "simuleren", tekst: "Simuleren" },
  { id: "scenarios", tekst: "Scenario's" },
  { id: "kerncijfers", tekst: "Kerncijfers" },
] as const;

const reeks = ref<"woontoren" | "besluiten">("woontoren");

const vak = computed(() => (staat.selectie ? vakkenIndex().opRd(staat.selectie.rd) : null));
const demoArt = computed(() => bron.demo().artikelen as Record<string, ArtikelInfo>);

const rijen = computed<ScenarioRij[]>(() => scenarioRijen()[reeks.value]);
const cijfers = computed(() => kerncijfers());

/** Klik op een artikel: volledige tekst uit de DSO-regeling in een sheet. */
function toonArtikel(selector: string): void {
  const [r, a] = selector.split("|");
  const reg = regelingVoorSelector(r);
  const art = reg?.artikelen.get(a);
  const info = demoArt.value[selector];
  const rawTitel = info?.t ?? art?.titel ?? `Artikel ${a}`;
  const titel = /^artikel/i.test(rawTitel) ? rawTitel : `Artikel ${a} ${rawTitel}`;
  const secties: { kop: string; tekst: string; mat?: boolean }[] = [];
  if (art?.tekst) secties.push({ kop: "Tekst uit het DSO", tekst: art.tekst });
  if (art?.url) secties.push({ kop: "Bron", tekst: art.url, mat: true });
  if (info) secties.push({ kop: "Rol op deze plek", tekst: `${info.rol}${info.g ? ` — grond: ${info.g}` : ""}`, mat: true });
  secties.push({ kop: "Regeling", tekst: `${reg?.titel ?? reg?.naam ?? r} (geldig vanaf ${reg?.validFrom ?? "?"})`, mat: true });
  openInfo(titel, secties);
}

/** Klik op een scenario: verwacht vs. gerekend, met de details van beide sporen. */
function toonScenario(s: ScenarioRij): void {
  const secties: { kop: string; tekst: string; mat?: boolean }[] = [];
  secties.push({ kop: "Verwachting", tekst: `${uitkomstLabel(s.verwacht?.uitkomst)}${s.besluit ? ` — ${s.besluit}` : ""}` });
  if (s.niet_te_plaatsen?.oud?.length) secties.push({ kop: "Niet te plaatsen (vóór DSO)", tekst: s.niet_te_plaatsen.oud.join("\n"), mat: true });
  if (s.niet_te_plaatsen?.dso?.length) secties.push({ kop: "Niet te plaatsen (met DSO)", tekst: s.niet_te_plaatsen.dso.join("\n"), mat: true });
  if (s.oud) {
    secties.push({
      kop: "Vóór DSO",
      tekst: `${uitkomstLabel(s.oud.uitkomst)} — gerekend: ${(s.oud.gerekend ?? []).join(", ") || "—"}`,
    });
    if (s.oud.open?.length) secties.push({ kop: "Open vragen vóór DSO", tekst: s.oud.open.join("\n"), mat: true });
  }
  if (s.dso) {
    secties.push({
      kop: "Met DSO",
      tekst: `${uitkomstLabel(s.dso.totaal ?? s.dso.uitkomst)}${s.dso.deel ? ` — bouwregels: ${s.dso.deel.bouwregels}, gebruiksregels: ${s.dso.deel.gebruiksregels}, aanvullend: ${s.dso.deel.aanvullend}` : ""}`,
    });
    if (s.dso.plichten?.length) secties.push({ kop: "Plichten", tekst: s.dso.plichten.join("\n"), mat: true });
  }
  secties.push({
    kop: "Klopt de uitkomst?",
    tekst: `vóór DSO: ${s.oudGoed === true ? "goed" : s.oudGoed === false ? "afwijkend" : "—"} · met DSO: ${s.dsoGoed === true ? "goed" : s.dsoGoed === false ? "afwijkend" : "—"}`,
  });
  openInfo(s.naam, secties);
}

const dsoPlannen = computed(() => vak.value?.dso?.plannen ?? []);
const dsoPlichten = computed(() => vak.value?.dso?.plichten ?? []);
const dsoAndere = computed(() => vak.value?.dso?.andere ?? {});
const dsoOpen = computed(() => vak.value?.open ?? []);

const artikelGroepen = computed(() => {
  const groepen: Record<string, { selector: string; info: ArtikelInfo }[]> = {};
  const arts = vak.value?.dso?.artikelen ?? {};
  for (const [overheid, lijst] of Object.entries(arts)) {
    groepen[overheid] = lijst
      .map(([selector]) => ({ selector, info: demoArt.value[selector] }))
      .filter((x) => x.info);
  }
  return groepen;
});

function seg(event: Event): string {
  const d = (event as CustomEvent).detail;
  return String(d?.value ?? (event.target as HTMLElement).getAttribute("value") ?? "");
}
</script>

<template>
  <nldd-form-field label="Deel van Met en zonder DSO">
    <nldd-segmented-control :value="staat.dsoDeel" @change="(e) => (staat.dsoDeel = seg(e) as typeof staat.dsoDeel)">
      <nldd-segmented-control-item v-for="d in delen" :key="d.id" :value="d.id" :text="d.tekst"></nldd-segmented-control-item>
    </nldd-segmented-control>
  </nldd-form-field>

  <!-- ============ OP DIT PUNT ============ -->
  <template v-if="staat.dsoDeel === 'punt'">
    <template v-if="!vak">
      <nldd-text size="sm" color="secondary"><p>Kies eerst een plek op de kaart of onder Testpunten.</p></nldd-text>
    </template>
    <template v-else>
      <nldd-text size="sm" color="secondary"><p>Geldend recht</p></nldd-text>
      <nldd-title size="display-2" heading-level="2" :text="`Vak bij RD ${vak.rd[0]}, ${vak.rd[1]}`"></nldd-title>
      <nldd-text size="sm" color="secondary"><p>Gestapeld woongebouw, 5 lagen van 3,2 m, 20 woningen. Open gegevens gunstig.</p></nldd-text>

      <nldd-title size="display-4" heading-level="3" text="Eerste PoC — Vóór DSO"></nldd-title>
      <nldd-text size="sm" color="secondary"><p>Eigen downloads, lagen en regels met de hand. Alleen de gemeente.</p></nldd-text>
      <span class="uik" :class="vak.oud?.tijdelijk?.uitkomst === 'toegestaan' ? 'toegestaan' : vak.oud?.tijdelijk?.uitkomst === 'niet toegestaan' ? 'niet' : 'onthouding'">
        {{ vak.oud?.tijdelijk?.uitkomst ? uitkomstLabel(vak.oud.tijdelijk.uitkomst) : 'rekent hier niet' }}
      </span>
      <nldd-text size="sm" color="secondary">
        <p v-for="o in vak.oud?.tijdelijk?.stappen ?? []" :key="String(o.regeling) + String(o.artikel)">{{ o.regeling }}, artikel {{ o.artikel }} — {{ o.uitkomst ?? 'onthouding' }}</p>
        <p v-for="op in vak.open ?? []" :key="op">⚠ {{ op }}</p>
      </nldd-text>

      <nldd-title size="display-4" heading-level="3" text="DSO-spoor — Met DSO"></nldd-title>
      <nldd-text size="sm" color="secondary"><p>Plannen, regels en teksten uit het DSO. Alle overheden.</p></nldd-text>
      <span class="uik" :class="vak.dso?.totaal === 'toegestaan' ? 'toegestaan' : vak.dso?.totaal === 'niet toegestaan' ? 'niet' : 'onthouding'">
        {{ vak.dso?.totaal ? uitkomstLabel(vak.dso.totaal) : 'rekt hier niet' }}
      </span>

      <template v-if="dsoPlannen.length">
        <nldd-title size="display-5" heading-level="4" text="Plannen, gelaagdheid afgeleid uit de gegevens"></nldd-title>
        <nldd-text size="sm" color="secondary"><p v-for="p in dsoPlannen" :key="p.id">{{ p.naam }} — {{ p.laag }} ({{ p.status }})</p></nldd-text>
      </template>

      <template v-if="dsoAndere && Object.keys(dsoAndere).length">
        <nldd-title size="display-5" heading-level="4" text="Andere overheden"></nldd-title>
        <nldd-text size="sm" color="secondary">
          <p v-for="(v, k) in dsoAndere" :key="k">{{ k === 'ministerie' ? 'Rijk' : k }}: {{ v.aantal }} artikelen gerekend — {{ uitkomstLabel(v.uitkomst) }}</p>
        </nldd-text>
      </template>

      <template v-if="dsoPlichten.length">
        <nldd-title size="display-5" heading-level="4" text="Wat je moet aanvragen of melden"></nldd-title>
        <nldd-text size="sm">
          <p v-for="(p, i) in dsoPlichten" :key="i"><strong>{{ p.overheid }}</strong> — {{ p.tekst }} <span class="mat">({{ p.grond }})</span></p>
        </nldd-text>
      </template>

      <nldd-title size="display-4" heading-level="3" text="Artikelen uit het DSO op deze plek"></nldd-title>
      <nldd-text size="sm" color="secondary"><p>Bij dit bouwplan, per overheid. Klik op een artikel voor de tekst.</p></nldd-text>
      <div v-for="(lijst, overheid) in artikelGroepen" :key="overheid">
        <nldd-title size="display-5" heading-level="4" :text="`${overheid === 'ministerie' ? 'Rijk' : overheid} (${lijst.length})`"></nldd-title>
        <nldd-list accessible-label="Artikelen">
          <nldd-list-item v-for="{ selector, info } in lijst" :key="selector" button @click="toonArtikel(selector)">
            <nldd-text-cell :text="`Artikel ${info.a} ${info.t}`" :supporting-text="info.rol"></nldd-text-cell>
          </nldd-list-item>
        </nldd-list>
      </div>
    </template>
  </template>

  <!-- ============ SIMULEREN ============ -->
  <template v-else-if="staat.dsoDeel === 'simuleren'">
    <nldd-title size="display-2" heading-level="2" text="Simuleren met het DSO-spoor"></nldd-title>
    <nldd-text size="sm" color="secondary">
      <p>De browser laadt de RegelRecht-engine (WASM) en dezelfde {{ staat.regelingenGeladen }} regelingen in YAML die het DSO-spoor gebruikt. Met de standaardinstelling komt er precies hetzelfde uit als vooraf gerekend; het paneel Toets rekent dit live na voor het gekozen punt.</p>
    </nldd-text>
    <nldd-button v-if="staat.selectie" appearance="primary" text="Naar de live toets voor dit punt" @click="staat.tab = 'toets'"></nldd-button>
    <nldd-text v-else size="sm" color="secondary"><p>Kies eerst een plek op de kaart.</p></nldd-text>
  </template>

  <!-- ============ SCENARIO'S ============ -->
  <template v-else-if="staat.dsoDeel === 'scenarios'">
    <nldd-form-field label="Reeks scenario's">
      <nldd-segmented-control :value="reeks" @change="(e) => (reeks = seg(e) as 'woontoren' | 'besluiten')">
        <nldd-segmented-control-item :value="'woontoren'" :text="`Woontoren (${scenarioRijen().woontoren.length})`"></nldd-segmented-control-item>
        <nldd-segmented-control-item :value="'besluiten'" :text="`Besluiten (${scenarioRijen().besluiten.length})`"></nldd-segmented-control-item>
      </nldd-segmented-control>
    </nldd-form-field>
    <nldd-title size="display-2" heading-level="2" :text="reeks === 'woontoren' ? 'Zeventien blinde scenario\u2019s' : 'Echte besluiten van de gemeente'"></nldd-title>
    <nldd-text size="sm" color="secondary"><p>Geschreven door een aparte sessie die alleen de bronnen zag, vóór het modelleren. Bouwplan: 5 lagen van 3,2 m, 20 woningen. Verwachting uit toelichting of regeltekst, met citaat.</p></nldd-text>
    <div style="overflow-x:auto">
      <table class="sweep-tabel">
        <thead><tr><th style="text-align:left">Scenario</th><th>Verwacht</th><th>Vóór DSO</th><th>Met DSO</th></tr></thead>
        <tbody>
          <tr v-for="r in rijen" :key="r.naam" style="cursor:pointer" @click="toonScenario(r)" title="Klik voor de details van dit scenario">
            <td style="text-align:left">{{ r.naam }}</td>
            <td>{{ uitkomstLabel(r.verwacht?.uitkomst) }}</td>
            <td :style="{ fontWeight: r.oudGoed === false ? 700 : 400 }">{{ r.oud?.uitkomst ? uitkomstLabel(r.oud.uitkomst) : '·' }}{{ r.oudGoed === false ? ' ⚠' : '' }}</td>
            <td :style="{ fontWeight: r.dsoGoed === false ? 700 : 400 }">{{ r.dso?.totaal ? uitkomstLabel(r.dso.totaal) : '·' }}{{ r.dsoGoed === false ? ' ⚠' : '' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </template>

  <!-- ============ KERNCIJFERS ============ -->
  <template v-else>
    <nldd-title size="display-2" heading-level="2" text="Kerncijfers"></nldd-title>
    <nldd-text size="sm" color="secondary"><p>Vóór DSO is de eerste PoC; met DSO is het DSO-spoor. Zelfde bouwplan, zelfde engine.</p></nldd-text>
    <nldd-text size="sm">
      <p><strong>{{ cijfers.vakkenZelfde.goed }} van {{ cijfers.vakkenZelfde.totaal }}</strong> vakken met hetzelfde oordeel van de gemeente (geldend recht)</p>
      <p><strong>{{ cijfers.woontoren.oud }} / {{ cijfers.woontoren.dso }}</strong> van {{ cijfers.woontoren.totaal }} woontoren-scenario's goed, vóór / met DSO</p>
      <p><strong>{{ cijfers.besluiten.oud }} / {{ cijfers.besluiten.dso }}</strong> van {{ cijfers.besluiten.totaal }} besluit-scenario's goed, vóór / met DSO</p>
      <p><strong>{{ cijfers.gemeenteArtikelen.oud }} / {{ cijfers.gemeenteArtikelen.dso }}</strong> van {{ cijfers.gemeenteArtikelen.verwacht }} verwachte gemeentelijke artikelen, vóór (gerekend) / met DSO (gevonden)</p>
      <p><strong>{{ cijfers.andereOverheden.oud }} / {{ cijfers.andereOverheden.dso }}</strong> van {{ cijfers.andereOverheden.verwacht }} verwachte regels van andere overheden, vóór / met DSO</p>
    </nldd-text>
    <nldd-title size="display-4" heading-level="3" text="Overgang per vak, geldend recht"></nldd-title>
    <nldd-text size="sm" color="secondary"><p v-for="o in cijfers.overgang" :key="o.label">{{ o.label }} — {{ o.aantal }}</p></nldd-text>
    <nldd-title size="display-4" heading-level="3" text="Testdata in de pre-productieomgeving, telt niet mee"></nldd-title>
    <nldd-text size="sm" color="secondary"><p v-for="u in cijfers.uitgesloten" :key="u.id">{{ u.id }} — {{ u.reden }}</p></nldd-text>
  </template>
</template>
