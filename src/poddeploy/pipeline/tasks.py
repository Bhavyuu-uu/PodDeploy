"""Celery tasks for build execution."""
import asyncio
from typing import Any

from celery import Celery

from poddeploy.config import settings
from poddeploy.db import get_db
from poddeploy.logging_config import get_logger
from poddeploy.pipeline.builder import execute_build

logger = get_logger(__name__)

# Create Celery app
celery_app = Celery(
    "poddeploy",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=settings.build_timeout + 300,  # 5 minutes buffer
    task_soft_time_limit=settings.build_timeout,
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=50,
)


@celery_app.task(name="execute_build", bind=True, max_retries=3)
def execute_build_celery(self: Any, build_id: str) -> dict:
    """Execute build in Celery worker.

    Args:
        build_id: Build ID

    Returns:
        Result dictionary
    """
    try:
        logger.info("Executing build in Celery worker", build_id=build_id, task_id=self.request.id)

        # Run async build in sync context
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Create new loop if one is already running
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        async def run_build() -> None:
            async with get_db() as session:
                await execute_build(build_id, session)

        loop.run_until_complete(run_build())

        return {"status": "success", "build_id": build_id}

    except Exception as e:
        logger.error("Build execution failed in Celery worker", build_id=build_id, error=str(e), exc_info=True)
        raise


async def execute_build_task(build_id: str) -> None:
    """Execute build task asynchronously.

    This function can be called directly for async execution
    or will delegate to Celery if available.

    Args:
        build_id: Build ID
    """
    try:
        # Try to use Celery if available
        execute_build_celery.apply_async(args=[build_id])
        logger.info("Build task queued in Celery", build_id=build_id)
    except Exception as e:
        # Fallback to direct execution
        logger.warning(
            "Celery unavailable, executing build directly",
            build_id=build_id,
            error=str(e),
        )
        async with get_db() as session:
            await execute_build(build_id, session)
