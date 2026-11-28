import asyncio
import os
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from quakeradar.domain.quake import Alert, Quake
from quakeradar.persistence.indexes import TTL_INDEX, QuakeIndexInitializer
from quakeradar.persistence.repository import MongoAlertRepository, MongoQuakeRepository
from quakeradar.persistence.stats import MongoQuakeStatsRepository

MONGO_TEST_URI = os.environ.get("MONGO_TEST_URI")
pytestmark = pytest.mark.skipif(
    not MONGO_TEST_URI, reason="defina MONGO_TEST_URI para testar com MongoDB"
)

TOKYO = (35.68, 139.69)
OSAKA = (34.69, 135.50)
SANTIAGO = (-33.45, -70.67)


def quake(id: str, point: tuple[float, float], mag: float | None = 4.0,
          days_ago: float = 0, place: str = "Somewhere, Japan") -> Quake:
    time = datetime.now(UTC) - timedelta(days=days_ago)
    return Quake(id, mag, place, time, 10.0, None, point[1], point[0])


@pytest.fixture
async def db() -> AsyncIterator[AsyncDatabase]:
    client: AsyncMongoClient = AsyncMongoClient(MONGO_TEST_URI, tz_aware=True)
    database = client[f"quakeradar_test_{uuid.uuid4().hex[:8]}"]
    await QuakeIndexInitializer(database, retention_days=30).initialize()
    try:
        yield database
    finally:
        await client.drop_database(database.name)
        await client.close()


async def test_upsert_is_idempotent_and_applies_revisions(db):
    repo = MongoQuakeRepository(db["quakes"])
    await repo.upsert_many([quake("a", TOKYO, mag=4.0)])
    await repo.upsert_many([quake("a", TOKYO, mag=4.4)])
    assert await db["quakes"].count_documents({}) == 1
    assert (await db["quakes"].find_one({"_id": "a"}))["mag"] == 4.4


async def test_find_near_filters_and_orders_by_distance(db):
    repo = MongoQuakeRepository(db["quakes"])
    await repo.upsert_many([
        quake("osaka", OSAKA),
        quake("tokyo", TOKYO),
        quake("santiago", SANTIAGO),
        quake("old", TOKYO, days_ago=10),
        quake("small", TOKYO, mag=1.0),
    ])
    found = await repo.find_near(*TOKYO, km=500, days=7, min_mag=3)
    assert [q.id for q in found] == ["tokyo", "osaka"]


async def test_latest_time(db):
    repo = MongoQuakeRepository(db["quakes"])
    assert await repo.latest_time() is None
    await repo.upsert_many([quake("old", TOKYO, days_ago=2), quake("new", TOKYO)])
    latest = await repo.latest_time()
    assert datetime.now(UTC) - latest < timedelta(minutes=1)


async def test_watch_inserts_ignores_replacements(db):
    repo = MongoQuakeRepository(db["quakes"])
    await repo.upsert_many([quake("existing", TOKYO)])
    stream = repo.watch_inserts()
    first = asyncio.create_task(anext(stream))
    await asyncio.sleep(1)
    await repo.upsert_many([quake("existing", TOKYO, mag=5.0), quake("new", OSAKA)])
    try:
        assert (await asyncio.wait_for(first, 10)).id == "new"
    finally:
        await stream.aclose()


async def test_stats(db):
    repo = MongoQuakeRepository(db["quakes"])
    stats = MongoQuakeStatsRepository(db["quakes"])
    await repo.upsert_many([
        quake("a", TOKYO, mag=1.5),
        quake("b", TOKYO, mag=5.5),
        quake("c", OSAKA, mag=4.5, place="Mid-Atlantic Ridge"),
        quake("d", OSAKA, mag=None),
    ])
    per_day = await stats.per_day(days=1)
    assert sum(r["total"] for r in per_day) == 3
    assert max(r["max"] for r in per_day) == 5.5
    by_magnitude = {r["range"]: r["total"] for r in await stats.by_magnitude(days=1)}
    assert by_magnitude == {"menor que 2": 1, "4 a 5": 1, "5 a 6": 1}
    by_region = {r["region"]: r["total"] for r in await stats.by_region(days=1)}
    assert by_region == {"Japan": 3, "Mid-Atlantic Ridge": 1}


async def test_explain_shows_index_gain(db):
    repo = MongoQuakeRepository(db["quakes"])
    stats = MongoQuakeStatsRepository(db["quakes"])
    await repo.upsert_many(
        [quake(f"t{n}", TOKYO) for n in range(5)] + [quake(f"s{n}", SANTIAGO) for n in range(20)]
    )
    with_index = await stats.explain_near(*TOKYO, km=500, without_index=False)
    without_index = await stats.explain_near(*TOKYO, km=500, without_index=True)
    assert with_index["plan"] == "IXSCAN"
    assert without_index["plan"] == "COLLSCAN"
    assert with_index["returned"] == without_index["returned"] == 5
    assert without_index["documentsExamined"] == 25
    assert with_index["documentsExamined"] < 25


async def test_ttl_index_follows_retention_setting(db):
    await QuakeIndexInitializer(db, retention_days=10).initialize()
    indexes = await db["quakes"].index_information()
    assert indexes[TTL_INDEX]["expireAfterSeconds"] == 10 * 24 * 60 * 60


async def test_alerts_are_listed_newest_first(db):
    repo = MongoAlertRepository(db["alerts"])
    now = datetime.now(UTC)
    for n in range(3):
        await repo.add(Alert(f"q{n}", 5.0, "Japan", now, now + timedelta(seconds=n)))
    assert [a.quake_id for a in await repo.latest(limit=2)] == ["q2", "q1"]
