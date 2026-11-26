/**
 * Vakken: het raster van 40 m, dynamisch over de hele gemeente.
 *
 * De toets zelf (regels, GIO-zones, zonekaart, omzettabel) geldt instrument-
 * breed: op elk punt in Eindhoven kan geklikt en getoetst worden. Het raster
 * volgt het kaartbeeld: per viewport wordt een venster op het 40 m-grid
 * neergezet (adaptieve stap bij uitzoomen, zodat de hoeveelheid vakken en
 * rekenwerk begrensd blijft). Zone-feiten worden per vak uit de GIO-geometrie
 * afgeleid en in een cache bewaard — pannen naar een al bezocht gebied is
 * daarna gratis.
 */
import { reactive } from "vue";
import { bron, type Zoekgebied } from "../bron/bron.ts";
import { puntInLocatie } from "./lagen.ts";
import { rdNaarWgs } from "./geo.ts";
import { artikel } from "../engine/registry.ts";
import { voerUit } from "./toets_engine.ts";

export interface VakFeiten {
  tijdelijkDeel: boolean;
  zones: { id: string; naam: string }[];
  hits: string[];
  /** aantal formalized hits (toetsbaar met de engine) */
  formalized: number;
  /** aantal hits met expliciet werkingsgebied (varieert per vak) */
  zoneHits: number;
}

export interface Vak {
  rd: [number, number];
  index: number;
  wgs: [number, number];
  ring: [number, number][];
  feiten?: VakFeiten;
  /** deterministische uitkomst van de woontoren-toets op dit vak (thema Uitkomst) */
  uitkomst?: { label: "geen belemmering" | "belemmerd" | "onthouding"; belemmerdDoor: string[] };
}

export interface Raster {
  bbox: [number, number, number, number];  // RD, op het grid gesnapt
  stap: number;                            // vakgrootte in m (veelvoud van 40)
  vakken: Vak[];
  versie: number;
}

export const rasterStaat = reactive({
  raster: null as Raster | null,
  bezig: false,
  voortgang: { klaar: 0, totaal: 0 },
});

const VAK_BASE = 40;
let _rasterId = 0;
let _versieTeller = 0;
const _feitenCache = new Map<string, VakFeiten>();

export function zoekgebied(): Zoekgebied {
  return bron.zoekgebied();
}

/** Zone-feiten voor een willekeurig RD-punt in de gemeente (met cache). */
export function vakFeiten(rd: readonly [number, number]): VakFeiten {
  const sleutel = `${Math.round(rd[0])},${Math.round(rd[1])}`;
  const gecachet = _feitenCache.get(sleutel);
  if (gecachet) return gecachet;
  const zk = bron.zonekaart();
  const namen = bron.locatienaam();
  const zoneIds = new Set<string>();
  const zones: { id: string; naam: string }[] = [];
  const gezien = new Set<string>();
  for (const [id] of Object.entries(bron.geo().geometrie)) {
    if (!puntInLocatie(rd, id)) continue;
    zoneIds.add(id);
    const naam = namen[id] ?? id;
    if (gezien.has(naam.toLowerCase())) continue;
    gezien.add(naam.toLowerCase());
    zones.push({ id, naam });
  }
  const hits: string[] = [];
  let formalized = 0;
  let zoneHits = 0;
  for (const [nummer, info] of Object.entries(zk.artikelen)) {
    const zoneTreffer = info.zoneRefs.some((r) => zoneIds.has(r));
    if (info.ambtsbreed || zoneTreffer) {
      hits.push(nummer);
      if (artikel(nummer)?.artikel.output) formalized++;
      if (zoneTreffer) zoneHits++;
    }
  }
  const feiten: VakFeiten = {
    tijdelijkDeel: zoneIds.has(zk.tijdelijkDeelRef),
    zones,
    hits,
    formalized,
    zoneHits,
  };
  _feitenCache.set(sleutel, feiten);
  return feiten;
}

/**
 * Zet het raster op een RD-venster (kaartbeeld). De stap wordt aan het venster
 * aangepast zodat het aantal vakken begrensd blijft; de vak-centra snappen op
 * het 40 m-grid. Feiten worden async in chunks afgelopen; een nieuw venster
 * annuleert het vorige werk.
 */
