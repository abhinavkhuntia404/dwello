.PHONY: up down backend-test frontend-test backend-dev frontend-dev

up:
	docker compose up --build

down:
	docker compose down

backend-dev:
	cd apps/backend && uvicorn app.main:app --reload --port 8000

frontend-dev:
	cd apps/frontend && npm run dev

backend-test:
	cd apps/backend && pytest

frontend-test:
	cd apps/frontend && npm test
