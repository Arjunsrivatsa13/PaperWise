from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    auth,
    chat,
    comparison,
    documents,
    gaps,
    knowledge_graph,
    literature,
    research,
    settings as settings_api,
    workspaces,
)
from app.config import get_settings
from app.core.logging import logger
from app.core.rate_limit import SlidingWindowRateLimiter, client_key_from_request
from app.database import init_db

settings = get_settings()
_global_limiter = SlidingWindowRateLimiter(
    max_requests=settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
    window_seconds=60,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_directories()
    init_db()
    logger.info(
        "PAPERWISE initialized (provider=%s, model=%s, embeddings=%s)",
        settings.LLM_PROVIDER,
        settings.LLM_MODEL,
        settings.EMBEDDING_MODEL,
    )
    yield


app = FastAPI(
    title="PAPERWISE — AI-Powered Research Intelligence LLM",
    description="Transforming Research Papers into Research Intelligence.",
    version="1.0.0",
    lifespan=lifespan,
)

@app.middleware("http")
async def global_rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.url.path != "/api/health":
        try:
            _global_limiter.check(client_key_from_request(request))
        except Exception as exc:
            status_code = getattr(exc, "status_code", 429)
            detail = getattr(exc, "detail", "Too many requests.")
            return JSONResponse(status_code=status_code, content={"detail": detail})
    return await call_next(request)


# Register CORSMiddleware last so it wraps all other middlewares (including 429 rate-limit responses)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX.strip() or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred. Please try again."},
    )


@app.get("/", tags=["Health"])
def root():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "health": "/api/health",
    }


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "llm_provider": settings.LLM_PROVIDER,
        "llm_model": settings.LLM_MODEL,
    }


app.include_router(auth.router)
app.include_router(workspaces.router)
app.include_router(documents.router)
app.include_router(research.router)
app.include_router(comparison.router)
app.include_router(gaps.router)
app.include_router(literature.router)
app.include_router(chat.router)
app.include_router(knowledge_graph.router)
app.include_router(settings_api.router)
