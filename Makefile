.PHONY: up down api web worker test

up:
	docker compose up --build

down:
	docker compose down

api:
	cd services/api && uvicorn app.main:app --reload --port 8000

worker:
	cd services/worker && python -m app.main

web:
	cd apps/web && npm run dev

test:
	cd services/api && pytest
	cd services/worker && pytest
