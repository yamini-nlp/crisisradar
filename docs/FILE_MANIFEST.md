# CrisisRadar — Complete File Manifest

crisisradar/
├── README.md
├── Makefile
├── docker-compose.yml
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pyproject.toml                    # Ruff + mypy config
│   ├── pytest.ini
│   ├── alembic.ini
│   ├── .env.example
│   │
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                       # FastAPI app, middleware, routes
│   │   │
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py                 # Pydantic settings
│   │   │   └── logging.py                # Structured logging (structlog)
│   │   │
│   │   ├── api/v1/
│   │   │   ├── __init__.py
│   │   │   ├── schemas.py                # Pydantic v2 DTOs
│   │   │   └── endpoints/
│   │   │       ├── __init__.py
│   │   │       ├── auth.py               # JWT auth + API key
│   │   │       ├── events.py             # Events CRUD
│   │   │       ├── stats.py              # Stats, clusters, anomalies, alerts, models, quality
│   │   │       └── websocket.py          # WebSocket streaming
│   │   │
│   │   ├── domain/
│   │   │   ├── entities/
│   │   │   │   ├── __init__.py
│   │   │   │   └── crisis_event.py       # All domain entities + enums
│   │   │   ├── repositories/
│   │   │   │   ├── __init__.py
│   │   │   │   └── interfaces.py         # ABC repository interfaces
│   │   │   └── services/
│   │   │       ├── __init__.py
│   │   │       └── clustering_service.py # HDBSCAN/DBSCAN + hotspot detection
│   │   │
│   │   ├── infrastructure/
│   │   │   ├── database/
│   │   │   │   ├── models/
│   │   │   │   │   ├── __init__.py
│   │   │   │   │   └── orm_models.py     # SQLAlchemy + GeoAlchemy2 ORM models
│   │   │   │   ├── repositories/
│   │   │   │   │   ├── __init__.py
│   │   │   │   │   ├── crisis_event_repository.py
│   │   │   │   │   └── mappers.py
│   │   │   │   └── session.py            # Async session management
│   │   │   ├── external/clients/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── usgs_client.py        # USGS + circuit breaker
│   │   │   │   ├── nasa_eonet_client.py  # NASA EONET
│   │   │   │   └── reliefweb_client.py   # ReliefWeb humanitarian
│   │   │   └── messaging/
│   │   │       ├── __init__.py
│   │   │       ├── cache.py              # Redis cache service
│   │   │       └── alert_delivery.py     # Email, webhook, Slack delivery
│   │   │
│   │   ├── ml/
│   │   │   ├── models/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── severity_engine.py    # Severity scoring (rule-based + XGBoost)
│   │   │   │   ├── escalation_engine.py  # 7-day escalation (XGBoost + SHAP)
│   │   │   │   └── anomaly_engine.py     # Isolation Forest anomaly detection
│   │   │   ├── features/
│   │   │   │   ├── __init__.py
│   │   │   │   └── feature_store.py      # File-system feature store
│   │   │   └── pipelines/
│   │   │       ├── __init__.py
│   │   │       └── training_pipeline.py  # Training pipelines for all models
│   │   │
│   │   ├── nlp/
│   │   │   ├── __init__.py
│   │   │   └── processor.py              # spaCy + transformers NLP pipeline
│   │   │
│   │   ├── monitoring/
│   │   │   ├── __init__.py
│   │   │   └── metrics.py                # Prometheus metrics registry
│   │   │
│   │   └── workers/
│   │       ├── __init__.py
│   │       ├── celery_app.py             # Celery app + beat schedule
│   │       └── tasks.py                  # All Celery tasks
│   │
│   ├── alembic/
│   │   ├── env.py                        # Async Alembic env
│   │   └── versions/
│   │       └── 001_initial.py            # Initial schema migration
│   │
│   └── tests/
│       ├── unit/
│       │   ├── test_severity_engine.py
│       │   ├── test_escalation_engine.py
│       │   ├── test_anomaly_engine.py
│       │   ├── test_clustering_service.py
│       │   └── test_usgs_client.py
│       ├── integration/                  # (DB integration tests)
│       └── api/
│           └── test_events_api.py
│
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── next.config.ts
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   ├── postcss.config.js
│   ├── jest.config.js
│   ├── .eslintrc.json
│   │
│   └── src/
│       ├── app/
│       │   ├── layout.tsx                # Root layout with providers
│       │   ├── page.tsx                  # Dashboard page (panel routing)
│       │   └── globals.css               # CrisisRadar design system
│       │
│       ├── components/
│       │   ├── layout/
│       │   │   ├── Providers.tsx         # QueryClient provider
│       │   │   └── TopNav.tsx            # Navigation bar
│       │   ├── map/
│       │   │   └── CrisisMap.tsx         # Mapbox GL live map
│       │   ├── events/
│       │   │   ├── EventFeed.tsx         # Live event feed + filters
│       │   │   └── EventDetailDrawer.tsx # Full ML insight drawer
│       │   ├── charts/
│       │   │   ├── StatsOverview.tsx     # Global statistics
│       │   │   ├── TrendChart.tsx        # Temporal trend analysis
│       │   │   ├── MLModelDashboard.tsx  # ML model registry
│       │   │   └── DataQualityDashboard.tsx
│       │   └── alerts/
│       │       └── AlertCenter.tsx       # Alert management
│       │
│       ├── hooks/
│       │   ├── useWebSocket.ts           # WS connection with reconnect
│       │   └── useQueries.ts             # React Query hooks
│       │
│       ├── services/
│       │   └── api.ts                    # Axios API client
│       │
│       ├── stores/
│       │   └── index.ts                  # Zustand state stores
│       │
│       └── types/
│           └── index.ts                  # TypeScript types + constants
│
├── airflow/
│   ├── dags/
│   │   ├── crisisradar_etl_pipeline.py   # Main ETL (every 15min)
│   │   └── crisisradar_ml_retraining.py  # Monthly ML retraining
│   └── plugins/
│       └── airflow_utils.py              # Shared DAG utilities
│
├── infrastructure/
│   ├── docker/
│   │   └── postgres-init.sql             # PostGIS + extension init
│   ├── nginx/
│   │   └── nginx.conf                    # Reverse proxy + SSL + rate limiting
│   ├── prometheus/
│   │   └── prometheus.yml                # Metrics scrape config
│   └── grafana/
│       ├── provisioning/
│       │   ├── datasources.yml
│       │   └── dashboards.yml
│       └── dashboards/
│           └── overview.json             # CrisisRadar Grafana dashboard
│
├── shared/
│   └── constants/
│       └── domain.py                     # Cross-service domain constants
│
└── .github/
    └── workflows/
        └── ci.yml                        # Full CI/CD pipeline
