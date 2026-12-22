"""FastAPI entry point.

Run locally with:  uvicorn app.main:app --reload
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.admin.router import router as admin_router
from app.assistant.chat.router import router as chat_router
from app.audit.router import router as audit_router
from app.auth.router import router as auth_router
from app.catalog.router import router as catalog_router
from app.conversations.router import router as conversations_router
from app.core import health
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.planner.router import router as planner_router
from app.procedures.router import router as procedures_router
from app.records.router import router as records_router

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

    app.add_middleware(RequestContextMiddleware)
    # Added last so it is outermost: error responses also get CORS headers.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    register_error_handlers(app)

    app.include_router(health.router)
    app.include_router(auth_router)
    app.include_router(catalog_router)
    app.include_router(records_router)
    app.include_router(audit_router)
    app.include_router(planner_router)
    app.include_router(procedures_router)
    app.include_router(chat_router)
    app.include_router(conversations_router)
    app.include_router(admin_router)

    logger.info(
        "Starting %s v%s (env=%s)", settings.app_name, settings.app_version, settings.app_env
    )
    return app


app = create_app()
