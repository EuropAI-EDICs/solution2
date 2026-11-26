/**
 * Live toets (DSO-spoor): rekent met de RegelRecht-engine op één punt.
 *
 * Artikel-selectie zoals het origineel: de paraplu-artikelen van het
 * basisplan, de gebruiks- en bouwregels van de bestemming (artikel n.1/n.2),
 * het omgevingsplan 22.26 en 22.29, het nieuwe deel (TAM + 5.x bij een
 * vastgesteld TAM) en de toets-artikelen van andere overheden.
 * Onthouding ontstaat uitsluitend uit ontbrekende gegevens.
 */
import { bron } from "../bron/bron.ts";
import { executeOutput } from "./toets_engine.ts";
import { regelingVoorSelector, artikelVoor } from "../engine/registry.ts";
import { bouwhoogte, type Bouwplan, type Aannames } from "./bouwplan.ts";
import { vakkenIndex } from "./vakken.ts";
import { feitenOpPunt, stapelOpPunt, type FeitenOpPunt, type StapelResultaat } from "./stapel.ts";

/**
 * Passthrough-artikelen (TOETS met enkel `aan_artikel_voldaan`) hangen alleen
 * van de aanname af; die rekenen we direct, zonder engine-call. Zelfde
 * berekening als de engine, maar zonder 90 losse aanroepen per toets.
 */
function passthroughUitkomst(selector: string, nummer: string, aannames: Aannames): RegelStap["uitkomst"] | null {
  const treffer = artikelVoor(selector, nummer);
  if (!treffer) return null;
  const { artikel } = treffer;
  const enkelPassthrough =
    artikel.parameters.length === 1 &&
    artikel.parameters[0].name === "aan_artikel_voldaan" &&
    artikel.outputs.length === 1 &&
    artikel.outputs[0].name === artikel.endpoint;
  if (!enkelPassthrough) return null;
  if (aannames.overigeGegevens === "gunstig") return "toegestaan";
  if (aannames.overigeGegevens === "ongunstig") return "niet toegestaan";
  return "onthouding";
}

export interface RegelStap {
  selector: string;      // "NL.IMRO…|13.2"
  label: string;
  groep: "bouwregels" | "gebruiksregels" | "aanvullend";
  uitkomst: "toegestaan" | "niet toegestaan" | "onthouding" | null;
  ontbreekt: string[];
  trace?: string;
}

export interface DeelResultaat {
  status: "gerekend" | "geen-regels" | "buiten-toepassing";
  uitkomst: string | null;
  stappen: RegelStap[];
  reden: string | null;
}

export interface ToetsResultaat {
  punt: [number, number];
  vergunningplicht: "ja" | "nee" | "onthouding";
  tijdelijk: DeelResultaat;
  nieuw: DeelResultaat;
  andere: Record<string, { uitkomst: string | null; gerekend: number }>;
}

const OMGEVINGSPLAN = "/akn/nl/act/gm0345/2020/omgevingsplan";

