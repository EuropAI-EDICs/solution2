/**
 * Live toets: rekent met de RegelRecht-engine (WASM) op één punt.
 *
 * Spiegelbeeld van de Python-punt-toets (nldt/simulation/regelrecht/tpod/toets.py):
 * - hit-artikelen uit de zonekaart (ambtsbreed of GIO-zone bevat het punt);
 * - geo-feit `in_werkingsgebied` is per constructie waar voor hits;
 * - voorstel-parameters: alleen wat het bouwplan kent (bouwhoogte_m);
 *   ontbrekende numerieke gegevens blijven onbekend → onthouding;
 * - scenario-velden (strijd_met_tijdelijk_deel, activiteit_valt_onder_verbod)
 *   zijn voorstelafhankelijk: bij "onbekend" worden alle polariteiten
 *   doorgerekend en als scenario gerapporteerd, nooit als feit verkocht.
 */
import { bron } from "../bron/bron.ts";
import { artikel, type ArtikelMachine } from "../engine/registry.ts";
import { lagenOpPunt, sorteerZones, type LagenOpPunt } from "./lagen.ts";
import { bouwhoogte, type Aannames, type Bouwplan } from "./bouwplan.ts";
import { voerUit, uitslagVan, type Uitslag } from "./toets_engine.ts";
import { engine } from "../engine/laad.ts";

export type ArtikelStatus = "toegestaan" | "niet toegestaan" | "onthouding" | "scenario" | "tekst-only" | "engineFout";

export interface ScenarioRun {
  scenario: Record<string, boolean>;
  output: unknown;
  uitslag: string | null;
}

export interface ArtikelUitslag {
  nummer: string;
  soort: ArtikelMachine["soort"];
  status: ArtikelStatus;
  reden: string | null;
  hoofdstuk: string;
  tekst: string;
  url?: string;
  zoneBron: "ambtsbreed" | "zone" | "ongekend";
  zoneNamen: string[];
  lawId: string;
  output: string;
  scenarioVelden: string[];
  runs: ScenarioRun[];
  ontbreekt: string[];
  limietWaarde?: number;
  voorstelWaarde?: number;
  trace?: string;
}

export interface ToetsResultaat {
  rd: [number, number];
  lagen: LagenOpPunt;
  artikelen: ArtikelUitslag[];
  tellingen: {
    hits: number;
    formalized: number;
    tekstOnly: number;
    toegestaan: number;
    niet: number;
    onthouding: number;
    scenario: number;
    engineFout: number;
  };
  /** deterministische samenvatting over de limiet-artikelen (voor de kaart) */
  eindoordeel: "geen belemmering" | "belemmerd" | "onthouding" | null;
  belemmerdDoor: string[];
}

const DATUM = "2026-06-29"; // geldend-sinds van de instrument-YAML

function scenarioWaarden(aannames: Aannames, veld: string): boolean[] | null {
  const waarde = veld === "strijd_met_tijdelijk_deel"
    ? aannames.strijdMetTijdelijkDeel
    : veld === "activiteit_valt_onder_verbod"
      ? aannames.activiteitOnderVerbod
      : "onbekend";
  if (waarde === "ja") return [true];
  if (waarde === "nee") return [false];
  return null; // onbekend → alle polariteiten
}

function parametersVoor(art: ArtikelMachine, plan: Bouwplan, aannames: Aannames): Record<string, unknown> {
  const params: Record<string, unknown> = { in_werkingsgebied: true };
  // voorstel-parameter: alleen de bouwhoogte is een gegeven van het voorstel;
  // andere numerieke inputs (limiet_m, goothoogte_m) blijven bewust onbekend.
  if (art.voorstelParam === "bouwhoogte_m") params.bouwhoogte_m = bouwhoogte(plan);
  // vastgestelde scenario-aannames gaan als waarde mee; onbekend → geen waarde
  for (const veld of art.scenarioVelden) {
    const waarden = scenarioWaarden(aannames, veld);
    if (waarden) params[veld] = waarden[0];
  }
  return params;
}

