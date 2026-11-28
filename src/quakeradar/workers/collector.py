import asyncio
import logging
from datetime import UTC, datetime, timedelta

from quakeradar.config import CollectorSettings
from quakeradar.feed.client import FeedClient
from quakeradar.persistence.repository import QuakeRepository

log = logging.getLogger(__name__)

CATCH_UP_FEEDS = [
    ("all_hour", timedelta(hours=1)),
    ("all_day", timedelta(days=1)),
    ("all_week", timedelta(days=7)),
]
SAFETY_MARGIN = 0.8


class UsgsCollector:
    def __init__(
        self, feed: FeedClient, repo: QuakeRepository, settings: CollectorSettings
    ) -> None:
        self._feed = feed
        self._repo = repo
        self._settings = settings

    async def run(self) -> None:
        feed_name = await self._first_feed()
        while True:
            if await self._collect(feed_name):
                feed_name = self._settings.live_feed
            await asyncio.sleep(self._settings.interval_seconds)

    async def _first_feed(self) -> str:
        """Escolhe o menor feed que cobre o tempo desde o último evento salvo."""
        try:
            latest = await self._repo.latest_time()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Falha ao ler o último evento salvo")
            return self._settings.backfill_feed
        if latest is None:
            return self._settings.backfill_feed
        gap = datetime.now(UTC) - latest
        for feed_name, window in CATCH_UP_FEEDS:
            if gap < window * SAFETY_MARGIN:
                return feed_name
        return self._settings.backfill_feed

    async def _collect(self, feed_name: str) -> bool:
        try:
            quakes = await self._feed.fetch(feed_name)
            if quakes:
                await self._repo.upsert_many(quakes)
                log.info("Feed %s: %d eventos gravados", feed_name, len(quakes))
            return True
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Falha ao coletar o feed %s", feed_name)
            return False
