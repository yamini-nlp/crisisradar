# CrisisRadar — File Manifest

```
crisisradar/
├── .github/
│   └── workflows/
│       └── ci.yml
├── airflow/
│   ├── dags/
│   │   ├── crisisradar_etl_pipeline.py  # ETL orchestration DAG
│   │   └── crisisradar_ml_retraining.py  # Anomaly model retraining DAG
│   └── plugins/
│       └── airflow_utils.py  # DAG helpers and manifest-aware model saving
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   │   ├── 001_initial.py
│   │   │   ├── 002_relabel_attributions.py  # Corrects legacy escalation attribution labels
│   │   │   └── __init__.py
│   │   ├── __init__.py
│   │   └── env.py
│   ├── app/
│   │   ├── api/
│   │   │   ├── v1/
│   │   │   │   ├── endpoints/
│   │   │   │   │   ├── __init__.py
│   │   │   │   │   ├── auth.py  # JWT login, API keys, login throttling, current-user dependency
│   │   │   │   │   ├── events.py  # Events API (authenticated)
│   │   │   │   │   ├── stats.py  # Stats, trends, clusters, anomalies, alerts, models, quality (authenticated)
│   │   │   │   │   └── websocket.py  # Live event stream (first-message auth)
│   │   │   │   ├── __init__.py
│   │   │   │   └── schemas.py  # Pydantic DTOs
│   │   │   └── __init__.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py  # Settings and validation
│   │   │   └── logging.py  # Structured logging
│   │   ├── domain/
│   │   │   ├── entities/
│   │   │   │   ├── __init__.py
│   │   │   │   └── crisis_event.py
│   │   │   ├── repositories/
│   │   │   │   ├── __init__.py
│   │   │   │   └── interfaces.py
│   │   │   ├── services/
│   │   │   │   ├── __init__.py
│   │   │   │   └── clustering_service.py  # HDBSCAN (scikit-learn) / DBSCAN clustering
│   │   │   └── __init__.py
│   │   ├── infrastructure/
│   │   │   ├── database/
│   │   │   │   ├── models/
│   │   │   │   │   ├── __init__.py
│   │   │   │   │   └── orm_models.py
│   │   │   │   ├── repositories/
│   │   │   │   │   ├── __init__.py
│   │   │   │   │   ├── crisis_event_repository.py
│   │   │   │   │   └── mappers.py
│   │   │   │   ├── __init__.py
│   │   │   │   └── session.py
│   │   │   ├── external/
│   │   │   │   ├── clients/
│   │   │   │   │   ├── __init__.py
│   │   │   │   │   ├── nasa_eonet_client.py
│   │   │   │   │   ├── reliefweb_client.py
│   │   │   │   │   └── usgs_client.py
│   │   │   │   └── __init__.py
│   │   │   └── __init__.py
│   │   ├── ml/
│   │   │   ├── models/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── anomaly_engine.py  # Isolation Forest anomaly detection
│   │   │   │   ├── escalation_engine.py  # 7-day escalation forecasting with labelled attributions
│   │   │   │   └── severity_engine.py  # Severity scoring
│   │   │   ├── __init__.py
│   │   │   └── model_loader.py  # Manifest-verified model loading and saving
│   │   ├── monitoring/
│   │   │   ├── __init__.py
│   │   │   ├── collector.py  # Database-backed gauge refresh loop
│   │   │   └── metrics.py  # Prometheus metric definitions
│   │   ├── workers/
│   │   │   ├── __init__.py
│   │   │   ├── celery_app.py  # Celery app and beat schedule
│   │   │   └── tasks.py  # Ingestion, scoring, clustering, alert and quality tasks
│   │   ├── __init__.py
│   │   └── main.py  # FastAPI app, middleware, metrics endpoint
│   ├── ml_models/
│   │   ├── anomaly_model.pkl  # Committed model (scikit-learn 1.9.0)
│   │   ├── anomaly_scaler.pkl  # Committed scaler (scikit-learn 1.9.0)
│   │   └── manifest.json  # SHA-256 and scikit-learn version of each model artifact
│   ├── tests/
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── test_events_api.py
│   │   │   └── test_websocket_auth.py
│   │   ├── integration/
│   │   │   ├── __init__.py
│   │   │   └── test_database_api.py
│   │   ├── unit/
│   │   │   ├── __init__.py
│   │   │   ├── test_anomaly_engine.py
│   │   │   ├── test_auth.py
│   │   │   ├── test_clustering_service.py
│   │   │   ├── test_escalation_engine.py
│   │   │   ├── test_model_loader.py
│   │   │   ├── test_severity_engine.py
│   │   │   └── test_usgs_client.py
│   │   ├── __init__.py
│   │   └── conftest.py
│   ├── .dockerignore
│   ├── .env.example  # Environment template (no secrets)
│   ├── alembic.ini  # Alembic configuration (URL comes from settings)
│   ├── Dockerfile  # Development and production targets
│   ├── pyproject.toml  # Ruff configuration
│   ├── pytest.ini  # Pytest configuration
│   ├── requirements-dev.txt  # Test and lint dependencies
│   ├── requirements-training.txt  # Standalone training dependencies
│   ├── requirements.txt  # Runtime dependencies
│   └── train_anomaly_model.py  # Trains the anomaly model from USGS data
├── docs/
│   └── FILE_MANIFEST.md
├── frontend/
│   ├── public/
│   │   └── .gitkeep
│   ├── src/
│   │   ├── app/
│   │   │   ├── globals.css
│   │   │   ├── layout.tsx
│   │   │   └── page.tsx
│   │   ├── components/
│   │   │   ├── alerts/
│   │   │   │   └── AlertCenter.tsx
│   │   │   ├── auth/
│   │   │   │   ├── AuthGate.tsx  # Renders the app only when signed in
│   │   │   │   └── LoginScreen.tsx  # Sign-in form
│   │   │   ├── charts/
│   │   │   │   ├── DataQualityDashboard.tsx
│   │   │   │   ├── MLModelDashboard.tsx
│   │   │   │   ├── StatsOverview.tsx
│   │   │   │   └── TrendChart.tsx
│   │   │   ├── events/
│   │   │   │   ├── EventDetailDrawer.tsx
│   │   │   │   └── EventFeed.tsx
│   │   │   ├── layout/
│   │   │   │   ├── Providers.tsx
│   │   │   │   ├── Sidebar.tsx
│   │   │   │   └── TopNav.tsx
│   │   │   └── map/
│   │   │       └── CrisisMap.tsx
│   │   ├── hooks/
│   │   │   ├── useQueries.ts
│   │   │   └── useWebSocket.ts
│   │   ├── services/
│   │   │   └── api.ts
│   │   ├── stores/
│   │   │   ├── auth.ts  # Session state
│   │   │   └── index.ts
│   │   └── types/
│   │       └── index.ts
│   ├── tests/
│   │   ├── api.test.ts
│   │   ├── auth.test.ts
│   │   ├── EventFeed.test.tsx
│   │   ├── setup.ts
│   │   └── stores.test.ts
│   ├── .eslintrc.json
│   ├── Dockerfile
│   ├── jest.config.js
│   ├── next.config.ts
│   ├── package.json
│   ├── postcss.config.js
│   ├── tailwind.config.ts
│   └── tsconfig.json
├── infrastructure/
│   ├── docker/
│   │   └── postgres-init.sql  # PostGIS extensions and UTC timezone
│   ├── grafana/
│   │   ├── dashboards/
│   │   │   └── overview.json  # Dashboard built from recorded metrics
│   │   └── provisioning/
│   │       ├── dashboards.yml
│   │       └── datasources.yml
│   └── prometheus/
│       └── prometheus.yml  # Scrapes the backend /metrics
├── scripts/
│   └── generate_env.py  # Generates backend/.env with random secrets
├── .editorconfig  # Editor defaults (final newline)
├── .gitattributes
├── .gitignore
├── docker-compose.yml  # Full stack (reads backend/.env)
├── Makefile  # Developer commands
└── README.md  # Project overview, setup, API and limitations
```