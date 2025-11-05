"""CLI commands for PodDeploy."""
import asyncio
from typing import Optional

import click
from rich.console import Console
from rich.table import Table

from poddeploy import __version__
from poddeploy.config import settings
from poddeploy.db import get_db
from poddeploy.logging_config import setup_logging

console = Console()


@click.group()
@click.version_option(version=__version__)
@click.pass_context
def cli(ctx: click.Context) -> None:
    """PodDeploy - Automated Podman container build and deployment system."""
    setup_logging()
    ctx.ensure_object(dict)


@cli.command()
@click.option("--host", default=None, help="Server host")
@click.option("--port", type=int, default=None, help="Server port")
@click.option("--reload/--no-reload", default=None, help="Enable auto-reload")
def server(host: Optional[str], port: Optional[int], reload: Optional[bool]) -> None:
    """Start the PodDeploy server."""
    import uvicorn

    from poddeploy.server.main import app

    uvicorn.run(
        "poddeploy.server.main:app",
        host=host or settings.host,
        port=port or settings.port,
        reload=reload if reload is not None else settings.debug,
        log_level=settings.log_level.lower(),
    )


@cli.command()
def worker() -> None:
    """Start the Celery worker."""
    from poddeploy.pipeline.tasks import celery_app

    console.print("[bold green]Starting Celery worker...[/bold green]")
    celery_app.worker_main(["worker", "--loglevel=info", "--concurrency=4"])


@cli.group()
def build() -> None:
    """Build management commands."""
    pass


@build.command("list")
@click.option("--repository", help="Filter by repository")
@click.option("--status", help="Filter by status")
@click.option("--limit", type=int, default=20, help="Number of results")
def list_builds(repository: Optional[str], status: Optional[str], limit: int) -> None:
    """List builds."""

    async def _list_builds() -> None:
        from sqlalchemy import select

        from poddeploy.db import Build, BuildStatus

        async with get_db() as session:
            query = select(Build).order_by(Build.created_at.desc()).limit(limit)

            if repository:
                query = query.where(Build.repository == repository)

            if status:
                try:
                    status_enum = BuildStatus(status)
                    query = query.where(Build.status == status_enum)
                except ValueError:
                    console.print(f"[red]Invalid status: {status}[/red]")
                    return

            result = await session.execute(query)
            builds = result.scalars().all()

            if not builds:
                console.print("[yellow]No builds found[/yellow]")
                return

            table = Table(title="Builds")
            table.add_column("Build ID", style="cyan")
            table.add_column("Repository", style="magenta")
            table.add_column("Branch", style="green")
            table.add_column("Commit", style="blue")
            table.add_column("Status", style="yellow")
            table.add_column("Duration", style="white")

            for build in builds:
                duration = (
                    f"{build.duration_seconds}s" if build.duration_seconds else "-"
                )
                table.add_row(
                    build.build_id[:8],
                    build.repository,
                    build.branch,
                    build.commit_sha[:8],
                    build.status.value,
                    duration,
                )

            console.print(table)

    asyncio.run(_list_builds())


@build.command("show")
@click.argument("build_id")
def show_build(build_id: str) -> None:
    """Show build details."""

    async def _show_build() -> None:
        from sqlalchemy import select

        from poddeploy.db import Build

        async with get_db() as session:
            result = await session.execute(select(Build).where(Build.build_id == build_id))
            build = result.scalar_one_or_none()

            if not build:
                console.print(f"[red]Build {build_id} not found[/red]")
                return

            console.print("\n[bold]Build Details[/bold]")
            console.print(f"ID: {build.build_id}")
            console.print(f"Repository: {build.repository}")
            console.print(f"Branch: {build.branch}")
            console.print(f"Commit: {build.commit_sha}")
            console.print(f"Status: {build.status.value}")
            console.print(f"Image Tag: {build.image_tag}")

            if build.image_id:
                console.print(f"Image ID: {build.image_id}")

            if build.started_at:
                console.print(f"Started: {build.started_at}")

            if build.completed_at:
                console.print(f"Completed: {build.completed_at}")

            if build.duration_seconds:
                console.print(f"Duration: {build.duration_seconds}s")

            if build.error_message:
                console.print(f"\n[red]Error: {build.error_message}[/red]")

            if build.build_log:
                console.print("\n[bold]Build Log:[/bold]")
                console.print(build.build_log)

    asyncio.run(_show_build())


