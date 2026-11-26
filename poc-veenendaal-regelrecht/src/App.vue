<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { bron } from "./bron/bron.ts";
import { staat, leesUrlStaats, schrijfUrlStaats } from "./domein/bouwplan.ts";
import { engine } from "./engine/laad.ts";
import { laadRegelingen } from "./engine/registry.ts";
import { berekenVakFeiten, vakkenIndex } from "./domein/vakken.ts";
import { toetsOpPunt } from "./domein/toets.ts";
import KaartView from "./kaart/KaartView.vue";
import GraafView from "./graaf/GraafView.vue";
import PaneelView from "./paneel/PaneelView.vue";
import OverSheet from "./sheets/OverSheet.vue";
import UitlegSheet from "./sheets/UitlegSheet.vue";
import InfoSheet from "./sheets/InfoSheet.vue";
import Presentatie from "./sheets/Presentatie.vue";

let gestart = false;
const thema = ref<"systeem" | "licht" | "donker">(
  (localStorage.getItem("nldd-scheme") as "licht" | "donker" | null) === "light"
    ? "licht"
    : (localStorage.getItem("nldd-scheme") as "donker" | null) === "dark"
      ? "donker"
      : "systeem",
);

function zetThema(keuze: "systeem" | "licht" | "donker"): void {
  thema.value = keuze;
  const html = document.documentElement;
  if (keuze === "licht") { html.setAttribute("data-scheme", "light"); localStorage.setItem("nldd-scheme", "light"); }
  else if (keuze === "donker") { html.setAttribute("data-scheme", "dark"); localStorage.setItem("nldd-scheme", "dark"); }
  else { html.removeAttribute("data-scheme"); localStorage.removeItem("nldd-scheme"); }
  document.getElementById("thema-menu")?.hidePopover?.();
}

async function laadAlles(): Promise<void> {
  if (gestart) return;
  gestart = true;
  try {
    staat.laadtekst = "Bron laden…";
    await bron.laad();
    staat.bronVersie = bron.staat.versie;

    staat.laadtekst = "RegelRecht-engine (WASM) laden…";
    const eng = await engine();
    staat.engineVersie = eng.version();

    staat.laadtekst = "Regelingen laden…";
    const fouten = await laadRegelingen(new Date().toISOString().slice(0, 10));
    staat.regelingenGeladen = eng.lawCount();
    if (fouten.length) console.warn("regelingen met fouten:", fouten);

    staat.geladen = true;

    await berekenVakFeiten((klaar, totaal) => {
      staat.vakFeitenVoortgang = { klaar, totaal };
    });
  } catch (fout) {
    staat.laadtekst = `Laden mislukt: ${String(fout)} — ontbreekt public/bron/spoorzone.json? Draai tools/haal_bron_op.py.`;
  }
}

onMounted(() => {
  leesUrlStaats();
  laadAlles();
});

// URL-state bijhouden zoals het origineel (rd, weergave, tab, thema, deel)
watch(() => [staat.selectie, staat.weergave, staat.tab, staat.thema, staat.dsoDeel], schrijfUrlStaats, { deep: true });

async function hertoets(): Promise<void> {
  if (!staat.selectie || !staat.geladen) return;
  staat.toetsBezig = true;
  try {
    staat.toetsResultaat = await toetsOpPunt(staat.selectie.rd, staat.bouwplan, staat.aannames);
  } finally {
    staat.toetsBezig = false;
  }
}
watch(() => [staat.selectie, staat.geladen, staat.bouwplan.lagen, staat.bouwplan.meterPerLaag, staat.bouwplan.woningen, staat.bouwplan.woningtype, staat.bouwplan.soortGebouw, staat.aannames], hertoets, { deep: true });

function kiesPunt(p: { rd: [number, number]; naam?: string; waarom?: string }): void {
  staat.selectie = p;
}
</script>

<template>
  <nldd-shell>
    <div class="app-hoofd">
      <div class="waarschuwingsstrook" role="status">
        <strong>Spoorzone Veenendaal — demonstratie, Verkenning</strong>
        <span class="strook-tekst">Verkenning op openbare plannen, deels met aannames; niet juridisch getoetst. Geen vergunning of advies.</span>
        <a class="strook-link" href="https://poc.regelrecht.rijks.app/" target="_blank" rel="noopener">Alle proof-of-concepts</a>
      </div>

      <nldd-skip-link href="#inhoud" text="Direct naar de kaart en het paneel"></nldd-skip-link>
      <header class="app-kop">
        <img class="rijkswapen" src="./assets/rijkswapen.svg" alt="Rijkswapen - Rijksoverheid" />
        <div class="kop-titels">
          <nldd-title size="display-3" heading-level="1" text="Spoorzone Veenendaal"></nldd-title>
          <nldd-text size="sm" color="secondary"><p>Verkenning · kan hier een woontoren van 5 lagen?</p></nldd-text>
        </div>
        <div class="kop-acties">
          <nldd-button appearance="secondary" size="sm" text="Over deze PoC" @click="staat.sheet = 'over'"></nldd-button>
          <nldd-button appearance="secondary" size="sm" start-icon="presentation" text="Presentatie" @click="staat.presentatie = true"></nldd-button>
          <nldd-button
            appearance="neutral-transparent"
            size="sm"
            start-icon="light-mode"
            text="Weergave"
            expandable
            popup-type="menu"
            popovertarget="thema-menu"
            accessible-label="Kies licht of donker"
          ></nldd-button>
        </div>
      </header>

      <template v-if="!staat.geladen">
        <nldd-container padding="24">
          <nldd-text size="md" color="secondary"><p>{{ staat.laadtekst }}</p></nldd-text>
        </nldd-container>
      </template>

      <template v-else>
        <div class="kaarttab" id="inhoud">
          <div class="kaartkader">
            <KaartView v-show="staat.weergave === 'kaart'" @kies="kiesPunt" />
            <GraafView v-if="staat.weergave === 'graaf'" />
            <PaneelView />
          </div>
        </div>
        <footer class="footer">
          <nldd-text size="sm" color="secondary">
            <p>
              RegelRecht-engine {{ staat.engineVersie }}, {{ staat.regelingenGeladen }} regelingen geladen,
              gegevens {{ staat.bronVersie }}. DSO-spoor: {{ vakkenIndex().vakken.filter(v => !v.extra).length }} vakken van 40 m,
              {{ Object.keys(bron.demo().artikelen).length }} artikelen, deels uit de pre-productieomgeving.
              Verkenning, geen besluit.
            </p>
          </nldd-text>
        </footer>
      </template>
    </div>

    <OverSheet :open="staat.sheet === 'over'" @close="staat.sheet = ''" />
    <UitlegSheet :open="staat.sheet === 'uitleg'" @close="staat.sheet = ''" />
    <InfoSheet :open="staat.sheet === 'info'" @close="staat.sheet = ''" />
    <Presentatie :open="staat.presentatie" @update:open="(v) => (staat.presentatie = v)" @close="staat.presentatie = false" />

    <nldd-menu id="thema-menu" accessible-label="Kies licht of donker">
      <nldd-menu-item type="radio" text="Systeem" icon="display" :selected="thema === 'systeem'" @click="zetThema('systeem')"></nldd-menu-item>
      <nldd-menu-item type="radio" text="Licht" icon="light-mode" :selected="thema === 'licht'" @click="zetThema('licht')"></nldd-menu-item>
      <nldd-menu-item type="radio" text="Donker" icon="dark-mode" :selected="thema === 'donker'" @click="zetThema('donker')"></nldd-menu-item>
    </nldd-menu>
  </nldd-shell>
</template>
