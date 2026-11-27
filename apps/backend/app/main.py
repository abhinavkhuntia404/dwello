from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.database.session import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("dwello.main")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Initializing DWELLO backend database tables...")
    await init_db()
    logger.info("DWELLO backend ready (simulation-only mode).")
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="DWELLO — Adaptive Urban Energy Intelligence API",
        version=settings.app_version,
        description="Backend simulation, digital twin, multi-agent intelligence, and validation API.",
        openapi_url=f"{settings.api_prefix}/openapi.json",
        docs_url=f"{settings.api_prefix}/docs",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
