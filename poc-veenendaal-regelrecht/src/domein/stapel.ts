/**
 * Gelaagdheid en feiten op een punt (eerste spoor).
 *
 * Implementeert de vaste stappen uit data/kaart/plannen.json:
 *  3. vastgesteld TAM-plan → bestemmingsplannen buiten toepassing (bruidschat blijft);
 *  4. anders: nieuwste basis-, wijzigings- of uitwerkingsplan is het basisplan,
 *     oudere plannen opzij;
 *  5. daarbovenop: paraplu-artikelen volgens de vervangingstabellen van het
 *     basisplan, archeologie van de paraplu, en de strook van Ondergrondse
 *     hoogspanning; beoogd: het ontwerp-TAM.
 */
import { bron, type PlanRecord, type ArtikelInfo } from "../bron/bron.ts";
import { rdNaarWgs, featureBevat, treffendeFeatures } from "./geo.ts";

export interface StapelResultaat {
  rd: [number, number];
  wgs: [number, number];
  basisplan: PlanRecord | null;
  tam: PlanRecord | null;
  beoogd: PlanRecord | null;
  opzij: { plan: PlanRecord; reden: string }[];
  daarbovenop: { bron: string; kop: string; sub: string; tabel?: string; link?: string }[];
  kandidaten: PlanRecord[];
  melding: string | null;
}

export interface FeitenOpPunt {
  bestemming: { naam: string; hoofdgroep?: string; artikel?: string; link?: string } | null;
  dubbelbestemming: { naam: string; artikel?: string } | null;
  bouwvlak: boolean;
  maatvoering: { type: string; waarde: number | null }[];
  bouwaanduiding: string | null;
  gebiedsaanduiding: string | null;
  functieaanduiding: string | null;
  alleen_plangrens: boolean;
}

const TYPE_RE = /'type'\s*:\s*'([^']+)'/;
const WAARDE_RE = /'(?:waarde|getal)'\s*:\s*'?\s*([0-9]+(?:\.[0-9]+)?)\s*'?/;

/**
 * Parseert de waarden-lijst (bv. maximum bouwhoogte) van een kaartfeature.
 * Sommige bronbestanden hebben al een JSON-array, anderen een Python-repr-
 * string; beide vormen worden hier gehanteerd.
 */
export function parseWaarden(tekst: unknown): { type: string; waarde: number | null }[] {
  if (Array.isArray(tekst)) {
    return tekst.map((item) => {
      const record = item as Record<string, unknown>;
      const waarde = record.getal ?? record.waarde;
      return {
        type: String(record.type ?? ""),
        waarde: waarde == null || waarde === "None" ? null : Number(waarde),
      };
    });
  }
  if (typeof tekst !== "string") return [];
  const uit: { type: string; waarde: number | null }[] = [];
  for (const item of tekst.split("{")) {
    const t = item.match(TYPE_RE);
    if (!t) continue;
    const w = item.match(WAARDE_RE);
    uit.push({ type: t[1], waarde: w ? Number(w[1]) : null });
  }
  return uit;
}

function plangebiedBevat(plan: PlanRecord, lon: number, lat: number): boolean {
  if (plan.alleen_plangrens) return false;
  const geo = bron.planGeo(plan);
  return treffendeFeatures(geo, lon, lat).some((f) => f.properties?.soort === "plangebied");
}

/** Bepaalt de planstapel op een punt (RD). */
export function stapelOpPunt(rd: [number, number]): StapelResultaat {
  const wgs = rdNaarWgs(rd);
  const lon = wgs[1], lat = wgs[0];
  const plannenJson = bron.plannen();
  const kandidaten = plannenJson.plannen.filter((p) => !p.alleen_plangrens && plangebiedBevat(p, lon, lat));

  const tamVast = kandidaten.find((p) => p.rol === "tam" && p.planstatus === "vastgesteld");
  const tamOntwerp = kandidaten.find((p) => p.rol === "tam-ontwerp");
  const parapluPlan = plannenJson.plannen.find((p) => p.rol === "paraplu");
  const facetten = kandidaten.filter((p) => p.rol === "facet");

  let basisplan: PlanRecord | null = null;
  const opzij: { plan: PlanRecord; reden: string }[] = [];
  let melding: string | null = null;

  if (!tamVast) {
    const basisKandidaten = kandidaten.filter((p) => ["basisplan", "wijzigingsplan", "uitwerkingsplan"].includes(p.rol));
    // wijzigingsplan/uitwerkingsplan gedraagt zich als herziening van het basisplan:
    // nieuwste datum wint; gelijke datums = melding (geen stille keuze).
    const gesorteerd = [...basisKandidaten].sort((a, b) => b.datum.localeCompare(a.datum));
    if (gesorteerd.length) {
      basisplan = gesorteerd[0];
      for (const p of gesorteerd.slice(1)) {
        const zelfdeDatum = p.datum === basisplan.datum;
        opzij.push({
          plan: p,
          reden: zelfdeDatum
            ? `zelfde vaststellingsdatum als ${basisplan.naam} (${p.datum}): melding in plaats van een stille keuze`
            : `herzien door ${basisplan.naam} (${basisplan.datum})`,
        });
        if (zelfdeDatum) melding = `Meerdere plannen met dezelfde vaststellingsdatum op dit punt (${p.datum}).`;
      }
    }
  }

  const daarbovenop: StapelResultaat["daarbovenop"] = [];
  const parapluOpPunt = parapluPlan && !tamVast && plangebiedBevat(parapluPlan, lon, lat);
  if (basisplan && parapluOpPunt) {
    for (const nummer of basisplan.paraplu) {
      const art = plannenJson.paraplu.artikelen[nummer];
      if (!art) continue;
      daarbovenop.push({
        bron: `Parapluplan 2022, artikel ${nummer}`,
        kop: art.onderwerp,
        sub: `vervangt de regels van ${basisplan.naam} volgens ${art.tabel}`,
      });
    }
    daarbovenop.push({
      bron: "Parapluplan 2022, artikel 6 t/m 9",
      kop: "Archeologie",
      sub: plannenJson.paraplu.archeologie.tekst,
    });
  }
  for (const facet of facetten) {
    const geo = bron.planGeo(facet);
    const raakt = treffendeFeatures(geo, lon, lat).some((f) => f.properties?.soort !== "plangebied");
    if (raakt) {
      daarbovenop.push({
        bron: `${facet.naam}`,
        kop: "Ondergrondse hoogspanning",
        sub: "strook met voorschriften voor bouwen bij de kabel",
      });
    }
  }

  return {
    rd,
    wgs,
    basisplan: tamVast ? null : basisplan,
    tam: tamVast ?? null,
    beoogd: tamOntwerp ?? null,
    opzij,
    daarbovenop,
    kandidaten,
    melding,
  };
}

