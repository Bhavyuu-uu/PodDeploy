"""Database models for PodDeploy."""
import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, Enum, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all database models."""

    pass


class BuildStatus(str, enum.Enum):
    """Build status enumeration."""

    PENDING = "pending"
    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Build(Base):
    """Build record model."""

    __tablename__ = "builds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    build_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)

    # Source information
    repository: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    branch: Mapped[str] = mapped_column(String(100), nullable=False)
    commit_sha: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    commit_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    author: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Build configuration
    dockerfile_path: Mapped[str] = mapped_column(String(255), default="Dockerfile")
    context_path: Mapped[str] = mapped_column(String(255), default=".")
    image_tag: Mapped[str] = mapped_column(String(255), nullable=False)
    build_args: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Status and timing
    status: Mapped[BuildStatus] = mapped_column(
        Enum(BuildStatus),
        default=BuildStatus.PENDING,
        nullable=False,
        index=True,
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Results
    image_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    pushed: Mapped[bool] = mapped_column(Boolean, default=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    build_log: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Retry information
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=3)

    # Metadata
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        """String representation."""
        return f"<Build {self.build_id} ({self.status.value})>"


class Repository(Base):
    """Repository configuration model."""

    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Repository information
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    default_branch: Mapped[str] = mapped_column(String(100), default="main")

    # Build configuration
    dockerfile_path: Mapped[str] = mapped_column(String(255), default="Dockerfile")
    context_path: Mapped[str] = mapped_column(String(255), default=".")
    image_name: Mapped[str] = mapped_column(String(255), nullable=False)
    registry_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Webhook configuration
    webhook_secret: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    webhook_enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    # Build settings
    auto_build: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_push: Mapped[bool] = mapped_column(Boolean, default=True)
    build_on_branches: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    build_on_tags: Mapped[bool] = mapped_column(Boolean, default=True)

    # Advanced settings
    build_args: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    build_timeout: Mapped[int] = mapped_column(Integer, default=3600)
    retry_attempts: Mapped[int] = mapped_column(Integer, default=3)

    # Status
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_build_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Metadata
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        """String representation."""
        return f"<Repository {self.name}>"


class WebhookEvent(Base):
    """Webhook event log model."""

    __tablename__ = "webhook_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Event information
    event_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    repository: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    # Payload
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    headers: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Processing
    processed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    processed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    build_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Metadata
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        """String representation."""
        return f"<WebhookEvent {self.event_id} ({self.event_type})>"
