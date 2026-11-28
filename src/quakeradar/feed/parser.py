from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from quakeradar.domain.quake import Quake


class UsgsParser:
    """Converte o GeoJSON do USGS em objetos de domínio. Sem rede e sem banco."""

    def parse(self, payload: Mapping[str, Any]) -> list[Quake]:
        quakes = (self._parse_feature(f) for f in payload.get("features") or [])
        return [q for q in quakes if q is not None]

    def _parse_feature(self, feature: Mapping[str, Any]) -> Quake | None:
        try:
            props = feature["properties"]
            coords = feature["geometry"]["coordinates"]
            lon, lat = float(coords[0]), float(coords[1])
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                return None
            depth = coords[2] if len(coords) > 2 else None
            mag = props.get("mag")
            return Quake(
                id=str(feature["id"]),
                mag=None if mag is None else float(mag),
                place=props.get("place") or "",
                time=datetime.fromtimestamp(props["time"] / 1000, UTC),
                depth_km=None if depth is None else float(depth),
                url=props.get("url"),
                lon=lon,
                lat=lat,
            )
        except (KeyError, IndexError, TypeError, ValueError):
            return None
