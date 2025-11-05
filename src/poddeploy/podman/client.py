"""Podman API client for cross-platform container operations."""
import asyncio
import platform
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx
from podman import PodmanClient

from poddeploy.config import settings
from poddeploy.logging_config import get_logger

logger = get_logger(__name__)


class PodmanAPIError(Exception):
    """Base exception for Podman API errors."""

    pass


class PodmanConnectionError(PodmanAPIError):
    """Raised when connection to Podman fails."""

    pass


class PodmanBuildError(PodmanAPIError):
    """Raised when image build fails."""

    pass


class PodmanPushError(PodmanAPIError):
    """Raised when image push fails."""

    pass


class CrossPlatformPodmanClient:
    """Cross-platform Podman API client.

    Handles platform-specific socket paths and connection methods
    for macOS, Linux, and Windows.
    """

    def __init__(self, socket_path: Optional[str] = None):
        """Initialize Podman client.

        Args:
            socket_path: Custom socket path, uses config default if None
        """
        self.socket_path = socket_path or settings.get_podman_connection_url()
        self.system = platform.system()
        self._client: Optional[PodmanClient] = None
        self._http_client: Optional[httpx.AsyncClient] = None
        logger.info(
            "Initializing Podman client",
            socket_path=self.socket_path,
            system=self.system,
        )

    def __enter__(self) -> "CrossPlatformPodmanClient":
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.close()

    async def __aenter__(self) -> "CrossPlatformPodmanClient":
        """Async context manager entry."""
        await self.aconnect()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit."""
        await self.aclose()

    def connect(self) -> None:
        """Establish connection to Podman."""
        try:
            # Extract socket path from URL
            base_url = self.socket_path
            if base_url.startswith("unix://"):
                base_url = self.socket_path

            self._client = PodmanClient(base_url=base_url)
            # Test connection
            self._client.ping()
            logger.info("Connected to Podman", version=self._client.version())
        except Exception as e:
            logger.error("Failed to connect to Podman", error=str(e))
            raise PodmanConnectionError(f"Failed to connect to Podman: {e}") from e

    async def aconnect(self) -> None:
        """Establish async connection to Podman."""
        try:
            # For async operations, we'll use httpx with Unix socket support
            if self.socket_path.startswith("unix://"):
                socket_path = self.socket_path.replace("unix://", "")
                transport = httpx.AsyncHTTPTransport(uds=socket_path)
                self._http_client = httpx.AsyncClient(
                    transport=transport,
                    base_url="http://localhost",
                    timeout=60.0,
                )
            elif self.socket_path.startswith("npipe://"):
                # Windows named pipe support
                # Note: httpx doesn't natively support named pipes,
                # we'll use the sync client for Windows
                self.connect()
                return
            else:
                # Regular HTTP connection
                self._http_client = httpx.AsyncClient(
                    base_url=self.socket_path,
                    timeout=60.0,
                )

            # Test connection
            response = await self._http_client.get("/v4.0.0/libpod/_ping")
            response.raise_for_status()
            logger.info("Async connection to Podman established")
        except Exception as e:
            logger.error("Failed to establish async connection to Podman", error=str(e))
            raise PodmanConnectionError(f"Failed to connect to Podman: {e}") from e

    def close(self) -> None:
        """Close Podman connection."""
        if self._client:
            self._client.close()
            self._client = None
            logger.info("Podman connection closed")

    async def aclose(self) -> None:
        """Close async Podman connection."""
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None
            logger.info("Async Podman connection closed")

    def ping(self) -> bool:
        """Ping Podman to check connection.

        Returns:
            True if Podman is reachable
        """
        try:
            if not self._client:
                self.connect()
            result = self._client.ping()
            return result == "OK"
        except Exception as e:
            logger.error("Podman ping failed", error=str(e))
            return False

    async def aping(self) -> bool:
        """Async ping Podman to check connection.

        Returns:
            True if Podman is reachable
        """
        try:
            if not self._http_client:
                await self.aconnect()
            response = await self._http_client.get("/v4.0.0/libpod/_ping")
            return response.status_code == 200
        except Exception as e:
            logger.error("Async Podman ping failed", error=str(e))
            return False

    def get_version(self) -> Dict[str, Any]:
        """Get Podman version information.

        Returns:
            Dictionary containing version information
        """
        if not self._client:
            self.connect()
        return self._client.version()

    async def aget_version(self) -> Dict[str, Any]:
        """Get Podman version information asynchronously.

        Returns:
            Dictionary containing version information
        """
        if not self._http_client:
            await self.aconnect()
        response = await self._http_client.get("/v4.0.0/libpod/version")
        response.raise_for_status()
        return response.json()

    def list_images(self) -> List[Dict[str, Any]]:
        """List all images.

        Returns:
            List of image information dictionaries
        """
        if not self._client:
            self.connect()

        images = self._client.images.list()
        return [
            {
                "id": img.id,
                "tags": img.tags,
                "created": img.attrs.get("Created"),
                "size": img.attrs.get("Size"),
            }
            for img in images
        ]

    async def alist_images(self) -> List[Dict[str, Any]]:
        """List all images asynchronously.

        Returns:
            List of image information dictionaries
        """
        if not self._http_client:
            await self.aconnect()

        response = await self._http_client.get("/v4.0.0/libpod/images/json")
        response.raise_for_status()
        return response.json()

    def build_image(
        self,
        path: str,
        tag: str,
        dockerfile: str = "Dockerfile",
        buildargs: Optional[Dict[str, str]] = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """Build an image from a Dockerfile.

        Args:
            path: Path to build context
            tag: Image tag
            dockerfile: Dockerfile name
            buildargs: Build arguments

        Yields:
            Build progress information

        Raises:
            PodmanBuildError: If build fails
        """
        if not self._client:
            self.connect()

        try:
            logger.info("Starting image build", tag=tag, path=path)

            # Use the images.build method
            image, build_logs = self._client.images.build(
                path=path,
                tag=tag,
                dockerfile=dockerfile,
                buildargs=buildargs or {},
                rm=True,
            )

            for log in build_logs:
                if isinstance(log, dict):
                    yield log
                elif isinstance(log, str):
                    yield {"stream": log}

            logger.info("Image build completed", tag=tag, image_id=image.id)
            yield {"stream": f"Successfully built {image.id}\n"}
            yield {"stream": f"Successfully tagged {tag}\n"}

        except Exception as e:
            logger.error("Image build failed", tag=tag, error=str(e))
            raise PodmanBuildError(f"Failed to build image {tag}: {e}") from e

    async def abuild_image(
        self,
        path: str,
        tag: str,
        dockerfile: str = "Dockerfile",
        buildargs: Optional[Dict[str, str]] = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """Build an image asynchronously.

        Args:
            path: Path to build context
            tag: Image tag
            dockerfile: Dockerfile name
            buildargs: Build arguments

        Yields:
            Build progress information

        Raises:
            PodmanBuildError: If build fails
        """
        if not self._http_client:
            await self.aconnect()

        try:
            logger.info("Starting async image build", tag=tag, path=path)

            # Prepare build parameters
            params = {
                "dockerfile": dockerfile,
                "t": tag,
                "rm": "true",
            }

            if buildargs:
                import json

                params["buildargs"] = json.dumps(buildargs)

            # Stream build output
            async with self._http_client.stream(
                "POST",
                "/v4.0.0/libpod/build",
                params=params,
                timeout=settings.build_timeout,
            ) as response:
                response.raise_for_status()

                async for line in response.aiter_lines():
                    if line:
                        import json

                        try:
                            data = json.loads(line)
                            yield data
                        except json.JSONDecodeError:
                            yield {"stream": line + "\n"}

            logger.info("Async image build completed", tag=tag)

        except Exception as e:
            logger.error("Async image build failed", tag=tag, error=str(e))
            raise PodmanBuildError(f"Failed to build image {tag}: {e}") from e

    def push_image(
        self,
        image: str,
        registry: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
    ) -> None:
        """Push an image to a registry.

        Args:
            image: Image name/tag to push
            registry: Registry URL
            username: Registry username
            password: Registry password

        Raises:
            PodmanPushError: If push fails
        """
        if not self._client:
            self.connect()

        try:
            logger.info("Pushing image", image=image, registry=registry)

            # Get image object
            img = self._client.images.get(image)

            # Set up authentication if provided
            auth_config = None
            if username and password:
                auth_config = {"username": username, "password": password}

            # Push image
            result = img.push(repository=image, auth_config=auth_config)

            logger.info("Image pushed successfully", image=image, result=result)

        except Exception as e:
            logger.error("Image push failed", image=image, error=str(e))
            raise PodmanPushError(f"Failed to push image {image}: {e}") from e

    async def apush_image(
        self,
        image: str,
        registry: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
    ) -> None:
        """Push an image to a registry asynchronously.

        Args:
            image: Image name/tag to push
            registry: Registry URL
            username: Registry username
            password: Registry password

        Raises:
            PodmanPushError: If push fails
        """
        if not self._http_client:
            await self.aconnect()

        try:
            logger.info("Pushing image asynchronously", image=image, registry=registry)

            # Prepare authentication header
            headers = {}
            if username and password:
                import base64
                import json

                auth_dict = {"username": username, "password": password}
                auth_json = json.dumps(auth_dict)
                auth_b64 = base64.b64encode(auth_json.encode()).decode()
                headers["X-Registry-Auth"] = auth_b64

            # Push image
            params = {"destination": image}
            response = await self._http_client.post(
                f"/v4.0.0/libpod/images/{image}/push",
                params=params,
                headers=headers,
                timeout=settings.build_timeout,
            )
            response.raise_for_status()

            logger.info("Image pushed successfully", image=image)

        except Exception as e:
            logger.error("Async image push failed", image=image, error=str(e))
            raise PodmanPushError(f"Failed to push image {image}: {e}") from e

    def remove_image(self, image: str, force: bool = False) -> None:
        """Remove an image.

        Args:
            image: Image name/tag/ID to remove
            force: Force removal

        Raises:
            PodmanAPIError: If removal fails
        """
        if not self._client:
            self.connect()

        try:
            logger.info("Removing image", image=image, force=force)
            img = self._client.images.get(image)
            img.remove(force=force)
            logger.info("Image removed successfully", image=image)
        except Exception as e:
            logger.error("Image removal failed", image=image, error=str(e))
            raise PodmanAPIError(f"Failed to remove image {image}: {e}") from e

    async def aremove_image(self, image: str, force: bool = False) -> None:
        """Remove an image asynchronously.

        Args:
            image: Image name/tag/ID to remove
            force: Force removal

        Raises:
            PodmanAPIError: If removal fails
        """
        if not self._http_client:
            await self.aconnect()

        try:
            logger.info("Removing image asynchronously", image=image, force=force)
            params = {"force": str(force).lower()}
            response = await self._http_client.delete(
                f"/v4.0.0/libpod/images/{image}",
                params=params,
            )
            response.raise_for_status()
            logger.info("Image removed successfully", image=image)
        except Exception as e:
            logger.error("Async image removal failed", image=image, error=str(e))
            raise PodmanAPIError(f"Failed to remove image {image}: {e}") from e
