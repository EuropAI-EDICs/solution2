<script setup lang="ts">
/** Sheet "Over deze PoC" als nldd-sheet (rechts), conform origineel. */
defineProps<{ open: boolean }>();
defineEmits<{ close: [] }>();

const stappen = [
  { kop: "Kies een plek", tekst: "Klik op de kaart, of kies een plek onder Testpunten. Onder \"Op dit punt\" zie je de instrument-gelaagdheid: het ambtsgebied, of het tijdelijk deel (bruidschat) daar nog geldt, welke GIO-zones het punt raken en welke artikelen het plan daarom worden geraakt." },
  { kop: "Toets", tekst: "Kan het bouwplan op die plek? De live toets rekent met de RegelRecht-engine (WASM) op de geformaliseerde artikelen van het omgevingsplan die het punt raken: limiet-artikelen (bijvoorbeeld maximale bouwhoogte), verbod-artikelen en conversie-equivalentie-artikelen. Onbekende gegevens geven een onthouding." },
  { kop: "Simuleren", tekst: "Stel het bouwplan in en zie per aantal lagen (1 tot en met 12) waar een hoogte-regel omslaat. Met \"Toon de uitkomst op de kaart\" rekent de browser alle vakken van 40 m live na." },
  { kop: "Kaartlagen", tekst: "Linksonder kies je het thema: Plan (de GIO-zones en het tijdelijk deel), Toets (hoeveel artikelen per vak), Uitkomst (de deterministische toets op het bouwplan) of Omzetting (waar de bruidschat nog geldt)." },
  { kop: "Graaf", tekst: "Linksboven op de kaart wissel je naar de graaf: de zones, het bouwplan, de bepalende artikelen en het eindoordeel achter elkaar." },
  { kop: "Uitleg", tekst: "De knop met het boek in het paneel legt de termen uit, zoals onthouding, tijdelijk deel, GIO-zone en scenario." },
  { kop: "Omzetting", tekst: "De tab die poc-bp2op toevoegt: de omzettabel en kennisbank van \"van bestemmingsplan naar omgevingsplan met AI\" — op dit punt welke bronregels (hfd 22/23) en doelregels (hfd 1-21) leven en welke rijen ze voorstellen, met de jurist altijd op de knoppen." },
];
</script>

<template>
  <nldd-sheet placement="right" width="min(640px, 100%)" :open="open" @close="$emit('close')">
    <nldd-page>
      <nldd-top-title-bar slot="header" text="Over deze PoC" dismiss-text="Sluiten"></nldd-top-title-bar>
      <nldd-simple-section>
        <nldd-title size="display-2" heading-level="2" text="Over deze PoC"></nldd-title>
        <nldd-text size="sm" color="secondary"><p>Omgevingsplan gemeente Eindhoven</p></nldd-text>
        <nldd-rich-text>
          <h3>Wat is dit?</h3>
          <p>De vraag van "Regels op een plek", nu voor het Omgevingsplan gemeente Eindhoven (CVDR696400): kan hier een woontoren van 5 lagen komen, en zo nee, waarom niet? Elke uitkomst is terug te volgen naar het artikel waar hij uit komt — ook een onthouding.</p>
          <p>De regels zijn echt: het volledige omgevingsplan als RegelRecht-YAML (1.074 artikelen, waarvan 567 geformaliseerd met machine-leesbare executie), uitgevoerd door de RegelRecht-engine als WASM in je browser. De zone-feiten zijn echt: de GIO-geometrieën uit het officiële OW-uitwisselpakket, op het canonieke toetspunt gevalideerd tegen de DSO-puntselectie (121/121). De omzettabel komt uit de canonieke run van poc-bp2op (311 rijen, 274 kennisbank-relaties).</p>
          <h3>Nabouw</h3>
          <p>Deze omgeving past de architectuur van poc-veenendaal-regelrecht (nabouw van het Rijks-POC "Regels op een plek") toe op een ander instrument: Eindhoven in plaats van Veenendaal, omgevingsplan-YAML in plaats van gegenereerde DSO-regelingen, zonekaart uit regelsVoorIedereen in plaats van plankaarten. Dezelfde doctrine: wat de kaart niet weet, is onbekend; een onthouding is een volwaardig resultaat; de engine verzint niets.</p>
          <h3>Zo gebruik je het</h3>
          <ol>
            <li v-for="(s, i) in stappen" :key="s.kop"><strong>{{ i + 1 }}. {{ s.kop }}</strong> — {{ s.tekst }}</li>
          </ol>
          <h3>Grenzen</h3>
          <p>Geen vergunning en geen juridisch advies. Alleen de geformaliseerde subset rekent; open normen en niet-geannoteerde artikelen zijn tekst-only of onthouding. De scenario-uitkomsten (strijd met het tijdelijk deel, verbodsaard) zijn voorstelafhankelijk en nooit een besluit. Verkenning, geen besluit.</p>
          <h3>Databronnen</h3>
          <p>Omgevingsplan gemeente Eindhoven (lokaleregelgeving.overheid.nl, CVDR696400/4), Omgevingsdocumenten presenteren v8 + OW-uitwisselpakket (DSO pre-productie, gecacht in de build), omzettabel uit poc-bp2op run 20260830-124515, de achtergrondkaart van PDOK (internet nodig voor de ondergrond; de lagen en toetsen werken offline).</p>
        </nldd-rich-text>
      </nldd-simple-section>
    </nldd-page>
  </nldd-sheet>
</template>