/** Engine-parameters uit bouwplan + feiten + aannames. */
export function parameters(bouwplan: Bouwplan, feiten: FeitenOpPunt, aannames: Aannames): Record<string, unknown> {
  const p: Record<string, unknown> = {
    bouwhoogte_bouwplan_m: bouwhoogte(bouwplan),
    aantal_bouwlagen_bouwplan: bouwplan.lagen,
    woningtype_gestapeld: bouwplan.woningtype === "gestapeld",
    woningtype_aaneen: bouwplan.woningtype === "aaneen",
    woningtype_twee_aaneen: bouwplan.woningtype === "twee-aaneen",
    woningtype_vrijstaand: bouwplan.woningtype === "vrijstaand",
    aantal_woningen_bouwplan: bouwplan.woningen,
    bouwplan_voegt_woningen_toe: bouwplan.voegtWoningenToe,
    soort_gebouw_stadswoning: bouwplan.soortGebouw === "stadswoning",
    soort_gebouw_parkeerhub: bouwplan.soortGebouw === "parkeerhub",
    // aanname van de aanvrager: dit is geen vergunningvrij bouwwerk (22.27)
    bouwwerk_valt_onder_artikel_22_27: false,
    binnen_bouwvlak: feiten.bouwvlak || undefined,
    aanduiding_gestapeld_ter_plaatse: feiten.bouwaanduiding?.includes("gestapeld") || undefined,
    aanduiding_aaneengebouwd_ter_plaatse: feiten.bouwaanduiding?.includes("aaneengebouwd") || undefined,
  };
  const hoogte = feiten.maatvoering.find((m) => m.type.startsWith("maximum bouwhoogte"));
  if (hoogte) {
    p.maatvoering_hoogte_ter_plaatse = true;
    p.maximum_bouwhoogte_ter_plaatse_m = hoogte.waarde ?? undefined;
  }
  const lagen = feiten.maatvoering.find((m) => m.type.includes("bouwlagen"));
  if (lagen) {
    p.maatvoering_lagen_ter_plaatse = true;
    p.maximum_bouwlagen_ter_plaatse = lagen.waarde ?? undefined;
  }
  const goot = feiten.maatvoering.find((m) => m.type.startsWith("maximum goothoogte"));
  if (goot) {
    p.maatvoering_goothoogte_ter_plaatse = true;
    p.maximum_goothoogte_ter_plaatse_m = goot.waarde ?? undefined;
  }
  if (aannames.funderingsdiepteM != null) p.funderingsdiepte_m = aannames.funderingsdiepteM;
  if (aannames.overigeGegevens === "gunstig") p.aan_artikel_voldaan = true;
  if (aannames.overigeGegevens === "ongunstig") p.aan_artikel_voldaan = false;
  if (aannames.parkeren === "gunstig") p.parkeren_ter_plaatse_voldaan = true;
  if (aannames.parkeren === "ongunstig") p.parkeren_ter_plaatse_voldaan = false;
  return p;
}

function groepVoor(regelingId: string, artikelNummer: string): RegelStap["groep"] {
  if (regelingId.includes("Parapluplan") || regelingId.includes("OndergrondseHV")) return "aanvullend";
  if (artikelNummer.endsWith(".1")) return "gebruiksregels";
  if (artikelNummer.endsWith(".2")) return "bouwregels";
  return "aanvullend";
}

/**
 * Bepaalt de te rekenen selectors op dit punt.
 * Gemeente: paraplu-artikelen + bestemming-artikelen basisplan
 *           (+ TAM / omgevingsplan 5.x bij een vastgesteld TAM).
 * Overige overheden: alle toets-artikelen uit de vak-lijst.
 */
export function selecteerSelectors(rd: [number, number], stapel: StapelResultaat, feiten: FeitenOpPunt): { gemeente: string[]; andere: string[] } {
  const demoArt = bron.demo().artikelen;
  const plannenJson = bron.plannen();
  const vak = vakkenIndex().opRd(rd);
  const gemeente: string[] = [];
  const andere: string[] = [];

  const celGemeente: string[] = [];
  for (const [overheid, lijst] of Object.entries(vak?.dso?.artikelen ?? {})) {
    for (const [selector] of lijst) {
      if (overheid === "gemeente") celGemeente.push(selector);
      else andere.push(selector);
    }
  }

  const basisplan = stapel.basisplan;
  const parapluOpPunt = stapel.daarbovenop.some((d) => d.bron.startsWith("Parapluplan"));

  if (basisplan) {
    // 1. paraplu-artikelen volgens de vervangingstabellen van dit basisplan;
    //    de DSO-versie gebruikt subnummers (bv. 10.1, 11.2), dus op prefix
    if (parapluOpPunt) {
      const parapluReg = regelingVoorSelector(plannenJson.paraplu.plan);
      if (parapluReg) {
        for (const nummer of basisplan.paraplu) {
          for (const nr of parapluReg.artikelen.keys()) {
            if (nr === nummer || nr.startsWith(`${nummer}.`)) {
              gemeente.push(`${plannenJson.paraplu.plan}|${nr}`);
            }
          }
        }
      }
    }
    // 2. gebruiks- en bouwregels van de bestemming op dit punt
    const art = feiten.bestemming?.artikel;
    if (art) {
      for (const sub of [".1", ".2"]) {
        const sel = `${basisplan.id}|${art}${sub}`;
        if (demoArt[sel]) gemeente.push(sel);
      }
    }
  }

  // 3. nieuw deel: TAM-plannen op dit vak + omgevingsplan 5.x bij vastgesteld TAM
  const tamIds = new Set<string>();
  for (const p of vak?.dso?.plannen ?? []) {
    if (p.laag === "tam" || /TAM/i.test(p.id)) tamIds.add(p.id);
  }
  if (stapel.beoogd) tamIds.add(stapel.beoogd.id);
  for (const sel of celGemeente) {
    const [r, a] = sel.split("|");
    if (tamIds.has(r)) gemeente.push(sel);
    else if (r === OMGEVINGSPLAN && /^5\./.test(a) && tamIds.size) gemeente.push(sel);
  }

  // 4. vergunningplicht + eindoordeel
  if (demoArt[`${OMGEVINGSPLAN}|22.26`]) gemeente.push(`${OMGEVINGSPLAN}|22.26`);

  return { gemeente: [...new Set(gemeente)], andere: [...new Set(andere)] };
}

