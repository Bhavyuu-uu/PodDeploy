"""API router for repository management."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poddeploy.db import Repository, get_db_session
from poddeploy.logging_config import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/repositories", tags=["repositories"])


class RepositoryCreate(BaseModel):
    """Repository creation model."""

    name: str = Field(..., description="Repository full name (owner/repo)")
    url: str = Field(..., description="Repository URL")
    default_branch: str = Field("main", description="Default branch")
    dockerfile_path: str = Field("Dockerfile", description="Path to Dockerfile")
    context_path: str = Field(".", description="Build context path")
    image_name: str = Field(..., description="Base image name")
    registry_url: Optional[str] = Field(None, description="Registry URL")
    webhook_secret: Optional[str] = Field(None, description="Webhook secret")
    webhook_enabled: bool = Field(True, description="Enable webhook")
    auto_build: bool = Field(True, description="Auto-build on push")
    auto_push: bool = Field(True, description="Auto-push after build")
    build_on_branches: Optional[List[str]] = Field(None, description="Branches to build")
    build_on_tags: bool = Field(True, description="Build on tag creation")
    build_args: Optional[dict] = Field(None, description="Build arguments")
    build_timeout: int = Field(3600, description="Build timeout in seconds")
    retry_attempts: int = Field(3, description="Number of retry attempts")


class RepositoryUpdate(BaseModel):
    """Repository update model."""

    url: Optional[str] = None
    default_branch: Optional[str] = None
    dockerfile_path: Optional[str] = None
    context_path: Optional[str] = None
    image_name: Optional[str] = None
    registry_url: Optional[str] = None
    webhook_secret: Optional[str] = None
    webhook_enabled: Optional[bool] = None
    auto_build: Optional[bool] = None
    auto_push: Optional[bool] = None
    build_on_branches: Optional[List[str]] = None
    build_on_tags: Optional[bool] = None
    build_args: Optional[dict] = None
    build_timeout: Optional[int] = None
    retry_attempts: Optional[int] = None
    enabled: Optional[bool] = None


class RepositoryResponse(BaseModel):
    """Repository response model."""

    id: int
    name: str
    url: str
    default_branch: str
    dockerfile_path: str
    context_path: str
    image_name: str
    registry_url: Optional[str]
    webhook_enabled: bool
    auto_build: bool
    auto_push: bool
    build_on_branches: Optional[List[str]]
    build_on_tags: bool
    build_timeout: int
    retry_attempts: int
    enabled: bool
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


@router.post("/", response_model=RepositoryResponse, status_code=201)
async def create_repository(
    repo_data: RepositoryCreate,
    session: AsyncSession = Depends(get_db_session),
) -> RepositoryResponse:
    """Create a new repository configuration.

    Args:
        repo_data: Repository data
        session: Database session

    Returns:
        Created repository
    """
    try:
        # Check if repository already exists
        result = await session.execute(select(Repository).where(Repository.name == repo_data.name))
        existing = result.scalar_one_or_none()

        if existing:
            raise HTTPException(
                status_code=400,
                detail=f"Repository {repo_data.name} already exists",
            )

        # Create repository
        repo = Repository(**repo_data.model_dump())
        session.add(repo)
        await session.commit()
        await session.refresh(repo)

        logger.info("Repository created", name=repo.name)

        return RepositoryResponse(
            id=repo.id,
            name=repo.name,
            url=repo.url,
            default_branch=repo.default_branch,
            dockerfile_path=repo.dockerfile_path,
            context_path=repo.context_path,
            image_name=repo.image_name,
            registry_url=repo.registry_url,
            webhook_enabled=repo.webhook_enabled,
            auto_build=repo.auto_build,
            auto_push=repo.auto_push,
            build_on_branches=repo.build_on_branches,
            build_on_tags=repo.build_on_tags,
            build_timeout=repo.build_timeout,
            retry_attempts=repo.retry_attempts,
            enabled=repo.enabled,
            created_at=repo.created_at.isoformat(),
            updated_at=repo.updated_at.isoformat(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to create repository", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to create repository: {e}")


@router.get("/", response_model=List[RepositoryResponse])
async def list_repositories(
    enabled: Optional[bool] = Query(None, description="Filter by enabled status"),
    session: AsyncSession = Depends(get_db_session),
) -> List[RepositoryResponse]:
    """List all repositories.

    Args:
        enabled: Filter by enabled status
        session: Database session

    Returns:
        List of repositories
    """
    try:
        query = select(Repository).order_by(Repository.name)

        if enabled is not None:
            query = query.where(Repository.enabled == enabled)

        result = await session.execute(query)
        repos = result.scalars().all()

        return [
            RepositoryResponse(
                id=repo.id,
                name=repo.name,
                url=repo.url,
                default_branch=repo.default_branch,
                dockerfile_path=repo.dockerfile_path,
                context_path=repo.context_path,
                image_name=repo.image_name,
                registry_url=repo.registry_url,
                webhook_enabled=repo.webhook_enabled,
                auto_build=repo.auto_build,
                auto_push=repo.auto_push,
                build_on_branches=repo.build_on_branches,
                build_on_tags=repo.build_on_tags,
                build_timeout=repo.build_timeout,
                retry_attempts=repo.retry_attempts,
                enabled=repo.enabled,
                created_at=repo.created_at.isoformat(),
                updated_at=repo.updated_at.isoformat(),
            )
            for repo in repos
        ]

    except Exception as e:
        logger.error("Failed to list repositories", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to list repositories: {e}")


@router.get("/{name:path}", response_model=RepositoryResponse)
async def get_repository(
    name: str,
    session: AsyncSession = Depends(get_db_session),
) -> RepositoryResponse:
    """Get repository details.

    Args:
        name: Repository name
        session: Database session

    Returns:
        Repository details
    """
    try:
        result = await session.execute(select(Repository).where(Repository.name == name))
        repo = result.scalar_one_or_none()

        if not repo:
            raise HTTPException(status_code=404, detail=f"Repository {name} not found")

        return RepositoryResponse(
            id=repo.id,
            name=repo.name,
            url=repo.url,
            default_branch=repo.default_branch,
            dockerfile_path=repo.dockerfile_path,
            context_path=repo.context_path,
            image_name=repo.image_name,
            registry_url=repo.registry_url,
            webhook_enabled=repo.webhook_enabled,
            auto_build=repo.auto_build,
            auto_push=repo.auto_push,
            build_on_branches=repo.build_on_branches,
            build_on_tags=repo.build_on_tags,
            build_timeout=repo.build_timeout,
            retry_attempts=repo.retry_attempts,
            enabled=repo.enabled,
            created_at=repo.created_at.isoformat(),
            updated_at=repo.updated_at.isoformat(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get repository", name=name, error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to get repository: {e}")


@router.patch("/{name:path}", response_model=RepositoryResponse)
async def update_repository(
    name: str,
    repo_data: RepositoryUpdate,
    session: AsyncSession = Depends(get_db_session),
) -> RepositoryResponse:
    """Update repository configuration.

    Args:
        name: Repository name
        repo_data: Update data
        session: Database session

    Returns:
        Updated repository
    """
    try:
        result = await session.execute(select(Repository).where(Repository.name == name))
        repo = result.scalar_one_or_none()

        if not repo:
            raise HTTPException(status_code=404, detail=f"Repository {name} not found")

        # Update fields
        update_data = repo_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(repo, field, value)

        await session.commit()
        await session.refresh(repo)

        logger.info("Repository updated", name=repo.name)

        return RepositoryResponse(
            id=repo.id,
            name=repo.name,
            url=repo.url,
            default_branch=repo.default_branch,
            dockerfile_path=repo.dockerfile_path,
            context_path=repo.context_path,
            image_name=repo.image_name,
            registry_url=repo.registry_url,
            webhook_enabled=repo.webhook_enabled,
            auto_build=repo.auto_build,
            auto_push=repo.auto_push,
            build_on_branches=repo.build_on_branches,
            build_on_tags=repo.build_on_tags,
            build_timeout=repo.build_timeout,
            retry_attempts=repo.retry_attempts,
            enabled=repo.enabled,
            created_at=repo.created_at.isoformat(),
            updated_at=repo.updated_at.isoformat(),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to update repository", name=name, error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to update repository: {e}")


@router.delete("/{name:path}", status_code=204)
async def delete_repository(
    name: str,
    session: AsyncSession = Depends(get_db_session),
) -> None:
    """Delete repository configuration.

    Args:
        name: Repository name
        session: Database session
    """
    try:
        result = await session.execute(select(Repository).where(Repository.name == name))
        repo = result.scalar_one_or_none()

        if not repo:
            raise HTTPException(status_code=404, detail=f"Repository {name} not found")

        await session.delete(repo)
        await session.commit()

        logger.info("Repository deleted", name=name)

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to delete repository", name=name, error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to delete repository: {e}")
