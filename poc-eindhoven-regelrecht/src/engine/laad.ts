/**
 * Engine-laag: laadt de RegelRecht-engine (WASM) in de browser.
 *
 * Zelfde patroon als het origineel: het JS-glue-bestand als tekst ophalen,
 * als blob-URL importeren en initialiseren met de WASM-binary, zodat de
 * engine los van bundel- en pad-instellingen werkt.
 */

export interface EngineOutputProvenance { type: string; law_id: string; article: string }

export interface EngineUitslag {
  outputs: Record<string, unknown>;
  output_provenance?: Record<string, EngineOutputProvenance>;
}

export interface EngineUitslagMetTrace extends EngineUitslag {
  law_id: string;
  article_number: string;
  trace?: unknown;
  trace_text?: string;
  engine_version?: string;
  schema_version?: string;
  regulation_hash?: string;
  regulation_valid_from?: string;
  resolved_inputs?: Record<string, unknown>;
}

export interface OnbekendMarker {
  __unknown: true;
  missing: { law: string; name: string; kind: string }[];
}

export function isOnbekend(waarde: unknown): waarde is OnbekendMarker {
  return typeof waarde === "object" && waarde !== null && (waarde as OnbekendMarker).__unknown === true;
}

interface WasmEngineRaw {
  version(): string;
  loadLaw(yaml: string): string;
  unloadLaw(lawId: string): void;
  hasLaw(lawId: string): boolean;
  lawCount(): number;
  listLaws(): string[];
  getLawInfo(lawId: string): unknown;
  execute(lawId: string, output: string, parameters: unknown, calculationDate: string): EngineUitslag;
  executeMultiple(lawId: string, outputs: unknown, parameters: unknown, calculationDate: string): EngineUitslag;
  executeMultipleWithTrace(lawId: string, outputs: unknown, parameters: unknown, calculationDate: string): EngineUitslagMetTrace;
  executeWithTrace(lawId: string, output: string, parameters: unknown, calculationDate: string): EngineUitslagMetTrace;
  registerDataSource(name: string, keyField: string, records: unknown): void;
  registerDataSourceForLaw(lawId: string, name: string, keyField: string, records: unknown, priority: number): void;
  removeDataSource(name: string): void;
  clearDataSources(): void;
}

let _engine: WasmEngineRaw | null = null;
let _bezig: Promise<WasmEngineRaw> | null = null;

export async function engine(): Promise<WasmEngineRaw> {
  if (_engine) return _engine;
  if (_bezig) return _bezig;
  _bezig = (async () => {
    const glueTekst = await (await fetch("./wasm/pkg/regelrecht_engine.js")).text();
    const blobUrl = URL.createObjectURL(new Blob([glueTekst], { type: "application/javascript" }));
    const mod = (await import(/* @vite-ignore */ blobUrl)) as { default: (opts: unknown) => Promise<void>; WasmEngine: new () => WasmEngineRaw };
    const wasmBinary = await (await fetch("./wasm/pkg/regelrecht_engine_bg.wasm")).arrayBuffer();
    await mod.default({ module_or_path: wasmBinary });
    _engine = new mod.WasmEngine();
    return _engine;
  })();
  return _bezig;
}

export function engineVersie(): string {
  return _engine ? _engine.version() : "";
}
