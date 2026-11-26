/**
 * Data-laag: client voor de bron-bundle (/bron/eindhoven.json).
 *
 * De bundle is één JSON: { naam, versie, bestanden: { pad: inhoud } }.
 * Bestanden eindigend op `.yaml` zijn YAML-tekst (de hoofdstuk-regelingen),
 * de rest is JSON. Alles is offline gevent: gegenereerd door
 * tools/bouw_bron.py met sha256-provenance in data/manifest.json.
 */
import { reactive } from "vue";

export interface BronBestanden { [pad: string]: string }

export interface Bron {
  naam: string;
  versie: string;
  gegenereerdDoor?: string;
  bestanden: BronBestanden;
}

export interface RegelingIndex {
  bestand: string | null;
  id: string;
  hoofdstuk: string;
  artikelen: number;
  formalized: number;
  bytes: number;
  laadbaar: boolean;
  reden?: string;
}

export interface GeoJson {
  toleranceM: number;
  puntenVoor: number;
  puntenNa: number;
  ambtsgebiedRef: string;
  tijdelijkDeelRef: string;
  groepen: Record<string, string>;            // id → noemer
  gebiedsaanwijzingen: Record<string, { naam: string; refs: string[] }>;
  verificatie: {
    punt: [number, number];
    dsoSelectie: number;
    gmlTotaal: number;
    pipOvereenstemming: string;
    hitToetsArtikelen: number;
    hitAfwijkingen: string[];
    perLocatie: { identificatie: string; pip: boolean; dso: boolean; klopt: boolean }[];
  };
  geometrie: Record<string, number[][][][]>;  // id → multipolygon (RD)
}

export interface ZoneInfo {
  refs: string[];
  ambtsbreed: boolean;
  zoneRefs: string[];
}

export interface Zonekaart {
  bron: string;
  idealisatie: Record<string, number>;
  ambtsgebiedRef: string;
  tijdelijkDeelRef: string;
  artikelen: Record<string, ZoneInfo>;
}

export interface ArtikelProfiel {
  artikel: string;
  hoofdstuk: string | null;
  leden: string[];
  activiteitGroepen: string[];
  rrStatus: string | null;
}

export interface Profielen {
  bron: string;
  artikelen: ArtikelProfiel[];
}

export interface Suggestie {
  doelRegelId: string;
  band: string;
  score: number;
  kennisbankHitId: string | null;
}

export interface OmzetRij {
  id: string;
  bronRegelId: string;
  status: string;
  needsHumanReden: string | null;
  toelichting: string;
  suggesties: Suggestie[];
  methodTrace: string[];
}

export interface BronRegel {
  id: string;
  locator: { hoofdstukNr?: number; artikel?: string; pad?: string; titel?: string };
  tekst: string;
  url?: string;
  statusInBron?: string;
  thema?: string;
}

export interface DoelRegel {
  locator: { hoofdstukNr?: number; hoofdstukTitel?: string; artikel?: string; pad?: string };
  tekst: string;
  url?: string;
}

export interface KennisbankRelatie {
  id: string;
  bronLabel: string | null;
  doelRegelId: string | null;
  relatie: string | null;
  quote: string;
  origin: string | null;
}

export interface Omzetting {
  run: string;
  kerncijfers: {
    bronregels: number;
    doelregels: number;
    kennisbankRelaties: number;
    omzettabelRijen: number;
    status: Record<string, number>;
    verdict: string | null;
  };
  rijen: OmzetRij[];
  bronregels: BronRegel[];
  doelregels: Record<string, DoelRegel>;
  kennisbank: KennisbankRelatie[];
}

export interface Testpunt {
  naam: string;
  rd: [number, number];
  waarom: string;
  zones: string[];
  tijdelijkDeel: boolean;
}

export interface Zoekgebied {
  naam: string;
  centreertOp: string;
  bbox: [number, number, number, number];
  vakGrootteM: number;
  aantalVakken: number;
}

export interface Springdoel {
  naam: string;
  soort: string;
  rd: [number, number];
  oppervlakM2: number;
  tijdelijkDeel: boolean;
}

export interface VerwachtArtikel {
  status: string;
  reden?: string | null;
  runs: { input: Record<string, boolean> | null; output: unknown }[];
}

export interface ToetsVerwachting {
  locatie: string;
  tellingen: Record<string, number>;
  artikelen: Record<string, VerwachtArtikel>;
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
  private _jsonCache = new Map<string, unknown>();

  async laad(): Promise<void> {
    if (this.staat.geladen || this.staat.bezig) return;
    this.staat.bezig = true;
    try {
      const resp = await fetch("./bron/eindhoven.json");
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

  yaml(bestand: string): string {
    const b = this.vereis().bestanden;
    if (b[bestand] === undefined) throw new Error(`bestand ontbreekt in bron: ${bestand}`);
    return b[bestand];
  }

  json<T>(pad: string): T {
    if (this._jsonCache.has(pad)) return this._jsonCache.get(pad) as T;
    const waarde = JSON.parse(this.yaml(pad)) as T;
    this._jsonCache.set(pad, waarde);
    return waarde;
  }

  regelingen(): RegelingIndex[] {
    return this.json<RegelingIndex[]>("regelingen.json");
  }

  geo(): GeoJson {
    return this.json<GeoJson>("geo.json");
  }

  zonekaart(): Zonekaart {
    return this.json<Zonekaart>("zonekaart.json");
  }

  profielen(): Profielen {
    return this.json<Profielen>("profielen.json");
  }

  omzetting(): Omzetting {
    return this.json<Omzetting>("omzetting.json");
  }

  testpunten(): Testpunt[] {
    return this.json<{ punten: Testpunt[] }>("testpunten.json").punten;
  }

  zoekgebied(): Zoekgebied {
    return this.json<Zoekgebied>("zoekgebied.json");
  }

  springdoelen(): Springdoel[] {
    return this.json<{ doelen: Springdoel[] }>("springdoelen.json").doelen;
  }

  verwachting(): ToetsVerwachting {
    return this.json<ToetsVerwachting>("toets-verwachting.json");
  }

  /** Vriendelijke naam van een locatie (groep-noemer, GA-naam of ambtsgebied). */
  locatienaam(): Record<string, string> {
    if (this._jsonCache.has("__locatienamen")) return this._jsonCache.get("__locatienamen") as Record<string, string>;
    const geo = this.geo();
    const map: Record<string, string> = {
      [geo.ambtsgebiedRef]: "gemeente Eindhoven (ambtsgebied)",
    };
    for (const [id, noemer] of Object.entries(geo.groepen)) map[id] = noemer;
    for (const [id, ga] of Object.entries(geo.gebiedsaanwijzingen)) map[id] = ga.naam;
    this._jsonCache.set("__locatienamen", map);
    return map;
  }
}

export const bron = new BronClient();
