.PHONY: help build up down restart logs shell-backend shell-frontend \
        migrate migrate-create test-backend test-frontend test-all \
        lint-backend lint-frontend lint-all format-backend \
        ingest-usgs ingest-nasa ingest-reliefweb \
        env clean prune

DOCKER_COMPOSE = docker compose --env-file backend/.env
ADMIN_USERNAME ?= admin
AIRFLOW_ADMIN_USERNAME ?= airflow_admin
AIRFLOW_ADMIN_EMAIL ?= airflow-admin@example.com
BACKEND_SERVICE = backend
FRONTEND_SERVICE = frontend
CELERY_SERVICE = celery_worker

help:
	@echo ""
	@echo "  ██████╗██████╗ ██╗███████╗██╗███████╗██████╗  █████╗ ██████╗  █████╗ ██████╗"
	@echo " ██╔════╝██╔══██╗██║██╔════╝██║██╔════╝██╔══██╗██╔══██╗██╔══██╗██╔══██╗██╔══██╗"
	@echo " ██║     ██████╔╝██║███████╗██║███████╗██████╔╝███████║██║  ██║███████║██████╔╝"
	@echo " ██║     ██╔══██╗██║╚════██║██║╚════██║██╔══██╗██╔══██║██║  ██║██╔══██║██╔══██╗"
	@echo " ╚██████╗██║  ██║██║███████║██║███████║██║  ██║██║  ██║██████╔╝██║  ██║██║  ██║"
	@echo "  ╚═════╝╚═╝  ╚═╝╚═╝╚══════╝╚═╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝"
	@echo ""
	@echo "Available targets:"
	@echo "  Infrastructure:"
	@echo "    build               Build all Docker images"
	@echo "    up                  Start all services"
	@echo "    down                Stop all services"
	@echo "    restart             Restart all services"
	@echo "    logs                Tail logs from all services"
	@echo "    logs-backend        Tail backend logs"
	@echo "    logs-celery         Tail Celery worker logs"
	@echo ""
	@echo "  Development:"
	@echo "    shell-backend       Open shell in backend container"
	@echo "    shell-frontend      Open shell in frontend container"
	@echo "    migrate             Run database migrations"
	@echo "    migrate-create      Create new migration (NAME=my_migration)"
	@echo "    migrate-rollback    Rollback last migration"
	@echo ""
	@echo "  Testing:"
	@echo "    test-backend        Run backend tests"
	@echo "    test-frontend       Run frontend tests"
	@echo "    test-all            Run all tests"
	@echo "    test-coverage       Run tests with coverage report"
	@echo ""
	@echo "  Code Quality:"
	@echo "    lint-backend        Lint backend with Ruff"
	@echo "    lint-frontend       Lint frontend with ESLint"
	@echo "    lint-all            Lint everything"
	@echo "    format-backend      Format backend code"
	@echo ""
	@echo "  Data Ingestion:"
	@echo "    ingest-usgs         Trigger USGS ingestion"
	@echo "    ingest-nasa         Trigger NASA EONET ingestion"
	@echo "    ingest-reliefweb    Trigger ReliefWeb ingestion"
	@echo "    ingest-all          Trigger all ingestion sources"
	@echo ""
	@echo "  Maintenance:"
	@echo "    env                 Generate backend/.env with random secrets"
	@echo "    clean               Remove containers, volumes, networks"
	@echo "    prune               Full Docker system prune"
	@echo "    setup               First-time project setup"
	@echo ""

build:
	$(DOCKER_COMPOSE) build --parallel

up:
	$(DOCKER_COMPOSE) up -d
	@echo ""
	@echo "Services started:"
	@echo "  Frontend:   http://localhost:3000"
	@echo "  Backend:    http://localhost:8000"
	@echo "  API Docs:   http://localhost:8000/docs"
	@echo "  RabbitMQ:   http://localhost:15672"
	@echo "  Grafana:    http://localhost:3001"
	@echo "  Airflow:    http://localhost:8080"
	@echo "  Credentials are stored in backend/.env"
	@echo "  Prometheus: http://localhost:9090"
	@echo ""

down:
	$(DOCKER_COMPOSE) down

restart:
	$(DOCKER_COMPOSE) restart

