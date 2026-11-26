/**
 * Regeling-registry: laadt de gegenereerde DSO-regelingen in de engine en
 * houdt een index bij van regeling → artikelen → endpoints/parameters.
 *
 * De law_id is de `$id` uit de YAML (bv. `dso_imro_woongeb2018_vg01`).
 * Voor het koppelen van bron-selectors (bv. `NL.IMRO.0345.Woongeb2018-vg01`
 * of `/akn/nl/act/gm0345/2020/omgevingsplan`) normaliseren we die naar de
 * zelfde vorm.
 */
import { bron } from "../bron/bron.ts";
import { engine } from "./laad.ts";

export interface ArtikelMachine {
  nummer: string;
  endpoint: string;
  titel: string;
  tekst: string;
  url?: string;
  legal_character?: string;
  parameters: { name: string; type: string; required?: boolean; description?: string }[];
  outputs: { name: string; type: string }[];
}

export interface RegelingInfo {
  lawId: string;
  naam: string;
  organisatie?: string;
  titel?: string;
  url?: string;
  validFrom?: string;
  artikelen: Map<string, ArtikelMachine>;   // nummer → artikel
  endpoints: Map<string, ArtikelMachine>;   // endpoint → artikel
}

const _regelingen = new Map<string, RegelingInfo>();

export function normaliseerSelector(selector: string): string {
  let s = selector.trim().toLowerCase();
  if (s.startsWith("/akn/nl/act/")) {
    const delen = s.replace("/akn/nl/act/", "").split("/");
    return `dso_${delen.join("_")}`;
  }
  if (s.startsWith("nl.imro.")) {
    // NL.IMRO.0345.Woongeb2018-vg01 → woongeb2018_vg01
    const rest = s.replace(/^nl\.imro\.\d+\./, "");
    return `dso_imro_${rest.replace(/-/g, "_")}`;
  }
  return s.replace(/[^a-z0-9]+/g, "_");
}

export function lawVoorSelector(selector: string): string | null {
  const genormaliseerd = normaliseerSelector(selector);
  if (_regelingen.has(genormaliseerd)) return genormaliseerd;
  // val terug op de langste gedeelde prefix (akn-paden kunnen extra segments hebben)
  for (const id of _regelingen.keys()) {
    if (genormaliseerd.startsWith(id) || id.startsWith(genormaliseerd)) return id;
  }
  return null;
}

export function regeling(lawId: string): RegelingInfo | undefined {
  return _regelingen.get(lawId);
}

export function alleRegelingen(): RegelingInfo[] {
  return [..._regelingen.values()];
}

export function regelingVoorSelector(selector: string): RegelingInfo | undefined {
  const id = lawVoorSelector(selector);
  return id ? _regelingen.get(id) : undefined;
}

export function artikelVoor(selector: string, nummer: string): { lawId: string; artikel: ArtikelMachine } | undefined {
  const reg = regelingVoorSelector(selector);
  const artikel = reg?.artikelen.get(nummer);
  if (!reg || !artikel) return undefined;
  return { lawId: reg.lawId, artikel };
}

/** Laadt alle DSO-regelingen uit de bron in de engine en vult de registry. */
export async function laadRegelingen(datum: string): Promise<string[]> {
  const eng = await engine();
  const lijst = bron.regelsLijst();
  const fouten: string[] = [];
  for (const bestand of lijst) {
    const tekst = bron.regelsYaml(bestand);
    let doc: Record<string, unknown>;
    try {
      const { default: yaml } = await import("js-yaml");
      doc = yaml.load(tekst) as Record<string, unknown>;
    } catch (fout) {
      fouten.push(`${bestand}: YAML-parsefout (${fout})`);
      continue;
    }
    const lawId = String(doc.$id ?? "");
    if (!lawId) {
      fouten.push(`${bestand}: geen $id`);
      continue;
    }
    try {
      eng.loadLaw(tekst);
    } catch (fout) {
      fouten.push(`${bestand}: engine laadfout (${fout})`);
      continue;
    }
    const artikelen = new Map<string, ArtikelMachine>();
    const endpoints = new Map<string, ArtikelMachine>();
    for (const art of (doc.articles as Record<string, unknown>[] | undefined) ?? []) {
      const nummer = String(art.number ?? "");
      const mr = art.machine_readable as Record<string, unknown> | undefined;
      const titel = String(art.titel ?? (art.text as string ?? "").split("\n")[0].slice(0, 80));
      const exec = mr?.execution as Record<string, unknown> | undefined;
      const produces = exec?.produces as Record<string, unknown> | undefined;
      const info: ArtikelMachine = {
        nummer,
        endpoint: String(mr?.endpoint ?? ""),
        titel,
        tekst: String(art.text ?? ""),
        url: art.url as string | undefined,
        legal_character: produces ? String((produces as { legal_character?: string }).legal_character ?? "") : undefined,
        parameters: ((exec?.parameters ?? []) as { name: string; type: string; required?: boolean; description?: string }[]) ?? [],
        outputs: ((exec?.output ?? []) as { name: string; type: string }[]) ?? [],
      };
      if (nummer) artikelen.set(nummer, info);
      if (info.endpoint) endpoints.set(info.endpoint, info);
    }
    _regelingen.set(lawId, {
      lawId,
      naam: String(doc.name ?? lawId),
      organisatie: doc.organisation as string | undefined,
      titel: doc.officiele_titel as string | undefined,
      url: doc.url as string | undefined,
      validFrom: doc.valid_from as string | undefined,
      artikelen,
      endpoints,
    });
  }
  // variant (ontwerp-TAM Het Ambacht) erbij
  try {
    for (const variant of bron.varianten()) {
      for (const wet of variant.wetten) {
        const tekst = bron.lawsYaml(wet.path);
        const { default: yaml } = await import("js-yaml");
        const doc = yaml.load(tekst) as Record<string, unknown>;
        const lawId = String(doc.$id ?? wet.id);
        if (!_regelingen.has(lawId)) {
          eng.loadLaw(tekst);
          _regelingen.set(lawId, {
            lawId,
            naam: String(doc.name ?? lawId),
            organisatie: doc.organisation as string | undefined,
            titel: doc.officiele_titel as string | undefined,
            url: doc.url as string | undefined,
            validFrom: doc.valid_from as string | undefined,
            artikelen: new Map(),
            endpoints: new Map(),
          });
        }
      }
    }
  } catch {
    // variant mag ontbreken; geen blokkerende fout
  }
  void datum;
  return fouten;
}

/** Endpoint-output(s) voor één artikel van een regeling (op nummer of endpoint). */
export function outputsVoorArtikel(selector: string, nummer: string): { lawId: string; endpoint: string; artikel: ArtikelMachine } | null {
  const reg = regelingVoorSelector(selector);
  if (!reg) return null;
  const artikel = reg.artikelen.get(nummer);
  if (!artikel) return null;
  return { lawId: reg.lawId, endpoint: artikel.endpoint, artikel };
}
