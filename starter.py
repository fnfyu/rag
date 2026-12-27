"""FastAPI application entry point."""

from contextlib import asynccontextmanager
import logging
import time
from typing import Any
import uuid

from fastapi import FastAPI, Request
from starlette.middleware.cors import CORSMiddleware

from backend import get_rag_service
from config import settings
from conversation import router as conversation_router
from evaluation_api import router as evaluation_router
from knowledge_api import router as knowledge_router
from report_api import router as report_router
from document_api import router as document_router
from search import router as chat_router
from souls_api import router as souls_router
from upload import router as upload_router
from utils import close_db_pool

logger = logging.getLogger("evidence_rag.http")


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Only create local directories. Model and vector-store initialization remain lazy.
    if settings.app_environment != "development" and not settings.api_key:
        raise RuntimeError("API_KEY must be configured outside development mode")
    settings.ensure_storage_directories()
    try:
        yield
    finally:
        close_db_pool()


app = FastAPI(
    title="Evidence RAG API",
    version="3.0.0",
    description="Evidence-driven hybrid RAG, budgeted multi-hop research and semantic claim auditing engine.",
    lifespan=lifespan,
)


@app.middleware("http")
async def request_observability_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    request.state.request_id = request_id
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = str(duration_ms)
    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%.2f",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(upload_router)
app.include_router(conversation_router)
app.include_router(evaluation_router)
app.include_router(knowledge_router)
app.include_router(report_router)
app.include_router(document_router)
app.include_router(souls_router)


@app.get("/", tags=["system"])
async def root() -> dict[str, str]:
    return {"name": settings.app_name, "docs": "/docs", "health": "/health"}


@app.get("/health", tags=["system"])
async def health() -> dict[str, Any]:
    """Configuration-only health check. It never downloads or initializes a model."""
    return get_rag_service().health_report()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "starter:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_environment == "development",
    )