/** Voert de toets uit op een punt. */
export async function toetsOpPunt(rd: [number, number], bouwplan: Bouwplan, aannames: Aannames): Promise<ToetsResultaat | null> {
  const stapel = stapelOpPunt(rd);
  const feiten = feitenOpPunt(stapel);
  const params = parameters(bouwplan, feiten, aannames);
  const datum = new Date().toISOString().slice(0, 10);

  const { gemeente, andere: andereSelectors } = selecteerSelectors(rd, stapel, feiten);
  const demoArt = bron.demo().artikelen;

  const stappenTijdelijk: RegelStap[] = [];
  const stappenNieuw: RegelStap[] = [];
  const andere: Record<string, { uitkomst: string | null; gerekend: number }> = {
    provincie: { uitkomst: "toegestaan", gerekend: 0 },
    waterschap: { uitkomst: "toegestaan", gerekend: 0 },
    ministerie: { uitkomst: "toegestaan", gerekend: 0 },
  };
  let vergunningplicht: ToetsResultaat["vergunningplicht"] = "onthouding";

  const stapVan = (selector: string, uitslag: Awaited<ReturnType<typeof executeOutput>>): RegelStap | null => {
    if (!uitslag) return null;
    const [r, a] = selector.split("|");
    const info = demoArt[selector];
    return {
      selector,
      label: `${info?.rt ?? r}, artikel ${a}${info?.t ? ` — ${info.t}` : ""}`,
      groep: groepVoor(r, a),
      uitkomst: uitslag.uitkomst,
      ontbreekt: uitslag.ontbreekt,
      trace: uitslag.trace,
    };
  };

  for (const selector of gemeente) {
    const [r, a] = selector.split("|");
    if (r === OMGEVINGSPLAN && a === "22.26") {
      const u = await executeOutput(selector, a, params, datum);
      const v = (u?.raw as { outputs?: Record<string, unknown> } | undefined)?.outputs?.art_22_26;
      vergunningplicht = v === true ? "ja" : v === false ? "nee" : "onthouding";
      continue;
    }
    if (r === OMGEVINGSPLAN && a === "22.29") continue; // eindoordeel komt hieronder
    const passthrough = passthroughUitkomst(selector, a, aannames);
    const u = passthrough
      ? { uitkomst: passthrough, ontbreekt: passthrough === "onthouding" ? ["aan_artikel_voldaan"] : [], trace: undefined, raw: undefined }
      : await executeOutput(selector, a, params, datum);
    const stap = stapVan(selector, u);
    if (!stap) continue;
    const isNieuwDeel = /TAM/i.test(r) || (r === OMGEVINGSPLAN && /^5\./.test(a));
    (isNieuwDeel ? stappenNieuw : stappenTijdelijk).push(stap);
  }

  // andere overheden: hun toets-artikelen hangen alleen van de aannames af
  for (const selector of andereSelectors) {
    const [r, a] = selector.split("|");
    const info = demoArt[selector];
    if (!info) continue;
    const passthrough = passthroughUitkomst(selector, a, aannames);
    const u = passthrough
      ? { uitkomst: passthrough, ontbreekt: [], trace: undefined, raw: undefined }
      : await executeOutput(selector, a, params, datum);
    if (!u) continue;
    const sleutel = info.o === "rijk" ? "ministerie" : info.o;
    if (!andere[sleutel]) continue;
    andere[sleutel].gerekend++;
    if (u.uitkomst === "niet toegestaan") andere[sleutel].uitkomst = "niet toegestaan";
    else if (u.uitkomst === "onthouding" && andere[sleutel].uitkomst === "toegestaan") andere[sleutel].uitkomst = "onthouding";
  }

  // 22.29: eindoordeel tijdelijk deel op basis van geaggregeerde deelresultaten
  const aggregeer = (stappen: RegelStap[]): true | false | undefined => {
    let onbekend = false;
    for (const s of stappen) {
      if (s.uitkomst === "niet toegestaan") return false;
      if (s.uitkomst === null || s.uitkomst === "onthouding") onbekend = true;
    }
    return stappen.length === 0 ? undefined : onbekend ? undefined : true;
  };
  const p29: Record<string, unknown> = {};
  const bouw = aggregeer(stappenTijdelijk.filter((s) => s.groep === "bouwregels"));
  const gebruik = aggregeer(stappenTijdelijk.filter((s) => s.groep === "gebruiksregels"));
  const aanvullend = aggregeer(stappenTijdelijk.filter((s) => s.groep === "aanvullend"));
  if (bouw !== undefined) p29.bouwregels_ter_plaatse_voldaan = bouw;
  if (gebruik !== undefined) p29.gebruiksregels_ter_plaatse_voldaan = gebruik;
  if (aanvullend !== undefined) p29.aanvullende_regels_ter_plaatse_voldaan = aanvullend;
  if (aannames.welstand === "gunstig") p29.niet_in_strijd_met_redelijke_eisen_van_welstand = true;
  if (aannames.welstand === "ongunstig") p29.niet_in_strijd_met_redelijke_eisen_van_welstand = false;
  if (aannames.bodem === "gunstig") p29.bodem_staat_niet_in_de_weg = true;
  if (aannames.bodem === "ongunstig") p29.bodem_staat_niet_in_de_weg = false;
  const u29 = await executeOutput(OMGEVINGSPLAN, "22.29", p29, datum);
  if (u29) {
    stappenTijdelijk.push({
      selector: `${OMGEVINGSPLAN}|22.29`,
      label: "omgevingsplan, artikel 22.29 — omgevingsvergunning wordt verleend",
      groep: "aanvullend",
      uitkomst: u29.uitkomst,
      ontbreekt: u29.ontbreekt,
      trace: u29.trace,
    });
  }

  const deelUitkomst = (stappen: RegelStap[], status: DeelResultaat["status"], reden: string | null): DeelResultaat => {
    if (status !== "gerekend") return { status, uitkomst: null, stappen: [], reden };
    let uitkomst: string | null = "toegestaan";
    for (const s of stappen) {
      if (s.uitkomst === "niet toegestaan") { uitkomst = "niet toegestaan"; break; }
      if (s.uitkomst === null || s.uitkomst === "onthouding") uitkomst = "onthouding";
    }
    if (!stappen.length) uitkomst = null;
    return { status, uitkomst, stappen, reden };
  };

  const tamVastgesteld = stapel.tam;
  const nieuwStatus: DeelResultaat["status"] = stappenNieuw.length ? "gerekend" : "geen-regels";
  const nieuwReden = stappenNieuw.length
    ? null
    : "het nieuwe deel heeft hier geen bouwregels (afdeling 5.3 gereserveerd), of er ligt geen TAM-plan";
  const tijdelijkStatus: DeelResultaat["status"] = tamVastgesteld ? "buiten-toepassing" : "gerekend";
  const tijdelijkReden = tamVastgesteld ? `bestemmingsplannen buiten toepassing door ${tamVastgesteld.naam} (artikel 2)` : null;

  return {
    punt: rd,
    vergunningplicht,
    tijdelijk: deelUitkomst(stappenTijdelijk, tijdelijkStatus, tijdelijkReden),
    nieuw: deelUitkomst(stappenNieuw, nieuwStatus, nieuwReden),
    andere,
  };
}

