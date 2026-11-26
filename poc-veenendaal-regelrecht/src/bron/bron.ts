/**
 * Data-laag: client voor de bron-bundle (/bron/spoorzone).
 *
 * De bundle is één JSON: { naam, versie, bestanden: { pad: inhoud } }.
 * Bestanden eindigend op `.yaml` zijn YAML-tekst (waaronder de kaartgeo's,
 * die als ruwe GeoJSON-tekst zijn opgenomen), de rest is JSON.
 */
import yaml from "js-yaml";
import { reactive } from "vue";

export interface BronBestanden { [pad: string]: string }

export interface Bron {
  naam: string;
  versie: string;
  bestanden: BronBestanden;
}

export interface PlanRecord {
  id: string;
  naam: string;
  typePlan: string;
  planstatus: "onherroepelijk" | "vastgesteld" | "ontwerp" | string;
  datum: string;
  rol: "basisplan" | "wijzigingsplan" | "uitwerkingsplan" | "facet" | "paraplu" | "tam" | "tam-ontwerp";
  paraplu: string[];
  grond: string;
  alleen_plangrens?: boolean;
  ha_in_zoekgebied?: number;
  bestand?: string;
  regels?: string;
  viewer?: string;
  plankaart?: string | null;
  uitzondering_vlak?: unknown;
}

export interface PlannenJson {
  bron: string;
  regel: { stap: number; tekst: string; grond: string }[];
  paraplu: {
    plan: string;
    vastgesteld: string;
    artikelen: Record<string, { onderwerp: string; tabel: string }>;
    archeologie: { tekst: string; open_na_vaststelling?: string };
  };
  ontbrekend: unknown[];
  plannen: PlanRecord[];
}

export interface Testpunt {
  naam: string;
  soort: "testpunt" | "voorbeeld";
  toets?: boolean;
  rd: [number, number];
  waarom: string;
}

export interface ArtikelInfo {
  o: string;         // overheid: gemeente | provincie | waterschap | rijk
  r: string;         // regeling-id (bv. NL.IMRO.0345.Woongeb2018-vg01)
  rt: string;        // regeling-titel (kort)
  a: string;         // artikelnummer
  t: string;         // titel
  at?: string;
  rol: "route" | "toets" | "onbepaald" | "algemeen" | string;
  b?: unknown;
  g?: string;        // grond
  kw?: unknown;
  act?: unknown;
  v?: string;
}

export interface Stap {
  regeling?: string;
  artikel?: string;
  uitkomst?: string;
  reden?: string | null;
  [veld: string]: unknown;
}

export interface CelDso {
  geldend: string | null;
  beoogd: string | null;
  totaal: string | null;
  tijdelijk: { status: string; uitkomst: string | null; reden: string | null; deel: { bouwregels: string | null; gebruiksregels: string | null; aanvullend: string | null } | null };
  nieuw: { status: string; uitkomst: string | null; reden: string | null; deel: unknown | null };
  andere?: Record<string, { uitkomst: string | null; aantal?: number; gerekend?: number }>;
  plichten?: { overheid: string; tekst: string; grond: string }[];
  plannen?: { id: string; naam: string; laag: string; status: string }[];
  artikelen?: Record<string, [string, unknown][]>;
  telling?: Record<string, number>;
}

export interface CelOud {
  geldend?: string;
  beoogd?: string | null;
  stapel?: { basisplan: string | null; tam: string | null; beoogd: string | null; aanvullend: string[] };
  tijdelijk?: { status: string; uitkomst: string | null; reden?: string | null; stappen?: Stap[]; [veld: string]: unknown };
  nieuw?: { status: string; uitkomst: string | null; reden?: string | null; stappen?: Stap[]; [veld: string]: unknown };
}

export interface Cel {
  rd: [number, number];
  extra: boolean;
  dso?: CelDso;
  open?: string[];
  oud?: CelOud;
}

export interface Scenario {
  naam: string;
  rd: [number, number];
  recht?: string;
  besluit?: string | null;
  status?: string;
  verwacht: { uitkomst: string };
  niet_te_plaatsen?: { oud?: string[]; dso?: string[] };
  oud?: ScenarioUitslag;
  dso?: ScenarioUitslagDso;
}

export interface ScenarioUitslag {
  kolom: string;
  status: string;
  uitkomst: string | null;
  gerekend?: string[];
  weigering?: unknown[];
  open?: string[];
  artikelen?: { verwacht: number; gerekend: number };
  andere?: { verwacht: number; gevonden: number };
  uitkomst_klopt?: boolean | null;
}

