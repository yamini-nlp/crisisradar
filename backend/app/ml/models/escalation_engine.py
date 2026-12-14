import os
import pickle
from datetime import UTC, datetime
from typing import Any

import numpy as np

from app.core.config import settings
from app.core.logging import get_logger
from app.domain.entities.crisis_event import (
    CrisisEvent,
    EscalationPrediction,
    EventType,
)

logger = get_logger(__name__)

ESCALATION_TYPE_WEIGHTS: dict[str, float] = {
    "earthquake": 0.6,
    "wildfire": 0.8,
    "flood": 0.7,
    "hurricane": 0.9,
    "tsunami": 0.7,
    "volcanic": 0.5,
    "epidemic": 0.95,
    "conflict": 0.85,
    "drought": 0.6,
    "landslide": 0.4,
    "tornado": 0.5,
    "industrial": 0.6,
    "unknown": 0.3,
}

SLOW_ONSET_TYPES = {EventType.DROUGHT, EventType.EPIDEMIC, EventType.CONFLICT}
FAST_ONSET_TYPES = {EventType.EARTHQUAKE, EventType.TSUNAMI, EventType.TORNADO}


def _hours_since(moment: datetime) -> float:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return (datetime.now(UTC) - moment).total_seconds() / 3600


class EscalationForecastingEngine:
    def __init__(self):
        self._model = None
        self._shap_explainer = None
        self._model_version = "1.0.0"
        self._feature_names = [
            "severity_score",
            "magnitude_normalized",
            "event_type_weight",
            "is_slow_onset",
            "confidence_score",
            "has_casualties",
            "casualty_log",
            "displacement_log",
            "area_log",
            "age_hours_normalized",
            "hour_sin",
            "hour_cos",
            "month_normalized",
            "is_high_pop_country",
            "source_reliability",
        ]
        self._load_model()

    def _load_model(self) -> None:
        model_path = os.path.join(settings.ML_MODEL_DIR, "escalation_model.pkl")
        if os.path.exists(model_path):
            try:
                with open(model_path, "rb") as f:
                    self._model = pickle.load(f)
                logger.info("escalation_model_loaded")
                self._init_shap()
            except Exception as exc:
                logger.warning("escalation_model_load_failed", error=str(exc))

    def _init_shap(self) -> None:
        if self._model is None:
            return
        try:
            import shap

            calibrated = getattr(self._model, "calibrated_classifiers_", None)
            target = calibrated[0].estimator if calibrated else self._model
            self._shap_explainer = shap.TreeExplainer(target)
            logger.info("shap_explainer_initialized")
        except ImportError:
            logger.warning("shap_not_available")
        except Exception as exc:
            logger.warning("shap_init_failed", error=str(exc))

    def _extract_features(self, event: CrisisEvent) -> np.ndarray:
        severity = 0.0
        if event.severity_score:
            severity = event.severity_score.score / 10.0

        magnitude_normalized = min((event.magnitude or 0.0) / 10.0, 1.0)
        event_type_str = event.event_type.value
        event_type_weight = ESCALATION_TYPE_WEIGHTS.get(event_type_str, 0.3)
        is_slow_onset = 1.0 if event.event_type in SLOW_ONSET_TYPES else 0.0

        confidence = event.confidence_score
        has_casualties = 1.0 if event.casualty_count is not None else 0.0
        casualty_log = np.log1p(event.casualty_count or 0) / np.log1p(100000)
        displacement_log = np.log1p(event.displacement_count or 0) / np.log1p(10000000)
        area_log = np.log1p(event.affected_area_km2 or 0) / np.log1p(1000000)

        age_hours = _hours_since(event.occurred_at)
        age_hours_normalized = min(age_hours / 168.0, 1.0)

        now = event.occurred_at
        hour_sin = np.sin(2 * np.pi * now.hour / 24)
        hour_cos = np.cos(2 * np.pi * now.hour / 24)
        month_normalized = (now.month - 1) / 11.0

        HIGH_POP_COUNTRIES = {"BD", "IN", "PK", "NG", "ET", "CD", "PH", "ID", "YE", "AF"}
        is_high_pop = 1.0 if event.country_code.upper() in HIGH_POP_COUNTRIES else 0.0

        SOURCE_RELIABILITY = {
            "usgs": 0.95,
            "nasa_eonet": 0.9,
            "reliefweb": 0.85,
            "twitter": 0.5,
            "manual": 0.7,
        }
        source_rel = SOURCE_RELIABILITY.get(event.source.value, 0.7)

        return np.array(
            [
                severity,
                magnitude_normalized,
                event_type_weight,
                is_slow_onset,
                confidence,
                has_casualties,
                casualty_log,
                displacement_log,
                area_log,
                age_hours_normalized,
                hour_sin,
                hour_cos,
                month_normalized,
                is_high_pop,
                source_rel,
            ],
            dtype=np.float32,
        )

    def _rule_based_probability(self, features: np.ndarray, event: CrisisEvent) -> float:
        severity = features[0]
        type_weight = features[2]
        is_slow = features[3]
        casualty_log = features[6]
        displacement_log = features[7]

        prob = 0.0
        prob += severity * 0.40
        prob += type_weight * 0.25
        prob += is_slow * 0.10
        prob += casualty_log * 0.15
        prob += displacement_log * 0.10

        return max(0.0, min(prob, 0.99))

    def _compute_shap_values(self, features: np.ndarray) -> dict[str, float]:
        if self._shap_explainer is None:
            weights = {
                "severity_score": 0.40,
                "event_type_weight": 0.25,
                "is_slow_onset": 0.10,
                "casualty_log": 0.15,
                "displacement_log": 0.10,
            }
            return {
                name: float(features[i] * weights.get(name, 0.0))
                for i, name in enumerate(self._feature_names)
            }

        try:
            shap_vals = self._shap_explainer.shap_values(features.reshape(1, -1))
            if isinstance(shap_vals, list):
                shap_vals = shap_vals[1]
            return {
                name: float(val)
                for name, val in zip(self._feature_names, shap_vals[0], strict=False)
            }
        except Exception as exc:
            logger.warning("shap_computation_failed", error=str(exc))
            return {}

    def _build_top_factors(
        self, shap_values: dict[str, float], features: np.ndarray
    ) -> list[dict[str, Any]]:
        sorted_factors = sorted(shap_values.items(), key=lambda x: abs(x[1]), reverse=True)
        top = []
        feature_labels = {
            "severity_score": "Current Severity Level",
            "event_type_weight": "Historical Escalation Rate for Event Type",
            "is_slow_onset": "Slow-Onset Event Pattern",
            "casualty_log": "Reported Casualty Impact",
            "displacement_log": "Population Displacement Scale",
            "is_high_pop_country": "High Population Density Region",
            "magnitude_normalized": "Event Magnitude",
            "source_reliability": "Data Source Reliability",
        }
        for factor_name, shap_val in sorted_factors[:7]:
            direction = "increases" if shap_val > 0 else "decreases"
            label = feature_labels.get(factor_name, factor_name.replace("_", " ").title())
            top.append(
                {
                    "factor": label,
                    "technical_name": factor_name,
                    "shap_value": round(shap_val, 4),
                    "direction": direction,
                    "magnitude": abs(round(shap_val, 4)),
                }
            )
        return top

    def _build_reasoning(
        self, probability: float, event: CrisisEvent, top_factors: list[dict[str, Any]]
    ) -> str:
        level = "high" if probability > 0.7 else "moderate" if probability > 0.4 else "low"
        primary_factors = [f["factor"] for f in top_factors[:3]]
        factors_str = ", ".join(primary_factors) if primary_factors else "general risk indicators"
        age_hours = _hours_since(event.occurred_at)

        return (
            f"The {event.event_type.value} event has a {level} escalation probability of "
            f"{probability:.0%} over the next 7 days. Primary contributing factors include "
            f"{factors_str}. The event occurred {age_hours:.1f} hours ago and remains "
            f"{'active' if event.status.value == 'active' else event.status.value}. "
            f"{'Slow-onset characteristics suggest prolonged impact.' if event.event_type in SLOW_ONSET_TYPES else ''}"
        )

    async def predict(self, event: CrisisEvent) -> EscalationPrediction:
        features = self._extract_features(event)

        if self._model is not None:
            try:
                prob_raw = self._model.predict_proba(features.reshape(1, -1))[0]
                probability = float(prob_raw[1]) if len(prob_raw) > 1 else float(prob_raw[0])
            except Exception as exc:
                logger.warning("escalation_predict_failed", error=str(exc))
                probability = self._rule_based_probability(features, event)
        else:
            probability = self._rule_based_probability(features, event)

        shap_values = self._compute_shap_values(features)
        top_factors = self._build_top_factors(shap_values, features)
        reasoning = self._build_reasoning(probability, event, top_factors)

        confidence = min(0.95, event.confidence_score * 0.9 + 0.05)
        if event.severity_score:
            confidence = min(0.95, confidence + 0.05)

        return EscalationPrediction(
            event_id=event.id,
            probability_7d=round(probability, 4),
            confidence=round(confidence, 4),
            top_factors=top_factors,
            shap_values={k: round(v, 4) for k, v in shap_values.items()},
            model_version=self._model_version,
            reasoning=reasoning,
            limitations=[
                "Prediction horizon limited to 7 days",
                "Does not account for humanitarian intervention capacity",
                "Weather and climate forecasts not integrated",
                "Political stability factors partially captured",
                "Trained on historical data which may not reflect novel event patterns",
            ],
        )

    async def batch_predict(self, events: list[CrisisEvent]) -> list[EscalationPrediction]:
        results = []
        for event in events:
            try:
                prediction = await self.predict(event)
                results.append(prediction)
            except Exception as exc:
                logger.error(
                    "escalation_batch_predict_error", event_id=str(event.id), error=str(exc)
                )
        return results

