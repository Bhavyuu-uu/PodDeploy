"""Prometheus metrics for monitoring."""
from prometheus_client import Counter, Gauge, Histogram, Info

from poddeploy import __version__

# Application info
app_info = Info("poddeploy_info", "PodDeploy application information")
app_info.info({"version": __version__})

# Build metrics
builds_total = Counter(
    "poddeploy_builds_total",
    "Total number of builds",
    ["repository", "status"],
)

builds_duration_seconds = Histogram(
    "poddeploy_build_duration_seconds",
    "Build duration in seconds",
    ["repository", "status"],
    buckets=[30, 60, 120, 300, 600, 1200, 1800, 3600],
)

builds_in_progress = Gauge(
    "poddeploy_builds_in_progress",
    "Number of builds currently in progress",
)

builds_queued = Gauge(
    "poddeploy_builds_queued",
    "Number of builds in queue",
)

# Webhook metrics
webhooks_received_total = Counter(
    "poddeploy_webhooks_received_total",
    "Total number of webhooks received",
    ["event_type", "repository"],
)

webhooks_processed_total = Counter(
    "poddeploy_webhooks_processed_total",
    "Total number of webhooks processed",
    ["event_type", "status"],
)

# Podman metrics
podman_operations_total = Counter(
    "poddeploy_podman_operations_total",
    "Total number of Podman operations",
    ["operation", "status"],
)

podman_operation_duration_seconds = Histogram(
    "poddeploy_podman_operation_duration_seconds",
    "Podman operation duration in seconds",
    ["operation"],
    buckets=[1, 5, 10, 30, 60, 120, 300, 600],
)

# System metrics
active_connections = Gauge(
    "poddeploy_active_connections",
    "Number of active WebSocket connections",
)

errors_total = Counter(
    "poddeploy_errors_total",
    "Total number of errors",
    ["component", "error_type"],
)
