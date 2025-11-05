"""Build pipeline orchestration and execution."""
import asyncio
import os
import shutil
import tempfile
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from git import Repo
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from poddeploy.config import settings
from poddeploy.db.models import Build, BuildStatus, Repository
from poddeploy.logging_config import get_logger
from poddeploy.podman.client import CrossPlatformPodmanClient, PodmanBuildError, PodmanPushError

logger = get_logger(__name__)


class BuildPipelineError(Exception):
    """Base exception for build pipeline errors."""

    pass


async def trigger_build(
    repository: str,
    branch: str,
    commit_sha: str,
    image_tag: str,
    commit_message: Optional[str] = None,
    author: Optional[str] = None,
    dockerfile_path: str = "Dockerfile",
    context_path: str = ".",
    build_args: Optional[Dict[str, str]] = None,
    session: Optional[AsyncSession] = None,
) -> str:
    """Trigger a new build.

    Args:
        repository: Repository name
        branch: Branch name
        commit_sha: Commit SHA
        image_tag: Image tag to build
        commit_message: Commit message
        author: Commit author
        dockerfile_path: Path to Dockerfile
        context_path: Build context path
        build_args: Build arguments
        session: Database session

    Returns:
        Build ID

    Raises:
        BuildPipelineError: If build creation fails
    """
    from poddeploy.db import get_db

    build_id = str(uuid.uuid4())

    try:
        # Create build record
        build = Build(
            build_id=build_id,
            repository=repository,
            branch=branch,
            commit_sha=commit_sha,
            commit_message=commit_message,
            author=author,
            dockerfile_path=dockerfile_path,
            context_path=context_path,
            image_tag=image_tag,
            build_args=build_args,
            status=BuildStatus.QUEUED,
        )

        if session:
            session.add(build)
            await session.commit()
        else:
            async with get_db() as db:
                db.add(build)
                await db.commit()

        logger.info(
            "Build queued",
            build_id=build_id,
            repository=repository,
            commit=commit_sha[:8],
        )

        # Queue the build task
        from poddeploy.pipeline.tasks import execute_build_task

        asyncio.create_task(execute_build_task(build_id))

        return build_id

    except Exception as e:
        logger.error("Failed to trigger build", error=str(e), exc_info=True)
        raise BuildPipelineError(f"Failed to trigger build: {e}") from e


async def clone_repository(
    repository_url: str,
    branch: str,
    commit_sha: str,
    dest_dir: Path,
) -> Path:
    """Clone repository to temporary directory.

    Args:
        repository_url: Repository URL
        branch: Branch to clone
        commit_sha: Commit SHA to checkout
        dest_dir: Destination directory

    Returns:
        Path to cloned repository

    Raises:
        BuildPipelineError: If cloning fails
    """
    try:
        logger.info(
            "Cloning repository",
            url=repository_url,
            branch=branch,
            commit=commit_sha[:8],
        )

        # Clone repository
        repo = Repo.clone_from(
            repository_url,
            dest_dir,
            branch=branch,
            depth=1,
        )

        # Checkout specific commit if different from HEAD
        if repo.head.commit.hexsha != commit_sha:
            repo.git.checkout(commit_sha)

        logger.info("Repository cloned successfully", path=str(dest_dir))
        return dest_dir

    except Exception as e:
        logger.error("Failed to clone repository", error=str(e), exc_info=True)
        raise BuildPipelineError(f"Failed to clone repository: {e}") from e