/** Feiten op een punt uit de kaartlagen van het geldende plan. */
export function feitenOpPunt(stapel: StapelResultaat): FeitenOpPunt {
  const plan = stapel.tam ?? stapel.basisplan;
  const lon = stapel.wgs[1], lat = stapel.wgs[0];
  const leeg: FeitenOpPunt = {
    bestemming: null,
    dubbelbestemming: null,
    bouwvlak: false,
    maatvoering: [],
    bouwaanduiding: null,
    gebiedsaanduiding: null,
    functieaanduiding: null,
    alleen_plangrens: false,
  };
  if (!plan) return leeg;
  if (plan.alleen_plangrens) {
    return { ...leeg, alleen_plangrens: true, bestemming: null };
  }
  const geo = bron.planGeo(plan);
  const treffer = treffendeFeatures(geo, lon, lat);
  const soort = (s: string) => treffer.find((f) => f.properties?.soort === s);

  const best = soort("enkelbestemming");
  const regelsBasis = plan.regels?.replace(/\/$/, "") ?? "";
  const bestemming = best
    ? {
        naam: String(best.properties?.naam ?? ""),
        hoofdgroep: best.properties?.hoofdgroep ? String(best.properties.hoofdgroep) : undefined,
        artikel: best.properties?.artikel ? String(best.properties.artikel) : undefined,
        link: best.properties?.verwijzing ? `${regelsBasis}/${best.properties.verwijzing}` : undefined,
      }
    : null;

  const dub = soort("dubbelbestemming");
  const maatvoering: { type: string; waarde: number | null }[] = [];
  for (const f of treffer.filter((f) => f.properties?.soort === "maatvoering")) {
    for (const w of parseWaarden(f.properties?.waarden)) maatvoering.push(w);
  }

  return {
    bestemming,
    dubbelbestemming: dub ? { naam: String(dub.properties?.naam ?? ""), artikel: dub.properties?.artikel ? String(dub.properties.artikel) : undefined } : null,
    bouwvlak: !!soort("bouwvlak"),
    maatvoering,
    bouwaanduiding: soort("bouwaanduiding") ? String(soort("bouwaanduiding")!.properties?.naam ?? "") : null,
    gebiedsaanduiding: soort("gebiedsaanduiding") ? String(soort("gebiedsaanduiding")!.properties?.naam ?? "") : null,
    functieaanduiding: soort("functieaanduiding") ? String(soort("functieaanduiding")!.properties?.naam ?? "") : null,
    alleen_plangrens: false,
  };
}

/** Hoogte-trek (legenda-categorie) op basis van max bouwhoogte. */
export function hoogteTrek(maxHoogte: number | null): 0 | 1 | 2 | 3 | 4 {
  if (maxHoogte == null) return 0;
  if (maxHoogte < 9.6) return 1;
  if (maxHoogte < 12.8) return 2;
  if (maxHoogte < 16) return 3;
  if (maxHoogte <= 22.4) return 4;
  return 0;
}

export const HOOGTE_TRAPPEN = [
  "tot 9,6 m (3 lagen)",
  "9,6 tot 12,8 m (4 lagen)",
  "12,8 tot 16 m (5 lagen)",
  "16 tot 22,4 m (6 of 7 lagen)",
  "meer dan 22,4 m (8 lagen of meer)",
];

/** Selector → kort label (bv. "woongebieden 2018, artikel 13.2"). */
export function selectorLabel(selector: string, artikelenIndex: Record<string, ArtikelInfo>): string {
  const [r, a] = selector.split("|");
  const info = artikelenIndex[selector];
  const naam = info?.rt ?? r;
  return `${naam}${a ? `, artikel ${a}` : ""}`;
}
