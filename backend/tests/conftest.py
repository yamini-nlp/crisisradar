import os
import secrets
import tempfile

os.environ.setdefault("SECRET_KEY", secrets.token_hex(32))
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost:5432/test")
os.environ.setdefault("CELERY_BROKER_URL", "memory://")
os.environ.setdefault("CELERY_RESULT_BACKEND", "cache+memory://")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("LOG_LEVEL", "WARNING")
os.environ["ADMIN_USERNAME"] = "test_admin"
os.environ["ADMIN_PASSWORD"] = secrets.token_urlsafe(24)
os.environ["ANALYST_USERNAME"] = "test_analyst"
os.environ["ANALYST_PASSWORD"] = secrets.token_urlsafe(24)
os.environ["API_KEYS"] = secrets.token_urlsafe(48)
os.environ["ML_MODEL_DIR"] = tempfile.mkdtemp(prefix="crisisradar-test-models-")
