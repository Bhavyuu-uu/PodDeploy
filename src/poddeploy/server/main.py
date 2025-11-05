"""Main FastAPI application."""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import generate_latest
from starlette.responses import Response

from poddeploy import __version__
from poddeploy.config import settings
from poddeploy.db import close_db, init_db
from poddeploy.logging_config import get_logger, setup_logging
from poddeploy.monitoring.health import get_system_health
from poddeploy.server.api import builds, repositories, webhooks

# Setup logging
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager.

    Args:
        app: FastAPI application

    Yields:
        None
    """
    # Startup
    logger.info("Starting PodDeploy server", version=__version__)

    try:
        await init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.error("Failed to initialize database", error=str(e))
        raise

    yield

    # Shutdown
    logger.info("Shutting down PodDeploy server")

    try:
        await close_db()
        logger.info("Database connections closed")
    except Exception as e:
        logger.error("Error during shutdown", error=str(e))


# Create FastAPI application
app = FastAPI(
    title="PodDeploy",
    description="Automated Podman container build and deployment system",
    version=__version__,
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.debug else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(builds.router)
app.include_router(webhooks.router)
app.include_router(repositories.router)

# Mount static files
static_dir = Path(__file__).parent / "static"
if static_dir.exists() and settings.dashboard_enabled:
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/")
async def root() -> FileResponse:
    """Root endpoint - serve dashboard.

    Returns:
        Dashboard HTML or API info
    """
    if settings.dashboard_enabled:
        static_file = static_dir / "index.html"
        if static_file.exists():
            return FileResponse(static_file)
    
    return JSONResponse({
        "name": "PodDeploy",
        "version": __version__,
        "status": "running",
    })


@app.get("/health")
async def health() -> JSONResponse:
    """Health check endpoint.

    Returns:
        System health status
    """
    health_status = await get_system_health()

    status_code = 200 if health_status["status"] == "healthy" else 503

    return JSONResponse(
        content=health_status,
        status_code=status_code,
    )


@app.get("/metrics")
async def metrics() -> Response:
    """Prometheus metrics endpoint.

    Returns:
        Prometheus metrics
    """
    if not settings.enable_metrics:
        return Response(content="Metrics disabled", status_code=404)

    metrics_data = generate_latest()
    return Response(content=metrics_data, media_type="text/plain")


def main() -> None:
    """Run the server."""
    import uvicorn

    uvicorn.run(
        "poddeploy.server.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
