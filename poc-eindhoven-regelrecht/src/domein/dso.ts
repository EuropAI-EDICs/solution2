/**
 * Live DSO-hit per punt (optioneel, via de lokale proxy).
 *
 * De offline zonekaart-model leidt de hit zelf af uit de annotatielaag
 * (regelsVoorIedereen + GIO-geometrie). Deze module haalt — als de proxy uit
 * tools/dso_proxy.py draait — de echte DSO-hit (Presenteren, pre-productie)
 * op voor een punt en vergelijkt die met het offline model: extra en
 * ontbrekende artikelen, per nummer benoemd. De DSO is hier de gouden
 * standaard; afwijkingen worden getoond, nooit weggepoetst.
 *
 * Zonder proxy werkt alles gewoon offline (status "niet beschikbaar").
 */
import { reactive } from "vue";
import { bron } from "../bron/bron.ts";

const PROXY_BASIS = "http://127.0.0.1:8180";

export const dsoStaat = reactive({
  beschikbaar: null as boolean | null,   // null = nog niet gecheckt
  bezig: null as string | null,          // rd-key die nu opgehaald wordt
  fout: "" as string,
  hits: {} as Record<string, DsoHit>,
});

export interface DsoHit {
  punt: { x: number; y: number };
  omgeving: string;
  sha256: string;
  fetchedAt: string;
  tellingen: {
    regelteksten: number;
    regelsVoorIedereen: number;
    regelsMetLocatieRefs: number;
    geselecteerdeLocatieRefs: number;
    artikelen: number;
  };
  geselecteerdeLocatieRefs: string[];
  artikelen: string[];
  uitCache?: boolean;
}

const _timeout = (ms: number): { signal: AbortSignal } => {
  const c = new AbortController();
  setTimeout(() => c.abort(), ms);
  return { signal: c.signal };
};

export async function checkDsoBeschikbaar(): Promise<boolean> {
  try {
    const r = await fetch(`${PROXY_BASIS}/health`, _timeout(2000));
    dsoStaat.beschikbaar = r.ok;
  } catch {
    dsoStaat.beschikbaar = false;
  }
  return dsoStaat.beschikbaar;
}

const _sleutel = (rd: readonly [number, number]) => `${Math.round(rd[0] * 10) / 10},${Math.round(rd[1] * 10) / 10}`;

export async function dsoHitOpPunt(rd: readonly [number, number]): Promise<DsoHit | null> {
  const sleutel = _sleutel(rd);
  const gecachet = dsoStaat.hits[sleutel];
  if (gecachet) return gecachet;
  if (dsoStaat.beschikbaar === null) await checkDsoBeschikbaar();
  if (!dsoStaat.beschikbaar) return null;
  dsoStaat.bezig = sleutel;
  dsoStaat.fout = "";
  try {
    const r = await fetch(
      `${PROXY_BASIS}/dso-hit?x=${Math.round(rd[0] * 10) / 10}&y=${Math.round(rd[1] * 10) / 10}`,
      _timeout(20000),
    );
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const hit = (await r.json()) as DsoHit & { fout?: string };
    if (hit.fout) throw new Error(hit.fout);
    dsoStaat.hits[sleutel] = hit;
    return hit;
  } catch (e) {
    dsoStaat.fout = String(e);
    return null;
  } finally {
    dsoStaat.bezig = null;
  }
}

export interface DsoVergelijking {
  offline: number;
  dso: number;
  gezamenlijk: number;
  /** in de offline hit, maar niet in de DSO-hit (mogelijk over-inclusief) */
  extra: string[];
  /** in de DSO-hit, maar niet in de offline hit (mogelijk onder-inclusief) */
  ontbreekt: string[];
  overeenstemming: string;
}

export function vergelijkDsoHit(
  dsoArtikelen: string[],
  offlineHits: readonly string[],
): DsoVergelijking {
  const dso = new Set(dsoArtikelen);
  const offline = new Set(offlineHits);
  const extra = offlineHits.filter((a) => !dso.has(a));
  const ontbreekt = dsoArtikelen.filter((a) => !offline.has(a));
  const gezamenlijk = [...offline].filter((a) => dso.has(a)).length;
  const denominator = new Set([...offline, ...dsoArtikelen]).size;
  return {
    offline: offline.size,
    dso: dso.size,
    gezamenlijk,
    extra,
    ontbreekt,
    overeenstemming: denominator ? `${gezamenlijk}/${denominator}` : "—",
  };
}

/** Leesbare naam van een locatie-ref, uit de geo-metadata van de bundle. */
export function locatieRefNaam(ref: string): string {
  return bron.locatienaam()[ref] ?? ref;
}

// --- stadsdekking: de gecachte sweep-punten (dso_proxy.py --sweep) ---------

export const dsoGridStaat = reactive({
  geladen: false,
  bezig: false,
  aantal: 0,
  fout: "" as string,
});

export interface DsoGridPunt {
  x: number;
  y: number;
  artikelen: string[];
  tellingen: Record<string, number>;
  fetchedAt?: string;
}

let _grid: DsoGridPunt[] | null = null;

/** Alle gecachte DSO-punten (de stads-sweep) lazily laden via de proxy. */
export async function laadDsoGrid(force = false): Promise<DsoGridPunt[] | null> {
  if (dsoGridStaat.geladen && !force) return _grid;
  if (dsoGridStaat.bezig) return null;
  if (dsoStaat.beschikbaar === null) await checkDsoBeschikbaar();
  if (!dsoStaat.beschikbaar) return null;
  dsoGridStaat.bezig = true;
  dsoStaat.fout = "";
  try {
    const r = await fetch(`${PROXY_BASIS}/dso-grid`, _timeout(20000));
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const data = (await r.json()) as { aantal: number; punten: DsoGridPunt[] };
    _grid = data.punten;
    dsoGridStaat.aantal = data.aantal;
    dsoGridStaat.geladen = true;
    return _grid;
  } catch (e) {
    dsoStaat.fout = String(e);
    return null;
  } finally {
    dsoGridStaat.bezig = false;
  }
}

/** Dichtstbijzijnde sweep-punt binnen maxAfstand (m, RD), of null. */
export function dsoPuntVoor(
  rd: readonly [number, number],
  maxAfstand: number,
): DsoGridPunt | null {
  if (!_grid) return null;
  let beste: DsoGridPunt | null = null;
  let besteD = maxAfstand * maxAfstand;
  for (const p of _grid) {
    const dx = p.x - rd[0];
    const dy = p.y - rd[1];
    const d = dx * dx + dy * dy;
    if (d <= besteD) {
      besteD = d;
      beste = p;
    }
  }
  return beste;
}
