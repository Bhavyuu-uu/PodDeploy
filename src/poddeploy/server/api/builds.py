"""API router for build endpoints."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poddeploy.db import Build, BuildStatus, get_db_session
from poddeploy.logging_config import get_logger
from poddeploy.monitoring.metrics import builds_total
from poddeploy.pipeline import cancel_build, trigger_build

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/builds", tags=["builds"])


class BuildRequest(BaseModel):
    """Build request model."""

    repository: str = Field(..., description="Repository name")
    branch: str = Field(..., description="Branch name")
    commit_sha: str = Field(..., description="Commit SHA")
    image_tag: str = Field(..., description="Image tag")
    commit_message: Optional[str] = Field(None, description="Commit message")
    author: Optional[str] = Field(None, description="Commit author")
    dockerfile_path: str = Field("Dockerfile", description="Dockerfile path")
    context_path: str = Field(".", description="Build context path")
    build_args: Optional[dict] = Field(None, description="Build arguments")


class BuildResponse(BaseModel):
    """Build response model."""

    build_id: str
    repository: str
    branch: str
    commit_sha: str
    image_tag: str
    status: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    duration_seconds: Optional[int] = None
    error_message: Optional[str] = None
    pushed: bool = False

    class Config:
        from_attributes = True


class BuildDetailResponse(BuildResponse):
    """Detailed build response with logs."""

    build_log: Optional[str] = None
    commit_message: Optional[str] = None
    author: Optional[str] = None
    dockerfile_path: str = "Dockerfile"
    context_path: str = "."
    build_args: Optional[dict] = None
    retry_count: int = 0
    max_retries: int = 3
    image_id: Optional[str] = None
    created_at: str
    updated_at: str


@router.post("/", response_model=BuildResponse, status_code=201)
async def create_build(
    build_request: BuildRequest,
    session: AsyncSession = Depends(get_db_session),
) -> BuildResponse:
    """Trigger a new build.

    Args:
        build_request: Build request data
        session: Database session

    Returns:
        Build information
    """
    try:
        build_id = await trigger_build(
            repository=build_request.repository,
            branch=build_request.branch,
            commit_sha=build_request.commit_sha,
            image_tag=build_request.image_tag,
            commit_message=build_request.commit_message,
            author=build_request.author,
            dockerfile_path=build_request.dockerfile_path,
            context_path=build_request.context_path,
            build_args=build_request.build_args,
            session=session,
        )

        # Get the created build
        result = await session.execute(select(Build).where(Build.build_id == build_id))
        build = result.scalar_one()

        builds_total.labels(repository=build.repository, status="queued").inc()

        return BuildResponse(
            build_id=build.build_id,
            repository=build.repository,
            branch=build.branch,
            commit_sha=build.commit_sha,
            image_tag=build.image_tag,
            status=build.status.value,
            pushed=build.pushed,
        )

    except Exception as e:
        logger.error("Failed to create build", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to create build: {e}")


@router.get("/", response_model=List[BuildResponse])
async def list_builds(
    repository: Optional[str] = Query(None, description="Filter by repository"),
    status: Optional[str] = Query(None, description="Filter by status"),
    limit: int = Query(50, ge=1, le=100, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    session: AsyncSession = Depends(get_db_session),
) -> List[BuildResponse]:
    """List builds with optional filtering.

    Args:
        repository: Filter by repository name
        status: Filter by build status
        limit: Maximum number of results
        offset: Pagination offset
        session: Database session

    Returns:
        List of builds
    """
    try:
        query = select(Build).order_by(Build.created_at.desc())

        if repository:
            query = query.where(Build.repository == repository)

        if status:
            try:
                status_enum = BuildStatus(status)
                query = query.where(Build.status == status_enum)
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid status: {status}")

        query = query.limit(limit).offset(offset)

        result = await session.execute(query)
        builds = result.scalars().all()

        return [
            BuildResponse(
                build_id=build.build_id,
                repository=build.repository,
                branch=build.branch,
                commit_sha=build.commit_sha,
                image_tag=build.image_tag,
                status=build.status.value,
                started_at=build.started_at.isoformat() if build.started_at else None,
                completed_at=build.completed_at.isoformat() if build.completed_at else None,
                duration_seconds=build.duration_seconds,
                error_message=build.error_message,
                pushed=build.pushed,
            )
            for build in builds
        ]

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to list builds", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to list builds: {e}")


@router.get("/{build_id}", response_model=BuildDetailResponse)
async def get_build(
    build_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> BuildDetailResponse:
    """Get build details.

    Args:
        build_id: Build ID
        session: Database session

    Returns:
        Build details
    """
    try:
        result = await session.execute(select(Build).where(Build.build_id == build_id))
        build = result.scalar_one_or_none()

        if not build:
            raise HTTPException(status_code=404, detail=f"Build {build_id} not found")

        return BuildDetailResponse(
            build_id=build.build_id,
            repository=build.repository,
            branch=build.branch,
            commit_sha=build.commit_sha,
            image_tag=build.image_tag,
            status=build.status.value,
            started_at=build.started_at.isoformat() if build.started_at else None,
            completed_at=build.completed_at.isoformat() if build.completed_at else None,
            duration_seconds=build.duration_seconds,
            error_message=build.error_message,
            pushed=build.pushed,
            build_log=build.build_log,
            commit_message=build.commit_message,
            author=build.author,
            dockerfile_path=build.dockerfile_path,
            context_path=build.context_path,
            build_args=build.build_args,
            retry_count=build.retry_count,
            max_retries=build.max_retries,
            image_id=build.image_id,
            created_at=build.created_at.isoformat(),
            updated_at=build.updated_at.isoformat(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get build", build_id=build_id, error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get build: {e}")


@router.post("/{build_id}/cancel", response_model=dict)
async def cancel_build_endpoint(
    build_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """Cancel a build.

    Args:
        build_id: Build ID
        session: Database session

    Returns:
        Cancellation result
    """
    try:
        success = await cancel_build(build_id, session)

        if success:
            return {"status": "success", "message": f"Build {build_id} cancelled"}
        else:
            return {"status": "failed", "message": f"Build {build_id} cannot be cancelled"}

    except Exception as e:
        logger.error("Failed to cancel build", build_id=build_id, error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to cancel build: {e}")


@router.get("/{build_id}/logs", response_model=dict)
async def get_build_logs(
    build_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """Get build logs.

    Args:
        build_id: Build ID
        session: Database session

    Returns:
        Build logs
    """
    try:
        result = await session.execute(select(Build).where(Build.build_id == build_id))
        build = result.scalar_one_or_none()

        if not build:
            raise HTTPException(status_code=404, detail=f"Build {build_id} not found")

        return {
            "build_id": build_id,
            "logs": build.build_log or "",
            "status": build.status.value,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get build logs", build_id=build_id, error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get build logs: {e}")
