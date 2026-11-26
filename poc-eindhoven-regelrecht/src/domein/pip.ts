/**
 * Punt-in-polygoon op RD-coördinaten in de bundle-vorm: multipolygon als
 * [polygon][ring][punt]-arrays met [x, y]-paren. Ray casting op de buitenring,
 * gaten trekken er weer af.
 */

function ringBevat(ring: number[][], x: number, y: number): boolean {
  let binnen = false;
  const n = ring.length;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    const snij = yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi;
    if (snij) binnen = !binnen;
  }
  return binnen;
}

export function puntInMultipolygon(
  punt: readonly [number, number],
  polys: number[][][][],
): boolean {
  const [x, y] = punt;
  for (const ringen of polys) {
    if (!ringen.length) continue;
    if (ringBevat(ringen[0], x, y)) {
      let inGat = false;
      for (let i = 1; i < ringen.length; i++) {
        if (ringBevat(ringen[i], x, y)) { inGat = true; break; }
      }
      if (!inGat) return true;
    }
  }
  return false;
}

/** Bounding box van een multipolygon in de bundle-vorm ([minX, minY, maxX, maxY], RD). */
export function multipolygonBbox(polys: number[][][][]): [number, number, number, number] {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
  for (const ringen of polys) {
    for (const ring of ringen) {
      for (const [x, y] of ring) {
        if (x < minX) minX = x;
        if (y < minY) minY = y;
        if (x > maxX) maxX = x;
        if (y > maxY) maxY = y;
      }
    }
  }
  return [minX, minY, maxX, maxY];
}