async def execute_build(
    build_id: str,
    session: AsyncSession,
) -> None:
    """Execute a build.

    Args:
        build_id: Build ID
        session: Database session

    Raises:
        BuildPipelineError: If build execution fails
    """
    build_log = []
    temp_dir = None

    try:
        # Get build record
        result = await session.execute(select(Build).where(Build.build_id == build_id))
        build = result.scalar_one_or_none()

        if not build:
            raise BuildPipelineError(f"Build {build_id} not found")

        # Update status to in progress
        build.status = BuildStatus.IN_PROGRESS
        build.started_at = datetime.utcnow()
        await session.commit()

        logger.info("Starting build execution", build_id=build_id)

        # Get repository configuration
        repo_result = await session.execute(
            select(Repository).where(Repository.name == build.repository)
        )
        repo_config = repo_result.scalar_one_or_none()

        if not repo_config:
            raise BuildPipelineError(f"Repository {build.repository} not configured")

        # Create temporary directory
        temp_dir = Path(tempfile.mkdtemp(prefix=f"poddeploy-{build_id}-"))
        build_log.append(f"Created build directory: {temp_dir}\n")

        # Clone repository
        repo_path = await clone_repository(
            repository_url=repo_config.url,
            branch=build.branch,
            commit_sha=build.commit_sha,
            dest_dir=temp_dir / "repo",
        )
        build_log.append(f"Cloned repository to {repo_path}\n")

        # Build context path
        context_path = repo_path / build.context_path
        dockerfile_path = context_path / build.dockerfile_path

        if not dockerfile_path.exists():
            raise BuildPipelineError(f"Dockerfile not found: {dockerfile_path}")

        build_log.append(f"Using Dockerfile: {dockerfile_path}\n")
        build_log.append(f"Build context: {context_path}\n")

        # Build image
        async with CrossPlatformPodmanClient() as podman:
            build_log.append(f"Building image: {build.image_tag}\n")

            async for log_entry in podman.abuild_image(
                path=str(context_path),
                tag=build.image_tag,
                dockerfile=build.dockerfile_path,
                buildargs=build.build_args,
            ):
                if "stream" in log_entry:
                    build_log.append(log_entry["stream"])
                elif "error" in log_entry:
                    build_log.append(f"ERROR: {log_entry['error']}\n")
                    raise PodmanBuildError(log_entry["error"])

            build_log.append("Build completed successfully\n")

            # Get image info
            images = await podman.alist_images()
            image_info = next((img for img in images if build.image_tag in img.get("Names", [])), None)

            if image_info:
                build.image_id = image_info.get("Id", "")[:12]
                build_log.append(f"Image ID: {build.image_id}\n")

            # Push image if configured
            if repo_config.auto_push:
                build_log.append(f"Pushing image to registry: {build.image_tag}\n")

                await podman.apush_image(
                    image=build.image_tag,
                    registry=repo_config.registry_url or settings.registry_url,
                    username=settings.registry_username,
                    password=settings.registry_password,
                )

                build.pushed = True
                build_log.append("Image pushed successfully\n")

        # Update build status
        build.status = BuildStatus.SUCCESS
        build.completed_at = datetime.utcnow()
        build.duration_seconds = int(
            (build.completed_at - build.started_at).total_seconds()
        )
        build.build_log = "".join(build_log)

        await session.commit()

        logger.info(
            "Build completed successfully",
            build_id=build_id,
            duration=build.duration_seconds,
        )

    except (PodmanBuildError, PodmanPushError) as e:
        # Build-specific errors
        build_log.append(f"\nERROR: {str(e)}\n")
        build.status = BuildStatus.FAILED
        build.error_message = str(e)
        build.build_log = "".join(build_log)
        build.completed_at = datetime.utcnow()
        if build.started_at:
            build.duration_seconds = int(
                (build.completed_at - build.started_at).total_seconds()
            )
        await session.commit()

        logger.error("Build failed", build_id=build_id, error=str(e))

        # Retry logic
        if build.retry_count < build.max_retries:
            logger.info(
                "Retrying build",
                build_id=build_id,
                retry=build.retry_count + 1,
                max_retries=build.max_retries,
            )
            build.retry_count += 1
            build.status = BuildStatus.QUEUED
            await session.commit()

            # Schedule retry
            await asyncio.sleep(settings.retry_delay)
            asyncio.create_task(execute_build_task(build_id))

    except Exception as e:
        # General errors
        build_log.append(f"\nERROR: {str(e)}\n")
        build.status = BuildStatus.FAILED
        build.error_message = str(e)
        build.build_log = "".join(build_log)
        build.completed_at = datetime.utcnow()
        if build.started_at:
            build.duration_seconds = int(
                (build.completed_at - build.started_at).total_seconds()
            )
        await session.commit()

        logger.error("Build failed with unexpected error", build_id=build_id, error=str(e), exc_info=True)

    finally:
        # Cleanup temporary directory
        if temp_dir and temp_dir.exists():
            try:
                shutil.rmtree(temp_dir)
                logger.debug("Cleaned up build directory", path=str(temp_dir))
            except Exception as e:
                logger.warning("Failed to clean up build directory", path=str(temp_dir), error=str(e))


async def cancel_build(build_id: str, session: AsyncSession) -> bool:
    """Cancel a build.

    Args:
        build_id: Build ID
        session: Database session

    Returns:
        True if build was cancelled

    Raises:
        BuildPipelineError: If cancellation fails
    """
    try:
        # Get build record
        result = await session.execute(select(Build).where(Build.build_id == build_id))
        build = result.scalar_one_or_none()

        if not build:
            raise BuildPipelineError(f"Build {build_id} not found")

        if build.status in [BuildStatus.SUCCESS, BuildStatus.FAILED, BuildStatus.CANCELLED]:
            logger.warning("Cannot cancel completed build", build_id=build_id, status=build.status)
            return False

        # Update status
        build.status = BuildStatus.CANCELLED
        build.completed_at = datetime.utcnow()
        if build.started_at:
            build.duration_seconds = int(
                (build.completed_at - build.started_at).total_seconds()
            )

        await session.commit()

        logger.info("Build cancelled", build_id=build_id)
        return True

    except Exception as e:
        logger.error("Failed to cancel build", build_id=build_id, error=str(e))
        raise BuildPipelineError(f"Failed to cancel build: {e}") from e
