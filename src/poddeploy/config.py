"""Configuration management for PodDeploy."""
import os
from pathlib import Path
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_prefix="PODDEPLOY_",
    )

    # Application
    env: str = Field(default="development", description="Environment (development/production)")
    debug: bool = Field(default=False, description="Debug mode")
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8080, description="Server port")

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./poddeploy.db",
        description="Database connection URL",
        alias="DATABASE_URL",
    )

    # Redis
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL",
        alias="REDIS_URL",
    )

    # Podman
    podman_socket_path: str = Field(
        default="unix:///var/run/podman/podman.sock",
        description="Podman socket path",
        alias="PODMAN_SOCKET_PATH",
    )

    # GitHub
    github_webhook_secret: str = Field(
        default="",
        description="GitHub webhook secret",
        alias="GITHUB_WEBHOOK_SECRET",
    )
    github_access_token: str = Field(
        default="",
        description="GitHub access token",
        alias="GITHUB_ACCESS_TOKEN",
    )

    # Security
    secret_key: str = Field(
        default="change-this-secret-key-in-production",
        description="Secret key for encryption",
        alias="SECRET_KEY",
    )
    api_key: str = Field(
        default="",
        description="API key for authentication",
        alias="API_KEY",
    )

    # Monitoring
    enable_metrics: bool = Field(default=True, description="Enable Prometheus metrics")
    metrics_port: int = Field(default=9090, description="Metrics server port")

    # Logging
    log_level: str = Field(default="INFO", description="Logging level")
    log_format: str = Field(default="json", description="Log format (json/text)")
    log_file: Optional[Path] = Field(default=None, description="Log file path")

    # Build Settings
    max_concurrent_builds: int = Field(default=3, description="Maximum concurrent builds")
    build_timeout: int = Field(default=3600, description="Build timeout in seconds")
    retry_attempts: int = Field(default=3, description="Number of retry attempts")
    retry_delay: int = Field(default=60, description="Delay between retries in seconds")

    # Container Registry
    registry_url: str = Field(default="docker.io", description="Container registry URL")
    registry_username: str = Field(default="", description="Registry username")
    registry_password: str = Field(default="", description="Registry password")

    # Dashboard
    dashboard_enabled: bool = Field(default=True, description="Enable dashboard")
    websocket_enabled: bool = Field(default=True, description="Enable WebSocket")

    @field_validator("log_file", mode="before")
    @classmethod
    def create_log_directory(cls, v: Optional[str]) -> Optional[Path]:
        """Create log directory if it doesn't exist."""
        if v:
            log_path = Path(v)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            return log_path
        return None

    @field_validator("podman_socket_path")
    @classmethod
    def detect_podman_socket(cls, v: str) -> str:
        """Auto-detect Podman socket path based on OS."""
        if v != "unix:///var/run/podman/podman.sock":
            return v

        # Try to detect the actual socket path
        import platform

        system = platform.system()

        if system == "Darwin":  # macOS
            user = os.getenv("USER", "")
            potential_paths = [
                f"/Users/{user}/.local/share/containers/podman/machine/podman-machine-default/podman.sock",
                "/var/run/podman/podman.sock",
            ]
        elif system == "Windows":
            return "npipe:////./pipe/podman-machine-default"
        else:  # Linux
            potential_paths = [
                "/run/podman/podman.sock",
                "/var/run/podman/podman.sock",
                f"/run/user/{os.getuid()}/podman/podman.sock",
            ]

        # Check which path exists
        for path in potential_paths:
            if path.startswith("unix://"):
                check_path = path.replace("unix://", "")
            else:
                check_path = path

            if os.path.exists(check_path):
                return f"unix://{check_path}" if not path.startswith("unix://") else path

        # Return default if none found
        return v

    def get_podman_connection_url(self) -> str:
        """Get the Podman connection URL for the current platform."""
        return self.podman_socket_path


# Global settings instance
settings = Settings()
