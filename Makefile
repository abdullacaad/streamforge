.PHONY: up down smoke test lint

up:
	docker compose up -d --build

down:
	docker compose down

smoke:
	bash scripts/smoke.sh

test:
	pytest -q

lint:
	ruff check .
	ruff format --check .
