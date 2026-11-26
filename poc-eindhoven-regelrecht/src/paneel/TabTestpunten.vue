<script setup lang="ts">
/** Tab "Testpunten": plekken als nldd-list + live verificatie op P1 tegen het build-orakel. */
import { computed, ref } from "vue";
import { bron, type Springdoel } from "../bron/bron.ts";
import { staat } from "../domein/bouwplan.ts";
import { toetsOpPunt } from "../domein/toets.ts";
import { verifieerP1, type VerificatieRapport } from "../domein/vergelijk.ts";

const punten = computed(() => bron.testpunten());
const doelen = computed(() => bron.springdoelen());
const verificatie = ref<VerificatieRapport | null>(null);
const verifieerBezig = ref(false);

function kies(p: { rd: [number, number]; naam: string; waarom?: string }): void {
  staat.selectie = { rd: p.rd, naam: p.naam, waarom: p.waarom };
  staat.tab = "punt";
}

function springNaar(d: Springdoel): void {
  const naam = d.naam.charAt(0).toUpperCase() + d.naam.slice(1);
  staat.selectie = {
    rd: d.rd,
    naam,
    waarom: `Springdoel: centrum van de zone "${d.naam}" (${(d.oppervlakM2 / 1e6).toLocaleString("nl-NL", { maximumFractionDigits: 1 })} km²) — de toets werkt hier net als in Woensel.`,
  };
  staat.tab = "punt";
}

async function verifieer(): Promise<void> {
  const p1 = punten.value.find((p) => p.naam.startsWith("P1"));
  if (!p1) return;
  verifieerBezig.value = true;
  verificatie.value = null;
  try {
    const res = await toetsOpPunt(p1.rd, staat.bouwplan, staat.aannames);
    verificatie.value = verifieerP1(res);
  } finally {
    verifieerBezig.value = false;
  }
}
</script>

<template>
  <nldd-title size="display-2" heading-level="2" text="Testpunten"></nldd-title>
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
  <nldd-text size="sm" color="secondary"><p>Verkenning, geen besluit.</p></nldd-text>

  <nldd-spacer size="16"></nldd-spacer>
  <nldd-title size="display-4" heading-level="3" text="Andere wijken en zones"></nldd-title>
  <nldd-text size="sm" color="secondary">
    <p>
      De toets, de zones en de omzetting gelden over de hele gemeente. Kies een
      springdoel (centrum van een GIO-zone) om daar te toetsen; het vakraster
      volgt daarna het kaartbeeld.
    </p>
  </nldd-text>
  <nldd-list accessible-label="Springdoelen">
    <nldd-list-item
      v-for="d in doelen"
      :key="d.naam"
      button
      @click="springNaar(d)"
    >
      <nldd-text-cell
        :text="d.naam"
        :supporting-text="`${d.soort} · ${(d.oppervlakM2 / 1e6).toLocaleString('nl-NL', { maximumFractionDigits: 1 })} km² · RD ${Math.round(d.rd[0])}, ${Math.round(d.rd[1])}`"
      ></nldd-text-cell>
    </nldd-list-item>
  </nldd-list>

  <nldd-spacer size="16"></nldd-spacer>
  <nldd-title size="display-4" heading-level="3" text="Verificatie op P1"></nldd-title>
  <nldd-text size="sm" color="secondary">
    <p>
      P1 is het canonieke toetspunt van de tpod-punt-toets (DSO pre-productie,
      8-11-2026): 457 formalized artikelen, 434 scenario + 23 onthouding. Recomputeer
      de toets live in je browser en leg hem naast dat build-orakel.
    </p>
  </nldd-text>
  <nldd-button appearance="secondary" size="sm" :disabled="verifieerBezig" :text="verifieerBezig ? 'Rekenen…' : 'Toets P1 en vergelijk'" @click="verifieer"></nldd-button>

  <template v-if="verificatie">
    <div class="veroordeling" :class="verificatie.klopt ? 'toegestaan' : 'onthouding'">
      <nldd-title size="display-5" heading-level="4" :text="verificatie.klopt ? 'Klopt met het orakel' : 'Afwijkingen t.o.v. het orakel'"></nldd-title>
      <nldd-text size="sm" color="secondary">
        <p>
          Status: {{ verificatie.kloppend }}/{{ verificatie.vergeleken }} artikelen gelijk ·
          scenario-runs afwijkend: {{ verificatie.runAfwijkend }} ·
          tellingen gerekend {{ JSON.stringify(verificatie.tellingen_gerekend) }}
        </p>
      </nldd-text>
    </div>
    <template v-if="verificatie.gemist.length">
      <h3>Gemist t.o.v. de DSO-hit (gedocumenteerde divergentie)</h3>
      <p v-for="g in verificatie.gemist" :key="g.nummer">
        <strong>art. {{ g.nummer }}</strong> — orakel: {{ g.verwacht }}<br />
        <span class="mat">{{ g.toelichting }}</span>
      </p>
    </template>
    <template v-if="verificatie.verbeterd.length">
      <h3>Beter dan het orakel (verwachte voorstel-verbetering)</h3>
      <p class="mat">
        Het build-orakel rekende zonder voorstel: numerieke gegevens waren onbekend en gaven
        een onthouding. Met de bouwhoogte van het bouwplan kan de engine hier wél beslissen.
      </p>
      <p v-for="w in verificatie.verbeterd" :key="w.nummer">
        <strong>art. {{ w.nummer }}</strong> — orakel: onthouding, hier: {{ w.gerekend }}
      </p>
    </template>
    <template v-if="verificatie.afwijkend.length">
      <h3>Afwijkende statussen (échte divergentie)</h3>
      <p v-for="a in verificatie.afwijkend" :key="a.nummer">
        <strong>art. {{ a.nummer }}</strong> — orakel: {{ a.verwacht }}, gerekend: {{ a.gerekend }}
      </p>
    </template>
    <nldd-text v-if="verificatie.klopt" size="sm" color="secondary">
      <p>
        Alle {{ verificatie.vergeleken }} gezamenlijke artikelen hebben dezelfde status of zijn
        een verwachte voorstel-verbetering; de scenario-uitkomsten zijn volledig gelijk
        ({{ verificatie.runAfwijkend }} afwijkend); de {{ verificatie.gemist.length }} gemiste
        artikelen zijn de gedocumenteerde DSO-divergentie (DSO-hit ruimer dan GIO-geometrie).
      </p>
    </nldd-text>
  </template>
</template>
