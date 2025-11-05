"""Tests for Podman client."""
import pytest

from poddeploy.podman.client import CrossPlatformPodmanClient, PodmanConnectionError


class TestPodmanClient:
    """Test Podman client functionality."""

    @pytest.mark.asyncio
    async def test_client_initialization(self):
        """Test client initialization."""
        client = CrossPlatformPodmanClient()
        assert client is not None
        assert client.socket_path is not None

    @pytest.mark.asyncio
    async def test_async_context_manager(self):
        """Test async context manager."""
        try:
            async with CrossPlatformPodmanClient() as client:
                assert client is not None
        except PodmanConnectionError:
            # Expected if Podman is not running
            pytest.skip("Podman not available")

    def test_sync_context_manager(self):
        """Test sync context manager."""
        try:
            with CrossPlatformPodmanClient() as client:
                assert client is not None
        except PodmanConnectionError:
            # Expected if Podman is not running
            pytest.skip("Podman not available")

    @pytest.mark.asyncio
    async def test_ping_when_available(self):
        """Test ping when Podman is available."""
        try:
            async with CrossPlatformPodmanClient() as client:
                result = await client.aping()
                assert isinstance(result, bool)
        except PodmanConnectionError:
            pytest.skip("Podman not available")

    @pytest.mark.asyncio
    async def test_get_version(self):
        """Test getting Podman version."""
        try:
            async with CrossPlatformPodmanClient() as client:
                version = await client.aget_version()
                assert isinstance(version, dict)
                assert "Version" in version or "version" in version
        except PodmanConnectionError:
            pytest.skip("Podman not available")

    @pytest.mark.asyncio
    async def test_list_images(self):
        """Test listing images."""
        try:
            async with CrossPlatformPodmanClient() as client:
                images = await client.alist_images()
                assert isinstance(images, list)
        except PodmanConnectionError:
            pytest.skip("Podman not available")
