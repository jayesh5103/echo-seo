"""FastAPI application entrypoint for EchoSEO."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.audits import router as audits_router
from app.api.v1.auth import router as auth_router
from app.api.v1.blog import router as blog_router
from app.api.v1.client_portals import router as client_portals_router
from app.api.v1.competitors import router as competitors_router
from app.api.v1.content_gaps import router as content_gaps_router
from app.api.v1.dashboard_reports import router as dashboard_reports_router
from app.api.v1.drift import router as drift_router
from app.api.v1.ecommerce import router as ecommerce_router
from app.api.v1.exports import router as exports_router
from app.api.v1.google import router as google_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.local_seo import router as local_seo_router
from app.api.v1.monitoring import router as monitoring_router
from app.api.v1.properties import router as properties_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title="EchoSEO API",
        version="0.1.0",
        description="Unified SEO, AEO, GEO & WCAG 2.2 Intelligence Platform API",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/api/v1/health", tags=["system"])
    def health_check() -> dict[str, str]:
        """Return service liveness status."""
        return {"status": "ok", "service": "echo-seo-api", "version": "0.1.0"}

    application.include_router(auth_router)
    application.include_router(properties_router)
    application.include_router(audits_router)
    application.include_router(competitors_router)
    application.include_router(content_gaps_router)
    application.include_router(client_portals_router)
    application.include_router(dashboard_reports_router)
    application.include_router(google_router)
    application.include_router(local_seo_router)
    application.include_router(ecommerce_router)
    application.include_router(monitoring_router)
    application.include_router(integrations_router)
    application.include_router(drift_router)
    application.include_router(blog_router)
    application.include_router(exports_router)
    return application


app = create_app()
