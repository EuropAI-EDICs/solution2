/**
 * Geometrische hulpfuncties: RD ↔ WGS84 (benadering) en punt-in-polygoon.
 *
 * De RD→WGS84-omrekening is een lineaire benadering, geijkt op het testpunt
 * P1 uit de bron (RD 166600,0 447832,2 ↔ WGS84 52,018722 / 5,556193).
 * Binnen het zoekgebied (ca. 5 km) is de afwijking meter-klein; voor
 * weergave volstaat dat. Officiële transformaties zijn niet nodig voor
 * deze verkenning.
 */

const ANKER_RD: [number, number] = [166600.0, 447832.2];
const ANKER_WGS: [number, number] = [52.018722, 5.556193];
const M_PER_DEG_BREEDTE = 111132.92 - 559.82 * Math.cos(2 * (ANKER_WGS[0] * Math.PI) / 180);
const M_PER_DEG_LENGTE = 111319.49 * Math.cos((ANKER_WGS[0] * Math.PI) / 180);

export function rdNaarWgs(rd: readonly [number, number]): [number, number] {
  const lat = ANKER_WGS[0] + (rd[1] - ANKER_RD[1]) / M_PER_DEG_BREEDTE;
  const lon = ANKER_WGS[1] + (rd[0] - ANKER_RD[0]) / M_PER_DEG_LENGTE;
  return [lat, lon];
}

export function wgsNaarRd(wgs: readonly [number, number]): [number, number] {
  const y = ANKER_RD[1] + (wgs[0] - ANKER_WGS[0]) * M_PER_DEG_BREEDTE;
  const x = ANKER_RD[0] + (wgs[1] - ANKER_WGS[1]) * M_PER_DEG_LENGTE;
  return [x, y];
}

/** Punt-in-polygoon (ray casting) op één ring [lon, lat]-paren. */
function ringBevat(ring: number[][] | number[][], lon: number, lat: number): boolean {
  let binnen = false;
  const n = (ring as number[][]).length;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const [xi, yi] = (ring as number[][])[i];
    const [xj, yj] = (ring as number[][])[j];
    const snij = yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi;
    if (snij) binnen = !binnen;
  }
  return binnen;
}

function polygoonBevat(geometry: GeoJSON.Polygon | GeoJSON.MultiPolygon, lon: number, lat: number): boolean {
  if (geometry.type === "Polygon") {
    const [buiten, ...gaten] = geometry.coordinates;
    if (!ringBevat(buiten as number[][], lon, lat)) return false;
    for (const gat of gaten) if (ringBevat(gat as number[][], lon, lat)) return false;
    return true;
  }
  for (const deel of geometry.coordinates) {
    if (ringBevat(deel[0] as number[][], lon, lat)) return true;
  }
  return false;
}

/** Bevat een GeoJSON-feature het punt [lon, lat]? */
export function featureBevat(feature: GeoJSON.Feature, lon: number, lat: number): boolean {
  const g = feature.geometry;
  if (!g) return false;
  if (g.type === "Polygon" || g.type === "MultiPolygon") return polygoonBevat(g, lon, lat);
  if (g.type === "Point") {
    const [px, py] = g.coordinates;
    return Math.abs(px - lon) < 1e-9 && Math.abs(py - lat) < 1e-9;
  }
  return false;
}

/** Bevat een FeatureCollection het punt? Geeft alle treffende features terug. */
export function treffendeFeatures(fc: GeoJSON.FeatureCollection, lon: number, lat: number): GeoJSON.Feature[] {
  return fc.features.filter((f) => featureBevat(f, lon, lat));
}

/** Bounding box van een FeatureCollection ([minLon, minLat, maxLon, maxLat]). */
export function bbox(fc: GeoJSON.FeatureCollection): [number, number, number, number] {
  let minLon = Infinity, minLat = Infinity, maxLon = -Infinity, maxLat = -Infinity;
  const pak = (c: unknown): void => {
    if (Array.isArray(c) && typeof c[0] === "number") {
      minLon = Math.min(minLon, c[0] as number);
      maxLon = Math.max(maxLon, c[0] as number);
      minLat = Math.min(minLat, c[1] as number);
      maxLat = Math.max(maxLat, c[1] as number);
    } else if (Array.isArray(c)) {
      for (const kind of c) pak(kind);
    }
  };
  for (const f of fc.features) pak((f.geometry as { coordinates: unknown })?.coordinates);
  return [minLon, minLat, maxLon, maxLat];
}
