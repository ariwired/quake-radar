from typing import Protocol

import httpx

from quakeradar.domain.quake import Quake
from quakeradar.feed.parser import UsgsParser


class FeedClient(Protocol):
    async def fetch(self, feed: str) -> list[Quake]: ...


class UsgsFeedClient:
    def __init__(self, http: httpx.AsyncClient, parser: UsgsParser) -> None:
        self._http = http
        self._parser = parser

    async def fetch(self, feed: str) -> list[Quake]:
        response = await self._http.get(f"{feed}.geojson")
        response.raise_for_status()
        return self._parser.parse(response.json())