async function toetsArtikel(
  nummer: string,
  info: { lawId: string; artikel: ArtikelMachine },
  plan: Bouwplan,
  aannames: Aannames,
  zoneBron: "ambtsbreed" | "zone" | "ongekend",
  zoneNamen: string[],
): Promise<ArtikelUitslag> {
  const art = info.artikel;
  const basis: ArtikelUitslag = {
    nummer,
    soort: art.soort,
    status: "tekst-only",
    reden: null,
    hoofdstuk: nummer.split(".")[0],
    tekst: art.tekst,
    url: art.url,
    zoneBron,
    zoneNamen,
    lawId: info.lawId,
    output: art.output,
    scenarioVelden: art.scenarioVelden,
    runs: [],
    ontbreekt: [],
    limietWaarde: art.limietWaarde,
    voorstelWaarde: art.voorstelParam === "bouwhoogte_m" ? bouwhoogte(plan) : undefined,
  };
  if (!art.output) return { ...basis, status: "tekst-only", reden: "geen machine_readable-sectie (carried as text only)" };

  const params = parametersVoor(art, plan, aannames);

  // scenario-velden: alle combinaties van de onbekende velden doorrekenen
  const onbekende = art.scenarioVelden.filter((v) => scenarioWaarden(aannames, v) === null);
  if (onbekende.length) {
    const combinaties: Record<string, boolean>[] = [];
    for (let i = 0; i < 1 << onbekende.length; i++) {
      const c: Record<string, boolean> = {};
      onbekende.forEach((veld, bit) => (c[veld] = Boolean((i >> bit) & 1)));
      combinaties.push(c);
    }
    const runs: ScenarioRun[] = [];
    for (const c of combinaties) {
      const alle = { ...params, ...c };
      const eng = await engine();
      let run: ScenarioRun = { scenario: c, output: null, uitslag: null };
      try {
        const raw = eng.executeMultipleWithTrace(info.lawId, [art.output], alle, DATUM) as unknown as Record<string, unknown>;
        const u = uitslagVan(raw, art.output);
        run = { scenario: c, output: u.uitkomst, uitslag: u.uitkomst, };
      } catch {
        run = { scenario: c, output: null, uitslag: null };
      }
      runs.push(run);
    }
    const waarden = [...new Set(runs.map((r) => r.uitslag))];
    return {
      ...basis,
      status: waarden.length === 1 && waarden[0] ? (waarden[0] as ArtikelStatus) : "scenario",
      reden: waarden.length > 1
        ? "voorstelafhankelijk: de uitkomst hangt af van " + onbekende.join(" en ")
        : "scenario-gegeven vastgesteld in de aannames",
      runs,
    };
  }

  // geen open scenario's: één run
  const uitslag = await voerUit(info.lawId, art.output, art.inputs, params, DATUM);
  if (!uitslag) {
    return { ...basis, status: "engineFout", reden: "engine-executie mislukt" };
  }
  const status = uitslag.uitkomst ?? "onthouding";
  return {
    ...basis,
    status: status === null ? "onthouding" : (status as ArtikelStatus),
    reden: uitslag.ontbreekt.length ? `onbekend: ${uitslag.ontbreekt.join(", ")}` : null,
    ontbreekt: uitslag.ontbreekt,
    trace: uitslag.trace,
  };
}

