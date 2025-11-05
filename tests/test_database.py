"""Tests for database models and operations."""
import pytest
from sqlalchemy import select

from poddeploy.db.models import Build, BuildStatus, Repository


class TestDatabaseModels:
    """Test database models."""

    @pytest.mark.asyncio
    async def test_create_repository(self, test_db_session, sample_repository_data):
        """Test creating a repository."""
        repo = Repository(**sample_repository_data)
        test_db_session.add(repo)
        await test_db_session.commit()
        await test_db_session.refresh(repo)

        assert repo.id is not None
        assert repo.name == sample_repository_data["name"]
        assert repo.enabled is True

    @pytest.mark.asyncio
    async def test_create_build(self, test_db_session, sample_build_data):
        """Test creating a build."""
        build = Build(
            build_id="test-build-123",
            **sample_build_data,
            status=BuildStatus.PENDING,
        )
        test_db_session.add(build)
        await test_db_session.commit()
        await test_db_session.refresh(build)

        assert build.id is not None
        assert build.build_id == "test-build-123"
        assert build.status == BuildStatus.PENDING

    @pytest.mark.asyncio
    async def test_query_builds(self, test_db_session, sample_build_data):
        """Test querying builds."""
        # Create test builds
        for i in range(5):
            build = Build(
                build_id=f"test-build-{i}",
                **sample_build_data,
                status=BuildStatus.SUCCESS if i % 2 == 0 else BuildStatus.FAILED,
            )
            test_db_session.add(build)

        await test_db_session.commit()

        # Query all builds
        result = await test_db_session.execute(select(Build))
        builds = result.scalars().all()
        assert len(builds) == 5

        # Query successful builds
        result = await test_db_session.execute(
            select(Build).where(Build.status == BuildStatus.SUCCESS)
        )
        success_builds = result.scalars().all()
        assert len(success_builds) == 3

    @pytest.mark.asyncio
    async def test_update_build_status(self, test_db_session, sample_build_data):
        """Test updating build status."""
        build = Build(
            build_id="test-build-update",
            **sample_build_data,
            status=BuildStatus.QUEUED,
        )
        test_db_session.add(build)
        await test_db_session.commit()

        # Update status
        build.status = BuildStatus.IN_PROGRESS
        await test_db_session.commit()

        # Verify update
        result = await test_db_session.execute(
            select(Build).where(Build.build_id == "test-build-update")
        )
        updated_build = result.scalar_one()
        assert updated_build.status == BuildStatus.IN_PROGRESS
