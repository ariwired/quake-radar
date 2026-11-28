import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from quakeradar.composition import build_container

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    container = build_container()
    app.state.container = container
    tasks: list[asyncio.Task[None]] = []
    try:
        await container.indexes.initialize()
        tasks = [
            asyncio.create_task(container.collector.run(), name="usgs-collector"),
            asyncio.create_task(container.watcher.run(), name="alert-watcher"),
        ]
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await container.close()


app = FastAPI(title="Quake Radar", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
