import json
import os
import sys
import time
import uuid
from datetime import datetime, timedelta

from airflow.operators.empty import EmptyOperator
from airflow.operators.python import PythonOperator
from airflow.utils.trigger_rule import TriggerRule

from airflow import DAG

sys.path.insert(0, "/opt/airflow/plugins")

DEFAULT_ARGS = {
    "owner": "crisisradar_ml",
    "depends_on_past": False,
    "email_on_failure": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

ML_MODEL_DIR = os.environ.get("CRISISRADAR_ML_MODEL_DIR", "/opt/airflow/ml_models")
MIN_TRAINING_SAMPLES = 100
ANOMALY_CONTAMINATION = 0.05


def collect_training_data(**context):
    from airflow_utils import create_sync_engine
    from sqlalchemy import text

    engine = create_sync_engine()
    try:
        with engine.connect() as connection:
            count = connection.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM events e
                    LEFT JOIN severity_scores ss ON e.id = ss.event_id
                    WHERE e.occurred_at >= NOW() - INTERVAL '180 days'
                    AND ss.id IS NOT NULL
                    """
                )
            ).scalar()
    finally:
        engine.dispose()

    count = int(count or 0)
    context["task_instance"].xcom_push(key="training_samples", value=count)
    return {"training_samples": count}


def retrain_severity_model(**context):
    n_samples = (
        context["task_instance"].xcom_pull(key="training_samples", task_ids="collect_data") or 0
    )
    print(
        f"Skipping severity model retraining. {n_samples} historical events are available, "
        "but severity_scores.score is itself produced by this same engine rather than an "
        "independently observed outcome, so retraining on it would only distil the existing "
        "rule-based formula rather than learn from real ground truth."
    )
    return {
        "status": "skipped",
        "reason": "no_independent_ground_truth_labels",
        "training_samples": n_samples,
    }


def retrain_escalation_model(**context):
    n_samples = (
        context["task_instance"].xcom_pull(key="training_samples", task_ids="collect_data") or 0
    )
    print(
        f"Skipping escalation model retraining. {n_samples} historical events are available, "
        "but escalation_predictions.probability_7d is itself produced by this same engine "
        "rather than an independently observed outcome, so retraining on it would only distil "
        "the existing rule-based formula rather than learn from real ground truth."
    )
    return {
        "status": "skipped",
        "reason": "no_independent_ground_truth_labels",
        "training_samples": n_samples,
    }


def retrain_anomaly_model(**context):
    import pickle

    import numpy as np
    from airflow_utils import create_sync_engine
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    from sqlalchemy import text

    started = time.monotonic()

    engine = create_sync_engine()
    try:
        with engine.connect() as connection:
            rows = connection.execute(
                text(
                    """
                    SELECT
                        e.magnitude, e.confidence_score, e.casualty_count,
                        e.displacement_count, e.affected_area_km2, e.occurred_at,
                        ss.score AS severity_score
                    FROM events e
                    LEFT JOIN severity_scores ss ON e.id = ss.event_id
                    WHERE e.occurred_at >= NOW() - INTERVAL '180 days'
                    LIMIT 5000
                    """
                )
            ).fetchall()
    finally:
        engine.dispose()

    if len(rows) < MIN_TRAINING_SAMPLES:
        print(
            f"Skipping anomaly model retraining. Only {len(rows)} real events available, "
            f"need at least {MIN_TRAINING_SAMPLES}."
        )
        return {"status": "skipped", "reason": "insufficient_real_data", "n_available": len(rows)}

    feature_rows = []
    for row in rows:
        magnitude = row.magnitude or 0.0
        severity = row.severity_score or 0.0
        confidence = row.confidence_score if row.confidence_score is not None else 1.0
        casualty_count = row.casualty_count or 0
        displacement = row.displacement_count or 0
        affected_area = row.affected_area_km2 or 0.0
        occurred_at = row.occurred_at or datetime.utcnow()
        hour = occurred_at.hour
        day_of_week = occurred_at.weekday()
        month = occurred_at.month - 1

        feature_rows.append(
            [
                magnitude,
                severity,
                confidence,
                1.0 if row.casualty_count is not None else 0.0,
                np.log1p(casualty_count),
                np.log1p(displacement),
                np.log1p(affected_area),
                np.sin(2 * np.pi * hour / 24),
                np.cos(2 * np.pi * hour / 24),
                np.sin(2 * np.pi * day_of_week / 7),
                np.cos(2 * np.pi * day_of_week / 7),
                np.sin(2 * np.pi * month / 12),
                np.cos(2 * np.pi * month / 12),
            ]
        )

    features = np.array(feature_rows, dtype=np.float32)

    scaler = StandardScaler()
    features_scaled = scaler.fit_transform(features)

    model = IsolationForest(
        n_estimators=200,
        contamination=ANOMALY_CONTAMINATION,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(features_scaled)
    training_anomaly_rate = float((model.predict(features_scaled) == -1).mean())

    os.makedirs(ML_MODEL_DIR, exist_ok=True)
    with open(os.path.join(ML_MODEL_DIR, "anomaly_model.pkl"), "wb") as f:
        pickle.dump(model, f)
    with open(os.path.join(ML_MODEL_DIR, "anomaly_scaler.pkl"), "wb") as f:
        pickle.dump(scaler, f)

    print(f"Anomaly model retrained successfully on {len(rows)} real historical events.")
    return {
        "status": "success",
        "n_samples": len(rows),
        "duration_seconds": round(time.monotonic() - started, 2),
        "metrics": {
            "contamination": ANOMALY_CONTAMINATION,
            "training_anomaly_rate": round(training_anomaly_rate, 4),
        },
    }


def register_model_versions(**context):
    from airflow_utils import create_sync_engine
    from sqlalchemy import text

    task_instance = context["task_instance"]
    severity_result = task_instance.xcom_pull(task_ids="retrain_severity") or {}
    escalation_result = task_instance.xcom_pull(task_ids="retrain_escalation") or {}
    anomaly_result = task_instance.xcom_pull(task_ids="retrain_anomaly") or {}

    version = datetime.utcnow().strftime("v%Y%m%d_%H%M")

    entries = [
        ("severity_scorer", severity_result, "rule_based_fallback", "severity_model.pkl"),
        ("escalation_forecaster", escalation_result, "rule_based_fallback", "escalation_model.pkl"),
        ("anomaly_detector", anomaly_result, "isolation_forest", "anomaly_model.pkl"),
    ]

    registered = []
    engine = create_sync_engine()
    try:
        with engine.begin() as connection:
            for model_name, result, model_type, artifact in entries:
                if result.get("status") != "success":
                    continue
                connection.execute(
                    text("UPDATE model_versions SET is_active = false WHERE model_name = :name"),
                    {"name": model_name},
                )
                connection.execute(
                    text(
                        """
                        INSERT INTO model_versions
                        (id, model_name, version, model_type, metrics, feature_importance,
                         training_samples, training_duration_seconds, is_active, artifact_path,
                         parameters, created_at, deployed_at)
                        VALUES (:id, :name, :version, :type, CAST(:metrics AS jsonb),
                                CAST('{}' AS jsonb), :samples, :duration, true, :path,
                                CAST('{}' AS jsonb), NOW(), NOW())
                        """
                    ),
                    {
                        "id": str(uuid.uuid4()),
                        "name": model_name,
                        "version": version,
                        "type": model_type,
                        "metrics": json.dumps(result.get("metrics", {})),
                        "samples": int(result.get("n_samples", 0)),
                        "duration": float(result.get("duration_seconds", 0.0)),
                        "path": os.path.join(ML_MODEL_DIR, artifact),
                    },
                )
                registered.append(model_name)
    finally:
        engine.dispose()

    return {"registered": registered, "version": version}


with DAG(
    dag_id="crisisradar_ml_retraining",
    description="Monthly ML model retraining pipeline with evaluation and model registry",
    default_args=DEFAULT_ARGS,
    start_date=datetime(2025, 1, 1),
    schedule="0 2 1 * *",
    catchup=False,
    max_active_runs=1,
    tags=["crisisradar", "ml", "training"],
) as dag:
    start = EmptyOperator(task_id="start")

    collect_data = PythonOperator(
        task_id="collect_data",
        python_callable=collect_training_data,
        execution_timeout=timedelta(minutes=20),
    )

    retrain_severity = PythonOperator(
        task_id="retrain_severity",
        python_callable=retrain_severity_model,
        execution_timeout=timedelta(minutes=30),
    )

    retrain_escalation = PythonOperator(
        task_id="retrain_escalation",
        python_callable=retrain_escalation_model,
        execution_timeout=timedelta(minutes=30),
    )

    retrain_anomaly = PythonOperator(
        task_id="retrain_anomaly",
        python_callable=retrain_anomaly_model,
        execution_timeout=timedelta(minutes=20),
    )

    register_models = PythonOperator(
        task_id="register_models",
        python_callable=register_model_versions,
        trigger_rule=TriggerRule.ALL_SUCCESS,
        execution_timeout=timedelta(minutes=10),
    )

    end = EmptyOperator(task_id="end")

    start >> collect_data >> [retrain_severity, retrain_escalation, retrain_anomaly]
    [retrain_severity, retrain_escalation, retrain_anomaly] >> register_models >> end