export interface ScenarioUitslagDso extends ScenarioUitslag {
  deel?: { bouwregels: string; gebruiksregels: string; aanvullend: string };
  totaal?: string;
  andereUitkomst?: Record<string, string>;
  plichten?: string[];
}

function isGeojsonTekst(pad: string, inhoud: string): boolean {
  if (!pad.endsWith(".geojson.yaml")) return false;
  const kop = inhoud.trim().slice(0, 1);
  return kop === "{" || kop === "[";
}

class BronClient {
  staat = reactive({
    geladen: false,
    bezig: false,
    fout: "" as string,
    versie: "",
    engineVersie: "",
  });

  private _bron: Bron | null = null;
  private _geoCache = new Map<string, GeoJSON.FeatureCollection>();

  async laad(): Promise<void> {
    if (this.staat.geladen || this.staat.bezig) return;
    this.staat.bezig = true;
    try {
      const resp = await fetch("./bron/spoorzone.json");
      if (!resp.ok) throw new Error(`bron ophalen mislukt: HTTP ${resp.status}`);
      this._bron = (await resp.json()) as Bron;
      this.staat.versie = this._bron.versie;
      this.staat.geladen = true;
    } catch (fout) {
      this.staat.fout = String(fout);
      throw fout;
    } finally {
      this.staat.bezig = false;
    }
  }

  private vereis(): Bron {
    if (!this._bron) throw new Error("bron nog niet geladen");
    return this._bron;
  }

  /** Ruwe bestandsinhoud op pad (de bundle zet .yaml achter elke sleutel). */
  bestand(pad: string): string {
    const b = this.vereis().bestanden;
    const kandidaten = [
      pad,
      `${pad}.yaml`,
      pad.startsWith("data/") ? pad : `data/${pad}`,
      (pad.startsWith("data/") ? pad : `data/${pad}`) + ".yaml",
    ];
    for (const k of kandidaten) {
      if (b[k] !== undefined) return b[k];
    }
    throw new Error(`bestand ontbreekt in bron: ${pad}`);
  }

  json<T>(pad: string): T {
    return JSON.parse(this.bestand(pad)) as T;
  }

  /** YAML-bestand (of geojson-in-yaml-jasje) geparseerd. */
  parsed<T = unknown>(pad: string): T {
    const pad2 = pad.startsWith("data/kaart/") || pad.startsWith("kaart/") ? pad : pad;
    const inhoud = this.bestand(pad2);
    if (isGeojsonTekst(pad2, inhoud)) return JSON.parse(inhoud) as T;
    return yaml.load(inhoud) as T;
  }

  plannen(): PlannenJson {
    return this.json<PlannenJson>("data/kaart/plannen.json");
  }

  testpunten(): Testpunt[] {
    return this.json<{ punten: Testpunt[] }>("data/testpunten.json").punten;
  }

  zoekgebied(): GeoJSON.FeatureCollection {
    return this.json<GeoJSON.FeatureCollection>("data/kaart/zoekgebied.geojson");
  }

  demo(): { cellen: Cel[]; artikelen: Record<string, ArtikelInfo>; scenarios: Scenario[]; besluiten: Scenario[]; zoekgebied: unknown; uitgesloten: Record<string, unknown> } {
    return this.json("demo.json");
  }

  /** GeoJSON van een plan (via bronbestandsnaam of plan-record). */
  planGeo(plan: PlanRecord): GeoJSON.FeatureCollection {
    const key = plan.bestand ? plan.bestand.replace(/^kaart\//, "data/kaart/") : `data/kaart/${plan.id}.geojson`;
    if (this._geoCache.has(key)) return this._geoCache.get(key)!;
    const g = this.json<GeoJSON.FeatureCollection>(key);
    this._geoCache.set(key, g);
    return g;
  }

  /** De lijst met gegenereerde DSO-regeling-YAML's (DSO-spoor). */
  regelsLijst(): string[] {
    return this.json<string[]>("regels/lijst.json");
  }

  regelsYaml(bestand: string): string {
    return this.bestand(`regels/${bestand}`);
  }

  lawsIndex(): { id: string; name: string; regulatory_layer: string; valid_from: string; path: string }[] {
    return this.json("laws/index.json");
  }

  lawsYaml(pad: string): string {
    return this.bestand(pad);
  }

  varianten(): { id: string; titel: string; toelichting: string; wetten: { id: string; path: string }[] }[] {
    return this.json("laws/varianten.json");
  }
}

export const bron = new BronClient();
