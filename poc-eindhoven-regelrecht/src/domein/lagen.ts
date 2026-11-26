/**
 * Lagen en zone-feiten op een punt.
 *
 * De instrument-gelaagdheid van het Omgevingsplan Eindhoven:
 * 1. het ambtsgebied (geldt overal binnen de gemeente);
 * 2. het tijdelijk deel — de bruidschat (hfd 22/23) geldt waar de
 *    gebiedengroep "ruimtelijke regels tijdelijk deel nog in werking" ligt;
 * 3. de themazonen: gebiedengroepen en gebiedsaanwijzingen met GIO-geometrie
 *    (sportgebied, groengebied, attentiezone waterhuishouding, …).
 *
 * Zone-feiten komen uit punt-in-polygoon op de GIO-geometrieën uit het
 * OW-uitwisselpakket; op P1 bevestigd tegen de DSO-puntselectie (121/121,
 * zie geo.json.verificatie). Wat de geometrie niet bevestigt, is onbekend.
 */
import { bron, type GeoJson } from "../bron/bron.ts";
import { puntInMultipolygon } from "./pip.ts";

export interface ZoneFeiten {
  /** alle GIO-locaties die het punt bevatten (met naam) */
  zones: { id: string; naam: string }[];
  tijdelijkDeel: boolean;
  ambtsgebied: boolean;
}

export interface LagenOpPunt extends ZoneFeiten {
  /** artikelen die op het punt raken (zonekaart: ambtsbreed of PIP-zone) */
  hits: string[];
  /** artikelen met zone-aannotatie die hier níet raken */
  nietGeraken: number;
}

let _geo: GeoJson | null = null;

function geo(): GeoJson {
  if (!_geo) _geo = bron.geo();
  return _geo;
}

export function puntInLocatie(rd: readonly [number, number], locatieId: string): boolean {
  const polys = geo().geometrie[locatieId];
  if (!polys) return false;
  return puntInMultipolygon(rd, polys);
}

export function zoneFeitenOpPunt(rd: readonly [number, number]): ZoneFeiten {
  const g = geo();
  const namen = bron.locatienaam();
  // 1. alle rakende locaties; onderscheid groepen (primaire zones) en
  //    gebiedsaanwijzingen (annotaties over groepen heen)
  const rakend = new Set<string>();
  const groepen: string[] = [];
  let tijdelijk = false;
  for (const [id, polys] of Object.entries(g.geometrie)) {
    if (!puntInMultipolygon(rd, polys)) continue;
    rakend.add(id);
    if (id === g.tijdelijkDeelRef) tijdelijk = true;
    if (!id.startsWith("nl.imow-gm0772.gebiedsaanwijzing.")) groepen.push(id);
  }
  // 2. alleen die GA's tonen waarvan niet alle gerefereerde groepen al zichtbaar zijn
  const groepSet = new Set(groepen);
  const zichtbaar = [...groepen];
  for (const [gaId, ga] of Object.entries(g.gebiedsaanwijzingen)) {
    if (!rakend.has(gaId)) continue;
    const refs = ga.refs ?? [];
    if (refs.length && refs.every((r) => groepSet.has(r))) continue;
    zichtbaar.push(gaId);
  }
  const gezien = new Set<string>();
  const zones: { id: string; naam: string }[] = [];
  for (const id of zichtbaar) {
    const naam = namen[id] ?? id;
    if (gezien.has(naam.toLowerCase())) continue;
    gezien.add(naam.toLowerCase());
    zones.push({ id, naam });
  }
  return {
    zones,
    tijdelijkDeel: tijdelijk,
    ambtsgebied: true, // binnen het zoekgebied
  };
}

export function lagenOpPunt(rd: readonly [number, number]): LagenOpPunt {
  const feiten = zoneFeitenOpPunt(rd);
  const zoneIds = new Set(feiten.zones.map((z) => z.id));
  const zk = bron.zonekaart();
  const hits: string[] = [];
  let nietGeraken = 0;
  for (const [nummer, info] of Object.entries(zk.artikelen)) {
    if (info.ambtsbreed || info.zoneRefs.some((r) => zoneIds.has(r))) {
      hits.push(nummer);
    } else if (info.zoneRefs.length) {
      nietGeraken++;
    }
  }
  return { ...feiten, hits, nietGeraken };
}

/** Rangschikking van zones voor het paneel: tijdelijk deel eerst, dan alfabetisch. */
export function sorteerZones(zones: { id: string; naam: string }[]): { id: string; naam: string }[] {
  const tijdelijk = bron.geo().tijdelijkDeelRef;
  return [...zones].sort((a, b) => {
    if (a.id === tijdelijk) return -1;
    if (b.id === tijdelijk) return 1;
    return a.naam.localeCompare(b.naam, "nl");
  });
}
