"""ProofFlow FastAPI modular monolith entrypoint."""
from __future__ import annotations

import logging
import time
import uuid

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routes_admin import router as admin_router
from app.api.routes_auth import router as auth_router
from app.api.routes_issues import router as issues_router
from app.api.routes_media import router as media_router
from app.api.routes_public import router as public_router
from app.core.database import get_engine
from app.core.logging import configure_logging, request_id_var
from app.core.settings import get_settings
from app.core.storage import get_storage

configure_logging()
logger = logging.getLogger("proofflow.api")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ProofFlow API",
        version="0.1.0",
        description=(
            "Civic repair verification platform treating 'closed' as a claim to verify. "
            "Verdicts state consistency with provenance checks, never absolute proof."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_and_security_headers(request: Request, call_next) -> Response:
        req_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        token = request_id_var.set(req_id)
        start = time.perf_counter()
        try:
            response: Response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
            request_id_var.reset(token)

        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(self), geolocation=(self), microphone=()"
        logger.info(
            f"{request.method} {request.url.path} -> {response.status_code}",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    @app.get("/healthz", tags=["ops"])
    def healthz() -> dict[str, str]:
        return {"status": "ok", "env": settings.app_env}

    @app.get("/readyz", tags=["ops"])
    def readyz(response: Response) -> dict[str, object]:
        checks: dict[str, bool] = {}
        try:
            with get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
            checks["database"] = True
        except Exception:
            checks["database"] = False
        try:
            checks["storage"] = get_storage().healthcheck()
        except Exception:
            checks["storage"] = False
        ok = all(checks.values())
        if not ok:
            response.status_code = 503
        return {"status": "ready" if ok else "degraded", "checks": checks}

    api_v1 = APIRouter(prefix="/api/v1")
    api_v1.include_router(auth_router)
    api_v1.include_router(media_router)
    api_v1.include_router(issues_router)
    api_v1.include_router(admin_router)
    api_v1.include_router(public_router)
    app.include_router(api_v1)

    return app


app = create_app()