/**
 * "Toon de uitkomst op de kaart": rekent alle vakken live opnieuw met de
 * engine (gemeente-artikelen per vak + 22.29), met de gedeelde parameters
 * van het bouwplan en de kaartfeiten van elk vak.
 */
export async function simulatieOverVakken(
  bouwplan: Bouwplan,
  aannames: Aannames,
  voortgang?: (klaar: number, totaal: number) => void,
): Promise<Record<number, string>> {
  const idx = vakkenIndex();
  const demoArt = bron.demo().artikelen;
  const plannenJson = bron.plannen();
  const parapluPlanId = plannenJson.paraplu.plan;
  const parapluReg = regelingVoorSelector(parapluPlanId);
  const uitkomsten: Record<number, string> = {};
  const vakken = idx.vakken.filter((v) => !v.extra && (v.oud?.stapel || v.feiten));
  const datum = new Date().toISOString().slice(0, 10);
  let klaar = 0;

  for (const vak of vakken) {
    const stapel = vak.oud?.stapel;
    const feiten = vak.feiten ?? null;
    const feitenVoorParams: FeitenOpPunt = {
      bestemming: feiten?.bestemmingArtikel ? { naam: feiten.functie ?? "", artikel: feiten.bestemmingArtikel } : null,
      dubbelbestemming: null,
      bouwvlak: feiten?.binnenBouwvlak ?? false,
      maatvoering: feiten?.maxHoogte != null
        ? [{ type: "maximum bouwhoogte (m)", waarde: feiten.maxHoogte }]
        : feiten?.maxLagen != null
          ? [{ type: "maximum aantal bouwlagen", waarde: feiten.maxLagen }]
          : [],
      bouwaanduiding: feiten?.bouwaanduiding ?? null,
      gebiedsaanduiding: feiten?.gebiedsaanduiding ?? null,
      functieaanduiding: null,
      alleen_plangrens: false,
    };
    const params = parameters(bouwplan, feitenVoorParams, aannames);

    const stappen: RegelStap[] = [];
    // tijdelijk deel: paraplu + bestemming-artikelen van het basisplan (uit de vooraf bepaalde stapel)
    if (stapel?.basisplan) {
      const basis = plannenJson.plannen.find((p) => p.id === stapel.basisplan);
      if (basis && parapluReg) {
        for (const nummer of basis.paraplu) {
          for (const nr of parapluReg.artikelen.keys()) {
            if (nr === nummer || nr.startsWith(`${nummer}.`)) {
              const sel = `${parapluPlanId}|${nr}`;
              const passthrough = passthroughUitkomst(sel, nr, aannames);
              const u = passthrough
                ? { uitkomst: passthrough, ontbreekt: passthrough === "onthouding" ? ["aan_artikel_voldaan"] : [] }
                : await executeOutput(sel, nr, params, datum);
              if (u) stappen.push({ selector: sel, label: `Parapluplan 2022, artikel ${nr}`, groep: "aanvullend", uitkomst: u.uitkomst, ontbreekt: u.ontbreekt });
            }
          }
        }
      }
      const art = feiten?.bestemmingArtikel;
      if (art) {
        for (const sub of [".1", ".2"]) {
          const sel = `${stapel.basisplan}|${art}${sub}`;
          if (!demoArt[sel]) continue;
          const u = await executeOutput(sel, art + sub, params, datum);
          if (u) {
            stappen.push({
              selector: sel,
              label: `${demoArt[sel].rt ?? "basisplan"}, artikel ${art}${sub}`,
              groep: sub === ".1" ? "gebruiksregels" : "bouwregels",
              uitkomst: u.uitkomst,
              ontbreekt: u.ontbreekt,
            });
          }
        }
      }
    }

    // 22.29 eindoordeel
    const aggregeer = (groep: RegelStap["groep"]): true | false | undefined => {
      let onbekend = false;
      for (const s of stappen) {
        if (s.groep !== groep) continue;
        if (s.uitkomst === "niet toegestaan") return false;
        if (s.uitkomst === null || s.uitkomst === "onthouding") onbekend = true;
      }
      return stappen.length === 0 ? undefined : onbekend ? undefined : true;
    };
    const p29: Record<string, unknown> = {};
    const bouw = aggregeer("bouwregels");
    const gebruik = aggregeer("gebruiksregels");
    const aanvullend = aggregeer("aanvullend");
    if (bouw !== undefined) p29.bouwregels_ter_plaatse_voldaan = bouw;
    if (gebruik !== undefined) p29.gebruiksregels_ter_plaatse_voldaan = gebruik;
    if (aanvullend !== undefined) p29.aanvullende_regels_ter_plaatse_voldaan = aanvullend;
    if (aannames.welstand === "gunstig") p29.niet_in_strijd_met_redelijke_eisen_van_welstand = true;
    if (aannames.welstand === "ongunstig") p29.niet_in_strijd_met_redelijke_eisen_van_welstand = false;
    if (aannames.bodem === "gunstig") p29.bodem_staat_niet_in_de_weg = true;
    if (aannames.bodem === "ongunstig") p29.bodem_staat_niet_in_de_weg = false;
    const u29 = await executeOutput(OMGEVINGSPLAN, "22.29", p29, datum);
    if (stapel?.tam) {
      // vastgesteld TAM: het oordeel komt uit het nieuwe deel; hier nog niet volledig naargerekend → passthrough-oordeel
      uitkomsten[vak.index] = "onthouding";
    } else if (u29?.uitkomst) {
      uitkomsten[vak.index] = u29.uitkomst;
    } else if (stappen.length === 0) {
      uitkomsten[vak.index] = "geen regels over bouwen";
    } else {
      uitkomsten[vak.index] = "onthouding";
    }

    klaar++;
    if (klaar % 25 === 0) {
      voortgang?.(klaar, vakken.length);
      await new Promise((r) => setTimeout(r, 0));
    }
  }
  voortgang?.(vakken.length, vakken.length);
  return uitkomsten;
}

