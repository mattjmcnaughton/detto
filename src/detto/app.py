"""FastAPI application factory."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from detto.config import Settings, settings
from detto.logging import configure_logging
from detto.oidc import OIDCProvider
from detto.routers import auth, drafts, health, ideas
from detto.web.serve import mount_frontend


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    configure_logging()
    yield


def create_app(config: Settings = settings, oidc_provider=None) -> FastAPI:
    """Create and configure the FastAPI application."""
    # The API docs describe every route; a public deployment does not serve them.
    docs = not config.is_production
    app = FastAPI(
        title="detto",
        description=(
            "A writing companion: capture ideas, draft, edit, and publish "
            "in your own voice."
        ),
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
    )
    app.state.settings = config
    app.state.oidc_provider = oidc_provider or OIDCProvider(config)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(ideas.router)
    app.include_router(drafts.router)

    # Mount frontend static files (only serves if dist/ exists)
    mount_frontend(app)

    return app


app = create_app()
