import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.health import router as health_router
from app.api.v1.router import api_router
from app.core.bootstrap import bootstrap_system
from app.core.config import settings
from app.core.logging import logger, setup_logging
from app.licensing.licensing_service import runtime as licensing_runtime
from app.licensing.middleware import ErpLicensingMiddleware
from app.licensing.route_policy import build_route_policy


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION} [{settings.ENVIRONMENT}]")

    # Enforce CORS check for production environment
    if settings.ENVIRONMENT == "production":
        if "*" in settings.CORS_ORIGINS:
            raise ValueError("Wildcard '*' CORS origin is not permitted in production environment")

    # Bootstrap system permissions, roles, and initial admin account
    try:
        bootstrap_system()
    except Exception as e:
        logger.error(f"Failed system bootstrap on startup: {str(e)}")

    # PESAGE Licensing R2: identity, trusted keys, state; periodic validation + cross-worker invalidation
    licensing_runtime.ensure_initialized()
    licensing_task = None
    if licensing_runtime.enabled:
        licensing_runtime.start_listener()
        licensing_task = asyncio.create_task(licensing_runtime.background_loop())

    yield
    if licensing_task is not None:
        licensing_task.cancel()
        with suppress(asyncio.CancelledError):
            await licensing_task
    logger.info(f"Shutting down {settings.APP_NAME}")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)

# License enforcement (PESAGE Licensing R2). Registered BEFORE CORSMiddleware so that CORS wraps it
# and licensing refusals (402/403) still carry CORS headers. Decisions come from the SDK policy.
app.add_middleware(
    ErpLicensingMiddleware,
    policy=build_route_policy(),
    state_provider=licensing_runtime.current_state,
)

# CORS Configuration
raw_origins = settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list) else [settings.CORS_ORIGINS]

# Development frontend origins to guarantee when not in production
dev_origins = [
    "http://localhost:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
]

origins = [o.rstrip("/") for o in raw_origins if o != "*"]
if settings.ENVIRONMENT != "production":
    for d_origin in dev_origins:
        if d_origin not in origins:
            origins.append(d_origin)

dev_origin_regex = r"^https?://(localhost|127\.0\.0\.1)(:[0-9]+)?$" if settings.ENVIRONMENT != "production" else None

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=dev_origin_regex,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


# Global Exception Handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.status_code,
                "message": exc.detail if isinstance(exc.detail, str) else exc.detail.get("message", "HTTP Error"),
                "details": exc.detail if isinstance(exc.detail, dict) else None,
            }
        },
    )


from fastapi.encoders import jsonable_encoder


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "code": status.HTTP_422_UNPROCESSABLE_ENTITY,
                "message": "Validation Error",
                "details": jsonable_encoder(exc.errors()),
            }
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.method} {request.url.path}: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": status.HTTP_500_INTERNAL_SERVER_ERROR,
                "message": "Internal Server Error",
            }
        },
    )


# Top-level health route shortcuts
app.include_router(health_router)

# Versioned API routes
app.include_router(api_router, prefix="/api/v1")


@app.get("/")
async def root():
    return {
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "status": "running",
    }