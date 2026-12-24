.PHONY: install migrate seed dev test lint format requirements

install:
	uv sync

migrate:
	uv run python manage.py migrate

seed:
	uv run python manage.py seed_demo

dev: install migrate seed
	uv run python manage.py runserver

test:
	uv run pytest

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy .

format:
	uv run ruff check --fix .
	uv run ruff format .

requirements:
	uv export --no-dev --no-hashes --no-emit-project -o requirements.txt