logs:
	$(DOCKER_COMPOSE) logs -f --tail=100

logs-backend:
	$(DOCKER_COMPOSE) logs -f --tail=100 $(BACKEND_SERVICE)

logs-celery:
	$(DOCKER_COMPOSE) logs -f --tail=100 celery_worker celery_beat

shell-backend:
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) /bin/bash

shell-frontend:
	$(DOCKER_COMPOSE) exec $(FRONTEND_SERVICE) /bin/sh

shell-db:
	$(DOCKER_COMPOSE) exec postgres sh -c 'psql -U $$POSTGRES_USER -d $$POSTGRES_DB'

migrate:
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) alembic upgrade head
	@echo "Migrations complete"

migrate-create:
	@test -n "$(NAME)" || (echo "Usage: make migrate-create NAME=my_migration_name" && exit 1)
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) alembic revision --autogenerate -m "$(NAME)"

migrate-rollback:
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) alembic downgrade -1

test-backend:
	@echo "Running backend tests..."
	cd backend && python -m pytest tests/ -v --tb=short

test-backend-unit:
	cd backend && python -m pytest tests/unit/ -v --tb=short

test-backend-api:
	cd backend && python -m pytest tests/api/ -v --tb=short

test-frontend:
	@echo "Running frontend tests..."
	cd frontend && npm test -- --watchAll=false

test-all: test-backend test-frontend

test-coverage:
	cd backend && python -m pytest tests/ --cov=app --cov-report=html:/tmp/coverage --cov-report=term-missing -v

lint-backend:
	cd backend && ruff check . && ruff format --check .

lint-frontend:
	cd frontend && npm run lint

lint-all: lint-backend lint-frontend

format-backend:
	cd backend && ruff format . && ruff check . --fix

ingest-usgs:
	$(DOCKER_COMPOSE) exec $(CELERY_SERVICE) celery -A app.workers.celery_app call app.workers.tasks.ingest_usgs
	@echo "USGS ingestion task queued"

ingest-nasa:
	$(DOCKER_COMPOSE) exec $(CELERY_SERVICE) celery -A app.workers.celery_app call app.workers.tasks.ingest_nasa_eonet
	@echo "NASA EONET ingestion task queued"

ingest-reliefweb:
	$(DOCKER_COMPOSE) exec $(CELERY_SERVICE) celery -A app.workers.celery_app call app.workers.tasks.ingest_reliefweb
	@echo "ReliefWeb ingestion task queued"

ingest-all: ingest-usgs ingest-nasa ingest-reliefweb
	@echo "All ingestion tasks queued"

score-events:
	$(DOCKER_COMPOSE) exec $(CELERY_SERVICE) celery -A app.workers.celery_app call app.workers.tasks.score_events
	@echo "Scoring task queued"

cluster-events:
	$(DOCKER_COMPOSE) exec $(CELERY_SERVICE) celery -A app.workers.celery_app call app.workers.tasks.cluster_events
	@echo "Clustering task queued"

env:
	python3 scripts/generate_env.py --admin-username $(ADMIN_USERNAME) --airflow-admin-username $(AIRFLOW_ADMIN_USERNAME) --airflow-admin-email $(AIRFLOW_ADMIN_EMAIL)

setup:
	@test -f backend/.env || $(MAKE) env
	$(MAKE) build
	$(MAKE) up
	@sleep 10
	$(MAKE) migrate
	@echo ""
	@echo "CrisisRadar setup complete."
	@echo "Visit http://localhost:3000 and sign in with ADMIN_USERNAME / ADMIN_PASSWORD from backend/.env."
	@echo ""

ps:
	$(DOCKER_COMPOSE) ps

stats:
	$(DOCKER_COMPOSE) stats --no-stream

clean:
	$(DOCKER_COMPOSE) down -v --remove-orphans
	docker image prune -f

prune: clean
	docker system prune -af --volumes

health:
	@echo "Checking service health..."
	@curl -sf http://localhost:8000/health | python3 -m json.tool || echo "Backend: UNHEALTHY"
	@curl -sf http://localhost:3000 > /dev/null && echo "Frontend: HEALTHY" || echo "Frontend: UNHEALTHY"