@build.command("trigger")
@click.option("--repository", required=True, help="Repository name")
@click.option("--branch", required=True, help="Branch name")
@click.option("--commit", required=True, help="Commit SHA")
@click.option("--tag", required=True, help="Image tag")
def trigger_build(repository: str, branch: str, commit: str, tag: str) -> None:
    """Trigger a new build."""

    async def _trigger_build() -> None:
        from poddeploy.pipeline import trigger_build as trigger

        async with get_db() as session:
            try:
                build_id = await trigger(
                    repository=repository,
                    branch=branch,
                    commit_sha=commit,
                    image_tag=tag,
                    session=session,
                )
                console.print(f"[green]Build triggered: {build_id}[/green]")
            except Exception as e:
                console.print(f"[red]Failed to trigger build: {e}[/red]")

    asyncio.run(_trigger_build())


@build.command("cancel")
@click.argument("build_id")
def cancel_build(build_id: str) -> None:
    """Cancel a build."""

    async def _cancel_build() -> None:
        from poddeploy.pipeline import cancel_build as cancel

        async with get_db() as session:
            try:
                success = await cancel(build_id, session)
                if success:
                    console.print(f"[green]Build {build_id} cancelled[/green]")
                else:
                    console.print(f"[yellow]Build {build_id} cannot be cancelled[/yellow]")
            except Exception as e:
                console.print(f"[red]Failed to cancel build: {e}[/red]")

    asyncio.run(_cancel_build())


@cli.group()
def repo() -> None:
    """Repository management commands."""
    pass


@repo.command("list")
def list_repos() -> None:
    """List repositories."""

    async def _list_repos() -> None:
        from sqlalchemy import select

        from poddeploy.db import Repository

        async with get_db() as session:
            result = await session.execute(select(Repository).order_by(Repository.name))
            repos = result.scalars().all()

            if not repos:
                console.print("[yellow]No repositories configured[/yellow]")
                return

            table = Table(title="Repositories")
            table.add_column("Name", style="cyan")
            table.add_column("Image", style="magenta")
            table.add_column("Auto Build", style="green")
            table.add_column("Auto Push", style="blue")
            table.add_column("Enabled", style="yellow")

            for repo in repos:
                table.add_row(
                    repo.name,
                    repo.image_name,
                    "✓" if repo.auto_build else "✗",
                    "✓" if repo.auto_push else "✗",
                    "✓" if repo.enabled else "✗",
                )

            console.print(table)

    asyncio.run(_list_repos())


@repo.command("add")
@click.option("--name", required=True, help="Repository name (owner/repo)")
@click.option("--url", required=True, help="Repository URL")
@click.option("--image", required=True, help="Image name")
@click.option("--branch", default="main", help="Default branch")
def add_repo(name: str, url: str, image: str, branch: str) -> None:
    """Add a new repository."""

    async def _add_repo() -> None:
        from poddeploy.db import Repository

        async with get_db() as session:
            try:
                repo = Repository(
                    name=name,
                    url=url,
                    image_name=image,
                    default_branch=branch,
                )
                session.add(repo)
                await session.commit()
                console.print(f"[green]Repository {name} added[/green]")
            except Exception as e:
                console.print(f"[red]Failed to add repository: {e}[/red]")

    asyncio.run(_add_repo())


@repo.command("remove")
@click.argument("name")
@click.confirmation_option(prompt="Are you sure you want to delete this repository?")
def remove_repo(name: str) -> None:
    """Remove a repository."""

    async def _remove_repo() -> None:
        from sqlalchemy import select

        from poddeploy.db import Repository

        async with get_db() as session:
            try:
                result = await session.execute(
                    select(Repository).where(Repository.name == name)
                )
                repo = result.scalar_one_or_none()

                if not repo:
                    console.print(f"[red]Repository {name} not found[/red]")
                    return

                await session.delete(repo)
                await session.commit()
                console.print(f"[green]Repository {name} removed[/green]")
            except Exception as e:
                console.print(f"[red]Failed to remove repository: {e}[/red]")

    asyncio.run(_remove_repo())


@cli.command()
def status() -> None:
    """Show system status."""

    async def _status() -> None:
        from poddeploy.monitoring.health import get_system_health

        health = await get_system_health()

        console.print("\n[bold]PodDeploy System Status[/bold]\n")
        console.print(f"Overall: [{'green' if health['status'] == 'healthy' else 'red'}]{health['status']}[/]")
        console.print(f"Version: {__version__}\n")

        console.print("[bold]Components:[/bold]")
        for component, check in health["checks"].items():
            status_color = "green" if check["status"] == "healthy" else "red"
            console.print(f"  {component}: [{status_color}]{check['status']}[/] - {check['message']}")

    asyncio.run(_status())


@cli.command()
def init() -> None:
    """Initialize the database."""

    async def _init() -> None:
        from poddeploy.db import init_db

        try:
            await init_db()
            console.print("[green]Database initialized successfully[/green]")
        except Exception as e:
            console.print(f"[red]Failed to initialize database: {e}[/red]")

    asyncio.run(_init())


if __name__ == "__main__":
    cli()