export async function toetsOpPunt(
  rd: readonly [number, number],
  plan: Bouwplan,
  aannames: Aannames,
): Promise<ToetsResultaat> {
  const lagen = lagenOpPunt(rd);
  const namen = bron.locatienaam();
  const zk = bron.zonekaart();
  const zoneIds = new Set(lagen.zones.map((z) => z.id));

  const uitkomsten: ArtikelUitslag[] = [];
  const tellingen = {
    hits: lagen.hits.length,
    formalized: 0,
    tekstOnly: 0,
    toegestaan: 0,
    niet: 0,
    onthouding: 0,
    scenario: 0,
    engineFout: 0,
  };

  for (const nummer of lagen.hits) {
    const info = artikel(nummer);
    const zinfo = zk.artikelen[nummer];
    const zoneBron: ArtikelUitslag["zoneBron"] = !zinfo || zinfo.ambtsbreed
      ? "ambtsbreed"
      : (zinfo.zoneRefs.some((r) => zoneIds.has(r)) ? "zone" : "ongekend");
    const zoneNamen = zinfo
      ? zinfo.zoneRefs.filter((r) => zoneIds.has(r)).map((r) => namen[r] ?? r)
      : [];
    if (!info) {
      tellingen.tekstOnly++;
      uitkomsten.push({
        nummer,
        soort: "tekst-only",
        status: "tekst-only",
        reden: "geen machine_readable-sectie (carried as text only)",
        hoofdstuk: nummer.split(".")[0],
        tekst: "",
        zoneBron,
        zoneNamen,
        lawId: "",
        output: "",
        scenarioVelden: [],
        runs: [],
        ontbreekt: [],
      });
      continue;
    }
    const uitslag = await toetsArtikel(nummer, info, plan, aannames, zoneBron, zoneNamen);
    if (uitslag.status === "tekst-only") tellingen.tekstOnly++;
    else {
      tellingen.formalized++;
      if (uitslag.status === "toegestaan") tellingen.toegestaan++;
      else if (uitslag.status === "niet toegestaan") tellingen.niet++;
      else if (uitslag.status === "onthouding") tellingen.onthouding++;
      else if (uitslag.status === "scenario") tellingen.scenario++;
      else if (uitslag.status === "engineFout") tellingen.engineFout++;
    }
    uitkomsten.push(uitslag);
  }

  // deterministisch eindoordeel over de limiet-artikelen met een echte uitslag
  const limieten = uitkomsten.filter(
    (u) => u.soort === "limiet" && (u.status === "toegestaan" || u.status === "niet toegestaan"),
  );
  const belemmerdDoor = limieten.filter((u) => u.status === "niet toegestaan").map((u) => `art. ${u.nummer}`);
  const eindoordeel: ToetsResultaat["eindoordeel"] = belemmerdDoor.length
    ? "belemmerd"
    : limieten.length
      ? "geen belemmering"
      : "onthouding";

  uitkomsten.sort((a, b) => {
    const rang = (s: ArtikelStatus) =>
      s === "niet toegestaan" ? 0 : s === "scenario" ? 1 : s === "onthouding" ? 2 : s === "toegestaan" ? 3 : 4;
    if (rang(a.status) !== rang(b.status)) return rang(a.status) - rang(b.status);
    return a.nummer.localeCompare(b.nummer, "nl", { numeric: true });
  });

  return { rd: [...rd], lagen: { ...lagen, zones: sorteerZones(lagen.zones) }, artikelen: uitkomsten, tellingen, eindoordeel, belemmerdDoor };
}

/**
 * Sweep: dezelfde toets over een reeks lagen-aantallen (Simuleren).
 * Geeft per hoogte het deterministische eindoordeel + de belemmerende artikelen.
 */
export interface SweepRij {
  lagen: number;
  hoogte: number;
  eindoordeel: ToetsResultaat["eindoordeel"];
  belemmerdDoor: string[];
  onthouding: number;
  scenario: number;
}

export async function sweepLagen(
  rd: readonly [number, number],
  plan: Bouwplan,
  aannames: Aannames,
  maxLagen: number,
  voortgang?: (klaar: number, totaal: number) => void,
): Promise<SweepRij[]> {
  const rijen: SweepRij[] = [];
  for (let i = 0; i < maxLagen; i++) {
    const variant: Bouwplan = { ...plan, lagen: i + 1 };
    const res = await toetsOpPunt(rd, variant, aannames);
    rijen.push({
      lagen: i + 1,
      hoogte: bouwhoogte(variant),
      eindoordeel: res.eindoordeel,
      belemmerdDoor: res.belemmerdDoor,
      onthouding: res.tellingen.onthouding,
      scenario: res.tellingen.scenario,
    });
    voortgang?.(i + 1, maxLagen);
  }
  return rijen;
}
