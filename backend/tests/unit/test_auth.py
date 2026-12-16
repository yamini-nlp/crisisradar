import os

import pytest

from app.api.v1.endpoints.auth import LoginThrottle, resolve_user
from app.api.v1.endpoints.stats import detect_anomalous_buckets
from app.core.config import Settings


def test_throttle_blocks_after_max_failures():
    throttle = LoginThrottle(max_failures=3, window_seconds=60)
    for _ in range(2):
        throttle.record_failure("1.2.3.4")
    assert throttle.retry_after("1.2.3.4") == 0
    throttle.record_failure("1.2.3.4")
    assert throttle.retry_after("1.2.3.4") > 0
    assert throttle.retry_after("5.6.7.8") == 0


def test_throttle_reset_clears_failures():
    throttle = LoginThrottle(max_failures=1, window_seconds=60)
    throttle.record_failure("ip")
    assert throttle.retry_after("ip") > 0
    throttle.reset("ip")
    assert throttle.retry_after("ip") == 0


def test_resolve_user_with_valid_api_key():
    user = resolve_user(None, os.environ["API_KEYS"])
    assert user == {"username": "api_client", "role": "analyst"}


def test_resolve_user_rejects_unknown_api_key():
    assert resolve_user(None, "x" * 40) is None
    assert resolve_user(None, None) is None


def test_settings_reject_short_secret_key():
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            SECRET_KEY="short",
            DATABASE_URL="postgresql://u:p@localhost/db",
            CELERY_BROKER_URL="memory://",
            CELERY_RESULT_BACKEND="cache+memory://",
        )


def test_settings_reject_placeholder_secret_key():
    with pytest.raises(ValueError, match="placeholder"):
        Settings(
            SECRET_KEY="change-this-to-a-random-32-character-minimum-secret-key",
            DATABASE_URL="postgresql://u:p@localhost/db",
            CELERY_BROKER_URL="memory://",
            CELERY_RESULT_BACKEND="cache+memory://",
        )


def test_settings_require_username_and_password_together():
    with pytest.raises(ValueError, match="set together"):
        Settings(
            SECRET_KEY="k" * 40,
            DATABASE_URL="postgresql://u:p@localhost/db",
            CELERY_BROKER_URL="memory://",
            CELERY_RESULT_BACKEND="cache+memory://",
            ADMIN_USERNAME="someone",
            ADMIN_PASSWORD=None,
        )


def test_anomalous_buckets_flags_spike():
    counts = [5, 6, 5, 4, 6, 5, 5, 60, 5, 6]
    assert detect_anomalous_buckets(counts) == [7]


def test_anomalous_buckets_flags_drop_to_zero():
    counts = [20, 22, 19, 21, 20, 0, 21, 20, 22]
    assert detect_anomalous_buckets(counts) == [5]


def test_anomalous_buckets_handles_zero_mad():
    counts = [1, 1, 1, 1, 1, 1, 1, 1, 40, 1]
    assert detect_anomalous_buckets(counts) == [8]


def test_anomalous_buckets_needs_enough_data():
    assert detect_anomalous_buckets([1, 2, 100]) == []


def test_anomalous_buckets_constant_series():
    assert detect_anomalous_buckets([4] * 12) == []
