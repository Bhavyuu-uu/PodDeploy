"""Tests for API endpoints."""
import pytest
from fastapi.testclient import TestClient

from poddeploy.db.models import Repository


class TestBuildAPI:
    """Test build API endpoints."""

    def test_list_builds_empty(self, client: TestClient):
        """Test listing builds when empty."""
        response = client.get("/api/v1/builds")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_build(self, client: TestClient, sample_build_data, test_db_session):
        """Test creating a build via API."""
        response = client.post("/api/v1/builds/", json=sample_build_data)
        assert response.status_code == 201
        data = response.json()
        assert "build_id" in data
        assert data["repository"] == sample_build_data["repository"]
        assert data["status"] == "queued"

    def test_get_build_not_found(self, client: TestClient):
        """Test getting non-existent build."""
        response = client.get("/api/v1/builds/nonexistent")
        assert response.status_code == 404


class TestRepositoryAPI:
    """Test repository API endpoints."""

    def test_list_repositories_empty(self, client: TestClient):
        """Test listing repositories when empty."""
        response = client.get("/api/v1/repositories")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_repository(self, client: TestClient, sample_repository_data):
        """Test creating a repository."""
        response = client.post("/api/v1/repositories/", json=sample_repository_data)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == sample_repository_data["name"]
        assert data["enabled"] is True

    def test_create_duplicate_repository(self, client: TestClient, sample_repository_data):
        """Test creating duplicate repository."""
        # Create first repository
        client.post("/api/v1/repositories/", json=sample_repository_data)

        # Try to create duplicate
        response = client.post("/api/v1/repositories/", json=sample_repository_data)
        assert response.status_code == 400

    def test_get_repository(self, client: TestClient, sample_repository_data):
        """Test getting repository details."""
        # Create repository
        create_response = client.post("/api/v1/repositories/", json=sample_repository_data)
        assert create_response.status_code == 201

        # Get repository
        response = client.get(f"/api/v1/repositories/{sample_repository_data['name']}")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == sample_repository_data["name"]

    def test_update_repository(self, client: TestClient, sample_repository_data):
        """Test updating repository."""
        # Create repository
        client.post("/api/v1/repositories/", json=sample_repository_data)

        # Update repository
        update_data = {"auto_build": False, "enabled": False}
        response = client.patch(
            f"/api/v1/repositories/{sample_repository_data['name']}", json=update_data
        )
        assert response.status_code == 200
        data = response.json()
        assert data["auto_build"] is False
        assert data["enabled"] is False

    def test_delete_repository(self, client: TestClient, sample_repository_data):
        """Test deleting repository."""
        # Create repository
        client.post("/api/v1/repositories/", json=sample_repository_data)

        # Delete repository
        response = client.delete(f"/api/v1/repositories/{sample_repository_data['name']}")
        assert response.status_code == 204

        # Verify deletion
        get_response = client.get(f"/api/v1/repositories/{sample_repository_data['name']}")
        assert get_response.status_code == 404


class TestHealthAPI:
    """Test health check endpoints."""

    def test_root_endpoint(self, client: TestClient):
        """Test root endpoint."""
        response = client.get("/")
        assert response.status_code == 200

    def test_health_endpoint(self, client: TestClient):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code in [200, 503]
        data = response.json()
        assert "status" in data
        assert "checks" in data

    def test_metrics_endpoint(self, client: TestClient):
        """Test metrics endpoint."""
        response = client.get("/metrics")
        assert response.status_code in [200, 404]  # 404 if metrics disabled
