/**
 * Verificatie en omzetting.
 *
 * - verifieerP1: vergelijkt de live gerekenende toets op toetspunt P1 met het
 *   build-orakel (toets-verwachting.json: de gecachte DSO-punt-toets). Deviaties
 *   worden benoemd, nooit weggepoetst — de gedocumenteerde hit-afwijking
 *   (DSO ruimhartiger dan GIO-geometrie, art. 8.4) is hier zichtbaar.
 * - omzettingshelpers: toegang tot de omzettabel, kennisbank en kerncijfers
 *   van de canonieke run van poc-bp2op (MC-3/MC-5/MC-6: de jurist blijft
 *   altijd op de knoppen; status "voorgesteld" is het maximum).
 */
import { bron, type OmzetRij } from "../bron/bron.ts";
import type { ToetsResultaat } from "./toets.ts";

export interface VerificatieRapport {
  tellingen_verwacht: Record<string, number>;
  tellingen_gerekend: Record<string, number>;
  /** status-overeenstemming over de gezamenlijke artikelen */
  vergeleken: number;
  kloppend: number;
  /** artikelen die het orakel kent maar de PIP-hit niet (gedocumenteerde DSO-divergentie) */
  gemist: { nummer: string; verwacht: string; toelichting: string }[];
  /** artikelen met een afwijkende status (échte divergentie) */
  afwijkend: { nummer: string; verwacht: string; gerekend: string }[];
  /** artikelen die het orakel open liet (zonder voorstel) en die hier wél
   *  deterministisch beantwoord worden met de bouwhoogte van het bouwplan —
   *  verwachte verbetering, geen divergentie */
  verbeterd: { nummer: string; gerekend: string }[];
  /** scenario-runs die qua output-uitslag afwijken */
  runAfwijkend: number;
  klopt: boolean;
}

export function verifieerP1(resultaat: ToetsResultaat): VerificatieRapport {
  const verwacht = bron.verwachting();
  const gerekend = new Map(resultaat.artikelen.map((a) => [a.nummer, a]));
  let vergeleken = 0;
  let kloppend = 0;
  let runAfwijkend = 0;
  const afwijkend: VerificatieRapport["afwijkend"] = [];
  const verbeterd: VerificatieRapport["verbeterd"] = [];
  for (const [nummer, v] of Object.entries(verwacht.artikelen)) {
    const g = gerekend.get(nummer);
    if (!g) continue;
    vergeleken++;
    if (g.status === v.status) {
      kloppend++;
      // bij scenario-runs: ook de polariteit-uitkomsten vergelijken
      // (orakel: {input: {veld: bool, …}, output: bool}; live: {scenario, uitslag});
      // in_werkingsgebied zit bij het orakel in de input maar is hier per
      // constructie waar — vergelijk alleen de echte scenario-velden
      for (const run of v.runs) {
        if (!run.input || typeof run.output !== "boolean") continue;
        const { in_werkingsgebied: _iw, ...scenarioInput } = run.input;
        const gc = g.runs.find(
          (r) => JSON.stringify(r.scenario) === JSON.stringify(scenarioInput),
        );
        if (!gc) { runAfwijkend++; continue; }
        const verwachteUitslag = run.output ? "toegestaan" : "niet toegestaan";
        if (gc.uitslag !== verwachteUitslag) runAfwijkend++;
      }
    } else if (v.status === "onthouding" && (g.status === "toegestaan" || g.status === "niet toegestaan")) {
      // het orakel rekende zonder voorstel: numeriek onbekend → onthouding;
      // met het bouwplan (bouwhoogte) kan de engine hier wél beslissen
      verbeterd.push({ nummer, gerekend: g.status });
    } else {
      afwijkend.push({ nummer, verwacht: v.status, gerekend: g.status });
    }
  }
  const gemist = Object.entries(verwacht.artikelen)
    .filter(([nummer]) => !gerekend.has(nummer))
    .map(([nummer, v]) => ({
      nummer,
      verwacht: v.status,
      toelichting:
        "de DSO-zoek-hit reikt ruimhartiger dan de GIO-geometrie: wat de geometrie " +
        "niet bevestigt is onbekend, dus de app toetst dit artikel hier niet (onthouding-docriterie)",
    }));
  return {
    tellingen_verwacht: verwacht.tellingen,
    tellingen_gerekend: {
      hits: resultaat.tellingen.hits,
      formalized: resultaat.tellingen.formalized,
      scenario: resultaat.tellingen.scenario,
      onthouding: resultaat.tellingen.onthouding,
      engineFout: resultaat.tellingen.engineFout,
    },
    vergeleken,
    kloppend,
    gemist,
    afwijkend,
    verbeterd,
    runAfwijkend,
    klopt: afwijkend.length === 0 && runAfwijkend === 0 && gemist.length <= 3,
  };
}

// --- omzetting (poc-bp2op) -------------------------------------------------

export function omzetRijen(): OmzetRij[] {
  return bron.omzetting().rijen;
}

export function rijVoorBronregel(bronRegelId: string): OmzetRij | undefined {
  return bron.omzetting().rijen.find((r) => r.bronRegelId === bronRegelId);
}

export function rijenVoorDoelregel(doelRegelId: string): OmzetRij[] {
  return bron.omzetting().rijen.filter((r) => r.suggesties.some((s) => s.doelRegelId === doelRegelId));
}

export function bronregel(bronRegelId: string) {
  return bron.omzetting().bronregels.find((b) => b.id === bronRegelId);
}

export function doelregel(doelRegelId: string) {
  return bron.omzetting().doelregels[doelRegelId];
}

export function kennisbankVoor(bronRegelId: string) {
  return bron.omzetting().kennisbank;
}

export const OMZET_STATUS_LABEL: Record<string, string> = {
  voorgesteld: "voorgesteld (wacht op de jurist)",
  nieuwe_regel_voorgesteld: "nieuwe regel voorgesteld",
  needs_human: "needs_human — jurist moet beslissen",
};
