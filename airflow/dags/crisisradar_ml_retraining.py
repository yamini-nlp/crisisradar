from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.empty import EmptyOperator
from airflow.utils.trigger_rule import TriggerRule

DEFAULT_ARGS = {
    "owner": "crisisradar_ml",
    "depends_on_past": False,
    "email_on_failure": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

import os
CRISISRADAR_DB_URL = os.environ.get(
    "CRISISRADAR_DB_URL",
    "postgresql://crisisradar:crisisradar_secret@postgres:5432/crisisradar",
)
ML_MODEL_DIR = "/opt/airflow/ml_models"
MIN_TRAINING_SAMPLES = 100


def collect_training_data(**context):
    import asyncio

    async def _run():
        from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
        from sqlalchemy import text

        db_url = CRISISRADAR_DB_URL.replace("postgresql://", "postgresql+asyncpg://")
        engine = create_async_engine(db_url)
        factory = async_sessionmaker(engine, expire_on_commit=False)

        async with factory() as session:
            result = await session.execute(
                text("""
                    SELECT
                        e.id, e.event_type, e.source, e.magnitude, e.confidence_score,
                        e.casualty_count, e.displacement_count, e.affected_area_km2,
                        e.occurred_at, e.country_code,
                        ss.score as severity_score,
                        ep.probability_7d as escalation_prob
                    FROM events e
                    LEFT JOIN severity_scores ss ON e.id = ss.event_id
                    LEFT JOIN escalation_predictions ep ON e.id = ep.event_id
                    WHERE e.occurred_at >= NOW() - INTERVAL '180 days'
                    AND ss.id IS NOT NULL
                    LIMIT 50000
                """)
            )
            rows = result.fetchall()
            await engine.dispose()
            return len(rows)

    count = asyncio.run(_run())
    context["task_instance"].xcom_push(key="training_samples", value=count)
    return {"training_samples": count}


def retrain_severity_model(**context):
    n_samples = context["task_instance"].xcom_pull(key="training_samples", task_ids="collect_data") or 0
    print(f"Skipping severity model retraining. {n_samples} historical events are available, but severity_scores.score is itself produced by this same engine rather than an independently observed outcome, so retraining on it would only distil the existing rule-based formula rather than learn from real ground truth.")
    return {"status": "skipped", "reason": "no_independent_ground_truth_labels", "training_samples": n_samples}


def retrain_escalation_model(**context):
    n_samples = context["task_instance"].xcom_pull(key="training_samples", task_ids="collect_data") or 0
    print(f"Skipping escalation model retraining. {n_samples} historical events are available, but escalation_predictions.probability_7d is itself produced by this same engine rather than an independently observed outcome, so retraining on it would only distil the existing rule-based formula rather than learn from real ground truth.")
    return {"status": "skipped", "reason": "no_independent_ground_truth_labels", "training_samples": n_samples}


def retrain_anomaly_model(**context):
    import asyncio
    import pickle
    import numpy as np
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler

    async def _fetch_rows():
        from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
        from sqlalchemy import text

        db_url = CRISISRADAR_DB_URL.replace("postgresql://", "postgresql+asyncpg://")
        engine = create_async_engine(db_url)
        factory = async_sessionmaker(engine, expire_on_commit=False)

        async with factory() as session:
            result = await session.execute(
                text("""
                    SELECT
                        e.magnitude, e.confidence_score, e.casualty_count,
                        e.displacement_count, e.affected_area_km2, e.occurred_at,
                        ss.score as severity_score
                    FROM events e
                    LEFT JOIN severity_scores ss ON e.id = ss.event_id
                    WHERE e.occurred_at >= NOW() - INTERVAL '180 days'
                    LIMIT 5000
                """)
            )
            rows = result.fetchall()
            await engine.dispose()
            return rows

    rows = asyncio.run(_fetch_rows())

    if len(rows) < MIN_TRAINING_SAMPLES:
        print(f"Skipping anomaly model retraining. Only {len(rows)} real events available, need at least {MIN_TRAINING_SAMPLES}.")
        return {"status": "skipped", "reason": "insufficient_real_data", "n_available": len(rows)}

    feature_rows = []
    for row in rows:
        magnitude = row.magnitude or 0.0
        severity = row.severity_score or 0.0
        confidence = row.confidence_score or 0.0
        casualty_count = row.casualty_count or 0
        displacement = row.displacement_count or 0
        affected_area = row.affected_area_km2 or 0.0
        occurred_at = row.occurred_at or datetime.utcnow()
        hour = occurred_at.hour
        day_of_week = occurred_at.weekday()
        month = occurred_at.month - 1

        feature_rows.append([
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
        ])

    X = np.array(feature_rows, dtype=np.float32)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = IsolationForest(
        n_estimators=200,
        contamination=0.05,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_scaled)

    os.makedirs(ML_MODEL_DIR, exist_ok=True)
    with open(os.path.join(ML_MODEL_DIR, "anomaly_model.pkl"), "wb") as f:
        pickle.dump(model, f)
    with open(os.path.join(ML_MODEL_DIR, "anomaly_scaler.pkl"), "wb") as f:
        pickle.dump(scaler, f)

    print(f"Anomaly model retrained successfully on {len(rows)} real historical events.")
    return {"status": "success", "n_samples": len(rows)}


def register_model_versions(**context):
    import asyncio
    import uuid
    from datetime import datetime

    severity_result = context["task_instance"].xcom_pull(task_ids="retrain_severity") or {}
    escalation_result = context["task_instance"].xcom_pull(task_ids="retrain_escalation") or {}
    anomaly_result = context["task_instance"].xcom_pull(task_ids="retrain_anomaly") or {}

    async def _run():
        from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
        from sqlalchemy import text

        db_url = CRISISRADAR_DB_URL.replace("postgresql://", "postgresql+asyncpg://")
        engine = create_async_engine(db_url)
        factory = async_sessionmaker(engine, expire_on_commit=False)

        version = datetime.utcnow().strftime("v%Y%m%d_%H%M")

        entries = [
            ("severity_scorer", severity_result, "rule_based_fallback"),
            ("escalation_forecaster", escalation_result, "rule_based_fallback"),
            ("anomaly_detector", anomaly_result, "isolation_forest"),
        ]

        async with factory() as session:
            for model_name, result, model_type in entries:
                if result.get("status") != "success":
                    continue
                await session.execute(text("UPDATE model_versions SET is_active = false WHERE model_name = :n"), {"n": model_name})
                await session.execute(
                    text("""
                        INSERT INTO model_versions
                        (id, model_name, version, model_type, metrics, feature_importance,
                         training_samples, training_duration_seconds, is_active, artifact_path,
                         parameters, created_at, deployed_at)
                        VALUES (:id, :name, :version, :type, :metrics::jsonb, '{}'::jsonb,
                                :samples, :duration, true, :path, '{}'::jsonb, NOW(), NOW())
                    """),
                    {
                        "id": str(uuid.uuid4()),
                        "name": model_name,
                        "version": version,
                        "type": model_type,
                        "metrics": str(result).replace("'", '"'),
                        "samples": result.get("n_samples", 0),
                        "duration": 30.0,
                        "path": f"{ML_MODEL_DIR}/{model_name}.pkl",
                    }
                )
            await session.commit()

        await engine.dispose()
        return {"registered": True, "version": version}

    return asyncio.run(_run())


with DAG(
    dag_id="crisisradar_ml_retraining",
    description="Monthly ML model retraining pipeline with evaluation and model registry",
    default_args=DEFAULT_ARGS,
    start_date=datetime(2025, 1, 1),
    schedule_interval="0 2 1 * *",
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