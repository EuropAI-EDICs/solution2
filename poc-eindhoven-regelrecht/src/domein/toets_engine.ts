/**
 * Bridge tussen registry en engine: voert één artikel-output uit en vertaalt
 * de engine-uitslag naar de vierwaarde-uitkomst (toegestaan / niet toegestaan /
 * onthouding / null) met de ontbrekende gegevens erbij.
 */
import { engine } from "../engine/laad.ts";

export interface Uitslag {
  uitkomst: "toegestaan" | "niet toegestaan" | "onthouding" | null;
  ontbreekt: string[];
  trace?: string;
  raw?: unknown;
}

export function uitslagVan(raw: Record<string, unknown>, output: string): Uitslag {
  const outputs = (raw.outputs ?? {}) as Record<string, unknown>;
  const waarde = outputs[output];
  const trace = typeof raw.trace_text === "string" ? raw.trace_text : undefined;
  if (waarde === true) return { uitkomst: "toegestaan", ontbreekt: [], trace, raw };
  if (waarde === false) return { uitkomst: "niet toegestaan", ontbreekt: [], trace, raw };
  if (waarde && typeof waarde === "object" && (waarde as { __unknown?: boolean }).__unknown) {
    const missing = ((waarde as { missing?: { name?: string }[] }).missing ?? []).map((m) => m.name ?? "onbekend gegeven");
    return { uitkomst: "onthouding", ontbreekt: [...new Set(missing)], trace, raw };
  }
  return { uitkomst: null, ontbreekt: [], trace, raw };
}

/** Voert één artikel-output uit op een regeling; parameters die de regeling niet kent vallen weg. */
export async function voerUit(
  lawId: string,
  output: string,
  inputs: { name: string }[],
  parameters: Record<string, unknown>,
  datum: string,
): Promise<Uitslag | null> {
  if (!output) return null;
  const namen = new Set(inputs.map((i) => i.name));
  const gefilterd: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(parameters)) {
    if (v !== undefined && (namen.size === 0 || namen.has(k))) gefilterd[k] = v;
  }
  const eng = await engine();
  try {
    const raw = eng.executeMultipleWithTrace(lawId, [output], gefilterd, datum) as unknown as Record<string, unknown>;
    return uitslagVan(raw, output);
  } catch {
    return null;
  }
}
