from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from quakeradar.domain.quake import Alert, Quake


def since(days: int) -> datetime:
    return datetime.now(UTC) - timedelta(days=days)


def quake_to_document(quake: Quake) -> dict[str, Any]:
    return {
        "_id": quake.id,
        "mag": quake.mag,
        "place": quake.place,
        "time": quake.time,
        "depth_km": quake.depth_km,
        "url": quake.url,
        "location": {"type": "Point", "coordinates": [quake.lon, quake.lat]},
    }


def quake_from_document(doc: Mapping[str, Any]) -> Quake:
    lon, lat = doc["location"]["coordinates"]
    return Quake(
        id=doc["_id"],
        mag=doc.get("mag"),
        place=doc.get("place", ""),
        time=doc["time"],
        depth_km=doc.get("depth_km"),
        url=doc.get("url"),
        lon=lon,
        lat=lat,
    )


def alert_from_document(doc: Mapping[str, Any]) -> Alert:
    return Alert(doc["quake_id"], doc["mag"], doc["place"], doc["quake_time"], doc["created_at"])
