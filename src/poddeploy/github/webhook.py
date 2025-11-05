"""GitHub webhook handler and integration."""
import hashlib
import hmac
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from poddeploy.config import settings
from poddeploy.db.models import Repository, WebhookEvent
from poddeploy.logging_config import get_logger

logger = get_logger(__name__)


class GitHubWebhookError(Exception):
    """Base exception for GitHub webhook errors."""

    pass


class GitHubSignatureError(GitHubWebhookError):
    """Raised when webhook signature validation fails."""

    pass


def verify_github_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify GitHub webhook signature.

    Args:
        payload: Raw request payload
        signature: Signature from X-Hub-Signature-256 header
        secret: Webhook secret

    Returns:
        True if signature is valid

    Raises:
        GitHubSignatureError: If signature is invalid
    """
    if not signature:
        raise GitHubSignatureError("Missing signature")

    if not signature.startswith("sha256="):
        raise GitHubSignatureError("Invalid signature format")

    # Calculate expected signature
    expected_signature = (
        "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    )

    # Compare signatures
    if not hmac.compare_digest(signature, expected_signature):
        raise GitHubSignatureError("Signature mismatch")

    return True


async def verify_webhook_signature(request: Request, secret: Optional[str] = None) -> bool:
    """Verify webhook signature from request.

    Args:
        request: FastAPI request object
        secret: Webhook secret, uses default if None

    Returns:
        True if signature is valid

    Raises:
        GitHubSignatureError: If signature is invalid
    """
    signature = request.headers.get("X-Hub-Signature-256", "")
    webhook_secret = secret or settings.github_webhook_secret

    if not webhook_secret:
        logger.warning("Webhook secret not configured, skipping signature verification")
        return True

    payload = await request.body()
    return verify_github_signature(payload, signature, webhook_secret)


async def process_push_event(
    payload: Dict[str, Any],
    session: AsyncSession,
) -> Optional[str]:
    """Process GitHub push event.

    Args:
        payload: GitHub push event payload
        session: Database session

    Returns:
        Build ID if build was triggered, None otherwise
    """
    try:
        # Extract repository information
        repo_name = payload.get("repository", {}).get("full_name", "")
        ref = payload.get("ref", "")
        branch = ref.replace("refs/heads/", "")

        # Get commit information
        commits = payload.get("commits", [])
        if not commits:
            logger.info("No commits in push event, skipping", repository=repo_name)
            return None

        head_commit = payload.get("head_commit", commits[-1])
        commit_sha = head_commit.get("id", "")
        commit_message = head_commit.get("message", "")
        author = head_commit.get("author", {}).get("name", "")

        logger.info(
            "Processing push event",
            repository=repo_name,
            branch=branch,
            commit=commit_sha[:8],
        )

        # Find repository configuration
        result = await session.execute(select(Repository).where(Repository.name == repo_name))
        repo_config = result.scalar_one_or_none()

        if not repo_config:
            logger.warning("Repository not configured", repository=repo_name)
            return None

        if not repo_config.enabled or not repo_config.auto_build:
            logger.info("Auto-build disabled for repository", repository=repo_name)
            return None

        # Check if we should build this branch
        if repo_config.build_on_branches:
            if branch not in repo_config.build_on_branches:
                logger.info(
                    "Branch not in build list",
                    repository=repo_name,
                    branch=branch,
                    allowed_branches=repo_config.build_on_branches,
                )
                return None

        # Create build
        from poddeploy.pipeline.builder import trigger_build

        build_id = await trigger_build(
            repository=repo_name,
            branch=branch,
            commit_sha=commit_sha,
            commit_message=commit_message,
            author=author,
            dockerfile_path=repo_config.dockerfile_path,
            context_path=repo_config.context_path,
            image_tag=f"{repo_config.image_name}:{branch}-{commit_sha[:8]}",
            build_args=repo_config.build_args,
            session=session,
        )

        logger.info("Build triggered", build_id=build_id, repository=repo_name)
        return build_id

    except Exception as e:
        logger.error("Failed to process push event", error=str(e), exc_info=True)
        raise


async def process_tag_event(
    payload: Dict[str, Any],
    session: AsyncSession,
) -> Optional[str]:
    """Process GitHub tag/release event.

    Args:
        payload: GitHub tag event payload
        session: Database session

    Returns:
        Build ID if build was triggered, None otherwise
    """
    try:
        # Extract repository information
        repo_name = payload.get("repository", {}).get("full_name", "")
        ref = payload.get("ref", "")
        tag = ref.replace("refs/tags/", "")

        logger.info("Processing tag event", repository=repo_name, tag=tag)

        # Find repository configuration
        result = await session.execute(select(Repository).where(Repository.name == repo_name))
        repo_config = result.scalar_one_or_none()

        if not repo_config:
            logger.warning("Repository not configured", repository=repo_name)
            return None

        if not repo_config.enabled or not repo_config.auto_build or not repo_config.build_on_tags:
            logger.info("Tag builds disabled for repository", repository=repo_name)
            return None

        # Get commit information
        head_commit = payload.get("head_commit", {})
        commit_sha = head_commit.get("id", "") or payload.get("after", "")
        commit_message = f"Tagged release: {tag}"
        author = head_commit.get("author", {}).get("name", "") if head_commit else ""

        # Create build
        from poddeploy.pipeline.builder import trigger_build

        build_id = await trigger_build(
            repository=repo_name,
            branch=tag,
            commit_sha=commit_sha,
            commit_message=commit_message,
            author=author,
            dockerfile_path=repo_config.dockerfile_path,
            context_path=repo_config.context_path,
            image_tag=f"{repo_config.image_name}:{tag}",
            build_args=repo_config.build_args,
            session=session,
        )

        logger.info("Build triggered for tag", build_id=build_id, tag=tag)
        return build_id

    except Exception as e:
        logger.error("Failed to process tag event", error=str(e), exc_info=True)
        raise


async def log_webhook_event(
    event_type: str,
    repository: str,
    payload: Dict[str, Any],
    headers: Dict[str, str],
    session: AsyncSession,
    build_id: Optional[str] = None,
    error: Optional[str] = None,
) -> str:
    """Log webhook event to database.

    Args:
        event_type: Type of GitHub event
        repository: Repository name
        payload: Event payload
        headers: Request headers
        session: Database session
        build_id: Associated build ID
        error: Error message if processing failed

    Returns:
        Event ID
    """
    event_id = str(uuid.uuid4())

    event = WebhookEvent(
        event_id=event_id,
        event_type=event_type,
        repository=repository,
        payload=payload,
        headers=headers,
        processed=build_id is not None,
        processed_at=datetime.utcnow() if build_id else None,
        build_id=build_id,
        error_message=error,
    )

    session.add(event)
    await session.commit()

    logger.info(
        "Webhook event logged",
        event_id=event_id,
        event_type=event_type,
        repository=repository,
    )

    return event_id


async def handle_webhook(
    event_type: str,
    payload: Dict[str, Any],
    headers: Dict[str, str],
    session: AsyncSession,
) -> Dict[str, Any]:
    """Handle GitHub webhook event.

    Args:
        event_type: Type of GitHub event
        payload: Event payload
        headers: Request headers
        session: Database session

    Returns:
        Response dictionary

    Raises:
        HTTPException: If webhook processing fails
    """
    repository = payload.get("repository", {}).get("full_name", "unknown")
    build_id = None
    error = None

    try:
        # Process based on event type
        if event_type == "push":
            build_id = await process_push_event(payload, session)
        elif event_type == "create" and payload.get("ref_type") == "tag":
            build_id = await process_tag_event(payload, session)
        elif event_type == "ping":
            logger.info("Received ping event", repository=repository)
        else:
            logger.info("Unsupported event type", event_type=event_type, repository=repository)

        # Log the event
        await log_webhook_event(
            event_type=event_type,
            repository=repository,
            payload=payload,
            headers=headers,
            session=session,
            build_id=build_id,
        )

        return {
            "status": "success",
            "event_type": event_type,
            "repository": repository,
            "build_id": build_id,
        }

    except Exception as e:
        error = str(e)
        logger.error(
            "Webhook processing failed",
            event_type=event_type,
            repository=repository,
            error=error,
            exc_info=True,
        )

        # Log the failed event
        await log_webhook_event(
            event_type=event_type,
            repository=repository,
            payload=payload,
            headers=headers,
            session=session,
            error=error,
        )

        raise HTTPException(status_code=500, detail=f"Webhook processing failed: {error}")
