"""API router for webhook endpoints."""
from typing import Any, Dict

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from poddeploy.db import get_db_session
from poddeploy.github.webhook import handle_webhook, verify_webhook_signature
from poddeploy.logging_config import get_logger
from poddeploy.monitoring.metrics import webhooks_received_total

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


@router.post("/github")
async def github_webhook(
    request: Request,
    x_github_event: str = Header(..., alias="X-GitHub-Event"),
    x_hub_signature_256: str = Header(None, alias="X-Hub-Signature-256"),
    session: AsyncSession = Depends(get_db_session),
) -> Dict[str, Any]:
    """Handle GitHub webhook events.

    Args:
        request: FastAPI request object
        x_github_event: GitHub event type
        x_hub_signature_256: GitHub signature
        session: Database session

    Returns:
        Webhook processing result
    """
    try:
        # Verify signature
        await verify_webhook_signature(request)

        # Parse payload
        payload = await request.json()
        repository = payload.get("repository", {}).get("full_name", "unknown")

        logger.info(
            "Received GitHub webhook",
            event_type=x_github_event,
            repository=repository,
        )

        # Track metric
        webhooks_received_total.labels(
            event_type=x_github_event,
            repository=repository,
        ).inc()

        # Get headers as dict
        headers = dict(request.headers)

        # Process webhook
        result = await handle_webhook(
            event_type=x_github_event,
            payload=payload,
            headers=headers,
            session=session,
        )

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Webhook processing failed", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Webhook processing failed: {e}")
