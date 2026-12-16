<div align="center">

# CrisisRadar

A dashboard and API that collects public disaster data (USGS, NASA EONET, ReliefWeb), scores each event, groups nearby events into clusters, and shows them on a map with a live feed.

[Architecture](#architecture) · [Getting started](#getting-started) · [API](#api-overview) · [Limitations](#limitations)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-000000?style=flat-square&logo=nextdotjs&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2F%20PostGIS-4169E1?style=flat-square&logo=postgresql&logoColor=white)

</div>

## 🎯 Motivation

Public agencies publish disaster data in different formats and on different schedules. I wanted one place that pulls several of these feeds into a single model, attaches a consistent severity score, and makes the result easy to browse. The project is also a way to practise building a full stack: a data pipeline, an API with authentication, a few small ML components, monitoring, and a web client.

## ✨ Features

**Data**
- Scheduled ingestion from USGS (earthquakes), NASA EONET (natural events) and ReliefWeb (disasters). Records are upserted into PostgreSQL with PostGIS locations.
- Thirteen event types, such as earthquake, wildfire, flood and conflict.
- Per-source health, ingestion job history and hourly data-quality scores.

**Analysis**
- Severity score (0 to 10) with a confidence range and a breakdown of contributing factors.
- Seven-day escalation probability with the factors behind it.
- Anomaly flags per event, and geographic clustering of events from the last seven days.
- Trend series by hour, day, week or month, with unusual periods flagged.

**Application**
- Login with JWT or API key. All API routes except login require authentication.
- Live feed over a WebSocket, an event map, event details, trends, model information, data quality and alerts.
- Alert rules with a minimum-severity threshold, and an acknowledge action.

<a id="architecture"></a>
## 🏗️ Architecture

```mermaid
flowchart LR
    S1[USGS] --> W
    S2[NASA EONET] --> W
    S3[ReliefWeb] --> W
    B[Celery beat] --> W[Celery workers]
    W --> DB[(PostgreSQL + PostGIS)]
    W --- Q[RabbitMQ / Redis]
    DB --> API[FastAPI]
    API -->|REST + WebSocket| UI[Next.js dashboard]
    API -->|/metrics| P[Prometheus] --> G[Grafana]
    AF[Airflow] -->|dispatches tasks, retrains anomaly model| Q
```

Workers do the slow work (fetching, scoring, clustering) and write results to the database. The API only reads and serves them, so the dashboard never waits on a data source.

What each analysis component actually does:

| Component | Method in the code | Notes |
| --- | --- | --- |
| Severity | Weighted rule-based formula | An optional pickled model is used only if present and verified. None is included. |
| Escalation | Weighted rule-based formula | SHAP values appear only if a trained model is supplied. None is included. |
| Anomaly | Isolation Forest (scikit-learn) | Committed model; falls back to simple thresholds if it cannot be loaded. |
| Clustering | HDBSCAN (20 or more events), otherwise DBSCAN | Haversine distance. |
| Trend flags | Median and MAD on bucket counts | Needs at least 7 buckets. |

## 🔧 Engineering notes

- **Authentication.** Users and API keys come from environment variables, not source code. Passwords are hashed in memory with bcrypt, API keys are compared by SHA-256 digest, and failed logins are rate limited per client address. The app refuses to start with a short or placeholder `SECRET_KEY`.
- **WebSocket.** The token is sent as the first message rather than in the URL, and the connection closes with code 1008 if it is missing or invalid.
- **Model files.** Pickles run code when loaded, so they load only if they sit inside the model directory, are listed in `manifest.json`, match their SHA-256 digest, and were saved with the same scikit-learn version as the runtime (1.9.0).
- **Metrics.** Celery runs in separate processes from the API, so ingestion and quality gauges are refreshed from the database every 30 seconds rather than counted in memory. The Grafana dashboard uses only metrics that are recorded.
- **Explanations.** Each escalation factor carries a `method` field that says whether it is a rule-based contribution or a real SHAP value.

## 📈 Tests

At the time of writing (16 December 2026), the working tree contains 166 backend tests (pytest) and 63 frontend tests (Jest). Five backend integration tests need a migrated PostGIS database and are skipped without one. There are no model-accuracy evaluations in this repository.

## 🧰 Tech stack

| Area | Tools |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy (async), Alembic, Celery, Pydantic |
| Data | PostgreSQL 16 with PostGIS, RabbitMQ, Redis |
| ML | scikit-learn 1.9.0, SHAP, XGBoost (only to load optional pickled models), NumPy |
| Frontend | Next.js 15, React 18, TypeScript, Zustand, TanStack Query, Recharts, Tailwind CSS |
| Operations | Docker Compose, Prometheus, Grafana, Airflow 2.10, GitHub Actions, Ruff |

## 🗂️ Project structure

```text
backend/
  app/api/v1/        routes, schemas, WebSocket
  app/domain/        entities and clustering
  app/infrastructure/  database models, repositories, source clients
  app/ml/            engines and trusted model loader
  app/monitoring/    Prometheus metrics and database-backed gauges
  app/workers/       Celery app and tasks
  alembic/           migrations
  ml_models/         committed anomaly model and manifest.json
  tests/             unit, api, integration
frontend/src/        pages, components, hooks, stores, API client
airflow/             ETL and retraining DAGs
infrastructure/      Prometheus, Grafana, PostGIS init
scripts/generate_env.py
```

<a id="getting-started"></a>
## 🚀 Getting started

**Prerequisites:** Docker with Compose v2, `make`, and Python 3 (used once to generate secrets). For running the parts separately: Python 3.12, Node 18.18 or newer (CI uses 20), and PostgreSQL with PostGIS.

**With Docker**

```bash
make env       # writes backend/.env with random secrets (mode 0600)
make setup     # builds, starts the stack, runs migrations
```

Open http://localhost:3000 and sign in with `ADMIN_USERNAME` and `ADMIN_PASSWORD` from `backend/.env`. Use `make` targets, or `docker compose --env-file backend/.env ...`, so Compose reads the same file. Other targets are listed by `make help`.

**Without Docker**

```bash
cd backend
pip install -r requirements-dev.txt
# set the variables below, with DATABASE_URL pointing at a PostGIS database
alembic upgrade head
uvicorn app.main:app --reload

cd ../frontend
npm ci
npm run dev
```

**Main environment variables** (full list in `backend/.env.example`)

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | JWT signing key, at least 32 characters |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | Admin login; set together, password at least 12 characters |
| `ANALYST_USERNAME`, `ANALYST_PASSWORD` | Optional second user |
| `API_KEYS` | Optional comma-separated keys for the `X-API-Key` header |
| `DATABASE_URL` | PostgreSQL connection string |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Message broker and result store |

**Checks**

```bash
cd backend && ruff check . && ruff format --check . && pytest tests/
cd frontend && npm run type-check && npm run lint && npm test
```

<a id="api-overview"></a>
## 🔌 API overview

Base path `/api/v1`. Interactive docs are served at `/docs`.

| Route | Purpose |
| --- | --- |
| `POST /auth/login`, `GET /auth/me` | Sign in, current user (login is the only public route) |
| `GET /events`, `GET /events/{id}` | Filtered and paginated events, event detail |
| `GET /events/{id}/predictions`, `GET /events/{id}/similar` | Escalation prediction, similar past events |
| `GET /stats`, `GET /stats/trends` | Totals and time series with flagged periods |
| `GET /clusters`, `GET /anomalies` | Clusters, detected anomalies |
| `GET /alerts`, `POST /alerts/rules`, `PATCH /alerts/{id}/acknowledge` | Alerts and rules |
| `GET /models`, `GET /quality` | Model versions, source health and quality scores |
| `WS /ws/events` | Live events; first message must be an auth message |

`/health` and `/metrics` sit outside this prefix and are not authenticated.

<a id="limitations"></a>
## ⚠️ Limitations

- No screenshots, hosted demo or model-accuracy results are included. The severity and escalation scores are hand-weighted formulas, not trained or validated models.
- The committed anomaly model has no recorded training data or metrics, so its quality is unknown.
- Alert rules store notification fields (email, webhook, Slack) but nothing sends notifications, and `cooldown_minutes` is not enforced.
- The `nlp_summaries` table and `nlp_summary` API field exist, but no code fills them. The `audit_logs` table is also unused.
- Celery beat and the Airflow ETL DAG both schedule ingestion every 15 minutes.
- The circuit breaker protects only the USGS client.
- The map loads Leaflet and leaflet.heat from unpkg and tiles from OpenStreetMap at runtime, so it needs internet access.
- Users come from environment variables, there is no user management, and the token is kept in browser local storage. The login rate limit is in memory and per process.
- Anyone who can write to the model volume can also change `manifest.json`.

---

<div align="center">
 
Built by [Yamini G](https://github.com/yamini-nlp)
 
</div>
