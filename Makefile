.PHONY: backend frontend test lint migrate migration

backend:
	uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8080

frontend:
	cd frontend && npm run dev

test:
	pytest tests/platform

lint:
	ruff check backend tests/platform

migrate:
	alembic upgrade head

migration:
	alembic revision --autogenerate -m "$(message)"
