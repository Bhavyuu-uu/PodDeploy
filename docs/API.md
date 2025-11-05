# PodDeploy API Documentation

## Overview

PodDeploy provides a RESTful API for managing container builds, repositories, and webhooks.

**Base URL:** `http://localhost:8080/api/v1`

**Authentication:** API Key in header `X-API-Key: your-api-key`

## Builds API

### List Builds

Get a list of builds with optional filtering.

**Endpoint:** `GET /builds`

**Query Parameters:**
- `repository` (optional): Filter by repository name
- `status` (optional): Filter by status (pending, queued, in_progress, success, failed, cancelled)
- `limit` (optional): Maximum results (default: 50, max: 100)
- `offset` (optional): Pagination offset (default: 0)

**Example Request:**
```bash
curl -H "X-API-Key: your-api-key" \
  "http://localhost:8080/api/v1/builds?repository=myorg/myrepo&status=success&limit=10"
```

**Example Response:**
```json
[
  {
    "build_id": "abc123",
    "repository": "myorg/myrepo",
    "branch": "main",
    "commit_sha": "def456",
    "image_tag": "myorg/myimage:latest",
    "status": "success",
    "started_at": "2025-11-02T10:00:00Z",
    "completed_at": "2025-11-02T10:05:30Z",
    "duration_seconds": 330,
    "error_message": null,
    "pushed": true
  }
]
```

### Create Build

Trigger a new build manually.

**Endpoint:** `POST /builds`

**Request Body:**
```json
{
  "repository": "myorg/myrepo",
  "branch": "main",
  "commit_sha": "abc123def456",
  "image_tag": "myorg/myimage:v1.0.0",
  "commit_message": "Add new feature",
  "author": "John Doe",
  "dockerfile_path": "Dockerfile",
  "context_path": ".",
  "build_args": {
    "BUILD_VERSION": "1.0.0"
  }
}
```

**Example Response:**
```json
{
  "build_id": "xyz789",
  "repository": "myorg/myrepo",
  "branch": "main",
  "commit_sha": "abc123def456",
  "image_tag": "myorg/myimage:v1.0.0",
  "status": "queued",
  "pushed": false
}
```

### Get Build Details

Get detailed information about a specific build.

**Endpoint:** `GET /builds/{build_id}`

**Example Response:**
```json
{
  "build_id": "abc123",
  "repository": "myorg/myrepo",
  "branch": "main",
  "commit_sha": "def456",
  "image_tag": "myorg/myimage:latest",
  "status": "success",
  "started_at": "2025-11-02T10:00:00Z",
  "completed_at": "2025-11-02T10:05:30Z",
  "duration_seconds": 330,
  "error_message": null,
  "pushed": true,
  "build_log": "Step 1/5 : FROM python:3.11...",
  "commit_message": "Add new feature",
  "author": "John Doe",
  "dockerfile_path": "Dockerfile",
  "context_path": ".",
  "build_args": {"BUILD_VERSION": "1.0.0"},
  "retry_count": 0,
  "max_retries": 3,
  "image_id": "sha256:abc123",
  "created_at": "2025-11-02T09:59:00Z",
  "updated_at": "2025-11-02T10:05:30Z"
}
```

### Get Build Logs

Get build logs for a specific build.

**Endpoint:** `GET /builds/{build_id}/logs`

**Example Response:**
```json
{
  "build_id": "abc123",
  "logs": "Step 1/5 : FROM python:3.11\nStep 2/5 : WORKDIR /app\n...",
  "status": "success"
}
```

### Cancel Build

Cancel a running or queued build.

**Endpoint:** `POST /builds/{build_id}/cancel`

**Example Response:**
```json
{
  "status": "success",
  "message": "Build abc123 cancelled"
}
```

## Repositories API

### List Repositories

Get all configured repositories.

**Endpoint:** `GET /repositories`

**Query Parameters:**
- `enabled` (optional): Filter by enabled status (true/false)

