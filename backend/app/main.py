import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from .api.payments import router as payments_router
from .api.plans import router as plans_router
from .api.routes import router
from .database import SessionLocal, init_db
from .services.plan_service import deactivate_expired_plans

EXPIRED_PLANS_CHECK_SECONDS = 3600
# A fast level: higher levels shrink the map responses only a little more but cost more time.
GZIP_LEVEL = 1

logger = logging.getLogger(__name__)


def clean_expired_plans() -> None:
    with SessionLocal() as db:
        deactivate_expired_plans(db)


async def clean_expired_plans_periodically() -> None:
    while True:
        await asyncio.sleep(EXPIRED_PLANS_CHECK_SECONDS)
        try:
            await asyncio.to_thread(clean_expired_plans)
        except Exception:
            logger.exception("Error cleaning expired plans")


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    init_db()
    cleanup_task = asyncio.create_task(clean_expired_plans_periodically())
    try:
        yield
    finally:
        cleanup_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cleanup_task


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Map responses are large and repetitive JSON; compressed they are about ten times smaller.
app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=GZIP_LEVEL)

app.include_router(payments_router)
app.include_router(plans_router)
app.include_router(router)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
