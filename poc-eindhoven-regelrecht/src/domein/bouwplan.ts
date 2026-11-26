/**
 * Bouwplan en aannames: de gedeelde staat van de toets.
 *
 * Doctrine: wat de kaart niet weet, is onbekend; onbekend geeft een
 * onthouding. De twee scenario-velden uit de geformaliseerde regels
 * (strijd_met_tijdelijk_deel, activiteit_valt_onder_verbod) zijn geen
 * feiten maar voorstelafhankelijk: bij "onbekend" rekent de toets alle
 * polariteiten door en toont ze als scenario — nooit als besluit.
 */
import { reactive } from "vue";

export interface Bouwplan {
  lagen: number;        // 1..12
  meterPerLaag: number;
  woningen: number;
  woningtype: "gestapeld" | "aaneen" | "twee-aaneen" | "vrijstaand";
}

export type ScenarioWaarde = "onbekend" | "ja" | "nee";

export interface Aannames {
  /** equivalentie-artikelen: is de conversie in strijd met het tijdelijk deel? */
  strijdMetTijdelijkDeel: ScenarioWaarde;
  /** verbod-artikelen: valt de activiteit onder het verbod? */
  activiteitOnderVerbod: ScenarioWaarde;
}

export function bouwhoogte(b: Bouwplan): number {
  return Math.round(b.lagen * b.meterPerLaag * 10) / 10;
}

export function samenvattingBouwplan(b: Bouwplan): string {
  const type = { gestapeld: "gestapeld", aaneen: "aaneengebouwd", "twee-aaneen": "twee-aaneengebouwd", vrijstaand: "vrijstaand" }[b.woningtype];
  return `${b.lagen} lagen van ${b.meterPerLaag.toLocaleString("nl-NL")} m is ${bouwhoogte(b).toLocaleString("nl-NL")} m hoog, ${type}, ${b.woningen} woningen`;
}

export const standaardBouwplan: Bouwplan = {
  lagen: 5,
  meterPerLaag: 3.2,
  woningen: 20,
  woningtype: "gestapeld",
};

export const standaardAannames: Aannames = {
  strijdMetTijdelijkDeel: "onbekend",
  activiteitOnderVerbod: "onbekend",
};

/** Gedeelde, reactieve app-staat. */
export const staat = reactive({
  geladen: false,
  laadtekst: "Bron laden…",
  engineVersie: "",
  regelingenGeladen: 0,
  bronVersie: "",

  weergave: "kaart" as "kaart" | "graaf",
  thema: "plan" as "plan" | "toets" | "uitkomst" | "omzetting" | "dso",
  tab: "punt" as "punt" | "toets" | "simuleren" | "testpunten" | "omzetting",

  selectie: null as { rd: [number, number]; naam?: string; waarom?: string } | null,

  bouwplan: { ...standaardBouwplan },
  aannames: { ...standaardAannames },

  toetsBezig: false,
  toetsResultaat: null as unknown,
  toetsWeergave: "stappen" as "stappen" | "trace",
  sweepBezig: false,
  sweepVoortgang: 0,
  sweepResultaat: null as unknown,

  paneelMin: false,

  simulatie: null as Record<string, string> | null,
  simulatieBezig: false,
  simulatieVoortgang: { klaar: 0, totaal: 0 },

  sheet: "" as "" | "over" | "uitleg" | "info" | "verificatie",
  infoTitel: "",
  infoSecties: [] as { kop: string; tekst: string; mat?: boolean }[],
});

export function openInfo(titel: string, secties: { kop: string; tekst: string; mat?: boolean }[]): void {
  staat.infoTitel = titel;
  staat.infoSecties = secties;
  staat.sheet = "info";
}

export function uitkomstKlasse(uitkomst: string | null | undefined): string {
  if (!uitkomst) return "onbekend";
  if (uitkomst === "toegestaan" || uitkomst === "geen belemmering") return "toegestaan";
  if (uitkomst === "niet toegestaan" || uitkomst === "niet" || uitkomst === "belemmerd") return "niet";
  if (uitkomst === "onthouding") return "onthouding";
  return "onbekend";
}

export function uitkomstLabel(uitkomst: string | null | undefined): string {
  if (!uitkomst) return "onbekend";
  return uitkomst;
}

/**
 * URL-state: rd, weergave, tab en thema blijven in de query staan, zodat een
 * herladen (of delen van de link) dezelfde weergave terugbrengt.
 */
export function leesUrlStaats(): void {
  const p = new URLSearchParams(location.search);
  const rd = p.get("rd");
  if (rd && /^\d+(\.\d+)?,\d+(\.\d+)?$/.test(rd)) {
    const [x, y] = rd.split(",").map(Number);
    staat.selectie = { rd: [x, y] };
  }
  const weergave = p.get("weergave");
  if (weergave === "kaart" || weergave === "graaf") staat.weergave = weergave;
  const tab = p.get("tab");
  if (tab && ["punt", "toets", "simuleren", "testpunten", "omzetting"].includes(tab)) staat.tab = tab as typeof staat.tab;
  const thema = p.get("thema");
  if (thema && ["plan", "toets", "uitkomst", "omzetting", "dso"].includes(thema)) staat.thema = thema as typeof staat.thema;
}

let _urlTimer: ReturnType<typeof setTimeout> | null = null;
export function schrijfUrlStaats(): void {
  if (_urlTimer) clearTimeout(_urlTimer);
  _urlTimer = setTimeout(() => {
    const p = new URLSearchParams();
    if (staat.selectie) p.set("rd", `${staat.selectie.rd[0]},${staat.selectie.rd[1]}`);
    if (staat.weergave !== "kaart") p.set("weergave", staat.weergave);
    if (staat.tab !== "punt") p.set("tab", staat.tab);
    if (staat.thema !== "plan") p.set("thema", staat.thema);
    const q = p.toString();
    history.replaceState(null, "", q ? `?${q}` : location.pathname);
  }, 250);
}
