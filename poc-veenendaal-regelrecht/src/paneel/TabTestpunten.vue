<script setup lang="ts">
/** Tab "Testpunten": plekken als nldd-list met button-rijen. */
import { computed } from "vue";
import { bron } from "../bron/bron.ts";
import { staat } from "../domein/bouwplan.ts";

const punten = computed(() => bron.testpunten());

function kies(p: (typeof punten.value)[number]): void {
  staat.selectie = { rd: p.rd, naam: p.naam, waarom: p.waarom };
  staat.tab = "punt";
}
</script>

<template>
  <nldd-title size="display-2" heading-level="2" text="Testpunten en voorbeeldplekken"></nldd-title>
  <nldd-text size="sm" color="secondary"><p>Kies een plek; de kaart springt erheen en je ziet wat daar geldt.</p></nldd-text>
  <nldd-list accessible-label="Testpunten">
    <nldd-list-item
      v-for="p in punten"
      :key="p.naam"
      button
      @click="kies(p)"
    >
      <nldd-text-cell :text="p.naam" :supporting-text="p.waarom"></nldd-text-cell>
    </nldd-list-item>
  </nldd-list>
  <nldd-spacer size="8"></nldd-spacer>
  <nldd-text size="sm" color="secondary"><p>P1 tot en met P4 zijn de testpunten voor de toets en staan genummerd op de kaart. Verkenning, geen besluit.</p></nldd-text>
</template>