/** Sweep: uitkomst per aantal lagen 1..15 (andere overheden zijn laagonafhankelijk en worden een keer gerekend). */
export async function sweepLagen(
  rd: [number, number],
  bouwplan: Bouwplan,
  aannames: Aannames,
  voortgang?: (klaar: number) => void,
): Promise<{ lagen: number[]; rijen: { label: string; uitkomsten: (string | null)[] }[]; eindoordeel: (string | null)[] } | null> {
  const lagen = Array.from({ length: 15 }, (_, i) => i + 1);
  const rijenMap = new Map<string, (string | null)[]>();
  const eindoordeel: (string | null)[] = [];
  for (const n of lagen) {
    const res = await toetsOpPunt(rd, { ...bouwplan, lagen: n }, aannames);
    if (!res) return null;
    for (const stap of res.tijdelijk.stappen) {
      const key = stap.label;
      if (!rijenMap.has(key)) rijenMap.set(key, new Array(lagen.length).fill(null));
      rijenMap.get(key)![n - 1] = stap.uitkomst;
    }
    eindoordeel.push(res.tijdelijk.uitkomst);
    voortgang?.(n);
    await new Promise((r) => setTimeout(r, 0));
  }
  return { lagen, rijen: [...rijenMap.entries()].map(([label, uitkomsten]) => ({ label, uitkomsten })), eindoordeel };
}