**Example Response:**
```json
[
  {
    "id": 1,
    "name": "myorg/myrepo",
    "url": "https://github.com/myorg/myrepo.git",
    "default_branch": "main",
    "dockerfile_path": "Dockerfile",
    "context_path": ".",
    "image_name": "myorg/myimage",
    "registry_url": "docker.io",
    "webhook_enabled": true,
    "auto_build": true,
    "auto_push": true,
    "build_on_branches": ["main", "develop"],
    "build_on_tags": true,
    "build_timeout": 3600,
    "retry_attempts": 3,
    "enabled": true,
    "created_at": "2025-11-01T12:00:00Z",
    "updated_at": "2025-11-01T12:00:00Z"
  }
]
```

### Create Repository

Add a new repository configuration.

**Endpoint:** `POST /repositories`

**Request Body:**
```json
{
  "name": "myorg/myrepo",
  "url": "https://github.com/myorg/myrepo.git",
  "default_branch": "main",
  "dockerfile_path": "Dockerfile",
  "context_path": ".",
  "image_name": "myorg/myimage",
  "registry_url": "docker.io",
  "webhook_secret": "optional-webhook-secret",
  "webhook_enabled": true,
  "auto_build": true,
  "auto_push": true,
  "build_on_branches": ["main", "develop"],
  "build_on_tags": true,
  "build_args": {
    "ENV": "production"
  },
  "build_timeout": 3600,
  "retry_attempts": 3
}
```

### Get Repository

Get details of a specific repository.

**Endpoint:** `GET /repositories/{name}`

**Note:** Use URL encoding for repository names (e.g., `myorg%2Fmyrepo`)

### Update Repository

Update repository configuration.

**Endpoint:** `PATCH /repositories/{name}`

**Request Body:**
```json
{
  "auto_build": false,
  "enabled": true,
  "build_on_branches": ["main"]
}
```

### Delete Repository

Remove a repository configuration.

**Endpoint:** `DELETE /repositories/{name}`

**Response:** 204 No Content

## Webhooks API

### GitHub Webhook

Receive GitHub webhook events.

**Endpoint:** `POST /webhooks/github`

**Headers:**
- `X-GitHub-Event`: Event type (push, create, etc.)
- `X-Hub-Signature-256`: HMAC signature

**Request Body:** GitHub webhook payload

**Example Response:**
```json
{
  "status": "success",
  "event_type": "push",
  "repository": "myorg/myrepo",
  "build_id": "abc123"
}
```

## System Endpoints

### Health Check

Check system health status.

**Endpoint:** `GET /health`

**Example Response:**
```json
{
  "status": "healthy",
  "checks": {
    "database": {
      "status": "healthy",
      "message": "Database connection OK"
    },
    "podman": {
      "status": "healthy",
      "message": "Podman connection OK",
      "version": "4.7.0"
    },
    "redis": {
      "status": "healthy",
      "message": "Redis connection OK"
    }
  },
  "version": "development"
}
```

### Metrics

Get Prometheus metrics.

**Endpoint:** `GET /metrics`

**Response:** Prometheus text format

## Error Responses

All endpoints may return the following error responses:

### 400 Bad Request
```json
{
  "detail": "Invalid status: invalid_status"
}
```

### 404 Not Found
```json
{
  "detail": "Build abc123 not found"
}
```

### 500 Internal Server Error
```json
{
  "detail": "Failed to create build: error message"
}
```

## Rate Limiting

Currently no rate limiting is implemented. Consider implementing rate limiting in production environments.

## Pagination

List endpoints support pagination using `limit` and `offset` parameters:

```bash
# First page (10 items)
GET /builds?limit=10&offset=0

# Second page (10 items)
GET /builds?limit=10&offset=10
```

## Filtering

Build and repository list endpoints support filtering:

```bash
# Filter builds by repository
GET /builds?repository=myorg/myrepo

# Filter builds by status
GET /builds?status=success

# Combine filters
GET /builds?repository=myorg/myrepo&status=failed

# Filter repositories by enabled status
GET /repositories?enabled=true
```

## WebSocket (Future)

Real-time build updates via WebSocket will be available in future versions at `ws://localhost:8080/ws/builds/{build_id}`
