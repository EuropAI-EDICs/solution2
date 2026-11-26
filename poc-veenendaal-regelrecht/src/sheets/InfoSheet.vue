<script setup lang="ts">
/** Algemene info-sheet (artikeltekst, scenario, graafknoop-trace) als nldd-sheet. */
import { staat } from "../domein/bouwplan.ts";

defineProps<{ open: boolean }>();
defineEmits<{ close: [] }>();
</script>

<template>
  <nldd-sheet placement="right" width="min(640px, 100%)" :open="open" @close="$emit('close')">
    <nldd-page>
      <nldd-top-title-bar slot="header" :text="staat.infoTitel || 'Details'" dismiss-text="Sluiten"></nldd-top-title-bar>
      <nldd-simple-section>
        <nldd-title size="display-2" heading-level="2" :text="staat.infoTitel || 'Details'"></nldd-title>
        <nldd-rich-text>
          <p v-for="(s, i) in staat.infoSecties" :key="i">
            <strong v-if="s.kop">{{ s.kop }}</strong><br />
            <span :style="s.mat ? 'color: var(--primitives-color-coolgray-600)' : ''">{{ s.tekst }}</span>
          </p>
        </nldd-rich-text>
      </nldd-simple-section>
    </nldd-page>
  </nldd-sheet>
</template>
