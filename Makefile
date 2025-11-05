# Makefile for PodDeploy

.PHONY: help install dev-install test coverage lint format clean run docker-build docker-up docker-down

help:
	@echo "PodDeploy Development Commands"
	@echo "==============================="
	@echo "make install        - Install production dependencies"
	@echo "make dev-install    - Install development dependencies"
	@echo "make test           - Run test suite"
	@echo "make coverage       - Run tests with coverage report"
	@echo "make lint           - Run linters"
	@echo "make format         - Format code"
	@echo "make clean          - Clean build artifacts"
	@echo "make run            - Run development server"
	@echo "make worker         - Run Celery worker"
	@echo "make docker-build   - Build Docker image"
	@echo "make docker-up      - Start Docker Compose services"
	@echo "make docker-down    - Stop Docker Compose services"

install:
	pip install -e .

dev-install:
	pip install -e ".[dev]"

test:
	pytest tests/ -v

coverage:
	pytest tests/ --cov=src/poddeploy --cov-report=html --cov-report=term-missing

lint:
	ruff check src/ tests/
	mypy src/

format:
	black src/ tests/
	ruff check --fix src/ tests/

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf build/ dist/ htmlcov/ .coverage .pytest_cache/

run:
	poddeploy server --reload

worker:
	poddeploy worker

docker-build:
	docker build -t poddeploy:latest .

docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f
