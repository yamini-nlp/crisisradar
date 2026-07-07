"""initial schema

Revision ID: 001_initial
Revises:
Create Date: 2025-01-01 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY
import geoalchemy2

revision = "001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm;")
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp";')

    op.create_table(
        "crisis_clusters",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("cluster_label", sa.Integer, nullable=False),
        sa.Column("centroid", geoalchemy2.Geography(geometry_type="POINT", srid=4326), nullable=False),
        sa.Column("event_count", sa.Integer, default=0),
        sa.Column("radius_km", sa.Float, default=0.0),
        sa.Column("dominant_event_type", sa.String(50), nullable=False),
        sa.Column("average_severity", sa.Float, default=0.0),
        sa.Column("bounding_box", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_clusters_updated_at", "crisis_clusters", ["updated_at"])
    op.create_index("ix_clusters_centroid", "crisis_clusters", ["centroid"], postgresql_using="gist")

    op.create_table(
        "events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("external_id", sa.String(255), nullable=False),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="active"),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("location", geoalchemy2.Geography(geometry_type="POINT", srid=4326), nullable=True),
        sa.Column("location_name", sa.String(500), server_default=""),
        sa.Column("country_code", sa.String(10), server_default=""),
        sa.Column("region", sa.String(255), server_default=""),
        sa.Column("magnitude", sa.Float, nullable=True),
        sa.Column("magnitude_unit", sa.String(50), server_default=""),
        sa.Column("affected_area_km2", sa.Float, nullable=True),
        sa.Column("affected_population", sa.BigInteger, nullable=True),
        sa.Column("casualty_count", sa.Integer, nullable=True),
        sa.Column("displacement_count", sa.Integer, nullable=True),
        sa.Column("confidence_score", sa.Float, server_default="1.0"),
        sa.Column("raw_data", JSONB, server_default="{}"),
        sa.Column("source_url", sa.Text, server_default=""),
        sa.Column("tags", ARRAY(sa.String), server_default="{}"),
        sa.Column("cluster_id", UUID(as_uuid=True), sa.ForeignKey("crisis_clusters.id"), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_unique_constraint("uq_events_external_source", "events", ["external_id", "source"])
    op.create_index("ix_events_occurred_at", "events", ["occurred_at"])
    op.create_index("ix_events_event_type", "events", ["event_type"])
    op.create_index("ix_events_source", "events", ["source"])
    op.create_index("ix_events_status", "events", ["status"])
    op.create_index("ix_events_country_code", "events", ["country_code"])
    op.create_index("ix_events_location", "events", ["location"], postgresql_using="gist")
    op.execute("CREATE INDEX ix_events_title_trgm ON events USING gin(title gin_trgm_ops);")

    op.create_table(
        "severity_scores",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("event_id", UUID(as_uuid=True), sa.ForeignKey("events.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("score", sa.Float, nullable=False),
        sa.Column("confidence_lower", sa.Float, nullable=False, server_default="0.0"),
        sa.Column("confidence_upper", sa.Float, nullable=False, server_default="10.0"),
        sa.Column("severity_level", sa.String(50), nullable=False),
        sa.Column("feature_contributions", JSONB, server_default="{}"),
        sa.Column("model_version", sa.String(50), server_default="1.0.0"),
        sa.Column("explanation", JSONB, server_default="{}"),
        sa.Column("computed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_severity_scores_event_id", "severity_scores", ["event_id"])
    op.create_index("ix_severity_scores_score", "severity_scores", ["score"])

    op.create_table(
        "escalation_predictions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("event_id", UUID(as_uuid=True), sa.ForeignKey("events.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("probability_7d", sa.Float, nullable=False),
        sa.Column("confidence", sa.Float, nullable=False),
        sa.Column("top_factors", JSONB, server_default="[]"),
        sa.Column("shap_values", JSONB, server_default="{}"),
        sa.Column("model_version", sa.String(50), server_default="1.0.0"),
        sa.Column("reasoning", sa.Text, server_default=""),
        sa.Column("limitations", ARRAY(sa.String), server_default="{}"),
        sa.Column("predicted_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "anomaly_detections",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("event_id", UUID(as_uuid=True), sa.ForeignKey("events.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("anomaly_score", sa.Float, nullable=False),
        sa.Column("is_anomaly", sa.Boolean, server_default="false"),
        sa.Column("anomaly_type", sa.String(100), server_default=""),
        sa.Column("contributing_features", JSONB, server_default="{}"),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("detected_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_anomaly_score", "anomaly_detections", ["anomaly_score"])
    op.create_index("ix_anomaly_detected_at", "anomaly_detections", ["detected_at"])

    op.create_table(
        "nlp_summaries",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("event_id", UUID(as_uuid=True), sa.ForeignKey("events.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("summary_text", sa.Text, server_default=""),
        sa.Column("entities", JSONB, server_default="[]"),
        sa.Column("keywords", ARRAY(sa.String), server_default="{}"),
        sa.Column("sentiment_score", sa.Float, server_default="0.0"),
        sa.Column("sentiment_label", sa.String(50), server_default="neutral"),
        sa.Column("detected_language", sa.String(10), server_default="en"),
        sa.Column("processed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "alert_rules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("rule_type", sa.String(50), nullable=False, server_default="threshold"),
        sa.Column("conditions", JSONB, nullable=False, server_default="{}"),
        sa.Column("notification_channels", ARRAY(sa.String), server_default="{}"),
        sa.Column("webhook_url", sa.Text, nullable=True),
        sa.Column("email_recipients", ARRAY(sa.String), server_default="{}"),
        sa.Column("slack_channel", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("cooldown_minutes", sa.Integer, server_default="60"),
        sa.Column("created_by", sa.String(255), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "alerts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("rule_id", UUID(as_uuid=True), sa.ForeignKey("alert_rules.id"), nullable=False),
        sa.Column("event_id", UUID(as_uuid=True), sa.ForeignKey("events.id"), nullable=True),
        sa.Column("cluster_id", UUID(as_uuid=True), sa.ForeignKey("crisis_clusters.id"), nullable=True),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("severity", sa.String(50), nullable=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_status", sa.String(50), server_default="pending"),
        sa.Column("delivery_attempts", sa.Integer, server_default="0"),
        sa.Column("reasoning", JSONB, server_default="{}"),
        sa.Column("acknowledged", sa.Boolean, server_default="false"),
        sa.Column("acknowledged_by", sa.String(255), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_alerts_triggered_at", "alerts", ["triggered_at"])
    op.create_index("ix_alerts_delivery_status", "alerts", ["delivery_status"])

    op.create_table(
        "model_versions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("model_name", sa.String(255), nullable=False),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column("model_type", sa.String(100), nullable=False),
        sa.Column("metrics", JSONB, server_default="{}"),
        sa.Column("feature_importance", JSONB, server_default="{}"),
        sa.Column("training_samples", sa.Integer, server_default="0"),
        sa.Column("training_duration_seconds", sa.Float, server_default="0.0"),
        sa.Column("is_active", sa.Boolean, server_default="false"),
        sa.Column("artifact_path", sa.Text, server_default=""),
        sa.Column("parameters", JSONB, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("deployed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "data_quality_metrics",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("completeness_score", sa.Float, server_default="1.0"),
        sa.Column("freshness_score", sa.Float, server_default="1.0"),
        sa.Column("consistency_score", sa.Float, server_default="1.0"),
        sa.Column("validity_score", sa.Float, server_default="1.0"),
        sa.Column("overall_score", sa.Float, server_default="1.0"),
        sa.Column("record_count", sa.Integer, server_default="0"),
        sa.Column("null_rate", sa.Float, server_default="0.0"),
        sa.Column("duplicate_rate", sa.Float, server_default="0.0"),
        sa.Column("schema_drift_detected", sa.Boolean, server_default="false"),
        sa.Column("details", JSONB, server_default="{}"),
        sa.Column("measured_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "source_health",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("source", sa.String(50), nullable=False, unique=True),
        sa.Column("is_healthy", sa.Boolean, server_default="true"),
        sa.Column("last_successful_fetch", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_failed_fetch", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consecutive_failures", sa.Integer, server_default="0"),
        sa.Column("average_response_ms", sa.Float, server_default="0.0"),
        sa.Column("events_ingested_24h", sa.Integer, server_default="0"),
        sa.Column("circuit_breaker_open", sa.Boolean, server_default="false"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("entity_type", sa.String(100), nullable=False),
        sa.Column("entity_id", UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("user_id", sa.String(255), nullable=True),
        sa.Column("ip_address", sa.String(50), nullable=True),
        sa.Column("changes", JSONB, server_default="{}"),
        sa.Column("metadata", JSONB, server_default="{}"),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_audit_timestamp", "audit_logs", ["timestamp"])
    op.create_index("ix_audit_entity_type", "audit_logs", ["entity_type"])

    op.create_table(
        "ingestion_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("source", sa.String(50), nullable=False),
        sa.Column("job_type", sa.String(100), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="running"),
        sa.Column("records_fetched", sa.Integer, server_default="0"),
        sa.Column("records_inserted", sa.Integer, server_default="0"),
        sa.Column("records_updated", sa.Integer, server_default="0"),
        sa.Column("records_skipped", sa.Integer, server_default="0"),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Float, nullable=True),
        sa.Column("metadata", JSONB, server_default="{}"),
    )
    op.create_index("ix_ingestion_jobs_started_at", "ingestion_jobs", ["started_at"])


def downgrade() -> None:
    for table in [
        "ingestion_jobs", "audit_logs", "source_health", "data_quality_metrics",
        "model_versions", "alerts", "alert_rules", "nlp_summaries",
        "anomaly_detections", "escalation_predictions", "severity_scores",
        "events", "crisis_clusters",
    ]:
        op.drop_table(table)
