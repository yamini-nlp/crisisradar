# CrisisRadar 🌍

**Real-time global disaster intelligence platform** with ML-driven severity scoring, escalation forecasting, geospatial clustering, and anomaly detection.

[![CI/CD](https://github.com/your-org/crisisradar/actions/workflows/ci.yml/badge.svg)](https://github.com/your-org/crisisradar/actions)
[![Python](https://img.shields.io/badge/Python-3.12-blue)](https://www.python.org)
[![Next.js](https://img.shields.io/badge/Next.js-15-black)](https://nextjs.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## Overview

CrisisRadar aggregates global crisis data from multiple authoritative sources (USGS, NASA EONET, ReliefWeb), applies machine learning pipelines for severity scoring and escalation prediction, detects statistical anomalies, performs geospatial clustering, and delivers real-time intelligence through a premium dashboard.

### Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        CrisisRadar                              │
├─────────────┬──────────────────────────────────────────────────┤
│  Frontend   │  Next.js 15 · Mapbox GL · Recharts · Zustand     │
│  (Port 3000)│  Real-time WebSocket · Framer Motion             │
├─────────────┼──────────────────────────────────────────────────┤
│  Backend    │  FastAPI · SQLAlchemy 2.0 · Pydantic v2          │
│  (Port 8000)│  WebSocket · JWT Auth · OpenAPI                  │
├─────────────┼──────────────────────────────────────────────────┤
│  ML Layer   │  XGBoost · Isolation Forest · SHAP               │
│             │  spaCy · HuggingFace · sentence-transformers      │
├─────────────┼──────────────────────────────────────────────────┤
│  Workers    │  Celery · RabbitMQ · 15-min ingestion schedules  │
├─────────────┼──────────────────────────────────────────────────┤
│  Orchestr.  │  Apache Airflow 2.10 · DAG-driven ETL pipelines  │
├─────────────┼──────────────────────────────────────────────────┤
│  Data       │  PostgreSQL 16 + PostGIS · Redis 7               │
│             │  Spatial indexes · Materialized views             │
├─────────────┼──────────────────────────────────────────────────┤
│  Monitoring │  Prometheus · Grafana · Structured JSON logging  │
└─────────────┴──────────────────────────────────────────────────┘
```

---

## Features

### Data Ingestion
- **USGS Earthquake API** — real-time seismic event polling
- **NASA EONET API** — wildfires, floods, volcanic activity, storms
- **ReliefWeb API** — humanitarian crisis and disaster reports
- Circuit breaker pattern with automatic recovery
- Event deduplication with provenance tracking
- Source health monitoring and quality metrics

### ML Intelligence
- **Severity Scoring Engine** — 0–10 score with confidence intervals, SHAP explanations
- **Escalation Forecasting** — 7-day probability using XGBoost + calibrated predictions
- **Anomaly Detection** — Isolation Forest with statistical outlier classification
- **NLP Pipeline** — entity extraction, summarization, sentiment, multilingual detection
- **Geospatial Clustering** — HDBSCAN/DBSCAN clustering with centroid computation

### Real-Time Dashboard
- Live Mapbox GL map with severity-colored event pins
- Heatmap overlay and cluster visualization
- WebSocket-powered live event feed
- Temporal trend analysis with Recharts
- Event detail drawer with full ML explainability
- Alert center with acknowledgment workflow
- Data quality monitoring per source
- ML model registry with performance metrics

### API
- REST API with JWT + API key authentication
- Full OpenAPI/Swagger documentation at `/docs`
- Rate limiting, pagination, filtering, sorting
- WebSocket endpoint for live streaming

---

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Make
- OpenSSL (for SSL cert generation)
- Mapbox account (for map tiles — free tier works)

### 1. Clone and Configure

```bash
git clone https://github.com/your-org/crisisradar.git
cd crisisradar

# Copy and edit environment variables
cp backend/.env.example backend/.env
# Edit backend/.env — set MAPBOX_PUBLIC_TOKEN at minimum
```

### 2. One-Command Setup

```bash
make setup
```

This will:
1. Generate self-signed SSL certificates
2. Build all Docker images
3. Start all services
4. Run database migrations

### 3. Access the Platform

| Service | URL | Credentials |
|---------|-----|-------------|
| Dashboard | http://localhost:3000 | — |
| API Docs | http://localhost:8000/docs | — |
| RabbitMQ | http://localhost:15672 | crisisradar / crisisradar_secret |
| Grafana | http://localhost:3001 | admin / crisisradar_admin |
| Airflow | http://localhost:8080 | admin / admin |
| Prometheus | http://localhost:9090 | — |

### 4. Login to Dashboard

Default credentials (change in production):
- **Username:** `admin` / **Password:** `crisisradar_admin`
- **Username:** `analyst` / **Password:** `crisisradar_analyst`
- **API Key:** `cr_demo_key_1234567890abcdef`

### 5. Trigger Initial Data Ingestion

```bash
make ingest-all
```

---

## Development

### Backend Development

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Download spaCy model
python -m spacy download en_core_web_sm

# Set environment variables
cp .env.example .env
# Edit .env

# Run with auto-reload
uvicorn app.main:app --reload --port 8000
```

### Frontend Development

```bash
cd frontend
npm install
npm run dev     # http://localhost:3000
```

### Running Tests

```bash
# Backend unit tests (no DB required)
cd backend
pytest tests/unit/ -v

# Backend API tests
pytest tests/api/ -v

# All backend tests with coverage
pytest tests/ --cov=app --cov-report=html

# Frontend tests
cd frontend
npm test
```

### Database Migrations

```bash
# Apply all pending migrations
make migrate

# Create a new migration
make migrate-create NAME=add_new_feature

# Rollback last migration
make migrate-rollback
```

---

## Project Structure

```
crisisradar/
├── backend/                          # FastAPI backend
│   ├── app/
│   │   ├── api/v1/endpoints/         # REST API endpoints
│   │   │   ├── auth.py               # JWT authentication
│   │   │   ├── events.py             # Crisis events CRUD
│   │   │   ├── stats.py              # Stats, clusters, anomalies, alerts
│   │   │   └── websocket.py          # WebSocket streaming
│   │   ├── core/
│   │   │   ├── config.py             # Pydantic settings
│   │   │   └── logging.py            # Structured logging
│   │   ├── domain/
│   │   │   ├── entities/             # Domain entities (CrisisEvent, etc.)
│   │   │   ├── repositories/         # Repository interfaces
│   │   │   └── services/             # Domain services (clustering)
│   │   ├── infrastructure/
│   │   │   ├── database/
│   │   │   │   ├── models/           # SQLAlchemy ORM models
│   │   │   │   ├── repositories/     # Concrete repository implementations
│   │   │   │   └── session.py        # Async session management
│   │   │   └── external/clients/     # USGS, NASA, ReliefWeb clients
│   │   ├── ml/models/                # ML engines
│   │   │   ├── severity_engine.py    # Severity scoring (XGBoost)
│   │   │   ├── escalation_engine.py  # Escalation forecasting
│   │   │   └── anomaly_engine.py     # Isolation Forest anomaly detection
│   │   ├── nlp/processor.py          # NLP pipeline
│   │   └── workers/
│   │       ├── celery_app.py         # Celery configuration + beat schedule
│   │       └── tasks.py              # Ingestion and ML worker tasks
│   ├── alembic/                      # Database migrations
│   ├── tests/
│   │   ├── unit/                     # Unit tests
│   │   ├── integration/              # Integration tests
│   │   └── api/                      # API endpoint tests
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/                         # Next.js 15 frontend
│   └── src/
│       ├── app/                      # Next.js App Router
│       ├── components/
│       │   ├── map/                  # Mapbox GL crisis map
│       │   ├── events/               # Event feed & detail drawer
│       │   ├── charts/               # Recharts trend analysis
│       │   ├── alerts/               # Alert center
│       │   └── layout/               # TopNav, Providers
│       ├── hooks/                    # React Query + WebSocket hooks
│       ├── services/api.ts           # Axios API client
│       ├── stores/index.ts           # Zustand state stores
│       └── types/index.ts            # TypeScript types
│
├── airflow/dags/                     # Airflow orchestration DAGs
│   ├── crisisradar_etl_pipeline.py   # Main ETL DAG (every 15 min)
│   └── crisisradar_ml_retraining.py  # ML retraining DAG (monthly)
│
├── infrastructure/
│   ├── docker/postgres-init.sql      # DB init with PostGIS extensions
│   ├── nginx/nginx.conf              # Reverse proxy + SSL termination
│   ├── prometheus/prometheus.yml     # Metrics collection config
│   └── grafana/                      # Dashboard provisioning
│
├── docker-compose.yml                # Full infrastructure stack
├── Makefile                          # Developer workflow automation
└── README.md
```

---

## API Reference

### Authentication

```bash
# Get JWT token
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "crisisradar_admin"}'

# Use token
curl http://localhost:8000/api/v1/events \
  -H "Authorization: Bearer <token>"

# Or use API key
curl http://localhost:8000/api/v1/events \
  -H "X-API-Key: cr_demo_key_1234567890abcdef"
```

### Key Endpoints

```
GET  /api/v1/events                  List events (paginated, filterable)
GET  /api/v1/events/{id}             Event detail with full ML outputs
GET  /api/v1/events/{id}/predictions Escalation prediction with SHAP
GET  /api/v1/events/{id}/similar     Similar historical events
GET  /api/v1/stats                   Global platform statistics
GET  /api/v1/stats/trends            Temporal trend analysis
GET  /api/v1/clusters                Geospatial clusters
GET  /api/v1/anomalies               Detected anomalies
GET  /api/v1/alerts                  Alert history
POST /api/v1/alerts/rules            Create alert rule
GET  /api/v1/models                  ML model registry
GET  /api/v1/quality                 Data quality metrics
WS   /ws/events                      Real-time WebSocket stream
```

### WebSocket Protocol

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/events');

// Messages received:
// { type: "initial_state", events: [...] }
// { type: "new_event", event: {...} }
// { type: "severity_update", event_id: "...", severity: {...} }
// { type: "alert", alert: {...} }
// { type: "heartbeat", timestamp: "..." }

// Messages you can send:
ws.send(JSON.stringify({ type: "ping" }));
ws.send(JSON.stringify({ type: "request_refresh" }));
```

---

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | JWT signing secret (min 32 chars) | Required |
| `DATABASE_URL` | PostgreSQL connection string | Required |
| `REDIS_URL` | Redis connection string | Required |
| `RABBITMQ_URL` | RabbitMQ AMQP URL | Required |
| `MAPBOX_PUBLIC_TOKEN` | Mapbox GL token for maps | Optional |
| `USGS_API_URL` | USGS FDSN endpoint | `https://earthquake.usgs.gov/fdsnws/event/1` |
| `NASA_EONET_API_URL` | NASA EONET endpoint | `https://eonet.gsfc.nasa.gov/api/v3` |
| `RELIEFWEB_API_URL` | ReliefWeb endpoint | `https://api.reliefweb.int/v1` |
| `INGESTION_INTERVAL_SECONDS` | Polling interval | `900` |
| `ALLOWED_ORIGINS` | CORS origins (comma-sep) | `http://localhost:3000` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `ML_MODEL_DIR` | Path for ML model artifacts | `/app/ml/models` |

---

## Technology Decisions

### Why FastAPI?
Async-first, automatic OpenAPI generation, Pydantic validation, and best-in-class performance for Python web services.

### Why PostGIS?
Native spatial data types, GiST indexes for geographic queries, ST_DWithin for radius search, and seamless integration with SQLAlchemy via GeoAlchemy2.

### Why Celery + RabbitMQ?
Reliable task queue with durable messaging, retry logic, priority queues per domain (ingestion, ML, alerts), and dead-letter handling.

### Why XGBoost + SHAP?
Interpretable ML critical for humanitarian intelligence — every prediction includes SHAP-attributed contributing factors so analysts understand model reasoning.

### Why Isolation Forest?
Unsupervised anomaly detection requires no labeled data, scales to streaming use cases, and provides anomaly scores for ranking outliers.

---

## Production Checklist

- [ ] Replace all default passwords in `.env`
- [ ] Generate production SSL certificates (not self-signed)
- [ ] Set `ENVIRONMENT=production` and `DEBUG=false`
- [ ] Configure SMTP for alert email delivery
- [ ] Set `SLACK_WEBHOOK_URL` for Slack alerts
- [ ] Replace `MAPBOX_PUBLIC_TOKEN` with production token
- [ ] Set `ALLOWED_ORIGINS` to your production domain
- [ ] Configure external PostgreSQL with read replicas
- [ ] Enable database connection pooling (PgBouncer)
- [ ] Configure Celery worker autoscaling
- [ ] Set up log aggregation (Datadog, ELK, etc.)
- [ ] Configure Prometheus alerting rules
- [ ] Enable database partitioning for events table
- [ ] Review and tune rate limiting thresholds
- [ ] Enable RBAC with proper role definitions

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Commit changes: `git commit -m 'feat: add your feature'`
4. Push: `git push origin feature/your-feature`
5. Open a Pull Request

All PRs must pass CI (lint + tests) before review.

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

*Built with care for crisis responders and humanitarian analysts worldwide.*
