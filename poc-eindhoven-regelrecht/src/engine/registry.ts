/**
 * Regeling-registry: laadt de hoofdstuk-regelingen van het Omgevingsplan
 * gemeente Eindhoven in de engine en indexeert artikel → regeling/output/input.
 *
 * De law_id is de `$id` uit de YAML (bv. `omgevingsplan_gemeente_eindhoven_h6`).
 * De engine-`execute` vraagt de *output-naam* (bv. `toegestaan_art_6_19`),
 * niet het endpoint; beide worden geïndexeerd. Regelsoorten:
 * - limiet       — voorstelparameter (bouwhoogte_m/…) ≤ limiet + geo-feit
 * - verbod       — scenario activiteit_valt_onder_verbod + geo-feit
 * - equivalentie — scenario strijd_met_tijdelijk_deel (conversieketen)
 * - tekst-only   — geen machine_readable; carried as text only
 */
import { bron } from "../bron/bron.ts";
import { engine } from "./laad.ts";

export type Regelsoort = "limiet" | "verbod" | "equivalentie" | "gelijk" | "anders" | "tekst-only";

export interface ArtikelMachine {
  nummer: string;
  endpoint: string;
  output: string;            // naam van de engine-output
  soort: Regelsoort;
  titel: string;
  tekst: string;
  url?: string;
  inputs: { name: string; type: string; description?: string }[];
  outputs: { name: string; type: string }[];
  /** numerieke voorstel-parameter (limiet-artikelen): bouwhoogte_m e.d. */
  voorstelParam?: string;
  /** scenario-velden (verbod/equivalentie): alle polariteiten doorgerekend */
  scenarioVelden: string[];
  /** de in de regel gebakken grenswaarde (limiet-artikelen), voor weergave */
  limietWaarde?: number;
}

export interface RegelingInfo {
  lawId: string;
  naam: string;
  hoofdstuk: string;
  url?: string;
  validFrom?: string;
  artikelen: Map<string, ArtikelMachine>;   // nummer → artikel
  outputs: Map<string, ArtikelMachine>;     // output-naam → artikel
}

const _regelingen = new Map<string, RegelingInfo>();
const _artikelIndex = new Map<string, { lawId: string; artikel: ArtikelMachine }>();

export function regeling(lawId: string): RegelingInfo | undefined {
  return _regelingen.get(lawId);
}

export function alleRegelingen(): RegelingInfo[] {
  return [..._regelingen.values()];
}

export function artikel(nummer: string): { lawId: string; artikel: ArtikelMachine } | undefined {
  return _artikelIndex.get(nummer);
}

export function alleFormalizedArtikelen(): ArtikelMachine[] {
  return [..._artikelIndex.values()].map((t) => t.artikel);
}

function classificeer(art: Record<string, unknown>): {
  soort: Regelsoort;
  output: string;
  voorstelParam?: string;
  scenarioVelden: string[];
  limietWaarde?: number;
} {
  const mr = art.machine_readable as Record<string, unknown> | undefined;
  const exec = mr?.execution as Record<string, unknown> | undefined;
  if (!mr || !exec) {
    return { soort: "tekst-only", output: "", scenarioVelden: [] };
  }
  const outputs = (exec.output ?? []) as { name: string }[];
  const output = String(outputs[0]?.name ?? "");
  const inputs = (exec.input ?? []) as { name: string; type: string }[];
  const numeric = inputs.filter((i) => i.type !== "boolean").map((i) => i.name);
  const scenario = inputs
    .filter((i) => i.type === "boolean" && i.name !== "in_werkingsgebied")
    .map((i) => i.name);
  const blob = JSON.stringify(exec);
  let soort: Regelsoort = "anders";
  if (numeric.length && (blob.includes("LESS_THAN") || blob.includes("GREATER_THAN"))) soort = "limiet";
  else if (scenario.includes("activiteit_valt_onder_verbod")) soort = "verbod";
  else if (scenario.includes("strijd_met_tijdelijk_deel")) soort = "equivalentie";
  else if (blob.includes("EQUALS")) soort = "gelijk";
  // grenswaarde uit de actie (LESS_THAN_OR_EQUAL $param value=<limiet>)
  let limietWaarde: number | undefined;
  const m = blob.match(/"LESS_THAN_OR_EQUAL"[^}]*?"value":\s*(-?[0-9.]+)/);
  if (m) limietWaarde = Number(m[1]);
  return {
    soort,
    output,
    voorstelParam: numeric[0],
    scenarioVelden: scenario,
    limietWaarde,
  };
}

/** Laadt alle hoofdstuk-regelingen uit de bron in de engine en vult de registry. */
export async function laadRegelingen(): Promise<string[]> {
  const eng = await engine();
  const fouten: string[] = [];
  for (const entry of bron.regelingen()) {
    if (!entry.laadbaar || !entry.bestand) continue;
    const tekst = bron.yaml(entry.bestand);
    let doc: Record<string, unknown>;
    try {
      const { default: yaml } = await import("js-yaml");
      doc = yaml.load(tekst) as Record<string, unknown>;
    } catch (fout) {
      fouten.push(`${entry.bestand}: YAML-parsefout (${fout})`);
      continue;
    }
    const lawId = String(doc.$id ?? entry.id);
    try {
      eng.loadLaw(tekst);
    } catch (fout) {
      fouten.push(`${entry.bestand}: engine laadfout (${fout})`);
      continue;
    }
    const artikelen = new Map<string, ArtikelMachine>();
    const outputs = new Map<string, ArtikelMachine>();
    for (const art of (doc.articles as Record<string, unknown>[] | undefined) ?? []) {
      const nummer = String(art.number ?? "");
      if (!nummer) continue;
      const mr = art.machine_readable as Record<string, unknown> | undefined;
      const exec = mr?.execution as Record<string, unknown> | undefined;
      const klass = classificeer(art);
      const inputs = ((exec?.input ?? []) as { name: string; type: string; description?: string }[]) ?? [];
      const outs = ((exec?.output ?? []) as { name: string; type: string }[]) ?? [];
      const info: ArtikelMachine = {
        nummer,
        endpoint: String(mr?.endpoint ?? ""),
        output: klass.output,
        soort: klass.soort,
        titel: String((art as { titel?: string }).titel ?? "").slice(0, 90),
        tekst: String(art.text ?? ""),
        url: art.url as string | undefined,
        inputs,
        outputs: outs,
        voorstelParam: klass.voorstelParam,
        scenarioVelden: klass.scenarioVelden,
        limietWaarde: klass.limietWaarde,
      };
      artikelen.set(nummer, info);
      if (info.output) outputs.set(info.output, info);
      if (!_artikelIndex.has(nummer)) _artikelIndex.set(nummer, { lawId, artikel: info });
    }
    _regelingen.set(lawId, {
      lawId,
      naam: String(doc.name ?? lawId),
      hoofdstuk: entry.hoofdstuk,
      url: doc.url as string | undefined,
      validFrom: doc.valid_from as string | undefined,
      artikelen,
      outputs,
    });
  }
  return fouten;
}
