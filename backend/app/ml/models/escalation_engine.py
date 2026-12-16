from datetime import UTC, datetime
from typing import Any

import numpy as np

from app.core.logging import get_logger
from app.domain.entities.crisis_event import (
    CrisisEvent,
    EscalationPrediction,
    EventType,
)
from app.ml.model_loader import load_trusted_pickle

logger = get_logger(__name__)

METHOD_SHAP = "shap_tree_explainer"
METHOD_RULE = "rule_based_additive_contribution"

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

RULE_WEIGHTS: dict[str, float] = {
    "severity_score": 0.40,
    "event_type_weight": 0.25,
    "is_slow_onset": 0.10,
    "casualty_log": 0.15,
    "displacement_log": 0.10,
}

HIGH_POP_COUNTRIES = {"BD", "IN", "PK", "NG", "ET", "CD", "PH", "ID", "YE", "AF"}

SOURCE_RELIABILITY = {
    "usgs": 0.95,
    "nasa_eonet": 0.9,
    "reliefweb": 0.85,
    "twitter": 0.5,
    "manual": 0.7,
}

FEATURE_LABELS = {
    "severity_score": "Current Severity Level",
    "event_type_weight": "Historical Escalation Rate for Event Type",
    "is_slow_onset": "Slow-Onset Event Pattern",
    "casualty_log": "Reported Casualty Impact",
    "displacement_log": "Population Displacement Scale",
    "is_high_pop_country": "High Population Density Region",
    "magnitude_normalized": "Event Magnitude",
    "source_reliability": "Data Source Reliability",
}

SLOW_ONSET_TYPES = {EventType.DROUGHT, EventType.EPIDEMIC, EventType.CONFLICT}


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
        try:
            model = load_trusted_pickle("escalation_model.pkl")
        except Exception as exc:
            logger.warning("escalation_model_load_failed", error=str(exc))
            return
        if model is None:
            return
        self._model = model
        logger.info("escalation_model_loaded")
        self._init_shap()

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
        event_type_weight = ESCALATION_TYPE_WEIGHTS.get(event.event_type.value, 0.3)
        is_slow_onset = 1.0 if event.event_type in SLOW_ONSET_TYPES else 0.0

        has_casualties = 1.0 if event.casualty_count is not None else 0.0
        casualty_log = np.log1p(event.casualty_count or 0) / np.log1p(100000)
        displacement_log = np.log1p(event.displacement_count or 0) / np.log1p(10000000)
        area_log = np.log1p(event.affected_area_km2 or 0) / np.log1p(1000000)

        age_hours_normalized = min(_hours_since(event.occurred_at) / 168.0, 1.0)

        occurred = event.occurred_at
        hour_sin = np.sin(2 * np.pi * occurred.hour / 24)
        hour_cos = np.cos(2 * np.pi * occurred.hour / 24)
        month_normalized = (occurred.month - 1) / 11.0

        is_high_pop = 1.0 if event.country_code.upper() in HIGH_POP_COUNTRIES else 0.0
        source_rel = SOURCE_RELIABILITY.get(event.source.value, 0.7)

        return np.array(
            [
                severity,
                magnitude_normalized,
                event_type_weight,
                is_slow_onset,
                event.confidence_score,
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

    def _rule_contributions(self, features: np.ndarray) -> dict[str, float]:
        index = {name: i for i, name in enumerate(self._feature_names)}
        return {
            name: float(features[index[name]] * weight) for name, weight in RULE_WEIGHTS.items()
        }

    def _rule_based_probability(self, features: np.ndarray) -> float:
        return max(0.0, min(sum(self._rule_contributions(features).values()), 0.99))

    def _compute_shap_values(self, features: np.ndarray) -> dict[str, float]:
        if self._shap_explainer is None:
            return {}
        try:
            raw = self._shap_explainer.shap_values(features.reshape(1, -1))
            if isinstance(raw, list):
                values = np.asarray(raw[-1])[0]
            else:
                array = np.asarray(raw)
                values = array[0, :, -1] if array.ndim == 3 else array[0]
            return {
                name: float(val) for name, val in zip(self._feature_names, values, strict=False)
            }
        except Exception as exc:
            logger.warning("shap_computation_failed", error=str(exc))
            return {}

    def _build_top_factors(
        self, contributions: dict[str, float], method: str
    ) -> list[dict[str, Any]]:
        ranked = sorted(
            ((name, value) for name, value in contributions.items() if value != 0.0),
            key=lambda item: abs(item[1]),
            reverse=True,
        )
        return [
            {
                "factor": FEATURE_LABELS.get(name, name.replace("_", " ").title()),
                "technical_name": name,
                "contribution": round(value, 4),
                "direction": "increases" if value > 0 else "decreases",
                "magnitude": abs(round(value, 4)),
                "method": method,
            }
            for name, value in ranked[:7]
        ]

    def _build_reasoning(
        self, probability: float, event: CrisisEvent, top_factors: list[dict[str, Any]]
    ) -> str:
        level = "high" if probability > 0.7 else "moderate" if probability > 0.4 else "low"
        primary_factors = [f["factor"] for f in top_factors[:3]]
        factors_str = ", ".join(primary_factors) if primary_factors else "general risk indicators"
        age_hours = _hours_since(event.occurred_at)
        status = "active" if event.status.value == "active" else event.status.value
        slow_note = (
            " Slow-onset characteristics suggest prolonged impact."
            if event.event_type in SLOW_ONSET_TYPES
            else ""
        )

        return (
            f"The {event.event_type.value} event has a {level} escalation probability of "
            f"{probability:.0%} over the next 7 days. Primary contributing factors include "
            f"{factors_str}. The event occurred {age_hours:.1f} hours ago and remains "
            f"{status}.{slow_note}"
        )

    async def predict(self, event: CrisisEvent) -> EscalationPrediction:
        features = self._extract_features(event)

        probability: float | None = None
        if self._model is not None:
            try:
                prob_raw = self._model.predict_proba(features.reshape(1, -1))[0]
                probability = float(prob_raw[1]) if len(prob_raw) > 1 else float(prob_raw[0])
            except Exception as exc:
                logger.warning("escalation_predict_failed", error=str(exc))

        shap_values: dict[str, float] = {}
        if probability is not None:
            shap_values = self._compute_shap_values(features)
            contributions, method = shap_values, METHOD_SHAP
        else:
            probability = self._rule_based_probability(features)
            contributions, method = self._rule_contributions(features), METHOD_RULE

        top_factors = self._build_top_factors(contributions, method)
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
