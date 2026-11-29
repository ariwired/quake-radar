from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pymongo.errors import PyMongoError
from sse_starlette.sse import EventSourceResponse

from quakeradar.api.schemas import AlertOut, QuakeOut
from quakeradar.composition import Container

router = APIRouter()


def get_container(request: Request) -> Container:
    return request.app.state.container


Services = Annotated[Container, Depends(get_container)]
Lat = Annotated[float, Query(ge=-90, le=90)]
Lon = Annotated[float, Query(ge=-180, le=180)]
Km = Annotated[float, Query(ge=1, le=20000)]
Days = Annotated[int, Query(ge=1, le=30)]


@router.get("/quakes/near", response_model=list[QuakeOut])
async def quakes_near(
    services: Services,
    lat: Lat,
    lon: Lon,
    km: Km = 500,
    days: Days = 7,
    min_mag: Annotated[float | None, Query(alias="minMag")] = None,
):
    return await services.repo.find_near(lat, lon, km, days, min_mag)


@router.get("/stats/per-day")
async def per_day(services: Services, days: Days = 30) -> list[dict[str, Any]]:
    return await services.stats.per_day(days)


@router.get("/stats/by-magnitude")
async def by_magnitude(services: Services, days: Days = 30) -> list[dict[str, Any]]:
    return await services.stats.by_magnitude(days)


@router.get("/stats/by-region")
async def by_region(services: Services, days: Days = 30) -> list[dict[str, Any]]:
    return await services.stats.by_region(days)


@router.get("/stats/explain")
async def explain(
    services: Services,
    lat: Lat,
    lon: Lon,
    km: Km = 500,
    without_index: Annotated[bool, Query(alias="semIndice")] = False,
) -> dict[str, Any]:
    return await services.stats.explain_near(lat, lon, km, without_index)


@router.get("/alerts", response_model=list[AlertOut])
async def latest_alerts(services: Services):
    return await services.alerts.latest()


@router.get("/events/stream")
async def stream(
    services: Services, min_mag: Annotated[float, Query(alias="minMag")] = 0
) -> EventSourceResponse:
    if services.broadcaster.full:
        raise HTTPException(503, "Limite de conexões ao vivo atingido")

    async def events() -> AsyncIterator[dict[str, str]]:
        with services.broadcaster.subscribe() as queue:
            while True:
                quake = await queue.get()
                if min_mag <= 0 or (quake.mag is not None and quake.mag >= min_mag):
                    payload = QuakeOut.model_validate(quake).model_dump_json(by_alias=True)
                    yield {"data": payload}

    return EventSourceResponse(events(), ping=15)


@router.get("/health")
async def health(services: Services) -> dict[str, str]:
    try:
        await services.mongo.admin.command("ping")
    except PyMongoError as error:
        raise HTTPException(503, "MongoDB indisponível") from error
    return {"status": "ok"}
