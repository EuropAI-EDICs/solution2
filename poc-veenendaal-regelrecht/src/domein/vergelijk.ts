/**
 * Scenario's en kerncijfers: vergelijking eerste spoor (Vóór DSO) en
 * DSO-spoor, uit de vooraf gerekende demo.json.
 */
import { bron, type Scenario } from "../bron/bron.ts";

export interface ScenarioRij extends Scenario {
  oudGoed: boolean | null;
  dsoGoed: boolean | null;
}

function metOordeel(lijst: Scenario[]): ScenarioRij[] {
  return lijst.map((s) => ({
    ...s,
    oudGoed: s.oud?.uitkomst_klopt ?? null,
    dsoGoed: s.dso ? (s.dso as unknown as { uitkomst_klopt?: boolean | null }).uitkomst_klopt ?? null : null,
  }));
}

export function scenarioRijen(): { woontoren: ScenarioRij[]; besluiten: ScenarioRij[] } {
  const demo = bron.demo();
  return { woontoren: metOordeel(demo.scenarios), besluiten: metOordeel(demo.besluiten) };
}

export interface Kerncijfers {
  vakkenZelfde: { goed: number; totaal: number };
  woontoren: { oud: number; dso: number; totaal: number };
  besluiten: { oud: number; dso: number; totaal: number };
  gemeenteArtikelen: { oud: number; dso: number; verwacht: number };
  andereOverheden: { oud: number; dso: number; verwacht: number };
  overgang: { label: string; aantal: number }[];
  uitgesloten: { id: string; reden: string }[];
}

const NORMALISEER = (v: string | null | undefined): string =>
  v === "niet" ? "niet toegestaan" : v ?? "";

/** Kerncijfers uit demo.json (zelfde opzet als het origineel). */
export function kerncijfers(): Kerncijfers {
  const { cellen, scenarios, besluiten, uitgesloten } = bron.demo();

  let goed = 0, totaal = 0;
  const overgang = new Map<string, number>();
  for (const cel of cellen) {
    const oud = cel.oud?.tijdelijk?.uitkomst ?? null;
    const dso = cel.dso?.totaal ?? null;
    if (cel.extra) continue;
    if (dso === null && oud === null) continue;
    totaal++;
    if (NORMALISEER(oud) === NORMALISEER(dso) && oud !== null) goed++;
    const label = `${titel(NORMALISEER(oud))} → ${titel(NORMALISEER(dso))}`;
    overgang.set(label, (overgang.get(label) ?? 0) + 1);
  }

  const tel = (lijst: ScenarioRij[]) => ({
    oud: lijst.filter((s) => s.oudGoed === true).length,
    dso: lijst.filter((s) => s.dsoGoed === true).length,
    totaal: lijst.length,
  });

  let gOud = 0, gDso = 0, gVerwacht = 0, aOud = 0, aDso = 0, aVerwacht = 0;
  for (const s of [...scenarios, ...besluiten]) {
    if (s.oud?.artikelen) {
      gVerwacht += s.oud.artikelen.verwacht ?? 0;
      gOud += s.oud.artikelen.gerekend ?? 0;
      gDso += s.dso?.artikelen?.gerekend ?? 0;
    }
    if (s.oud?.andere) {
      aVerwacht += s.oud.andere.verwacht ?? 0;
      aOud += s.oud.andere.gevonden ?? 0;
      aDso += s.dso?.andere?.gevonden ?? 0;
    }
  }

  return {
    vakkenZelfde: { goed, totaal },
    woontoren: tel(scenarioRijen().woontoren),
    besluiten: tel(scenarioRijen().besluiten),
    gemeenteArtikelen: { oud: gOud, dso: gDso, verwacht: gVerwacht },
    andereOverheden: { oud: aOud, dso: aDso, verwacht: aVerwacht },
    overgang: [...overgang.entries()].map(([label, aantal]) => ({ label, aantal })).sort((a, b) => b.aantal - a.aantal),
    uitgesloten: Object.entries(uitgesloten).map(([id, reden]) => ({ id, reden: String(reden) })),
  };
}

function titel(v: string): string {
  if (!v) return "Rekent hier niet";
  if (v === "onthouding") return "Onthouding";
  return v.charAt(0).toUpperCase() + v.slice(1);
}
