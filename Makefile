.PHONY: help build up down restart logs shell-backend shell-frontend \
        migrate migrate-create test-backend test-frontend test-all \
        lint-backend lint-frontend lint-all format-backend \
        ingest-usgs ingest-nasa ingest-reliefweb \
        generate-ssl clean prune

DOCKER_COMPOSE = docker compose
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
	@echo "    generate-ssl        Generate self-signed SSL certs for nginx"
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
	@echo "  RabbitMQ:   http://localhost:15672  (crisisradar/crisisradar_secret)"
	@echo "  Grafana:    http://localhost:3001   (admin/crisisradar_admin)"
	@echo "  Airflow:    http://localhost:8080"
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
	$(DOCKER_COMPOSE) exec postgres psql -U crisisradar -d crisisradar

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
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) pytest tests/ -v --tb=short

test-backend-unit:
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) pytest tests/unit/ -v --tb=short -m unit

test-backend-api:
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) pytest tests/api/ -v --tb=short

test-frontend:
	@echo "Running frontend tests..."
	$(DOCKER_COMPOSE) exec $(FRONTEND_SERVICE) npm test -- --watchAll=false

test-all: test-backend test-frontend

test-coverage:
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) pytest tests/ \
		--cov=app \
		--cov-report=html:/tmp/coverage \
		--cov-report=term-missing \
		-v

lint-backend:
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) ruff check app/ tests/
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) ruff format app/ tests/ --check

lint-frontend:
	$(DOCKER_COMPOSE) exec $(FRONTEND_SERVICE) npm run lint

lint-all: lint-backend lint-frontend

format-backend:
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) ruff format app/ tests/
	$(DOCKER_COMPOSE) exec $(BACKEND_SERVICE) ruff check app/ tests/ --fix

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

generate-ssl:
	@mkdir -p infrastructure/nginx/ssl
	openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
		-keyout infrastructure/nginx/ssl/key.pem \
		-out infrastructure/nginx/ssl/cert.pem \
		-subj "/C=US/ST=CA/L=SF/O=CrisisRadar/CN=localhost"
	@echo "SSL certificates generated at infrastructure/nginx/ssl/"

setup: generate-ssl
	@test -f backend/.env || cp backend/.env.example backend/.env
	@echo "Environment file created. Edit backend/.env with your settings."
	$(MAKE) build
	$(MAKE) up
	@sleep 10
	$(MAKE) migrate
	@echo ""
	@echo "CrisisRadar setup complete!"
	@echo "Visit http://localhost:3000 to access the dashboard."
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
