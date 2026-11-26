/**
 * Plankaart-lagen: bestemming-vlakken met hun eigen hoogte en functie.
 *
 * Het origineel kleurt de thema's Hoogte en Functie op de plankaart
 * ("maatvoering op de plankaart van het plan dat hier geldt"): de
 * bestemming-vlakken van elk plan, gekleurd naar de maximum bouwhoogte
 * (resp. hoofdgroep) die er geldt. De hoogte komt van de maatvoering-vlakken
 * die binnen een bestemming liggen; ontbreekt die, dan valt het vlak weg.
 */
import { bron, type PlanRecord } from "../bron/bron.ts";
import { parseWaarden } from "./stapel.ts";

export interface BestemmingsVlak extends GeoJSON.Feature {
  properties: {
    planid: string;
    planrol: string;
    naam: string;
    trek: number | null;      // 1..4 = hoogte-trek (legenda-categorie), null = onbekend
    maxHoogte: number | null;
    functie: string | null;
    kleur?: string;
  };
}

function bboxVanRing(ring: number[][]): [number, number, number, number] {
  let minLon = Infinity, minLat = Infinity, maxLon = -Infinity, maxLat = -Infinity;
  for (const [x, y] of ring) {
    minLon = Math.min(minLon, x); maxLon = Math.max(maxLon, x);
    minLat = Math.min(minLat, y); maxLat = Math.max(maxLat, y);
  }
  return [minLon, minLat, maxLon, maxLat];
}

function puntInRing(ring: number[][], lon: number, lat: number): boolean {
  let binnen = false;
  const n = ring.length;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) binnen = !binnen;
  }
  return binnen;
}

function puntInFeature(f: GeoJSON.Feature, lon: number, lat: number): boolean {
  const g = f.geometry;
  if (!g) return false;
  if (g.type === "Polygon") {
    const [buiten, ...gaten] = g.coordinates;
    if (!puntInRing(buiten as number[][], lon, lat)) return false;
    for (const gat of gaten) if (puntInRing(gat as number[][], lon, lat)) return false;
    return true;
  }
  if (g.type === "MultiPolygon") {
    for (const deel of g.coordinates) if (puntInRing(deel[0] as number[][], lon, lat)) return true;
  }
  return false;
}

function centrum(f: GeoJSON.Feature): [number, number] | null {
  const g = f.geometry;
  if (!g) return null;
  const ring = g.type === "Polygon" ? (g.coordinates[0] as number[][]) : g.type === "MultiPolygon" ? (g.coordinates[0][0] as number[][]) : null;
  if (!ring) return null;
  const [minLon, minLat, maxLon, maxLat] = bboxVanRing(ring);
  return [(minLon + maxLon) / 2, (minLat + maxLat) / 2];
}

function hoogteTrek(hoogte: number | null): number | null {
  if (hoogte == null) return null;
  if (hoogte < 9.6) return 1;
  if (hoogte < 12.8) return 2;
  if (hoogte < 16) return 3;
  if (hoogte <= 22.4) return 4;
  return 5;
}

const _cache: { data: BestemmingsVlak[] } = { data: [] };

/** Bestemming-vlakken van alle plannen, met afgeleide hoogte-trek en functie. */
export function bestemmingsvlakken(): BestemmingsVlak[] {
  if (_cache.data.length) return _cache.data;
  const uit: BestemmingsVlak[] = [];
  const plannen: PlanRecord[] = bron.plannen().plannen.filter((p) => !p.alleen_plangrens);

  for (const plan of plannen) {
    const geo = bron.planGeo(plan);
    const bestemmingen = geo.features.filter((f) => f.properties?.soort === "enkelbestemming");
    if (!bestemmingen.length) continue;
    // bbox-index voor de join bestemming ← maatvoering
    const metBbox = bestemmingen.map((f) => {
      const ring = f.geometry?.type === "Polygon"
        ? (f.geometry.coordinates[0] as number[][])
        : f.geometry?.type === "MultiPolygon" ? (f.geometry.coordinates[0][0] as number[][]) : [];
      return { f, bbox: ring.length ? bboxVanRing(ring) : null, maxHoogte: null as number | null };
    });
    for (const maat of geo.features.filter((f) => f.properties?.soort === "maatvoering")) {
      const waarden = parseWaarden(maat.properties?.waarden).filter((w) => w.type.startsWith("maximum bouwhoogte") || w.type.startsWith("maximum goothoogte"));
      if (!waarden.length) continue;
      const hoogte = Math.max(...waarden.map((w) => w.waarde ?? 0));
      if (!hoogte) continue;
      const c = centrum(maat);
      if (!c) continue;
      for (const b of metBbox) {
        if (!b.bbox) continue;
        if (c[0] < b.bbox[0] || c[0] > b.bbox[2] || c[1] < b.bbox[1] || c[1] > b.bbox[3]) continue;
        if (puntInFeature(b.f, c[0], c[1])) {
          b.maxHoogte = Math.max(b.maxHoogte ?? 0, hoogte);
        }
      }
    }
    for (const b of metBbox) {
      const p = b.f.properties ?? {};
      const hoofdgroep = p.hoofdgroep ? String(p.hoofdgroep) : null;
      uit.push({
        ...b.f,
        properties: {
          planid: plan.id,
          planrol: plan.rol,
          naam: String(p.naam ?? ""),
          trek: hoogteTrek(b.maxHoogte),
          maxHoogte: b.maxHoogte,
          functie: hoofdgroep ?? (p.naam ? String(p.naam) : null),
        },
      });
    }
  }
  _cache.data = uit;
  return uit;
}
