.PHONY: install api web test build docker

install:            ## one-time setup
	cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
	cd frontend && npm ci

api:                ## backend with auto-reload on :8000
	cd backend && . .venv/bin/activate && uvicorn --factory server.main:create_default_app --reload --port 8000

web:                ## frontend dev server on :5173 (proxies /api to :8000)
	cd frontend && npm run dev

test:
	cd backend && . .venv/bin/activate && python -m pytest -q tests
	cd frontend && npm test && npm run build

build:              ## production UI bundle, served by the backend
	cd frontend && npm run build

docker:
	docker compose up -d --build
