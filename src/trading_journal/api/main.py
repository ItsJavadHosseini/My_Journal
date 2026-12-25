"""FastAPI application factory.

Run it with::

    uv run trading-journal-api
    # or
    uv run uvicorn trading_journal.api.main:app --reload

The application never creates or deletes the database itself: schema
changes go through Alembic (``uv run alembic upgrade head``).
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from trading_journal import __version__
from trading_journal.api.routes import (
    accounts,
    analytics,
    csv,
    health,
    journal,
    risk,
    tags,
    trades,
    trading_plans,
)
from trading_journal.core.config import Settings, get_settings
from trading_journal.core.errors import register_exception_handlers
from trading_journal.core.logging import configure_logging

logger = logging.getLogger("trading_journal.api")

DESCRIPTION = """
A local-first trading journal API for Forex and prop-firm accounts.

* Money is handled with exact decimal arithmetic and returned as strings.
* Timestamps are timezone aware and stored in UTC.
* Analytics are deterministic and documented in the README.
* The API is unauthenticated and must not be exposed publicly.
""".strip()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI application."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=DESCRIPTION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    register_exception_handlers(app)

    if settings.cors_enabled:
        # CORS is opt-in: without CORS_ORIGINS no cross-origin headers are
        # emitted at all.
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["*"],
        )
        logger.info("CORS enabled for %s", settings.cors_origins)

    api_router = APIRouter(prefix=settings.api_prefix)

    # CSV routes are registered before /trades/{trade_id} so literal
    # paths such as /trades/export are matched first.
    api_router.include_router(csv.router)
    api_router.include_router(trades.router)
    api_router.include_router(accounts.router)
    api_router.include_router(trading_plans.router)
    api_router.include_router(journal.router)
    api_router.include_router(tags.router)
    api_router.include_router(analytics.router)
    api_router.include_router(risk.router)
    api_router.include_router(health.router)

    app.include_router(api_router)
    # Also expose the health check at the root, outside the API prefix.
    app.include_router(health.router)

    return app


app = create_app()


def run() -> None:
    """Console-script entry point."""
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "trading_journal.api.main:app",
        host="127.0.0.1",
        port=8000,
        reload=False,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    run()
