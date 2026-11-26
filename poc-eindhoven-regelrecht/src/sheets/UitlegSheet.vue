<script setup lang="ts">
/** Sheet "Uitleg": glossarium + combinatietabel, als nldd-sheet. */
defineProps<{ open: boolean }>();
defineEmits<{ close: [] }>();

const termen = [
  { kop: "Toegestaan, niet toegestaan, onthouding", tekst: "De engine geeft per regel ja, nee of onthouding. Een onthouding betekent: de engine zegt niet ja en niet nee, omdat er een gegeven ontbreekt (bijvoorbeeld een goothoogte die het bouwplan niet kent). De engine verzint niets. Ontbreekt een gegeven, dan raadt hij niet, maar zegt: dit moet je aanvullen." },
  { kop: "Scenario", tekst: "Een voorstelafhankelijk gegeven dat geen feit is: of de conversie van een regel in strijd is met het tijdelijk deel, of een activiteit onder een verbod valt. Bij \"onbekend\" rekent de toets alle polariteiten (ja én nee) door en toont ze als scenario — nooit als besluit." },
  { kop: "Tijdelijk deel (bruidschat)", tekst: "Het omgevingsplan Eindhoven bestaat uit het nieuwe deel (hoofdstukken 1-21, de doelregeling) en het tijdelijk deel (hoofdstukken 22 en 23): de oude bestemmingsplan-regels die als bruidschat zijn overgezet. Die oude regels gelden alleen nog waar de gebiedengroep \"ruimtelijke regels tijdelijk deel nog in werking\" ligt en moeten artikel voor artikel worden omgezet." },
  { kop: "GIO-zone", tekst: "Een gebiedsgeometrie uit het omgevingsplan (gebiedengroep of gebiedsaanwijzing), zoals sportgebied, groengebied of de attentiezone waterhuishouding. De app rekent punt-in-polygoon op deze geometrieën en valideerde dat op toetspunt P1 tegen de DSO-puntselectie (121/121)." },
  { kop: "Limiet-artikel", tekst: "Een geformaliseerd artikel met een echte grenswaarde, bijvoorbeeld \"ter plaatse van begraafplaats zijn gebouwen toegestaan met een maximale bouwhoogte van 5 m\". De engine rekent bouwhoogte ≤ 5 met de bouwhoogte van jouw bouwplan; de grenswaarde zit letterlijk in de regel." },
  { kop: "Equivalentie-artikel", tekst: "Een doelregel waarvan de conversie-equivalentie getest wordt: houdt de nieuwe regel hetzelfde in als de oude, of strijdt hij met wat het tijdelijk deel daar nog bepaalt? De conversieketen van poc-bp2op levert die vraag als externe input." },
  { kop: "Vak van 40 m", tekst: "Het zoekgebied (2×2 km rond Winkelcentrum Woensel) is verdeeld in vakken van 40 meter. Per vak zijn de zone-feiten afgeleid en is de toets live te rekenen met de engine." },
  { kop: "Zonekaart (regelsVoorIedereen)", tekst: "De DSO-annotatielaag \"regels voor iedereen\" geeft per juridische regel (idealisatie: exact) de werkingsgebieden. Daaruit is per artikel bepaald of het ambtsbreed geldt of binnen expliciete zones — de offline vervanger van de DSO-puntzoekvraag." },
  { kop: "Provenance en trace", tekst: "Elke uitkomst is terug te volgen: de engine houdt per artikel bij welke invoer hij las en welke stappen hij nam (trace, in de graaf). De bron-bundle staat met sha256-provenance vast in data/manifest.json; de WASM-engine in data/wasm-manifest.json." },
  { kop: "AI stelt voor · rekenlaag beslist · mens beslist", tekst: "Waar AI in de keten zit (de omzetsuggesties van poc-bp2op), beslist de deterministische rekenlaag (de RegelRecht-engine) over de toets en beslist uiteindelijk de mens (bevoegd gezag; de jurist koppelt een omzet-rij). Geen AI in de beslislijn." },
];

const combinaties = [
  { a: "ja", b: "ja", and: "ja", or: "ja" },
  { a: "ja", b: "nee", and: "nee", or: "ja" },
  { a: "nee", b: "nee", and: "nee", or: "nee" },
  { a: "ja", b: "onbekend", and: "onbekend", or: "ja" },
  { a: "nee", b: "onbekend", and: "nee", or: "onbekend" },
  { a: "onbekend", b: "onbekend", and: "onbekend", or: "onbekend" },
];
</script>

<template>
  <nldd-sheet placement="right" width="min(640px, 100%)" :open="open" @close="$emit('close')">
    <nldd-page>
      <nldd-top-title-bar slot="header" text="Uitleg: wat de termen betekenen" dismiss-text="Sluiten"></nldd-top-title-bar>
      <nldd-simple-section>
        <nldd-title size="display-2" heading-level="2" text="Uitleg: wat de termen betekenen"></nldd-title>
        <nldd-rich-text>
          <p v-for="t in termen" :key="t.kop"><strong>{{ t.kop }}</strong> — {{ t.tekst }}</p>
          <h3>Hoe de engine ja, nee en onbekend combineert</h3>
          <p>De engine rekent nooit met een waarde die hij niet heeft: onbekend blijft onbekend en wordt bovenin het besluit een onthouding.</p>
          <table class="sweep-tabel">
            <thead>
              <tr><th style="text-align:left">regel A</th><th style="text-align:left">regel B</th><th>A én B</th><th>A óf B</th></tr>
            </thead>
            <tbody>
              <tr v-for="c in combinaties" :key="c.a + c.b">
                <td style="text-align:left">{{ c.a }}</td>
                <td style="text-align:left">{{ c.b }}</td>
                <td>{{ c.and }}</td>
                <td>{{ c.or }}</td>
              </tr>
            </tbody>
          </table>
        </nldd-rich-text>
      </nldd-simple-section>
    </nldd-page>
  </nldd-sheet>
</template>
