"""Health check endpoints and system status."""
from typing import Any, Dict

from poddeploy.config import settings
from poddeploy.db.database import engine
from poddeploy.logging_config import get_logger
from poddeploy.podman.client import CrossPlatformPodmanClient

logger = get_logger(__name__)


async def check_database() -> Dict[str, Any]:
    """Check database connectivity.

    Returns:
        Health check result
    """
    try:
        async with engine.connect() as conn:
            await conn.execute("SELECT 1")
        return {"status": "healthy", "message": "Database connection OK"}
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        return {"status": "unhealthy", "message": f"Database error: {e}"}


async def check_podman() -> Dict[str, Any]:
    """Check Podman connectivity.

    Returns:
        Health check result
    """
    try:
        async with CrossPlatformPodmanClient() as client:
            if await client.aping():
                version = await client.aget_version()
                return {
                    "status": "healthy",
                    "message": "Podman connection OK",
                    "version": version.get("Version", "unknown"),
                }
            else:
                return {"status": "unhealthy", "message": "Podman ping failed"}
    except Exception as e:
        logger.error("Podman health check failed", error=str(e))
        return {"status": "unhealthy", "message": f"Podman error: {e}"}


async def check_redis() -> Dict[str, Any]:
    """Check Redis connectivity.

    Returns:
        Health check result
    """
    try:
        import redis.asyncio as aioredis

        redis_client = await aioredis.from_url(settings.redis_url)
        await redis_client.ping()
        await redis_client.close()
        return {"status": "healthy", "message": "Redis connection OK"}
    except Exception as e:
        logger.error("Redis health check failed", error=str(e))
        return {"status": "unhealthy", "message": f"Redis error: {e}"}


async def get_system_health() -> Dict[str, Any]:
    """Get overall system health status.

    Returns:
        System health information
    """
    checks = {
        "database": await check_database(),
        "podman": await check_podman(),
        "redis": await check_redis(),
    }

    # Determine overall status
    all_healthy = all(check["status"] == "healthy" for check in checks.values())
    overall_status = "healthy" if all_healthy else "unhealthy"

    return {
        "status": overall_status,
        "checks": checks,
        "version": settings.env,
    }
