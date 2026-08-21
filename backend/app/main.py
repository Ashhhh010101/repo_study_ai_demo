from contextlib import asynccontextmanager
import logging
import time
from uuid import uuid4
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.middleware.base import RequestResponseEndpoint

from app.api.routes import chat, jobs, repos, stats
from app.core.config import get_settings
from app.core.container import Container
from app.db.init_db import init_db
from app.db.session import engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("repo_study_ai")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("Starting application")
    init_db()
    logger.info("Database initialized")
    yield
    logger.info("Stopping application")


def create_app() -> FastAPI:
    settings = get_settings()
    # Each application instance owns its local adapter state. Distributed
    # adapters remain shared through their backing services.
    container = Container(settings)
    rate_limiter = container.rate_limiter()
    telemetry = container.telemetry()
    app = FastAPI(
        title="Repo Study AI",
        summary="Local-first repository intelligence with bring-your-own-key AI.",
        version="0.2.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Project-Token", "X-User-ID"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

    @app.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready", tags=["system"])
    async def ready():
        checks: dict[str, dict[str, object]] = {}
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            checks["database"] = {"ok": True, "detail": engine.dialect.name}
        except Exception as exc:
            checks["database"] = {"ok": False, "detail": type(exc).__name__}

        for name, dependency in (
            ("storage", container.storage()),
            ("retrieval", container.retriever()),
            ("rate_limiter", rate_limiter),
            ("jobs", container.job_executor()),
        ):
            ok, detail = dependency.readiness()
            checks[name] = {"ok": ok, "detail": detail}
        healthy = all(bool(item["ok"]) for item in checks.values())
        payload = {"status": "ready" if healthy else "not_ready", "checks": checks}
        return payload if healthy else JSONResponse(status_code=503, content=payload)

    @app.middleware("http")
    async def add_security_headers(
        request: Request,
        call_next: RequestResponseEndpoint,
    ):
        started = time.perf_counter()
        request_id = str(uuid4())
        logger.info("request.start request_id=%s method=%s path=%s", request_id, request.method, request.url.path)
        is_analyze = request.method == "POST" and request.url.path == "/api/repos/analyze"
        is_chat = request.method == "POST" and request.url.path.startswith("/api/chat/")
        is_visit = request.method == "POST" and request.url.path == "/api/stats/visit"
        if is_analyze or is_chat or is_visit:
            bucket = "analyze" if is_analyze else "chat" if is_chat else "visit"
            limit = settings.analyze_rate_limit if bucket == "analyze" else settings.chat_rate_limit
            if bucket == "visit":
                limit = settings.visit_rate_limit
            client_host = request.client.host if request.client else "unknown"
            retry_after = rate_limiter.check(
                client_host, bucket, limit, settings.rate_limit_window_seconds
            )
            if retry_after is not None:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please try again later."},
                    headers={"Retry-After": str(retry_after)},
                )
        try:
            with telemetry.span("http.request", method=request.method, path=request.url.path, request_id=request_id):
                response = await call_next(request)
        except Exception:
            logger.exception("request.error request_id=%s method=%s path=%s duration_ms=%.1f", request_id, request.method, request.url.path, (time.perf_counter() - started) * 1000)
            raise
        logger.info("request.end request_id=%s method=%s path=%s status=%s duration_ms=%.1f", request_id, request.method, request.url.path, response.status_code, (time.perf_counter() - started) * 1000)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        # FastAPI's default payload can echo invalid inputs. Omit all input values
        # so malformed BYOK fields never appear in response bodies or proxy logs.
        safe_errors = [
            {
                key: value
                for key, value in error.items()
                if key in {"type", "loc", "msg"}
            }
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": safe_errors})

    app.include_router(repos.router, prefix="/api/repos", tags=["repos"])
    app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
    app.include_router(jobs.router, prefix="/api/jobs", tags=["jobs"])
    app.include_router(stats.router, prefix="/api/stats", tags=["stats"])
    return app


app = create_app()
