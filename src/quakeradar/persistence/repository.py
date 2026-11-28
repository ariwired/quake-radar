from collections.abc import AsyncIterator, Sequence
from dataclasses import asdict
from datetime import datetime
from typing import Any, Protocol

from pymongo import ReplaceOne
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.errors import OperationFailure

from quakeradar.domain.quake import Alert, Quake
from quakeradar.persistence.documents import (
    alert_from_document,
    quake_from_document,
    quake_to_document,
    since,
)

MAX_RESULTS = 500


class QuakeRepository(Protocol):
    async def upsert_many(self, quakes: Sequence[Quake]) -> None: ...

    async def latest_time(self) -> datetime | None: ...

    def watch_inserts(self) -> AsyncIterator[Quake]: ...


class AlertRepository(Protocol):
    async def add(self, alert: Alert) -> None: ...

    async def latest(self, limit: int = 20) -> list[Alert]: ...


class MongoQuakeRepository:
    def __init__(self, collection: AsyncCollection) -> None:
        self._collection = collection
        self._resume_token: Any = None

    async def upsert_many(self, quakes: Sequence[Quake]) -> None:
        if not quakes:
            return
        operations = [ReplaceOne({"_id": q.id}, quake_to_document(q), upsert=True) for q in quakes]
        await self._collection.bulk_write(operations, ordered=False)

    async def latest_time(self) -> datetime | None:
        doc = await self._collection.find_one({}, {"time": 1}, sort=[("time", -1)])
        return None if doc is None else doc["time"]

    async def find_near(
        self, lat: float, lon: float, km: float, days: int, min_mag: float | None
    ) -> list[Quake]:
        query: dict[str, Any] = {
            "location": {
                "$nearSphere": {
                    "$geometry": {"type": "Point", "coordinates": [lon, lat]},
                    "$maxDistance": km * 1000,
                }
            },
            "time": {"$gte": since(days)},
        }
        if min_mag is not None:
            query["mag"] = {"$gte": min_mag}
        cursor = self._collection.find(query).limit(MAX_RESULTS)
        return [quake_from_document(doc) async for doc in cursor]

    async def watch_inserts(self) -> AsyncIterator[Quake]:
        pipeline = [{"$match": {"operationType": "insert"}}]
        try:
            async with await self._collection.watch(
                pipeline, resume_after=self._resume_token
            ) as stream:
                async for change in stream:
                    yield quake_from_document(change["fullDocument"])
                    self._resume_token = stream.resume_token
        except OperationFailure:
            self._resume_token = None
            raise


class MongoAlertRepository:
    def __init__(self, collection: AsyncCollection) -> None:
        self._collection = collection

    async def add(self, alert: Alert) -> None:
        await self._collection.insert_one(asdict(alert))

    async def latest(self, limit: int = 20) -> list[Alert]:
        cursor = self._collection.find().sort("created_at", -1).limit(limit)
        return [alert_from_document(doc) async for doc in cursor]
