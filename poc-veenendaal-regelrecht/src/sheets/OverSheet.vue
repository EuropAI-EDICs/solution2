<script setup lang="ts">
/** Sheet "Over deze PoC" als nldd-sheet (rechts), conform origineel. */
defineProps<{ open: boolean }>();
defineEmits<{ close: [] }>();

const stappen = [
  { kop: "Kies een plek", tekst: "Klik op de kaart, of kies een plek onder Testpunten. Onder \"Op dit punt\" zie je welke plannen daar liggen, welk plan ter plaatse de regels geeft, wat erbovenop komt en wat opzij gaat, met de reden." },
  { kop: "Toets", tekst: "Kan het bouwplan op die plek? De toets rekent het tijdelijk deel (de oude bestemmingsplannen) en het nieuwe deel (TAM-plannen) naast elkaar. Het eindoordeel komt uit artikel 22.29 van het omgevingsplan: toegestaan, niet toegestaan of onthouding." },
  { kop: "Simuleren", tekst: "Stel het bouwplan in. Zie per aantal lagen (1 tot en met 15) waar een regel omslaat. Vul onder \"Gegevens invullen\" in wat de kaart niet weet, zoals welstand, parkeren of de afstand tot de perceelsgrens." },
  { kop: "Kaartlagen", tekst: "Linksonder kies je wat de kaart kleurt: welk plan waar ligt, maximale hoogte, functie, waar de toets rekent, de uitkomst, of het DSO." },
  { kop: "Graaf", tekst: "Linksboven op de kaart wissel je naar de graaf: alle regels en verwijzingen achter de uitkomst op de gekozen plek, ook de opties die afvallen." },
  { kop: "Uitleg", tekst: "De knop met het boek in het paneel legt de termen uit, zoals onthouding, tijdelijk en nieuw deel, en geldend en beoogd." },
  { kop: "Met en zonder DSO", tekst: "De tab die het DSO-spoor toevoegt. \"Op dit punt\" zet beide sporen naast elkaar. Verder: simuleren met het DSO-spoor, twee reeksen scenario's (de woontoren en echte besluiten van de gemeente) en de kerncijfers. Het kaartthema DSO kleurt vóór DSO, met DSO, alle overheden samen of het verschil." },
];
</script>

<template>
  <nldd-sheet placement="right" width="min(640px, 100%)" :open="open" @close="$emit('close')">
    <nldd-page>
      <nldd-top-title-bar slot="header" text="Over deze PoC" dismiss-text="Sluiten"></nldd-top-title-bar>
      <nldd-simple-section>
        <nldd-title size="display-2" heading-level="2" text="Over deze PoC"></nldd-title>
        <nldd-text size="sm" color="secondary"><p>Spoorzone Veenendaal</p></nldd-text>
        <nldd-rich-text>
          <h3>Wat is dit?</h3>
          <p>Een proof of concept (PoC) van RegelRecht voor de fysieke leefomgeving. De vraag: kan er in de Spoorzone van Veenendaal een woontoren van 5 lagen komen, en zo nee, waarom niet? Elke uitkomst is terug te volgen naar het artikel waar hij uit komt.</p>
          <p>De kaart, de toets en de simulatie zijn die van de eerste PoC: plannen zelf opgehaald, lagen met de hand gelegd, regels per bestemming geschreven, alleen de gemeente. Daarnaast staat het DSO-spoor: plannen, regels en teksten uit het Digitaal Stelsel Omgevingswet (DSO), via één zoekvraag op het gebied, voor gemeente, provincie, waterschap en rijk tegelijk. Beide rekenen op dezelfde RegelRecht-engine. De tab "Met en zonder DSO" zet ze naast elkaar.</p>
          <h3>Nabouw</h3>
          <p>Deze omgeving is een nabouw van het Rijks-POC "Regels op een plek", met dezelfde open data (bron-bundle ee84ec6), dezelfde RegelRecht-engine (WASM) en dezelfde doctrine: wat de kaart niet weet, is onbekend; een onthouding is een volwaardig resultaat; de engine verzint niets.</p>
          <h3>Zo gebruik je het</h3>
          <ol>
            <li v-for="(s, i) in stappen" :key="s.kop"><strong>{{ i + 1 }}. {{ s.kop }}</strong> — {{ s.tekst }}</li>
          </ol>
          <h3>Grenzen</h3>
          <p>Geen vergunning en geen juridisch advies. Open gegevens (welstand, parkeren, fundering) zijn gunstig ingevuld in de vooraf gerekende uitkomsten. Het DSO-materiaal komt deels uit de pre-productieomgeving, met testregelingen; die tellen niet mee. Het Ambacht uit 2009 staat niet in het DSO. Verkenning, geen besluit.</p>
          <h3>Databronnen</h3>
          <p>Ruimtelijke plannen opvragen v4 (productie), Omgevingsdocumenten presenteren v8 en Geometrie opvragen v1 (pre-productie), bekendmakingen van officielebekendmakingen.nl, de achtergrondkaart van PDOK.</p>
        </nldd-rich-text>
      </nldd-simple-section>
    </nldd-page>
  </nldd-sheet>
</template>
