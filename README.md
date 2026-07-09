# 🌍 CrisisRadar

**Real-time global disaster data platform** — aggregates live crisis events, applies ML-based severity/escalation/anomaly scoring with a rule-based fallback path, and serves the result through a FastAPI backend and Next.js dashboard, built as a domain-driven, multi-service system across ingestion, ML, and orchestration layers.

**Demo video:** [add link here — see "Recording a Demo Video" below]

**Live Demo:** Not deployed. The stack requires 12 concurrent services (Postgres+PostGIS, Redis, RabbitMQ, Celery, Airflow, Prometheus, Grafana, backend, frontend) — see [Local Setup](#-local-setup) to run it with Docker Compose, and [Limitations](#-Limitations) for why it isn't hosted live.

**Repository:** https://github.com/yamini-nlp/CrisisRadar

![Python](https://img.shields.io/badge/Python-3.12-blue?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-black?style=flat-square&logo=next.js&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20PostGIS-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Airflow](https://img.shields.io/badge/Airflow-2.10-017CEE?style=flat-square&logo=apacheairflow&logoColor=white)

---

## 💡 Motivation

Disaster-monitoring platforms typically make a hidden architectural choice: whether ML scoring depends on a trained model being available, and what happens when it isn't — during cold start, retraining, or a broken pickle load. Most implementations either hard-fail or silently return meaningless zeros. This project was built to make that choice explicit: every ML engine (severity, escalation, anomaly) is designed to load a trained model where one exists, and to fall back to a documented, rule-based scoring path where it doesn't, rather than degrading silently. The platform — real-time disaster intelligence — is the deployment context; the graceful-degradation design is the engineering question the codebase is organized around.

---

## 🧭 Overview

CrisisRadar ingests live events from three public disaster-data APIs (USGS earthquakes, NASA EONET, ReliefWeb), stores them in PostgreSQL with PostGIS for geospatial queries, scores them through three independent ML engines, and serves the result through a FastAPI backend and a Next.js dashboard with a live-updating map and WebSocket event feed.

The backend follows a domain-driven, hexagonal structure: domain entities and services have no dependency on infrastructure, so the same clustering, severity, and escalation logic could run against a different database or a different set of upstream data sources without modification.

---

## 🎯 Problem Statement

Global disaster information is scattered across single-purpose sources — a seismic feed here, a humanitarian-report feed there — each with its own schema, update cadence, and reliability characteristics. CrisisRadar normalizes these into one event model, adds derived signal (severity, escalation risk, anomaly flags, geospatial clusters) on top of the raw feed, and exposes it through one API and one dashboard, rather than requiring a separate integration per source.

---

## 🧩 What It Does

**Data Ingestion**
Three clients (`usgs_client.py`, `nasa_eonet_client.py`, `reliefweb_client.py`) poll the USGS Earthquake API, NASA EONET (wildfires, floods, volcanic activity, storms), and ReliefWeb (humanitarian reports) on a schedule, normalizing each into a shared `CrisisEvent` entity with provenance tracking back to the source.

**ML Scoring**
Three independent engines process each event:
- **Severity Scoring** — an 18-feature vector (normalized magnitude, population-density priors by event type, historical risk baselines, high-risk-region flags, cyclical time-of-day/month encoding, casualty/displacement/affected-area figures, and interaction terms) feeds either a trained gradient-boosted model or a documented rule-based fallback (see [ML Model Lifecycle](#-ml-model-lifecycle-trained-vs-fallback-scoring)).
- **Escalation Forecasting** — estimates a 7-day escalation probability from the same feature family, with SHAP-based feature attribution.
- **Anomaly Detection** — an Isolation Forest, trained on 3,000 historical USGS earthquake events via `train_on_historical` (see below).

**Geospatial Clustering**
`clustering_service.py` groups nearby events using HDBSCAN where available, falling back to scikit-learn's DBSCAN, and computes cluster centroids.

**NLP Pipeline**
`nlp/processor.py` runs spaCy (`en_core_web_sm`) for entity extraction and a HuggingFace sentiment pipeline over event text.

**Real-Time Dashboard**
A Next.js frontend renders events on an interactive map (Leaflet, loaded client-side, with a custom dark tile filter), a live WebSocket event feed, temporal trend charts (Recharts), an alert center, a data-quality-per-source view, and an ML model registry view.

**API**
A versioned REST API (`/api/v1`) with JWT auth, OpenAPI docs at `/docs`, a WebSocket endpoint for live events, and a Prometheus `/metrics` endpoint.

---

## 🏗️ Architecture

```
┌────────────────────────────────────────────────────────────────┐
│                        CrisisRadar                             │
├─────────────┬──────────────────────────────────────────────────┤
│  Frontend   │  Next.js 15 · Leaflet (CDN-loaded) · Recharts    │
│  (Port 3000)│  Zustand · TanStack Query · WebSocket client     │
├─────────────┼──────────────────────────────────────────────────┤
│  Backend    │  FastAPI · SQLAlchemy 2.0 (async) · Pydantic v2  │
│  (Port 8000)│  WebSocket · JWT auth · OpenAPI                  │
├─────────────┼──────────────────────────────────────────────────┤
│  ML Layer   │  XGBoost · Isolation Forest (scikit-learn)       │
│             │  spaCy · HuggingFace transformers · sentence-    │
│             │  transformers · HDBSCAN / DBSCAN                 │
├─────────────┼──────────────────────────────────────────────────┤
│  Workers    │  Celery + RabbitMQ · scheduled ingestion         │
├─────────────┼──────────────────────────────────────────────────┤
│  Orchestr.  │  Apache Airflow 2.10 · ETL + retraining DAGs     │
├─────────────┼──────────────────────────────────────────────────┤
│  Data       │  PostgreSQL 16 + PostGIS · Redis 7 (cache/broker)│
├─────────────┼──────────────────────────────────────────────────┤
│  Monitoring │  Prometheus · Grafana · structured JSON logging  │
└─────────────┴──────────────────────────────────────────────────┘
```

**Ingestion → scoring flow:**
```
USGS / NASA EONET / ReliefWeb
        │  (Celery Beat, scheduled)
        ▼
  Ingestion clients → CrisisEvent (normalized)
        │
        ▼
 Severity engine · Escalation engine · Anomaly engine · Clustering
        │
        ▼
 PostgreSQL + PostGIS  ──►  FastAPI (/api/v1)  ──►  Next.js dashboard
                                  │
                                  └──► WebSocket → live event feed
```

Airflow DAGs (`airflow/dags/`) separately orchestrate the ETL pipeline and periodic model retraining, independent of the request-serving path above.

---

## 🧠 ML Model Lifecycle: Trained vs. Fallback Scoring

Each of the three ML engines checks for a trained model artifact on startup (`ML_MODEL_DIR`) and behaves differently depending on whether one is present:

| Engine | With trained model | Without one |
|---|---|---|
| Severity | Loads `severity_model.pkl` (+ calibration model) | Falls back to the rule-based feature score described above |
| Escalation | Loads `escalation_model.pkl` | Falls back to a heuristic estimate from the same features |
| Anomaly | Loads `anomaly_model.pkl` + scaler | Falls back to a per-event heuristic check |

**Current state of this repository:** the anomaly engine's trained path has been exercised end-to-end. `train_on_historical` was run against 3,000 real historical earthquake events (magnitude ≥ 4.0, sourced live from the USGS Earthquake API, trailing 365 days — 3,000 was the request's result cap, so the true annual count for this magnitude range may be somewhat higher). This produced a trained `IsolationForest` (200 estimators, contamination = 0.05) and its `StandardScaler`, committed at `backend/ml_models/anomaly_model.pkl` and `backend/ml_models/anomaly_scaler.pkl`. The training script used is `backend/train_anomaly_model.py`.

The severity and escalation engines still run their rule-based fallback in this repository — their training pipelines exist in `ml/pipelines/training_pipeline.py`, but have not yet been run against a populated historical dataset here.

**Why this design:** a system that hard-fails or returns silent zeros when a model is stale, mid-retrain, or missing is worse than one with a documented, deterministic fallback. Making the fallback explicit and testable (see `backend/tests/unit/`), and then actually exercising the trained path for at least one engine, was the point.

---

## ⚙️ Key Design Decisions

| Component | Choice | Rationale |
|---|---|---|
| Backend architecture | Hexagonal / DDD (domain, infrastructure layers) | Domain logic (clustering, scoring) has no dependency on FastAPI, SQLAlchemy, or any specific data source |
| Database | PostgreSQL 16 + PostGIS | Native geospatial indexing and queries for event clustering and proximity search |
| Task scheduling | Celery + RabbitMQ | Decouples scheduled ingestion from the request-serving API |
| Orchestration | Apache Airflow | Separates long-running ETL/retraining DAGs from the always-on API and worker processes |
| Map rendering | Leaflet, loaded via CDN at runtime | No paid map-tile API key required to run the dashboard |
| ML fallback | Rule-based scoring when no trained model is present | Avoids a hard dependency on model artifacts that aren't checked into the repo |
| Anomaly model training | Standalone script (`train_anomaly_model.py`) with its own minimal requirements file | Retraining shouldn't require installing the full app stack (Torch, spaCy, transformers) just to fit an Isolation Forest |
| Monitoring | Prometheus + Grafana | Request-level metrics and a pre-built dashboard (`infrastructure/grafana/dashboards/overview.json`) rather than ad hoc logging |

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI 0.115, SQLAlchemy 2.0 (async, `asyncpg`), Pydantic v2, Alembic |
| Database | PostgreSQL 16, PostGIS (via GeoAlchemy2), Redis 7 |
| Task queue | Celery 5.4, RabbitMQ (Kombu) |
| Orchestration | Apache Airflow 2.10 |
| ML / data science | XGBoost, scikit-learn, SHAP, HDBSCAN, statsmodels, pandas, numpy |
| NLP | spaCy (`en_core_web_sm`), HuggingFace `transformers`, `sentence-transformers` |
| Geospatial | GeoPandas, Shapely, pyproj |
| Frontend | Next.js 15, React 18, TypeScript 5.6 |
| Frontend state/data | Zustand, TanStack Query, Socket.IO client |
| Frontend UI | Tailwind CSS, Radix UI primitives, Recharts, D3, Framer Motion, Leaflet (CDN) |
| Auth | JWT (`python-jose`), `bcrypt` password hashing |
| Monitoring | Prometheus client, Grafana, `structlog` (JSON logging) |
| CI/CD | GitHub Actions — Ruff + mypy lint, pytest (backend), Jest (frontend), Docker build |

---

## 📁 Repository Structure

```
CrisisRadar/
├── README.md
├── Makefile
├── docker-compose.yml
├── .gitignore
├── .github/
│   └── workflows/
│       └── ci.yml
├── airflow/
│   ├── dags/
│   │   ├── crisisradar_etl_pipeline.py
│   │   └── crisisradar_ml_retraining.py
│   └── plugins/
│       └── airflow_utils.py
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-training.txt
│   ├── train_anomaly_model.py
│   ├── ml_models/
│   │   ├── anomaly_model.pkl
│   │   └── anomaly_scaler.pkl
│   ├── pyproject.toml
│   ├── pytest.ini
│   ├── alembic.ini
│   ├── .env.example
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/001_initial.py
│   ├── app/
│   │   ├── main.py
│   │   ├── core/                  # config, logging
│   │   ├── domain/
│   │   │   ├── entities/crisis_event.py
│   │   │   ├── repositories/interfaces.py
│   │   │   └── services/clustering_service.py
│   │   ├── infrastructure/
│   │   │   ├── database/          # models, repositories, session
│   │   │   ├── external/clients/  # usgs, nasa_eonet, reliefweb
│   │   │   └── messaging/         # alert_delivery, cache
│   │   ├── ml/
│   │   │   ├── models/            # severity, escalation, anomaly engines
│   │   │   ├── features/feature_store.py
│   │   │   └── pipelines/training_pipeline.py
│   │   ├── nlp/processor.py
│   │   ├── api/v1/endpoints/      # auth, events, stats, websocket
│   │   ├── workers/                # celery_app, tasks
│   │   └── monitoring/metrics.py
│   └── tests/
│       ├── unit/                  # 5 suites, 86 tests
│       └── api/                   # 20 tests
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── next.config.ts
│   ├── tailwind.config.ts
│   ├── src/
│   │   ├── app/                   # layout.tsx, page.tsx, globals.css
│   │   ├── components/
│   │   │   ├── map/CrisisMap.tsx
│   │   │   ├── events/            # EventFeed, EventDetailDrawer
│   │   │   ├── charts/            # StatsOverview, TrendChart, MLModelDashboard, DataQualityDashboard
│   │   │   ├── alerts/AlertCenter.tsx
│   │   │   └── layout/            # Sidebar, TopNav, Providers
│   │   ├── hooks/                 # useQueries, useWebSocket
│   │   ├── services/api.ts
│   │   ├── stores/index.ts
│   │   └── types/index.ts
│   └── tests/                     # EventFeed, api, stores — 57 tests
├── infrastructure/
│   ├── docker/postgres-init.sql
│   ├── nginx/nginx.conf
│   ├── prometheus/prometheus.yml
│   └── grafana/
│       ├── dashboards/overview.json
│       └── provisioning/
├── shared/
│   └── constants/domain.py
└── docs/
    └── FILE_MANIFEST.md
```

*Excluded from version control:* `.venv/`, `node_modules/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `frontend/coverage/`, `backend/.env` (real secrets), `infrastructure/nginx/ssl/*.pem` (generated locally via `make generate-ssl`), and all `.pkl` files except the committed `backend/ml_models/*.pkl` trained anomaly model.

*Not shown above:* `backend/app/application/` (commands/handlers/queries) exists as scaffolding for a future CQRS layer but currently contains only empty `__init__.py` files — see [Limitations](#-Limitations). Standard tooling/config files (`.eslintrc.json`, `tsconfig.json`, `postcss.config.js`, `package-lock.json`, `.gitattributes`) are omitted from this tree for brevity.

---

## 🚀 Local Setup

**Prerequisites:** Docker & Docker Compose, Make, OpenSSL.

```bash
git clone https://github.com/yamini-nlp/CrisisRadar.git
cd CrisisRadar

cp backend/.env.example backend/.env

make setup
make build
make up
make migrate
```

Backend: `http://localhost:8000/docs` (OpenAPI) · Frontend: `http://localhost:3000`

```bash
make test-backend
make test-frontend
make ingest-all
```

### Retraining the anomaly model

`backend/train_anomaly_model.py` fetches recent USGS earthquake events and retrains the anomaly detector. It only needs the packages in `backend/requirements-training.txt`, not the full app stack — the app's Python 3.12 pin in `requirements.txt` is unrelated to this script and shouldn't be changed to accommodate it.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-training.txt
python train_anomaly_model.py
```

---

## 🔒 Security

- `backend/.env` is excluded from version control; only `.env.example` (no real values) is committed.
- `infrastructure/nginx/ssl/*.pem` are generated locally via `make generate-ssl` and are not committed.
- JWT-based auth with `bcrypt` password hashing.
- Security headers (`X-Content-Type-Options`, `X-Frame-Options`, CSP-adjacent headers) applied via FastAPI middleware in `main.py`.
- CORS restricted to an explicit `ALLOWED_ORIGINS` list, not a wildcard.

---

## ⚠️ Limitations

- **The anomaly engine has a trained model** (`backend/ml_models/anomaly_model.pkl`), fit on 3,000 historical USGS earthquake events (M4.0+, trailing 365 days). **Severity and escalation engines still ship fallback-only** in this repository — their training pipelines exist in `ml/pipelines/training_pipeline.py` but haven't been run against a populated historical dataset here.
- **`backend/app/application/` (commands/handlers/queries) is empty scaffolding.** The directories exist with `__init__.py` stubs but no implemented commands, queries, or handlers — the app currently doesn't route through a CQRS layer despite the folder structure suggesting one.
- **`backend/tests/integration/` is empty.** The directory and its `__init__.py` exist but no integration tests have been written yet; current test coverage is unit tests (`backend/tests/unit/`) and API tests (`backend/tests/api/`) only.
- **Not deployed.** The Docker Compose stack runs 12 services (Postgres+PostGIS, Redis, RabbitMQ, Celery worker + beat, Airflow db/webserver/scheduler, Prometheus, Grafana, backend, frontend) — beyond what free-tier hosting supports as a single deployment. See the architecture diagram above for the intended production topology.
- **CI does not deploy anywhere real.** The `deploy-staging` and `deploy-production` jobs in `.github/workflows/ci.yml` are placeholders (they log an intended action) rather than live deployment steps.
- **Alert delivery (`alert_delivery.py`) and SMTP/Slack integration require external credentials** (SMTP host, Slack webhook) that are not provided and have not been exercised end-to-end.
- **Twitter/X is defined as an ingestion source in the data model (`IngestionSource.TWITTER`) but has no corresponding client implementation** — only USGS, NASA EONET, and ReliefWeb are live.

---

## 🔭 Future Work

- Run the severity and escalation training pipelines against a real historical dataset and commit versioned model artifacts, matching what's now done for the anomaly engine.
- Implement the CQRS `application/` layer (commands, queries, handlers) or remove the scaffolding if the pattern isn't going to be used.
- Add integration tests to `backend/tests/integration/`, which currently has none.
- Replace the placeholder deploy jobs in CI with an actual staging/production deployment target.
- Add an evaluation harness for the ML engines analogous to schema-conformance testing — e.g., backtesting severity/escalation scores against known historical outcomes.
- Implement a real ingestion client for at least one additional source (e.g., GDACS) to validate the `IngestionSource` abstraction beyond the three currently wired in.

---

<div align="center">

Built by Yamini G

</div>
