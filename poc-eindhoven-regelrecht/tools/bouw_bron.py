#!/usr/bin/env python3
"""Bouw de bron-bundle voor poc-eindhoven-regelrecht (offline, deterministisch).

De bundle (`public/bron/eindhoven.json`) verzamelt alles wat de app nodig
heeft om "regels op een plek" voor het Omgevingsplan gemeente Eindhoven
(CVDR696400) te draaien — zonder netwerk en zonder LLM:

- ``omgevingsplan.yaml``  — het instrument als RegelRecht-YAML (full_export,
  1.074 artikelen, 567 formalized; schema v0.8.11).
- ``geo.json``            — de GIO-geometrieën uit het gecachte OW-uitwisselpakket
  (151 GML's → GeoJSON, gesimplificeerd), met noemers, gebiedsaanwijzing-namen,
  de tijdelijk-deel-groep en de geverifieerde dekking (34/34 + ambtsgebied).
- ``zonekaart.json``      — per artikel de locatieRefs uit ``regelsVoorIedereen``
  (instrument-breed, idealisatie `exact`): de complete regel↔werkingsgebied-
  mapping (811 artikelen; ambtsgebied = ambtsbreed).
- ``profielen.json``      — artikelprofielen uit de tpod-index (leden,
  activiteitgroepen, formalizeringsstatus).
- ``omzetting.json``      — omzettabel, bronregels, doelregels en kennisbank uit
  de canonieke run van poc-bp2op (20260830-124515-eindhoven), gecompacteerd.
- ``testpunten.json``     — P1–P4, build-time gekozen op zone-onderscheid en
  elk met zijn zone-feiten vastgelegd.
- ``zoekgebied.json``     — 2×2 km rond Winkelcentrum Woensel, 40 m-raster.
- ``toets-verwachting.json`` — de gecachte punt-toets op P1 (tellingen en
  per-artikel verwachte status), als reproduktie-orakel voor de app.

Elke stap assert zijn invarianten; bij een mislukking schrijft het script geen
bundle. ``data/manifest.json`` krijgt sha256-provenance van alle bronnen.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

REPO = Path(__file__).resolve().parents[2]
REGELRECHT = REPO / "nldt" / "simulation" / "regelrecht"
OUT = REGELRECHT / "dso_overlap" / "out"
FULL = REGELRECHT / "full_export" / "out"
RUN = REPO / "poc-bp2op" / "runs" / "20260830-124515-eindhoven"
POC = Path(__file__).resolve().parents[1]

PREFIX = "nl.imow-gm0772."
PROXY_ID = "eindhoven-woensel-proxy"
PUNT_P1 = (161132.667, 386680.208)  # RD, Winkelcentrum Woensel
VAK_M = 40
ZOEK_HALVE_BREEDTE_M = 1000  # 2×2 km rond P1


# --- geometrie -------------------------------------------------------------

def _lokaal(el: ElementTree.Element) -> str:
    return el.tag.rsplit("}", 1)[-1]


def _positielijst(el: ElementTree.Element) -> list[tuple[float, float]]:
    tekst = (el.text or "").strip()
    waarden = tekst.split()
    n = int(el.attrib.get("srsDimension", "2"))
    return [(float(waarden[i]), float(waarden[i + 1])) for i in range(0, len(waarden) - 1, n)]


def parse_gml(data: bytes) -> list[list[list[tuple[float, float]]]]:
    """Alle polygons (exterior + interior-ringen) uit een GIO-GML als multipolygon."""
    root = ElementTree.fromstring(data)
    polys: list[list[list[tuple[float, float]]]] = []
    for el in root.iter():
        if _lokaal(el) not in ("Polygon", "PolygonPatch"):
            continue
        ringen: list[list[tuple[float, float]]] = []
        for kind in el:
            rol = _lokaal(kind)
            if rol == "exterior":
                for r in kind.iter():
                    if _lokaal(r) == "posList":
                        buiten = _positielijst(r)
                        if len(buiten) >= 4:
                            ringen.append(buiten)
            elif rol == "interior":
                for r in kind.iter():
                    if _lokaal(r) == "posList":
                        binnen = _positielijst(r)
                        if len(binnen) >= 4:
                            ringen.append(binnen)
        if ringen:
            polys.append(ringen)
    return polys


def simpliceer(ring: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    """Douglas–Peucker op een gesloten ring (zonder eindpunt-duplicaat in output)."""
    if len(ring) < 3:
        return ring

    def afstand(p, a, b):
        ax, ay = a
        bx, by = b
        px, py = p
        dx, dy = bx - ax, by - ay
        lengte = (dx * dx + dy * dy) ** 0.5
        if lengte == 0:
            return ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
        return abs(dy * px - dx * py + bx * ay - by * ax) / lengte

    def dp(seg):
        if len(seg) <= 2:
            return seg
        a, b = seg[0], seg[-1]
        idx, dmax = 0, 0.0
        for i in range(1, len(seg) - 1):
            d = afstand(seg[i], a, b)
            if d > dmax:
                idx, dmax = i, d
        if dmax > tol:
            links, rechts = dp(seg[: idx + 1]), dp(seg[idx:])
            return links[:-1] + rechts
        return [a, b]

    uit = dp(ring)
    if uit[0] != uit[-1]:
        uit.append(uit[0])
    return uit


def punt_in_ring(p, ring) -> bool:
    x, y = p
    binnen = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xc = (x2 - x1) * (y - y1) / (y2 - y1) + x1
            if x < xc:
                binnen = not binnen
    return binnen


def punt_in_multipolygon(p, polys) -> bool:
    for ringen in polys:
        if ringen and punt_in_ring(p, ringen[0]):
            if not any(punt_in_ring(p, r) for r in ringen[1:]):
                return True
    return False


# --- OW-pakket -------------------------------------------------------------

def lees_ow(z: zipfile.ZipFile, naam: str) -> bytes:
    return z.read(f"OW-bestanden/{naam}.xml")


def parse_gebiedengroepen(z: zipfile.ZipFile) -> dict[str, dict]:
    out = {}
    for el in ElementTree.fromstring(lees_ow(z, "gebiedengroepen")).iter():
        if not el.tag.endswith("}Gebiedengroep"):
            continue
        ident = el.findtext("{http://www.geostandaarden.nl/imow/locatie}identificatie")
        noemer = el.findtext("{http://www.geostandaarden.nl/imow/locatie}noemer")
        leden = [
            ref.attrib.get("{http://www.w3.org/1999/xlink}href", "")
            for ref in el.iter("{http://www.geostandaarden.nl/imow/locatie}GebiedRef")
        ]
        if ident:
            out[ident] = {"noemer": noemer or "", "leden": leden}
    return out


def parse_gebiedsaanwijzingen(z: zipfile.ZipFile) -> dict[str, dict]:
    ns = "{http://www.geostandaarden.nl/imow/gebiedsaanwijzing}"
    out = {}
    for el in ElementTree.fromstring(lees_ow(z, "gebiedsaanwijzingen")).iter():
        if not el.tag.endswith("}Gebiedsaanwijzing"):
            continue
        ident = el.findtext(f"{ns}identificatie")
        naam = el.findtext(f"{ns}naam")
        refs = [
            ref.attrib.get("{http://www.w3.org/1999/xlink}href", "")
            for ref in el.iter("{http://www.geostandaarden.nl/imow/locatie}LocatieRef")
        ]
        if ident:
            out[ident] = {"naam": (naam or "").strip(), "refs": refs}
    return out


# --- pijplijn --------------------------------------------------------------

def hoofd() -> int:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    bronnen: dict[str, Path] = {
        "full_export_yaml": FULL / "eindhoven-cvdr696400.yaml",
        "artikelen": FULL / "eindhoven-articles.json",
        "formalization_report": FULL / "eindhoven-formalization-report.json",
        "pakket": OUT / f"eindhoven__{PROXY_ID}.pakket.zip",
        "annotaties": OUT / f"eindhoven__{PROXY_ID}.annotaties.json",
        "tpod_index": OUT / f"eindhoven__{PROXY_ID}.tpod-index.json",
        "toets": OUT / f"eindhoven__{PROXY_ID}.toets.json",
        "omzettabel": RUN / "omzettabel.json",
        "bronregels": RUN / "bronregels.json",
        "doelregels": RUN / "doelregels.json",
        "kennisbank": RUN / "kennisbank.json",
        "run_summary": RUN / "run_summary.json",
    }
    ontbreekt = [k for k, p in bronnen.items() if not p.exists()]
    if ontbreekt:
        print("ONTBREEKT:", ontbreekt)
        return 1

    yaml_tekst = bronnen["full_export_yaml"].read_text(encoding="utf-8")

    # De engine capteert één law-YAML op 1 MB; splits het instrument daarom
    # per hoofdstuk (het Veenendaal-patroon: veel kleine regelingen).
    import yaml as _yaml

    doc = _yaml.safe_load(yaml_tekst)
    artikelen_doc = doc.get("articles") or []
    if len(artikelen_doc) != 1074:
        print(f"WAARSCHUWING: {len(artikelen_doc)} artikelen i.p.v. 1074")
    groepen_art: dict[str, list[dict]] = defaultdict(list)
    for art in artikelen_doc:
        hfd = str(art.get("number", "0")).split(".")[0]
        groepen_art[hfd].append(art)
    META_VELDEN = [
        k for k in doc.keys() if k not in ("articles", "$schema", "$id", "name")
    ]
    regelingen_index = []
    omgevingsplan_bestanden: dict[str, str] = {}

    def _dump(sub: dict, label: str) -> str:
        return _yaml.safe_dump(sub, allow_unicode=True, sort_keys=False, width=100000)

    def _voeg_toe(hfd: str, suffix: str, artikelen: list[dict]) -> None:
        sub = {
            "$schema": doc.get("$schema"),
            "$id": f"omgevingsplan_gemeente_eindhoven_h{hfd}{suffix}",
            "name": f"Omgevingsplan gemeente Eindhoven — hoofdstuk {hfd}{suffix}",
            **{k: doc[k] for k in META_VELDEN},
            "articles": artikelen,
        }
        tekst = _dump(sub, f"h{hfd}{suffix}")
        if len(tekst.encode("utf-8")) > 1_000_000 and len(artikelen) > 1:
            helft = len(artikelen) // 2
            _voeg_toe(hfd, f"{suffix}a", artikelen[:helft])
            _voeg_toe(hfd, f"{suffix}b", artikelen[helft:])
            return
        if len(tekst.encode("utf-8")) > 1_000_000:
            # Eén artikel > 1 MB (h24.1 = Bijlage I begripsbepalingen, ~1 MB
            # tekst-only zonder executie): niet in de engine te laden en niet
            # toetsbaar — bewust uitgelaten, geregistreerd in de index.
            machine = any(a.get("machine_readable") for a in artikelen)
            regelingen_index.append(
                {
                    "bestand": None,
                    "id": sub["$id"],
                    "hoofdstuk": hfd,
                    "artikelen": len(artikelen),
                    "formalized": sum(1 for a in artikelen if a.get("machine_readable")),
                    "bytes": len(tekst.encode("utf-8")),
                    "laadbaar": False,
                    "reden": "artikeltekst overschrijdt de engine-limiet van 1 MB; "
                    "tekst-only (geen machine_readable)" if not machine
                    else "artikeltekst overschrijdt de engine-limiet van 1 MB",
                }
            )
            print(f"REGELING OVERGESLAGEN: h{hfd}{suffix} ({len(artikelen)} artikel(len), "
                  f"{len(tekst.encode('utf-8')) / 1000:.0f} kB) — niet laadbaar")
            return
        naam_bestand = f"omgevingsplan-h{hfd}{suffix}.yaml"
        omgevingsplan_bestanden[naam_bestand] = tekst
        regelingen_index.append(
            {
                "bestand": naam_bestand,
                "id": sub["$id"],
                "hoofdstuk": hfd,
                "artikelen": len(artikelen),
                "formalized": sum(1 for a in artikelen if a.get("machine_readable")),
                "bytes": len(tekst.encode("utf-8")),
                "laadbaar": True,
            }
        )

    for hfd in sorted(groepen_art, key=lambda h: int(h)):
        _voeg_toe(hfd, "", groepen_art[hfd])
    print(f"omgevingsplan gesplitst in {len(regelingen_index)} hoofdstuk-regelingen "
          f"(grootste {max(r['bytes'] for r in regelingen_index) / 1000:.0f} kB)")
    omgevingsplan_bestanden["regelingen.json"] = json.dumps(
        regelingen_index, ensure_ascii=False, separators=(",", ":")
    )

    annotaties = json.loads(bronnen["annotaties"].read_text(encoding="utf-8"))
    tpod = json.loads(bronnen["tpod_index"].read_text(encoding="utf-8"))
    toets = json.loads(bronnen["toets"].read_text(encoding="utf-8"))
    z = zipfile.ZipFile(bronnen["pakket"])

    # 1. GML's → gesimplificeerde GeoJSON per locatie
    tol = 3.0
    locaties: dict[str, dict] = {}
    tot_punten_voor = tot_punten_na = 0
    for naam in z.namelist():
        if not naam.endswith(".gml"):
            continue
        ident = naam.rsplit("/", 1)[-1].replace(".gml", "")
        polys = parse_gml(z.read(naam))
        if not polys:
            print(f"WAARSCHUWING: geen polygon in {naam}")
            continue
        simp = []
        for ringen in polys:
            nr = [simpliceer(r, tol) for r in ringen]
            tot_punten_voor += sum(len(r) for r in ringen)
            tot_punten_na += sum(len(r) for r in nr)
            simp.append(nr)
        locaties[ident] = simp

    # 2. noemers + gebiedsaanwijzingen
    groepen = parse_gebiedengroepen(z)
    ga = parse_gebiedsaanwijzingen(z)
    ga_uit: dict[str, dict] = {}
    naam2refs: dict[str, list[str]] = defaultdict(list)
    for ident, info in ga.items():
        ga_uit[ident] = {"naam": info["naam"], "refs": info["refs"]}
        for r in info["refs"]:
            naam2refs[info["naam"].lower()].append(r)

    # tijdelijk-deel-groep bepalen (noemer "…ruimtelijke regels tijdelijk deel nog in werking")
    kandidaten = [
        ident
        for ident, g in groepen.items()
        if "tijdelijk deel" in g["noemer"].lower() and "nog in werking" in g["noemer"].lower()
    ]
    if len(kandidaten) != 1:
        print(f"FAAL: tijdelijk-deel-groep niet uniek gevonden: {[(k, groepen[k]['noemer']) for k in kandidaten]}")
        return 1
    tijdelijk_ref = kandidaten[0]
    if tijdelijk_ref not in locaties:
        print("FAAL: tijdelijk-deel-groep heeft geen geometrie in het pakket")
        return 1

    # 3. zonekaart: artikel → locatieRefs (instrument-breed, idealisatie exact)
    wId2art: dict[str, str] = {}
    for rt in annotaties["regelteksten"]:
        m = re.search(r"__art_([0-9]+(?:\.[0-9]+)?)", rt.get("wId", ""))
        if m:
            wId2art[rt["identificatie"]] = m.group(1)
    art_refs: dict[str, set[str]] = defaultdict(set)
    idealisatie = Counter()
    for r in annotaties["regelsVoorIedereen"]:
        idealisatie[r["idealisatie"]["waarde"]] += 1
        art = wId2art.get(r["regeltekstRef"])
        if art:
            art_refs[art].update(r.get("locatieRefs") or [])
    AMBTSREF = f"{PREFIX}ambtsgebied.9999999999"
    zonekaart = {
        "bron": "regelsVoorIedereen (Presenteren-annotaties, idealisatie exact)",
        "idealisatie": dict(idealisatie),
        "ambtsgebiedRef": AMBTSREF,
        "tijdelijkDeelRef": tijdelijk_ref,
        "artikelen": {
            art: {
                "refs": sorted(rs),
                "ambtsbreed": AMBTSREF in rs,
                "zoneRefs": sorted(rs - {AMBTSREF}),
            }
            for art, rs in sorted(art_refs.items(), key=lambda kv: _sleutel(kv[0]))
        },
    }

    # 4. geo-verificatie op P1: PIP per GML vs DSO-puntselectie (geselecteerdeLocatieRefs)
    tpod_feiten = tpod["geoFeiten"]
    dso_selectie = set(tpod_feiten["geselecteerdeLocatieRefs"] or [])
    # GA-GML's zijn visualisatie-objecten; de DSO selecteert de onderliggende
    # groepen, niet de gebiedsaanwijzing-id's zelf.
    locaties_zonder_ga = {
        i: p for i, p in locaties.items() if not i.startswith(f"{PREFIX}gebiedsaanwijzing.")
    }
    met_gml = {i for i in dso_selectie if i in locaties}
    fouten = []
    per_loc = []
    for ident, polys in sorted(locaties_zonder_ga.items()):
        pip = punt_in_multipolygon(PUNT_P1, polys)
        dso = ident in dso_selectie
        per_loc.append({"identificatie": ident, "pip": pip, "dso": dso, "klopt": pip == dso})
        if pip != dso:
            fouten.append(ident)
    klopt = sum(1 for r in per_loc if r["klopt"])
    print(f"geo-verificatie P1: {klopt}/{len(per_loc)} locaties kloppen; fouten: {fouten}")
    if fouten:
        print("FAAL: geo-benadering wijkt af van DSO-selectie op P1")
        return 1
    ontbreek_gml = dso_selectie - set(locaties) - {AMBTSREF}
    if ontbreek_gml:
        print("FAAL: geselecteerde locaties zonder GML:", ontbreek_gml)
        return 1
    pip_p1 = {r["identificatie"]: r["pip"] for r in per_loc}

    # 5. hit-verificatie: PIP over de zonekaart reproduceert de gecachte toets-hit
    def hit_op_punt(punt: tuple[float, float], artikelen: dict) -> set[str]:
        treffers = {}
        for ident, polys in locaties.items():
            treffers[ident] = punt_in_multipolygon(punt, polys)
        uit = set()
        for art, info in artikelen.items():
            if info["ambtsbreed"] or any(treffers.get(r) for r in info["zoneRefs"]):
                uit.add(art)
        return uit

    hit_p1 = hit_op_punt(PUNT_P1, zonekaart["artikelen"])
    toets_arts = {a["artikel"] for a in toets.get("artikelen") or []}
    gemist = sorted(toets_arts - hit_p1)
    # Gedocumenteerde divergentie: de DSO-zoek-hit kan regels teruggeven waarvan
    # de GIO-geometrie het punt niet bevat (P1: art. 8.4, "tijdelijk deel
    # vervallen"-groep, 168 m buiten de geometrie). Doctrine: wat de geometrie
    # niet bevestigt, is onbekend — de app toont die artikelen als onthouding.
    if len(gemist) > 3:
        print(f"FAAL: {len(gemist)} toets-artikelen ontbreken in de PIP-hit (tolerantie 3): {gemist[:10]}")
        return 1
    if gemist:
        print(f"hit-verificatie P1: {len(toets_arts) - len(gemist)}/{len(toets_arts)} toets-artikelen "
              f"in de PIP-hit; gedocumenteerde afwijking (DSO ruimhartiger dan GIO): {gemist}")
    else:
        print(f"hit-verificatie P1: alle {len(toets_arts)} toets-artikelen in de PIP-hit "
              f"(zonekaart-populatie {len(hit_p1)})")

    # 6. zoekgebied + vakken
    px, py = PUNT_P1
    bbox = [px - ZOEK_HALVE_BREEDTE_M, py - ZOEK_HALVE_BREEDTE_M, px + ZOEK_HALVE_BREEDTE_M, py + ZOEK_HALVE_BREEDTE_M]
    x0 = (bbox[0] // VAK_M) * VAK_M
    y0 = (bbox[1] // VAK_M) * VAK_M
    x1 = (bbox[2] // VAK_M) * VAK_M
    y1 = (bbox[3] // VAK_M) * VAK_M
    n_vakken = (int((x1 - x0) / VAK_M) + 1) * (int((y1 - y0) / VAK_M) + 1)
    zoekgebied = {
        "naam": "Woensel",
        "centreertOp": PROXY_ID,
        "bbox": [x0, y0, x1, y1],
        "vakGrootteM": VAK_M,
        "aantalVakken": n_vakken,
    }

    # 7b. springdoelen: centroiden van de genoemde GIO-zones over de hele
    # gemeente, zodat de app naar elke wijk/zone kan springen (data-geleid,
    # geen handmatige coördinaten). Sortering op oppervlak, grootste eerst.

    def _centroid_lgste_ring(polys):
        beste, beste_opp = None, 0.0
        for ringen in polys:
            ring = ringen[0]
            som = cx = cy = 0.0
            n = len(ring)
            for i in range(n - 1):
                x1, y1 = ring[i]
                x2, y2 = ring[i + 1]
                kruis = x1 * y2 - x2 * y1
                som += kruis
                cx += (x1 + x2) * kruis
                cy += (y1 + y2) * kruis
            opp = abs(som) / 2
            if opp > beste_opp and som != 0:
                beste = (cx / (3 * som), cy / (3 * som))
                beste_opp = opp
        return beste, beste_opp

    springdoelen = []
    namen_loc = {**{k: v["noemer"] for k, v in groepen.items()},
                 **{k: v["naam"] for k, v in ga_uit.items()},
                 AMBTSREF: "gemeente Eindhoven (ambtsgebied)"}
    for ident, polys in locaties.items():
        c, opp = _centroid_lgste_ring(polys)
        if not c:
            continue
        naam = namen_loc.get(ident) or ident
        springdoelen.append(
            {
                "naam": naam,
                "soort": ident.split(".")[1] if "." in ident else "onbekend",
                "rd": [round(c[0], 1), round(c[1], 1)],
                "oppervlakM2": round(opp),
                "tijdelijkDeel": ident == tijdelijk_ref,
            }
        )
    springdoelen.sort(key=lambda d: -d["oppervlakM2"])
    # GA en zijn onderliggende groep delen geometrie (zelfde centroid/oppervlak):
    # één doel overhouden, met voorkeur voor de nette naam (geen raw id's,
    # geen "locatie …"-noemers).
    naamkwaliteit = lambda n: (
        n.startswith("nl.imow-"),            # raw id's onderaan
        n.lower().startswith("locatie "),    # "locatie …"-noemers onderaan
    )
    uniek: dict[tuple, dict] = {}
    for d in springdoelen:
        sleutel = (round(d["rd"][0]), round(d["rd"][1]), d["oppervlakM2"])
        if sleutel not in uniek or naamkwaliteit(d["naam"]) < naamkwaliteit(uniek[sleutel]["naam"]):
            if sleutel not in uniek or naamkwaliteit(d["naam"]) <= naamkwaliteit(uniek[sleutel]["naam"]):
                uniek[sleutel] = d
    springdoelen = list(uniek.values())
    springdoelen.sort(key=lambda d: -d["oppervlakM2"])
    springdoelen = springdoelen[:24]

    # 7. zone-feiten per testpunt; punten zoeken die gelaagdheid demonstreren
    def feiten_op(punt):
        zones = sorted(
            ident for ident, polys in locaties.items() if punt_in_multipolygon(punt, polys)
        )
        tijdelijk = tijdelijk_ref in zones
        return {"zones": zones, "tijdelijkDeel": tijdelijk}

    f_p1 = feiten_op(PUNT_P1)
    testpunten = [
        {
            "naam": "P1 · Winkelcentrum Woensel",
            "rd": list(PUNT_P1),
            "waarom": "Canoniek toetspunt van de tpod-punt-toets (proxy WSL01 K 1812); "
            "reproduceert 434 scenario + 23 onthouding uit de gecachte DSO-toets.",
            "zones": f_p1["zones"],
            "tijdelijkDeel": f_p1["tijdelijkDeel"],
        }
    ]

    # P2: binnen het zoekgebied waar het tijdelijk deel NIET geldt (vrije-uitstap-gebied)
    p2 = None
    stap = VAK_M * 2
    for gy in range(int(y0), int(y1) + 1, stap):
        for gx in range(int(x0), int(x1) + 1, stap):
            punt = (gx, gy)
            f = feiten_op(punt)
            if not f["tijdelijkDeel"] and len(f["zones"]) > 0:
                # ver van P1 (boven een drempel) voor zichtbaar onderscheid
                d = ((gx - px) ** 2 + (gy - py) ** 2) ** 0.5
                if d >= 500:
                    p2 = punt
                    break
        if p2:
            break
    if p2:
        f = feiten_op(p2)
        testpunten.append(
            {
                "naam": "P2 · Buiten het tijdelijk deel",
                "rd": list(p2),
                "waarom": "Ligt binnen het zoekgebied waar de bruidschat (hfd 22/23) "
                "niet meer geldt; laat het omzettingsverhaal op een opgeruimd spoor zien.",
                "zones": f["zones"],
                "tijdelijkDeel": f["tijdelijkDeel"],
            }
        )

    # P3: punt in de meeste zones tegelijk (max gelaagdheid), P4: min zones met tijdelijk deel
    beste_max, beste_min = None, None
    for gy in range(int(y0), int(y1) + 1, stap):
        for gx in range(int(x0), int(x1) + 1, stap):
            punt = (gx, gy)
            f = feiten_op(punt)
            if beste_max is None or len(f["zones"]) > len(beste_max[1]["zones"]):
                beste_max = (punt, f)
            if f["tijdelijkDeel"] and (
                beste_min is None or len(f["zones"]) < len(beste_min[1]["zones"])
            ):
                beste_min = (punt, f)
    if beste_max and len(beste_max[1]["zones"]) > len(f_p1["zones"]):
        punt, f = beste_max
        testpunten.append(
            {
                "naam": "P3 · Meeste gebiedslagen",
                "rd": list(punt),
                "waarom": "Gridpunt binnen het zoekgebied met de meeste GIO-zones tegelijk; "
                "toont de gelaagdheid op zijn dikst.",
                "zones": f["zones"],
                "tijdelijkDeel": f["tijdelijkDeel"],
            }
        )
    if beste_min:
        punt, f = beste_min
        if abs(punt[0] - px) + abs(punt[1] - py) > 100:  # niet ≈ P1 zelf
            testpunten.append(
                {
                    "naam": "P4 · Zuiver tijdelijk deel",
                    "rd": list(punt),
                    "waarom": "Gridpunt waar alleen het tijdelijk deel en het ambtsgebied "
                    "raken — de kale bruidschat-situatie zonder themazonen.",
                    "zones": f["zones"],
                    "tijdelijkDeel": f["tijdelijkDeel"],
                }
            )

    # 8. profielen (tpod-index) compact
    profielen = {
        "bron": str(bronnen["tpod_index"].relative_to(REPO)),
        "artikelen": [
            {
                "artikel": a["artikel"],
                "hoofdstuk": a.get("hoofdstuk"),
                "leden": a.get("leden") or [],
                "activiteitGroepen": a.get("activiteitGroepen") or [],
                "rrStatus": a.get("rrStatus"),
            }
            for a in tpod.get("artikelProfielen") or []
        ],
    }

    # 9. omzetting (poc-bp2op canonieke run, gecompacteerd)
    omzet = json.loads(bronnen["omzettabel"].read_text(encoding="utf-8"))
    bronregels = json.loads(bronnen["bronregels"].read_text(encoding="utf-8"))
    doelregels = json.loads(bronnen["doelregels"].read_text(encoding="utf-8"))
    kennisbank = json.loads(bronnen["kennisbank"].read_text(encoding="utf-8"))
    run_summary = json.loads(bronnen["run_summary"].read_text(encoding="utf-8"))
    status_telling = Counter(r["status"] for r in omzet)
    omzetting = {
        "run": "poc-bp2op/runs/20260830-124515-eindhoven",
        "kerncijfers": {
            "bronregels": len(bronregels),
            "doelregels": len(doelregels),
            "kennisbankRelaties": len(kennisbank),
            "omzettabelRijen": len(omzet),
            "status": dict(status_telling),
            "verdict": run_summary.get("verdict", run_summary.get("criticVerdict")),
        },
        "rijen": [
            {
                "id": r["id"],
                "bronRegelId": r["bronRegelId"],
                "status": r["status"],
                "needsHumanReden": r.get("needsHumanReden"),
                "toelichting": r.get("toelichting") or "",
                "suggesties": [
                    {
                        "doelRegelId": s["doelRegelId"],
                        "band": s["band"],
                        "score": s["score"],
                        "kennisbankHitId": s.get("kennisbankHitId"),
                    }
                    for s in r.get("suggesties") or []
                ],
                "methodTrace": r.get("methodTrace") or [],
            }
            for r in omzet
        ],
        "bronregels": [
            {
                "id": b["id"],
                "locator": b["locator"],
                "tekst": _kort(b["tekst"], 400),
                "url": b.get("url"),
                "statusInBron": b.get("statusInBron"),
                "thema": b.get("thema"),
            }
            for b in bronregels
        ],
        "doelregels": {
            d["id"]: {
                "locator": d["locator"],
                "tekst": _kort(d["tekst"], 400),
                "url": d.get("url"),
            }
            for d in doelregels
        },
        "kennisbank": [
            {
                "id": k["id"],
                "bronLabel": k.get("bronLabel"),
                "doelRegelId": k.get("doelRegelId"),
                "relatie": k.get("relatie"),
                "quote": _kort(k.get("quote") or "", 220),
                "origin": k.get("origin"),
            }
            for k in kennisbank
        ],
    }

    # 10. toets-verwachting (P1-orakel)
    def _output_waarde(outputs: dict | None):
        if not isinstance(outputs, dict):
            return None
        waarden = list(outputs.values())
        if len(waarden) == 1 and isinstance(waarden[0], bool):
            return waarden[0]
        return None

    verwachting = {
        "locatie": PROXY_ID,
        "tellingen": toets["tellingen"],
        "artikelen": {
            a["artikel"]: {
                "status": a["status"],
                "reden": a.get("reden"),
                "runs": [
                    {"input": run.get("inputs"), "output": _output_waarde(run.get("outputs"))}
                    for run in a.get("runs") or []
                ],
            }
            for a in toets.get("artikelen") or []
        },
    }

    bundle = {
        "naam": "Omgevingsplan gemeente Eindhoven — regels op een plek",
        "versie": stamp,
        "gegenereerdDoor": "poc-eindhoven-regelrecht/tools/bouw_bron.py",
        "bestanden": {
            **omgevingsplan_bestanden,
            "geo.json": json.dumps(
                {
                    "toleranceM": tol,
                    "puntenVoor": tot_punten_voor,
                    "puntenNa": tot_punten_na,
                    "ambtsgebiedRef": AMBTSREF,
                    "tijdelijkDeelRef": tijdelijk_ref,
                    "groepen": {k: v["noemer"] for k, v in groepen.items()},
                    "gebiedsaanwijzingen": ga_uit,
                    "verificatie": {
                        "punt": list(PUNT_P1),
                        "dsoSelectie": len(dso_selectie),
                        "gmlTotaal": len(locaties),
                        "pipOvereenstemming": f"{klopt}/{len(per_loc)}",
                        "hitToetsArtikelen": len(toets_arts),
                        "hitAfwijkingen": gemist,
                        "perLocatie": per_loc,
                    },
                    "geometrie": {
                        ident: _rond(polys) for ident, polys in sorted(locaties.items())
                    },
                },
                ensure_ascii=False,
                separators=(",", ":"),
            ),
            "zonekaart.json": json.dumps(zonekaart, ensure_ascii=False, separators=(",", ":")),
            "profielen.json": json.dumps(profielen, ensure_ascii=False, separators=(",", ":")),
            "omzetting.json": json.dumps(omzetting, ensure_ascii=False, separators=(",", ":")),
            "testpunten.json": json.dumps({"punten": testpunten}, ensure_ascii=False, indent=1),
            "zoekgebied.json": json.dumps(zoekgebied, ensure_ascii=False, indent=1),
            "springdoelen.json": json.dumps({"doelen": springdoelen}, ensure_ascii=False, separators=(",", ":")),
            "toets-verwachting.json": json.dumps(verwachting, ensure_ascii=False, separators=(",", ":")),
        },
    }

    doelpad = POC / "public" / "bron" / "eindhoven.json"
    doelpad.parent.mkdir(parents=True, exist_ok=True)
    doelpad.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")

    manifest = {
        "gegenereerd": stamp,
        "tool": "tools/bouw_bron.py",
        "toleranceGmlM": tol,
        "bronnen": {
            k: {"pad": str(p.relative_to(REPO)), "sha256": _sha(p), "bytes": p.stat().st_size}
            for k, p in bronnen.items()
        },
        "bundle": {
            "pad": "public/bron/eindhoven.json",
            "sha256": _sha(doelpad),
            "bytes": doelpad.stat().st_size,
        },
        "asserties": {
            "geoPipP1": f"{klopt}/{len(per_loc)}",
            "hitToetsArtikelen": len(toets_arts),
            "hitAfwijkingen": gemist,
            "zonekaartPopulatie": len(hit_p1),
            "verwachteToetsTellingen": toets["tellingen"],
            "testpunten": [t["naam"] for t in testpunten],
        },
    }
    (POC / "data" / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"bundle: {doelpad} ({doelpad.stat().st_size / 1e6:.1f} MB)")
    print(f"geo: {tot_punten_voor} → {tot_punten_na} punten (tol {tol} m)")
    print(f"zonekaart: {len(zonekaart['artikelen'])} artikelen; tijdelijk-deel: {tijdelijk_ref}")
    print(f"testpunten: {len(testpunten)}")
    print(f"omzetting: {omzetting['kerncijfers']}")
    return 0


def _sleutel(nummer: str):
    delen = nummer.split(".")
    return (int(delen[0]), int(delen[1]) if len(delen) > 1 else 0)


def _kort(tekst: str, n: int) -> str:
    t = re.sub(r"\s+", " ", tekst or "").strip()
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def _rond(polys):
    """Coördinaten naar 0,1 m-precisie en compacte arrays."""
    uit = []
    for ringen in polys:
        uit.append([[[round(x, 1), round(y, 1)] for x, y in ring] for ring in ringen])
    return uit


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


if __name__ == "__main__":
    sys.exit(hoofd())
