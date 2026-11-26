<script setup lang="ts">
/**
 * Paneel — zwevend ín het kaartkader, conform het origineel (.paneel met
 * blur, schaduw en clamp-breedte; .breed voor het brede DSO-tabblad;
 * .klein voor de geminimaliseerde staat). Tabs zijn een nldd-tab-bar met
 * eigen "Meer tabs"-overflow; rechts de uitleg-knop en minimaliseren.
 */
import { staat } from "../domein/bouwplan.ts";
import TabPunt from "./TabPunt.vue";
import TabToets from "./TabToets.vue";
import TabSimuleren from "./TabSimuleren.vue";
import TabTestpunten from "./TabTestpunten.vue";
import TabOmzetting from "./TabOmzetting.vue";

const tabs = [
  { id: "punt", tekst: "Op dit punt" },
  { id: "toets", tekst: "Toets" },
  { id: "simuleren", tekst: "Simuleren" },
  { id: "testpunten", tekst: "Testpunten" },
  { id: "omzetting", tekst: "Omzetting" },
] as const;

function opSelect(item: unknown): void {
  const tekst = String((item as { text?: string })?.text ?? "");
  const tab = tabs.find((t) => t.tekst === tekst);
  if (tab) staat.tab = tab.id;
}
</script>

<template>
  <section
    class="paneel"
    :class="{ breed: staat.tab === 'omzetting', klein: staat.paneelMin }"
    aria-label="Paneel bij de kaart"
  >
    <div class="paneel-kop">
      <nldd-tab-bar accessible-label="Paneel" style="min-width:0;flex:1">
        <nldd-tab-bar-item
          v-for="t in tabs"
          :key="t.id"
          :text="t.tekst"
          :current="staat.tab === t.id"
          @select="opSelect($event.detail?.item)"
        ></nldd-tab-bar-item>
      </nldd-tab-bar>
      <nldd-icon-button
        icon="book"
        text="Uitleg: wat de termen betekenen"
        @click="staat.sheet = 'uitleg'"
      ></nldd-icon-button>
      <nldd-icon-button
        :icon="staat.paneelMin ? 'chevron-left' : 'chevron-right'"
        :text="staat.paneelMin ? 'Paneel tonen' : 'Paneel minimaliseren'"
        @click="staat.paneelMin = !staat.paneelMin"
      ></nldd-icon-button>
    </div>
    <div v-if="staat.paneelMin" class="paneel-klein">
      <div class="klein-rij">
        <nldd-text size="xs" color="secondary" text="Paneel is geminimaliseerd"></nldd-text>
      </div>
      <div class="klein-rij">
        <nldd-button size="sm" appearance="secondary" text="Op dit punt" @click="staat.paneelMin = false; staat.tab = 'punt'"></nldd-button>
        <nldd-button size="sm" appearance="secondary" text="Toets" @click="staat.paneelMin = false; staat.tab = 'toets'"></nldd-button>
        <nldd-button size="sm" appearance="secondary" text="Testpunten" @click="staat.paneelMin = false; staat.tab = 'testpunten'"></nldd-button>
      </div>
    </div>
    <div v-else class="paneel-inhoud">
      <TabPunt v-if="staat.tab === 'punt'" />
      <TabToets v-else-if="staat.tab === 'toets'" />
      <TabSimuleren v-else-if="staat.tab === 'simuleren'" />
      <TabTestpunten v-else-if="staat.tab === 'testpunten'" />
      <TabOmzetting v-else />
    </div>
  </section>
</template>
