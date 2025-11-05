"""Celery worker entry point."""
from poddeploy.logging_config import setup_logging
from poddeploy.pipeline.tasks import celery_app

setup_logging()


def main() -> None:
    """Run Celery worker."""
    celery_app.worker_main(
        [
            "worker",
            "--loglevel=info",
            "--concurrency=4",
            f"--max-tasks-per-child=50",
        ]
    )


if __name__ == "__main__":
    main()
