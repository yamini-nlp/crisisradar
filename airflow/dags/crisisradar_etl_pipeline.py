import sys
from datetime import datetime, timedelta

from airflow.operators.empty import EmptyOperator
from airflow.operators.python import PythonOperator
from airflow.utils.trigger_rule import TriggerRule

from airflow import DAG

sys.path.insert(0, "/opt/airflow/plugins")

DEFAULT_ARGS = {
    "owner": "crisisradar",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=10),
}


def _dispatch(key: str, xcom_key: str, context) -> dict:
    from airflow_utils import dispatch_task

    result = dispatch_task(key)
    context["task_instance"].xcom_push(key=xcom_key, value=result["task_id"])
    return result


def fetch_usgs_events(**context):
    return _dispatch("usgs", "usgs_task_id", context)


def fetch_nasa_eonet(**context):
    return _dispatch("nasa_eonet", "eonet_task_id", context)


def fetch_reliefweb(**context):
    return _dispatch("reliefweb", "reliefweb_task_id", context)


def run_severity_scoring(**context):
    return _dispatch("score_events", "scoring_task_id", context)


def run_clustering(**context):
    return _dispatch("cluster_events", "clustering_task_id", context)


def run_anomaly_detection(**context):
    from airflow_utils import create_sync_engine
    from sqlalchemy import text

    engine = create_sync_engine()
    try:
        with engine.connect() as connection:
            count = connection.execute(
                text(
                    """
                    SELECT COUNT(*) FROM events e
                    LEFT JOIN anomaly_detections ad ON e.id = ad.event_id
                    WHERE ad.id IS NULL AND e.occurred_at >= NOW() - INTERVAL '24 hours'
                    """
                )
            ).scalar()
    finally:
        engine.dispose()

    context["task_instance"].xcom_push(key="pending_anomaly_events", value=count or 0)
    return {"events_pending_anomaly_detection": count or 0}


def compute_data_quality(**context):
    return _dispatch("compute_data_quality", "quality_task_id", context)


def send_pipeline_summary(**context):
    ti = context["task_instance"]
    usgs = ti.xcom_pull(key="usgs_task_id", task_ids="fetch_usgs") or "-"
    eonet = ti.xcom_pull(key="eonet_task_id", task_ids="fetch_nasa_eonet") or "-"
    rw = ti.xcom_pull(key="reliefweb_task_id", task_ids="fetch_reliefweb") or "-"
    scoring = ti.xcom_pull(key="scoring_task_id", task_ids="score_severity") or "-"
    clustering = ti.xcom_pull(key="clustering_task_id", task_ids="cluster_events") or "-"
    quality = ti.xcom_pull(key="quality_task_id", task_ids="data_quality_check") or "-"
    pending = ti.xcom_pull(key="pending_anomaly_events", task_ids="detect_anomalies") or 0

    print(
        "CrisisRadar pipeline summary\n"
        f"  USGS ingestion task:        {usgs}\n"
        f"  NASA EONET ingestion task:  {eonet}\n"
        f"  ReliefWeb ingestion task:   {rw}\n"
        f"  Scoring task:               {scoring}\n"
        f"  Clustering task:            {clustering}\n"
        f"  Data quality task:          {quality}\n"
        f"  Events pending anomaly run: {pending}\n"
        f"  Run time (UTC):             {datetime.utcnow().isoformat()[:19]}"
    )


with DAG(
    dag_id="crisisradar_etl_pipeline",
    description="Main ETL pipeline: ingestion, scoring, clustering, anomaly detection, quality",
    default_args=DEFAULT_ARGS,
    start_date=datetime(2025, 1, 1),
    schedule="*/15 * * * *",
    catchup=False,
    max_active_runs=1,
    max_active_tasks=8,
    tags=["crisisradar", "etl", "ingestion"],
) as dag:
    start = EmptyOperator(task_id="start")

    fetch_usgs = PythonOperator(
        task_id="fetch_usgs",
        python_callable=fetch_usgs_events,
        execution_timeout=timedelta(minutes=10),
        doc="Queue USGS earthquake ingestion on the Celery worker",
    )

    fetch_eonet = PythonOperator(
        task_id="fetch_nasa_eonet",
        python_callable=fetch_nasa_eonet,
        execution_timeout=timedelta(minutes=10),
        doc="Queue NASA EONET ingestion on the Celery worker",
    )

    fetch_rw = PythonOperator(
        task_id="fetch_reliefweb",
        python_callable=fetch_reliefweb,
        execution_timeout=timedelta(minutes=10),
        doc="Queue ReliefWeb ingestion on the Celery worker",
    )

    ingest_complete = EmptyOperator(
        task_id="ingestion_complete",
        trigger_rule=TriggerRule.ALL_DONE,
        doc="Synchronization point after all ingestion tasks are queued",
    )

    score_severity = PythonOperator(
        task_id="score_severity",
        python_callable=run_severity_scoring,
        execution_timeout=timedelta(minutes=15),
        doc="Queue severity, escalation and anomaly scoring for unscored events",
    )

    cluster_events = PythonOperator(
        task_id="cluster_events",
        python_callable=run_clustering,
        execution_timeout=timedelta(minutes=10),
        doc="Queue geospatial clustering of recent events",
    )

    detect_anomalies = PythonOperator(
        task_id="detect_anomalies",
        python_callable=run_anomaly_detection,
        execution_timeout=timedelta(minutes=10),
        doc="Count recent events still awaiting anomaly detection",
    )

    quality_check = PythonOperator(
        task_id="data_quality_check",
        python_callable=compute_data_quality,
        execution_timeout=timedelta(minutes=5),
        trigger_rule=TriggerRule.ALL_DONE,
        doc="Queue data quality metric computation for all sources",
    )

    summary = PythonOperator(
        task_id="pipeline_summary",
        python_callable=send_pipeline_summary,
        trigger_rule=TriggerRule.ALL_DONE,
        doc="Log pipeline execution summary",
    )

    end = EmptyOperator(task_id="end", trigger_rule=TriggerRule.ALL_DONE)

    start >> [fetch_usgs, fetch_eonet, fetch_rw] >> ingest_complete
    ingest_complete >> [score_severity, cluster_events, detect_anomalies]
    [score_severity, cluster_events, detect_anomalies] >> quality_check
    quality_check >> summary >> end