export async function zetRaster(
  bboxRd: readonly [number, number, number, number],
  opts?: { doelVakken?: number; voortgang?: (klaar: number, totaal: number) => void },
): Promise<void> {
  const id = ++_rasterId;
  const doel = opts?.doelVakken ?? 2200;
  const [minX, minY, maxX, maxY] = bboxRd;

  // stap: veelvoud van 40 dat het venster op ~doel vakken houdt
  const nxRu = Math.max(1, (maxX - minX) / VAK_BASE);
  const nyRu = Math.max(1, (maxY - minY) / VAK_BASE);
  const factor = Math.max(1, Math.ceil(Math.sqrt((nxRu * nyRu) / doel)));
  const stap = VAK_BASE * factor;
  const x0 = Math.floor(minX / stap) * stap;
  const y0 = Math.floor(minY / stap) * stap;
  const x1 = Math.ceil(maxX / stap) * stap;
  const y1 = Math.ceil(maxY / stap) * stap;

  const vakken: Vak[] = [];
  for (let y = y0; y <= y1; y += stap) {
    for (let x = x0; x <= x1; x += stap) {
      const rd: [number, number] = [x, y];
      const wgs = rdNaarWgs(rd);
      const mPerDegLat = 111132.92 - 559.82 * Math.cos(2 * (wgs[0] * Math.PI) / 180);
      const mPerDegLon = 111319.49 * Math.cos((wgs[0] * Math.PI) / 180);
      const ring: [number, number][] = [];
      for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]] as const) {
        ring.push([wgs[1] + (sx * stap) / 2 / mPerDegLon, wgs[0] + (sy * stap) / 2 / mPerDegLat]);
      }
      vakken.push({ rd, index: vakken.length, wgs, ring });
    }
  }

  rasterStaat.raster = { bbox: [x0, y0, x1, y1], stap, vakken, versie: ++_versieTeller };
  rasterStaat.bezig = true;
  rasterStaat.voortgang = { klaar: 0, totaal: vakken.length };

  // feiten in chunks; cachetreffers zijn gratis
  const chunk = 60;
  let klaar = 0;
  for (let i = 0; i < vakken.length; i += chunk) {
    for (let j = i; j < Math.min(i + chunk, vakken.length); j++) {
      vakken[j].feiten = vakFeiten(vakken[j].rd);
      klaar++;
    }
    if (id !== _rasterId) return; // afgebroken door een nieuwer venster
    rasterStaat.voortgang = { klaar, totaal: vakken.length };
    opts?.voortgang?.(klaar, vakken.length);
    await new Promise((r) => setTimeout(r, 0));
  }
  if (id === _rasterId) rasterStaat.bezig = false;
}

/** Dichtstbijzijnde vak uit het huidige raster (binnen de halve vakgrootte). */
export function vakOpRd(rd: readonly [number, number]): Vak | null {
  const r = rasterStaat.raster;
  if (!r) return null;
  let beste: Vak | null = null;
  let besteD = Infinity;
  for (const vak of r.vakken) {
    const dx = vak.rd[0] - rd[0];
    const dy = vak.rd[1] - rd[1];
    const d = dx * dx + dy * dy;
    if (d < besteD) {
      besteD = d;
      beste = vak;
    }
  }
  return besteD < (r.stap / 2) ** 2 ? beste : null;
}

/**
 * "Toon de uitkomst op de kaart": per vak van het huidige raster de
 * limiet-artikelen met de bouwhoogte van het bouwplan door de engine.
 * Alleen deterministische artikelen kleuren; scenario's (equivalentie/verbod)
 * kleuren nooit.
 */
export async function berekenVakUitkomsten(
  plan: { lagen: number; meterPerLaag: number },
  voortgang?: (klaar: number, totaal: number) => void,
): Promise<void> {
  const r = rasterStaat.raster;
  if (!r) return;
  const totaal = r.vakken.length;
  const chunk = 40;
  for (let i = 0; i < totaal; i += chunk) {
    for (let j = i; j < Math.min(i + chunk, totaal); j++) {
      r.vakken[j].uitkomst = await vakUitkomst(r.vakken[j], plan);
    }
    if (rasterStaat.raster !== r) return; // raster is vervangen
    voortgang?.(Math.min(i + chunk, totaal), totaal);
    await new Promise((r2) => setTimeout(r2, 0));
  }
}

async function vakUitkomst(
  vak: Vak,
  plan: { lagen: number; meterPerLaag: number },
): Promise<Vak["uitkomst"]> {
  const feiten = vak.feiten;
  if (!feiten) return undefined;
  const bouw = Math.round(plan.lagen * plan.meterPerLaag * 10) / 10;
  const belemmerdDoor: string[] = [];
  let deterministisch = 0;
  for (const nummer of feiten.hits) {
    const info = artikel(nummer);
    if (!info?.artikel.output || info.artikel.soort !== "limiet" || info.artikel.voorstelParam !== "bouwhoogte_m") continue;
    const params: Record<string, unknown> = {
      in_werkingsgebied: true,
      bouwhoogte_m: bouw,
    };
    const uitslag = await voerUit(info.lawId, info.artikel.output, info.artikel.inputs, params, "2026-06-29");
    if (!uitslag || !uitslag.uitkomst) continue;
    deterministisch++;
    if (uitslag.uitkomst === "niet toegestaan") belemmerdDoor.push(`art. ${nummer}`);
  }
  if (belemmerdDoor.length) return { label: "belemmerd", belemmerdDoor };
  if (deterministisch) return { label: "geen belemmering", belemmerdDoor: [] };
  return { label: "onthouding", belemmerdDoor: [] };
}
