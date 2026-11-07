"""FastAPI entry point.

Run locally with:  uvicorn app.main:app --reload
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.academics.router import router as academics_router
from app.assistant.router import router as assistant_router
from app.auth.router import router as auth_router
from app.conversations.router import router as conversations_router
from app.core import health
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.knowledge.router import router as knowledge_router

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        # Interactive docs are off in production; the OpenAPI schema stays available for clients.
        docs_url=None if settings.app_env == "production" else "/docs",
        redoc_url=None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)

    app.include_router(health.router)
    app.include_router(auth_router)
    app.include_router(assistant_router)
    app.include_router(academics_router)
    app.include_router(knowledge_router)
    app.include_router(conversations_router)

    logger.info(
        "Starting %s v%s (env=%s)", settings.app_name, settings.app_version, settings.app_env
    )
    return app


app = create_app()
