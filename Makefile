.PHONY: help install dev-backend dev-frontend build start test docker-build docker-run sync-github deploy

PROJECT_ID ?= taxfiler-516011
REGION ?= asia-south1
SERVICE ?= taxfiler
PORT ?= 8080
REPO_URL ?= https://github.com/ausanyal/TaxFiler.git
GCLOUD ?= $(shell command -v gcloud 2>/dev/null || echo /Users/aubins/google-cloud-sdk/bin/gcloud)

help:
	@echo "TaxFiler Developer & Deployment Commands:"
	@echo "  make install       - Install Python backend and Node frontend dependencies"
	@echo "  make dev-backend   - Start FastAPI backend with hot-reload on :8000"
	@echo "  make dev-frontend  - Start Vite React dev server on :5173 (proxies /api -> :8000)"
	@echo "  make build         - Compile production React SPA into frontend/dist"
	@echo "  make start         - Build frontend and run integrated FastAPI server on :8080"
	@echo "  make test          - Run full pytest suite (tax_engine, backend, e2e)"
	@echo "  make docker-build  - Build multi-stage production Docker image"
	@echo "  make docker-run    - Run production Docker container on http://127.0.0.1:8080"
	@echo "  make sync-github   - Safely fetch/reconcile, commit, and push to GitHub (ausanyal/TaxFiler)"
	@echo "  make deploy        - Build & deploy to Google Cloud Run (asia-south1 / taxfiler)"

install:
	python3 -m pip install -r backend/requirements.txt
	cd frontend && npm install

dev-backend:
	PYTHONPATH=. uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000

dev-frontend:
	cd frontend && npm run dev

build:
	cd frontend && npm run build

start: build
	PYTHONPATH=. PORT=$(PORT) uvicorn backend.main:app --host 0.0.0.0 --port $(PORT)

test:
	pytest

docker-build:
	docker build -t taxfiler:local .

docker-run:
	docker run --rm -p $(PORT):8080 -e PORT=8080 taxfiler:local

sync-github:
	@if [ ! -d .git ]; then git init -b main; fi
	@git remote get-url origin >/dev/null 2>&1 && git remote set-url origin $(REPO_URL) || git remote add origin $(REPO_URL)
	git fetch origin || true
	@if git show-ref --verify --quiet refs/remotes/origin/main; then \
		git merge --allow-unrelated-histories --no-edit origin/main || true; \
	fi
	git add .
	git diff --cached --quiet || git commit -m "feat: initial release of TaxFiler multi-country tax engine, auditor, optimizer & Cloud Run SPA"
	git push -u origin main

deploy:
	$(GCLOUD) builds submit --project=$(PROJECT_ID) --config=cloudbuild.yaml
	$(GCLOUD) run services describe $(SERVICE) --region=$(REGION) --project=$(PROJECT_ID) --format="value(status.url,status.latestReadyRevisionName)"
