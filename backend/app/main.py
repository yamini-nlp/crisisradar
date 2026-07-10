import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.events import router as events_router
from app.api.v1.endpoints.stats import (
    alerts_router,
    anomalies_router,
    clusters_router,
    models_router,
    quality_router,
    stats_router,
)
from app.api.v1.endpoints.websocket import router as ws_router
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.infrastructure.database.session import get_engine

configure_logging()
logger = get_logger(__name__)

REQUEST_COUNT = Counter(
    "crisisradar_http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"],
)
REQUEST_LATENCY = Histogram(
    "crisisradar_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "endpoint"],
)
INGESTION_COUNT = Counter(
    "crisisradar_events_ingested_total",
    "Total events ingested",
    ["source"],
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("crisisradar_starting", version=settings.APP_VERSION, env=settings.ENVIRONMENT)
    engine = get_engine()
    yield
    await engine.dispose()
    logger.info("crisisradar_shutdown")


app = FastAPI(
    title="CrisisRadar API",
    description=(
        "Real-time disaster intelligence platform providing ML-driven severity scoring, "
        "escalation forecasting, geospatial clustering, and anomaly detection for global crisis events."
    ),
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    response: Response = await call_next(request)
    elapsed = time.perf_counter() - start
    endpoint = request.url.path
    REQUEST_COUNT.labels(
        method=request.method,
        endpoint=endpoint,
        status_code=str(response.status_code),
    ).inc()
    REQUEST_LATENCY.labels(method=request.method, endpoint=endpoint).observe(elapsed)
    response.headers["X-Response-Time"] = f"{elapsed:.4f}s"
    response.headers["X-API-Version"] = settings.APP_VERSION
    return response


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


API_V1_PREFIX = "/api/v1"

app.include_router(auth_router, prefix=API_V1_PREFIX)
app.include_router(events_router, prefix=API_V1_PREFIX)
app.include_router(stats_router, prefix=API_V1_PREFIX)
app.include_router(clusters_router, prefix=API_V1_PREFIX)
app.include_router(anomalies_router, prefix=API_V1_PREFIX)
app.include_router(alerts_router, prefix=API_V1_PREFIX)
app.include_router(models_router, prefix=API_V1_PREFIX)
app.include_router(quality_router, prefix=API_V1_PREFIX)
app.include_router(ws_router)


@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/metrics", tags=["Monitoring"])
async def prometheus_metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(
        "unhandled_exception",
        path=request.url.path,
        method=request.method,
        error=str(exc),
        error_type=type(exc).__name__,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "type": type(exc).__name__},
    )

    