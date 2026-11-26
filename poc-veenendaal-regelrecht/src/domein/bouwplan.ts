/**
 * Bouwplan en aannames: de gedeelde staat van de toets.
 *
 * Doctrine: wat de kaart niet weet, is onbekend; onbekend geeft een
 * onthouding. De gebruiker kan aannames zetten (gunstig/onbekend/ongunstig),
 * maar de engine verzint niets.
 */
import { reactive } from "vue";

export interface Bouwplan {
  lagen: number;        // 1..15
  meterPerLaag: number;
  woningen: number;
  woningtype: "gestapeld" | "aaneen" | "twee-aaneen" | "vrijstaand";
  soortGebouw: "overig" | "stadswoning" | "parkeerhub";
  voegtWoningenToe: boolean;
}

export type AannameWaarde = "gunstig" | "onbekend" | "ongunstig";

export interface Aannames {
  welstand: AannameWaarde;
  bodem: AannameWaarde;
  overigeGegevens: AannameWaarde;   // TOETS-artikelen (aan_artikel_voldaan), incl. andere overheden
  parkeren: AannameWaarde;          // paraplu art. 11
  funderingsdiepteM: number | null; // provincie: verbod vanaf 30 m
}

export function bouwhoogte(b: Bouwplan): number {
  return Math.round(b.lagen * b.meterPerLaag * 10) / 10;
}

export function samenvattingBouwplan(b: Bouwplan): string {
  const type = { gestapeld: "gestapeld", aaneen: "aaneengebouwd", "twee-aaneen": "twee-aaneengebouwd", vrijstaand: "vrijstaand" }[b.woningtype];
  return `${b.lagen} lagen van ${b.meterPerLaag.toLocaleString("nl-NL")} m is ${bouwhoogte(b).toLocaleString("nl-NL")} m, ${type}, ${b.woningen} woningen`;
}

export const standaardBouwplan: Bouwplan = {
  lagen: 5,
  meterPerLaag: 3.2,
  woningen: 20,
  woningtype: "gestapeld",
  soortGebouw: "overig",
  voegtWoningenToe: true,
};

export const standaardAannames: Aannames = {
  welstand: "onbekend",
  bodem: "onbekend",
  overigeGegevens: "onbekend",
  parkeren: "onbekend",
  funderingsdiepteM: null,
};

/** Gedeelde, reactieve app-staat. */
export const staat = reactive({
  geladen: false,
  laadtekst: "Bron laden…",
  engineVersie: "",
  regelingenGeladen: 0,
  bronVersie: "",

  weergave: "kaart" as "kaart" | "graaf",
  thema: "hoogte" as "plan" | "hoogte" | "functie" | "toets" | "uitkomst" | "dso",
  dsoThema: "met" as "voor" | "met" | "alle" | "verschil",
  tab: "punt" as "punt" | "toets" | "simuleren" | "testpunten" | "dso",
  dsoDeel: "punt" as "punt" | "simuleren" | "scenarios" | "kerncijfers",

  selectie: null as { rd: [number, number]; naam?: string; waarom?: string } | null,

  bouwplan: { ...standaardBouwplan },
  aannames: { ...standaardAannames },

  toetsBezig: false,
  toetsResultaat: null as unknown,
  toetsWeergave: "stappen" as "stappen" | "trace",
  sweepBezig: false,
  sweepVoortgang: 0,
  sweepResultaat: null as unknown,
  dsoLiveBezig: false,
  dsoLiveResultaat: null as unknown,

  paneelMin: false,

  simulatie: null as Record<number, string> | null,
  simulatieBezig: false,
  simulatieVoortgang: { klaar: 0, totaal: 0 },

  vakFeitenVoortgang: { klaar: 0, totaal: 0 },

  sheet: "" as "" | "over" | "uitleg" | "info",
  infoTitel: "",
  infoSecties: [] as { kop: string; tekst: string; mat?: boolean }[],
  presentatie: false,
});

export function openInfo(titel: string, secties: { kop: string; tekst: string; mat?: boolean }[]): void {
  staat.infoTitel = titel;
  staat.infoSecties = secties;
  staat.sheet = "info";
}

export function uitkomstKlasse(uitkomst: string | null | undefined): string {
  if (!uitkomst) return "onbekend";
  if (uitkomst === "toegestaan") return "toegestaan";
  if (uitkomst === "niet toegestaan" || uitkomst === "niet") return "niet";
  if (uitkomst === "onthouding") return "onthouding";
  return "onbekend";
}

export function uitkomstLabel(uitkomst: string | null | undefined): string {
  if (!uitkomst) return "onbekend";
  if (uitkomst === "niet") return "niet toegestaan";
  return uitkomst;
}

/**
 * URL-state zoals het origineel: rd, weergave, tab, thema en deel blijven
 * in de query staan, zodat een herladen (of delen van de link) dezelfde
 * weergave terugbrengt.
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
  if (tab && ["punt", "toets", "simuleren", "testpunten", "dso"].includes(tab)) staat.tab = tab as typeof staat.tab;
  const thema = p.get("thema");
  if (thema && ["plan", "hoogte", "functie", "toets", "uitkomst", "dso"].includes(thema)) staat.thema = thema as typeof staat.thema;
  const deel = p.get("deel");
  if (deel && ["punt", "simuleren", "scenarios", "kerncijfers"].includes(deel)) staat.dsoDeel = deel as typeof staat.dsoDeel;
}

let _urlTimer: ReturnType<typeof setTimeout> | null = null;
export function schrijfUrlStaats(): void {
  if (_urlTimer) clearTimeout(_urlTimer);
  _urlTimer = setTimeout(() => {
    const p = new URLSearchParams();
    if (staat.selectie) p.set("rd", `${staat.selectie.rd[0]},${staat.selectie.rd[1]}`);
    if (staat.weergave !== "kaart") p.set("weergave", staat.weergave);
    if (staat.tab !== "punt") p.set("tab", staat.tab);
    if (staat.thema !== "hoogte") p.set("thema", staat.thema);
    if (staat.dsoDeel !== "punt") p.set("deel", staat.dsoDeel);
    const q = p.toString();
    history.replaceState(null, "", q ? `?${q}` : location.pathname);
  }, 250);
}
