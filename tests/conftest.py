"""Test configuration and fixtures."""
import asyncio
import os
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from poddeploy.db.database import get_db_session
from poddeploy.db.models import Base
from poddeploy.server.main import app

# Test database URL
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def test_db_engine():
    """Create test database engine."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        pool_pre_ping=True,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture
async def test_db_session(test_db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Create test database session."""
    async_session_maker = async_sessionmaker(
        test_db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session_maker() as session:
        yield session


@pytest.fixture
def client(test_db_session) -> TestClient:
    """Create test client."""

    async def override_get_db():
        yield test_db_session

    app.dependency_overrides[get_db_session] = override_get_db
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture
def sample_repository_data() -> dict:
    """Sample repository data for testing."""
    return {
        "name": "test/repo",
        "url": "https://github.com/test/repo.git",
        "default_branch": "main",
        "dockerfile_path": "Dockerfile",
        "context_path": ".",
        "image_name": "test/image",
        "auto_build": True,
        "auto_push": False,
    }


@pytest.fixture
def sample_build_data() -> dict:
    """Sample build data for testing."""
    return {
        "repository": "test/repo",
        "branch": "main",
        "commit_sha": "abc123def456",
        "image_tag": "test/image:latest",
        "commit_message": "Test commit",
        "author": "Test Author",
    }


@pytest.fixture
def sample_webhook_payload() -> dict:
    """Sample GitHub webhook payload for testing."""
    return {
        "ref": "refs/heads/main",
        "repository": {
            "full_name": "test/repo",
            "url": "https://github.com/test/repo",
        },
        "head_commit": {
            "id": "abc123def456",
            "message": "Test commit",
            "author": {"name": "Test Author", "email": "test@example.com"},
        },
        "commits": [
            {
                "id": "abc123def456",
                "message": "Test commit",
                "author": {"name": "Test Author"},
            }
        ],
    }
