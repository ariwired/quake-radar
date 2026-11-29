import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from quakeradar.api.routes import router
from quakeradar.composition import build_container

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)

INDEX_PAGE = Path(__file__).parent / "static" / "index.html"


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
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    details = [{"field": str(e["loc"][-1]), "message": e["msg"]} for e in error.errors()]
    return JSONResponse({"detail": details}, status_code=400)


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(INDEX_PAGE)
