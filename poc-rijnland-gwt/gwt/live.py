"""Live peilmeting-ingest voor MCP events (webhook-pad).

Een `ldt.peil.measurement`-event bevat een waterstand in m NAP; de
batch-poc rekent in diepte (m onder maaiveld). Dit is de plek waar de
eenheden worden vertaald en waar het event in het groeiende archief
(``data/gwt/gwt.json``, zelfde formaat als ``archive.load_or_seed``)
terechtkomt — het merge_real-patroon: een live dag overschrijft de
gesimuleerde dag en markeert de logger ``measured``.

Verwerking gebruikt uitsluitend de echte gwt-API's:
``archive.load/save``, ``predict.forecast_logger`` (valt zelf terug op
persistence bij korte reeksen) en ``triggers.evaluate``.
"""

from __future__ import annotations

import datetime as _dt
from pathlib import Path
from typing import Any, Dict, Optional

from . import archive as gwt_archive
from . import predict, triggers

DEFAULT_INGRESS = 0.4  # m -mv: ondieper → WaterpumpON (ingress)
DEFAULT_DROUGHT = 1.2  # m -mv: dieper → WaterpumpOFF + vasthouden


class LiveIngestError(ValueError):
    """Verwerpbaar event: onbekende logger of onbepaalbare diepte."""


def resolve_depth(*, water_level: Optional[float] = None,
                  surface_level: Optional[float] = None,
                  depth: Optional[float] = None) -> float:
    """Bepaal de diepte in m-onder-maaiveld.

    - ``depth`` alleen: al in m -mv, direct gebruiken.
    - ``water_level`` (m NAP) + ``surface_level`` (maaiveld, m NAP):
      depth = surface − level.
    - combinaties of missende velden: weigeren (dubbelzinnig/onbepaalbaar).
    """
    if depth is not None:
        if water_level is not None or surface_level is not None:
            raise LiveIngestError(
                "event geeft depth én water_level/surface_level — "
                "kies één aanduiding"
            )
        return round(float(depth), 3)
    if water_level is None or surface_level is None:
        raise LiveIngestError(
            "event mist depth (m -mv) of de combinatie "
            "water_level + surface_level (beide m NAP)"
        )
    return round(float(surface_level) - float(water_level), 3)


def _date_of(timestamp: Optional[str]) -> str:
    """Datumdeel (UTC) van een ISO-timestamp; default vandaag."""
    if not timestamp:
        return _dt.datetime.now(_dt.timezone.utc).date().isoformat()
    stamp = _dt.datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if stamp.tzinfo is not None:
        stamp = stamp.astimezone(_dt.timezone.utc)
    return stamp.date().isoformat()


def process_measurement(
    archive_path: Path,
    *,
    station_id: str,
    water_level: Optional[float] = None,
    surface_level: Optional[float] = None,
    depth: Optional[float] = None,
    timestamp: Optional[str] = None,
    ingress: float = DEFAULT_INGRESS,
    drought: float = DEFAULT_DROUGHT,
    forecast_days: int = 5,
) -> Dict[str, Any]:
    """Verwerk één peilmeting: archief bijwerken, trigger evalueren,
    korte forecast via de echte predict-API.

    Live-pad heeft geen regenreeks; de forecast werkt met rain=0 en valt
    bij korte reeksen automatisch terug op persistence (gemarkeerd in
    ``forecast.method``)."""
    depth = resolve_depth(water_level=water_level,
                          surface_level=surface_level, depth=depth)

    doc = gwt_archive.load(archive_path)
    loggers = doc.setdefault("loggers", {})
    entry = loggers.get(station_id)
    if not entry or not entry.get("days"):
        raise LiveIngestError(
            f"onbekende logger-code: {station_id} — live ingest schrijft "
            "alléén in het bestaande archief (draai eerst de batch-poc)"
        )

    date_iso = _date_of(timestamp)
    entry.setdefault("days", {})[date_iso] = {"depth": depth}
    entry["measured"] = True
    doc["updatedAt"] = _dt.datetime.now(_dt.timezone.utc).isoformat(
        timespec="seconds")

    days = sorted(entry["days"])
    depths = [entry["days"][d].get("depth") for d in days]
    last = _dt.date.fromisoformat(days[-1])
    forecast_dates = [(last + _dt.timedelta(days=j + 1)).isoformat()
                      for j in range(forecast_days)]
    zeros_past = [0.0] * len(days)
    zeros_fc = [0.0] * forecast_days
    forecast = predict.forecast_logger(days, depths, zeros_past,
                                       forecast_dates, zeros_fc)
    forecast["rain"] = "live-pad zonder regenreeks (rain=0)"

    trigger = triggers.evaluate(depth, ingress=ingress, drought=drought)

    gwt_archive.save(doc, archive_path)
    return {
        "status": "success",
        "station_id": station_id,
        "date": date_iso,
        "depth": depth,
        "unit": "m-onder-maaiveld",
        "measured": True,
        "trigger": trigger,
        "forecast": forecast,
    }
