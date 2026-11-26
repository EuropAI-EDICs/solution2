/**
 * Vakken: het vaste raster van 40 m over het zoekgebied (uit demo.json).
 *
 * Elk vak kent zijn vooraf gerekende uitkomsten (eerste spoor en DSO-spoor).
 * De kaartfeiten per vak (hoogte, functie) worden async per vak afgeleid uit
 * de planlagen, in kleine chunks zodat de UI blijft reageren.
 */
import { bron, type Cel } from "../bron/bron.ts";
import { rdNaarWgs, treffendeFeatures } from "./geo.ts";
import { parseWaarden, type PlanRecord } from "./stapel.ts";

export interface VakFeiten {
  maxHoogte: number | null;
  maxLagen: number | null;
  functie: string | null;
  basisplanId: string | null;
  binnenBouwvlak: boolean;
  bouwaanduiding: string | null;
  gebiedsaanduiding: string | null;
  bestemmingArtikel: string | null;
}

export interface Vak extends Cel {
  index: number;
  wgs: [number, number];
  /** Vier hoekpunten (WGS84) van het 40 m-vak, volgorde ring. */
  ring: [number, number][];
  feiten?: VakFeiten;
}

export interface VakkenIndex {
  vakken: Vak[];
  opRd(rd: [number, number]): Vak | null;
  label(vak: Vak): string;
}

let _index: VakkenIndex | null = null;

export function vakkenIndex(): VakkenIndex {
  if (_index) return _index;
  const cellen = bron.demo().cellen;
  const vakken: Vak[] = cellen.map((cel, index) => {
    const wgs = rdNaarWgs(cel.rd);
    // 40 m-vak: 20 m rond het middelpunt (RD-meters naar graden via lokalen schaal)
    const ring: [number, number][] = [];
    const dxM = 20, dyM = 20;
    const mPerDegLat = 111132.92 - 559.82 * Math.cos(2 * (wgs[0] * Math.PI) / 180);
    const mPerDegLon = 111319.49 * Math.cos((wgs[0] * Math.PI) / 180);
    for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]] as const) {
      ring.push([wgs[1] + (sx * dxM) / mPerDegLon, wgs[0] + (sy * dyM) / mPerDegLat]);
    }
    return { ...cel, index, wgs, ring };
  });

  const dichtst = (rd: [number, number]): Vak | null => {
    let beste: Vak | null = null;
    let besteD = Infinity;
    for (const vak of vakken) {
      const dx = vak.rd[0] - rd[0];
      const dy = vak.rd[1] - rd[1];
      const d = dx * dx + dy * dy;
      if (d < besteD) {
        besteD = d;
        beste = vak;
      }
    }
    // alleen vakken binnen 30 m (dus niet ver buiten het raster)
    return besteD < 30 * 30 ? beste : null;
  };

  _index = {
    vakken,
    opRd: dichtst,
    label: (vak) => `RD ${vak.rd[0]}, ${vak.rd[1]}`,
  };
  return _index;
}

/** Afleiden van de kaartfeiten per vak, in chunks (async). */
export async function berekenVakFeiten(voortgang?: (klaar: number, totaal: number) => void): Promise<void> {
  const idx = vakkenIndex();
  const totaal = idx.vakken.length;
  const plannen = bron.plannen().plannen.filter((p) => !p.alleen_plangrens);
  // bbox-prefilter: welke plannen kunnen een vak überhaupt bevatten
  const poly = (p: PlanRecord) => bron.planGeo(p).features.find((f) => f.properties?.soort === "plangebied");

  const chunk = 60;
  for (let i = 0; i < totaal; i += chunk) {
    for (let j = i; j < Math.min(i + chunk, totaal); j++) {
      const vak = idx.vakken[j];
      const lon = vak.wgs[1], lat = vak.wgs[0];
      // geldende plan op het vak: TAM vastgesteld wint, anders nieuwste basisplan
      let geldend: PlanRecord | null = null;
      for (const p of plannen) {
        const pg = poly(p);
        if (!pg || !treffendeFeatures({ type: "FeatureCollection", features: [pg] }, lon, lat).length) continue;
        if (p.rol === "tam" && p.planstatus === "vastgesteld") { geldend = p; break; }
        if (["basisplan", "wijzigingsplan", "uitwerkingsplan"].includes(p.rol)) {
          if (!geldend || p.datum.localeCompare(geldend.datum) > 0) geldend = p;
        }
      }
      const feiten: VakFeiten = {
        maxHoogte: null,
        maxLagen: null,
        functie: null,
        basisplanId: geldend?.id ?? null,
        binnenBouwvlak: false,
        bouwaanduiding: null,
        gebiedsaanduiding: null,
        bestemmingArtikel: null,
      };
      if (geldend && !geldend.alleen_plangrens) {
        const geo = bron.planGeo(geldend);
        const treffer = treffendeFeatures(geo, lon, lat);
        for (const f of treffer) {
          const soort = f.properties?.soort;
          if (soort === "maatvoering") {
            for (const w of parseWaarden(f.properties?.waarden)) {
              if (w.type.startsWith("maximum bouwhoogte")) feiten.maxHoogte ??= w.waarde;
              if (w.type.includes("bouwlagen") || w.type.startsWith("maximum aantal bouwlagen")) feiten.maxLagen ??= w.waarde;
            }
          } else if (soort === "enkelbestemming") {
            feiten.functie ??= String(f.properties?.hoofdgroep ?? f.properties?.naam ?? "");
            if (f.properties?.artikel != null) feiten.bestemmingArtikel ??= String(f.properties.artikel);
          } else if (soort === "bouwvlak") {
            feiten.binnenBouwvlak = true;
          } else if (soort === "bouwaanduiding") {
            feiten.bouwaanduiding ??= String(f.properties?.naam ?? "");
          } else if (soort === "gebiedsaanduiding") {
            feiten.gebiedsaanduiding ??= String(f.properties?.naam ?? "");
          }
        }
      }
      vak.feiten = feiten;
    }
    voortgang?.(Math.min(i + chunk, totaal), totaal);
    await new Promise((r) => setTimeout(r, 0));
  }
}
