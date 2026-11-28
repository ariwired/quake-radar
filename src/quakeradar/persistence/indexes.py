from pymongo import ASCENDING, GEOSPHERE
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import OperationFailure

TTL_INDEX = "time_ttl"
INDEX_OPTIONS_CONFLICT = 85


class QuakeIndexInitializer:
    def __init__(self, database: AsyncDatabase, retention_days: int) -> None:
        self._quakes = database["quakes"]
        self._ttl_seconds = retention_days * 24 * 60 * 60

    async def initialize(self) -> None:
        await self._quakes.create_index([("location", GEOSPHERE)])
        try:
            await self._create_ttl_index()
        except OperationFailure as error:
            if error.code != INDEX_OPTIONS_CONFLICT:
                raise
            await self._quakes.drop_index(TTL_INDEX)
            await self._create_ttl_index()

    async def _create_ttl_index(self) -> None:
        await self._quakes.create_index(
            [("time", ASCENDING)], name=TTL_INDEX, expireAfterSeconds=self._ttl_seconds
        )
