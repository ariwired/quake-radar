from dataclasses import dataclass

import httpx
from pymongo import AsyncMongoClient

from quakeradar.alerts.dispatcher import AlertDispatcher, NullAlertDispatcher
from quakeradar.config import Settings
from quakeradar.feed.client import UsgsFeedClient
from quakeradar.feed.parser import UsgsParser
from quakeradar.persistence.indexes import QuakeIndexInitializer
from quakeradar.persistence.repository import MongoQuakeRepository
from quakeradar.workers.collector import UsgsCollector
from quakeradar.workers.watcher import AlertWatcher


@dataclass(frozen=True, slots=True)
class Container:
    settings: Settings
    mongo: AsyncMongoClient
    http: httpx.AsyncClient
    indexes: QuakeIndexInitializer
    repo: MongoQuakeRepository
    dispatcher: AlertDispatcher
    collector: UsgsCollector
    watcher: AlertWatcher

    async def close(self) -> None:
        await self.http.aclose()
        await self.mongo.close()


def build_container(settings: Settings | None = None) -> Container:
    settings = settings or Settings()
    mongo: AsyncMongoClient = AsyncMongoClient(settings.mongo.connection_string, tz_aware=True)
    database = mongo[settings.mongo.database]
    http = httpx.AsyncClient(base_url=settings.collector.base_url, timeout=30)

    repo = MongoQuakeRepository(database["quakes"])
    dispatcher = NullAlertDispatcher()

    feed = UsgsFeedClient(http, UsgsParser())
    return Container(
        settings=settings,
        mongo=mongo,
        http=http,
        indexes=QuakeIndexInitializer(database, settings.mongo.retention_days),
        repo=repo,
        dispatcher=dispatcher,
        collector=UsgsCollector(feed, repo, settings.collector),
        watcher=AlertWatcher(repo, dispatcher),
    )
