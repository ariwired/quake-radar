from typing import Any

from pymongo.asynchronous.collection import AsyncCollection

from quakeradar.persistence.documents import since

EARTH_RADIUS_KM = 6378.1
BOUNDARIES = [-10, 2, 4, 5, 6, 10]


class MongoQuakeStatsRepository:
    def __init__(self, collection: AsyncCollection) -> None:
        self._collection = collection

    async def per_day(self, days: int) -> list[dict[str, Any]]:
        rows = await self._aggregate([
            {"$match": {"mag": {"$ne": None}, "time": {"$gte": since(days)}}},
            {"$group": {
                "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$time"}},
                "total": {"$sum": 1}, "avg": {"$avg": "$mag"}, "max": {"$max": "$mag"},
            }},
            {"$sort": {"_id": 1}},
        ])
        return [
            {"date": r["_id"], "total": r["total"], "avg": round(r["avg"], 2), "max": r["max"]}
            for r in rows
        ]

    async def by_magnitude(self, days: int) -> list[dict[str, Any]]:
        rows = await self._aggregate([
            {"$match": {"mag": {"$ne": None}, "time": {"$gte": since(days)}}},
            {"$bucket": {
                "groupBy": "$mag",
                "boundaries": BOUNDARIES,
                "default": "other",
                "output": {"total": {"$sum": 1}, "max": {"$max": "$mag"}},
            }},
        ])
        labels: dict[Any, str] = {
            low: f"{low} a {high}" for low, high in zip(BOUNDARIES, BOUNDARIES[1:])
        }
        labels[BOUNDARIES[0]] = f"menor que {BOUNDARIES[1]}"
        labels["other"] = "outros"
        return [{"range": labels[r["_id"]], "total": r["total"], "max": r["max"]} for r in rows]

    async def by_region(self, days: int) -> list[dict[str, Any]]:
        rows = await self._aggregate([
            {"$match": {"time": {"$gte": since(days)}}},
            {"$addFields": {"region": {"$trim": {"input": {
                "$arrayElemAt": [{"$split": ["$place", ","]}, -1]
            }}}}},
            {"$group": {"_id": "$region", "total": {"$sum": 1}, "max": {"$max": "$mag"}}},
            {"$sort": {"total": -1}},
            {"$limit": 15},
        ])
        return [{"region": r["_id"], "total": r["total"], "max": r["max"]} for r in rows]

    async def explain_near(
        self, lat: float, lon: float, km: float, without_index: bool
    ) -> dict[str, Any]:
        cursor = self._collection.find({
            "location": {"$geoWithin": {"$centerSphere": [[lon, lat], km / EARTH_RADIUS_KM]}}
        })
        if without_index:
            cursor = cursor.hint([("$natural", 1)])
        explanation = await cursor.explain()
        stats = explanation["executionStats"]
        stages = _stages(explanation["queryPlanner"]["winningPlan"])
        scan = next((s for s in ("COLLSCAN", "IXSCAN") if s in stages), "DESCONHECIDO")
        return {
            "plan": scan,
            "returned": stats["nReturned"],
            "documentsExamined": stats["totalDocsExamined"],
            "keysExamined": stats["totalKeysExamined"],
            "totalDocuments": await self._collection.estimated_document_count(),
        }

    async def _aggregate(self, pipeline: list[dict[str, Any]]) -> list[dict[str, Any]]:
        cursor = await self._collection.aggregate(pipeline)
        return await cursor.to_list()


def _stages(node: Any) -> list[str]:
    """Nomes dos estágios do plano, em qualquer profundidade."""
    if isinstance(node, dict):
        own = [node["stage"]] if "stage" in node else []
        return own + [s for value in node.values() for s in _stages(value)]
    if isinstance(node, list):
        return [s for item in node for s in _stages(item)]
    return []
