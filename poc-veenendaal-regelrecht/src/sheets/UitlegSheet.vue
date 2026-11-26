<script setup lang="ts">
/** Sheet "Uitleg": glossarium + combinatietabel, als nldd-sheet. */
defineProps<{ open: boolean }>();
defineEmits<{ close: [] }>();

const termen = [
  { kop: "Toegestaan, niet toegestaan, onthouding", tekst: "De engine geeft per regel ja, nee of onthouding. Een onthouding betekent: de engine zegt niet ja en niet nee, omdat er een gegeven ontbreekt dat het besluit nodig heeft. De gebruiker kan dat gegeven invullen (onder Gegevens invullen). De engine verzint niets. Ontbreekt een gegeven, dan raadt hij niet, maar zegt: dit moet je aanvullen." },
  { kop: "Aanname", tekst: "Een waarde die de kaart niet kan leveren en die de gebruiker bewust zet: welstand, bodem, parkeren, de funderingsdiepte, of een gegeven-artikel. Een aanname is zichtbaar in de graaf en verandert niets aan de kaart zelf." },
  { kop: "Tijdelijk en nieuw deel", tekst: "Tot het omgevingsplan compleet is, geldt het tijdelijk deel: de oude bestemmingsplannen en TAM-plannen die al vastgesteld zijn. Het nieuwe deel is de rest van het nieuwe omgevingsplan van de gemeente. In de Spoorzone staat afdeling 5.3 Bouwactiviteiten op \"Gereserveerd\": daar staat nog geen hoogteregel." },
  { kop: "Geldend en beoogd", tekst: "Geldend is wat nu rechtsgeldig is; beoogd is wat vastgesteld is of ligt, maar nog niet werking heeft, zoals het ontwerp-TAM Het Ambacht. Beide worden naast elkaar getoond en nooit gemengd." },
  { kop: "Voorrang tussen plannen", tekst: "Een vastgesteld TAM-plan zet de bestemmingsplannen eronder buiten toepassing; alleen de bruidschat blijft, voor zover niet in strijd met het TAM-plan. Anders geldt het nieuwste basisplan, met de paraplu-artikelen erbovenop volgens de vervangingstabellen. Plannen met dezelfde vaststellingsdatum geven een melding, geen stille keuze." },
  { kop: "Vak van 40 m", tekst: "Het zoekgebied is verdeeld in vakken van 40 meter. Per vak staan de plannen en de artikelen uit het DSO al klaar, en de uitkomst van beide sporen is vooraf gerekend." },
  { kop: "Simulatie op de kaart", tekst: "Met \"Toon de uitkomst op de kaart\" rekent de browser alle vakken opnieuw (een paar seconden) en kleurt de laag Uitkomst naar de live uitkomst voor het ingestelde bouwplan. Verander je daarna iets, dan rekent de laag opnieuw. Er gaat niets naar een server." },
  { kop: "Provenance en trace", tekst: "Elke uitkomst is terug te volgen: de engine houdt per artikel bij welke invoer hij las, welke stappen hij nam en welk artikel de uitkomst gaf (trace — klik in de graaf op een kader). De vooraf gerekende uitslagen komen met een bron-bundle met vastlegging van versie en bestandshashes (manifest)." },
  { kop: "AI stelt voor · rekenlaag beslist · mens beslist", tekst: "Waar AI in de keten zit (vertalen, voorstellen, triëren), beslist de deterministische rekenlaag (de RegelRecht-engine) en beslist uiteindelijk de mens (bevoegd gezag). Geen AI in de beslislijn." },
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
