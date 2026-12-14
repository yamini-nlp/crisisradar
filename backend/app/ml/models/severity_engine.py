import os
import pickle
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import numpy as np

from app.core.config import settings
from app.core.logging import get_logger
from app.domain.entities.crisis_event import (
    CrisisEvent,
    EventType,
    SeverityLevel,
    SeverityScore,
)

logger = get_logger(__name__)

POPULATION_DENSITY_LOOKUP: dict[str, float] = {
    "earthquake": 1.0,
    "wildfire": 0.3,
    "flood": 0.8,
    "hurricane": 0.9,
    "tsunami": 1.2,
    "volcanic": 0.6,
    "epidemic": 1.5,
    "conflict": 1.0,
    "drought": 0.5,
    "landslide": 0.4,
    "tornado": 0.7,
    "industrial": 0.5,
    "unknown": 0.3,
}

HISTORICAL_RISK_BASELINE: dict[str, float] = {
    "earthquake": 6.5,
    "wildfire": 4.5,
    "flood": 5.0,
    "hurricane": 7.0,
    "tsunami": 7.5,
    "volcanic": 6.0,
    "epidemic": 6.8,
    "conflict": 7.2,
    "drought": 5.5,
    "landslide": 4.0,
    "tornado": 5.5,
    "industrial": 5.0,
    "unknown": 3.0,
}

HIGH_RISK_REGIONS = {
    "earthquake": ["JP", "TR", "ID", "CL", "US", "CN", "IR", "PH", "NZ", "GR"],
    "wildfire": ["AU", "US", "CA", "RU", "BR", "PT", "GR", "TR"],
    "flood": ["BD", "IN", "PK", "CN", "NG", "ET", "MZ", "VN"],
    "hurricane": ["US", "PH", "JM", "CU", "HT", "MX", "BD", "IN"],
    "epidemic": ["CD", "NG", "ET", "SD", "SO", "YE", "AF"],
}


def _hours_since(moment: datetime) -> float:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return (datetime.now(UTC) - moment).total_seconds() / 3600


@dataclass
class FeatureVector:
    magnitude_normalized: float
    magnitude_squared: float
    population_density_factor: float
    historical_risk_score: float
    is_high_risk_region: float
    temporal_hour_sin: float
    temporal_hour_cos: float
    temporal_month_sin: float
    temporal_month_cos: float
    event_type_encoded: float
    recency_score: float
    confidence_weight: float
    has_casualty_data: float
    casualty_normalized: float
    displacement_normalized: float
    affected_area_log: float
    magnitude_x_population: float
    historical_x_region: float


class SeverityScoringEngine:
    def __init__(self):
        self._model = None
        self._calibration_model = None
        self._model_version = "1.0.0"
        self._model_loaded = False
        self._event_type_encoding: dict[str, float] = {
            evt.value: idx / len(EventType) for idx, evt in enumerate(EventType)
        }
        self._load_model()

    def _load_model(self) -> None:
        model_path = os.path.join(settings.ML_MODEL_DIR, "severity_model.pkl")
        calibration_path = os.path.join(settings.ML_MODEL_DIR, "severity_calibration.pkl")

        if os.path.exists(model_path):
            try:
                with open(model_path, "rb") as f:
                    self._model = pickle.load(f)
                self._model_loaded = True
                logger.info("severity_model_loaded", path=model_path)
            except Exception as exc:
                logger.warning("severity_model_load_failed", error=str(exc))

        if os.path.exists(calibration_path):
            try:
                with open(calibration_path, "rb") as f:
                    self._calibration_model = pickle.load(f)
            except Exception as exc:
                logger.warning("calibration_model_load_failed", error=str(exc))

    def _extract_features(self, event: CrisisEvent) -> FeatureVector:
        magnitude = event.magnitude or 0.0
        magnitude_normalized = min(magnitude / 10.0, 1.0)
        magnitude_squared = magnitude_normalized**2

        event_type_str = event.event_type.value
        population_density_factor = POPULATION_DENSITY_LOOKUP.get(event_type_str, 0.3)
        historical_risk_score = HISTORICAL_RISK_BASELINE.get(event_type_str, 3.0) / 10.0

        high_risk_list = HIGH_RISK_REGIONS.get(event_type_str, [])
        is_high_risk_region = 1.0 if event.country_code.upper() in high_risk_list else 0.0

        now = event.occurred_at
        hour = now.hour
        month = now.month
        temporal_hour_sin = np.sin(2 * np.pi * hour / 24)
        temporal_hour_cos = np.cos(2 * np.pi * hour / 24)
        temporal_month_sin = np.sin(2 * np.pi * (month - 1) / 12)
        temporal_month_cos = np.cos(2 * np.pi * (month - 1) / 12)

        event_type_encoded = self._event_type_encoding.get(event_type_str, 0.0)

        age_hours = _hours_since(event.occurred_at)
        recency_score = max(0.0, 1.0 - age_hours / 168.0)

        confidence_weight = event.confidence_score

        has_casualty_data = 1.0 if event.casualty_count is not None else 0.0
        casualty_normalized = min((event.casualty_count or 0) / 10000.0, 1.0)
        displacement_normalized = min((event.displacement_count or 0) / 1000000.0, 1.0)

        affected_area = event.affected_area_km2 or 0.0
        affected_area_log = np.log1p(affected_area) / np.log1p(1000000)

        magnitude_x_population = magnitude_normalized * population_density_factor
        historical_x_region = historical_risk_score * (1.0 + is_high_risk_region * 0.3)

        return FeatureVector(
            magnitude_normalized=magnitude_normalized,
            magnitude_squared=magnitude_squared,
            population_density_factor=population_density_factor,
            historical_risk_score=historical_risk_score,
            is_high_risk_region=is_high_risk_region,
            temporal_hour_sin=temporal_hour_sin,
            temporal_hour_cos=temporal_hour_cos,
            temporal_month_sin=temporal_month_sin,
            temporal_month_cos=temporal_month_cos,
            event_type_encoded=event_type_encoded,
            recency_score=recency_score,
            confidence_weight=confidence_weight,
            has_casualty_data=has_casualty_data,
            casualty_normalized=casualty_normalized,
            displacement_normalized=displacement_normalized,
            affected_area_log=affected_area_log,
            magnitude_x_population=magnitude_x_population,
            historical_x_region=historical_x_region,
        )

    def _features_to_array(self, features: FeatureVector) -> np.ndarray:
        return np.array(
            [
                features.magnitude_normalized,
                features.magnitude_squared,
                features.population_density_factor,
                features.historical_risk_score,
                features.is_high_risk_region,
                features.temporal_hour_sin,
                features.temporal_hour_cos,
                features.temporal_month_sin,
                features.temporal_month_cos,
                features.event_type_encoded,
                features.recency_score,
                features.confidence_weight,
                features.has_casualty_data,
                features.casualty_normalized,
                features.displacement_normalized,
                features.affected_area_log,
                features.magnitude_x_population,
                features.historical_x_region,
            ],
            dtype=np.float32,
        )

    def _rule_based_score(self, features: FeatureVector, event: CrisisEvent) -> float:
        score = 0.0
        score += features.magnitude_normalized * 3.5
        score += features.population_density_factor * 2.0
        score += features.historical_risk_score * 1.5
        score += features.is_high_risk_region * 0.5
        score += features.casualty_normalized * 2.0
        score += features.displacement_normalized * 1.5
        score += features.affected_area_log * 0.5
        score += features.magnitude_x_population * 1.0
        score = score * features.confidence_weight
        return max(0.0, min(score, 10.0))

    def _compute_confidence_interval(
        self, score: float, features: FeatureVector
    ) -> tuple[float, float]:
        base_uncertainty = 1.5
        if features.has_casualty_data > 0:
            base_uncertainty -= 0.5
        if features.confidence_weight > 0.8:
            base_uncertainty -= 0.3
        uncertainty = max(0.5, base_uncertainty)
        lower = max(0.0, score - uncertainty)
        upper = min(10.0, score + uncertainty)
        return lower, upper

    def _score_to_level(self, score: float) -> SeverityLevel:
        if score >= 8.0:
            return SeverityLevel.CRITICAL
        elif score >= 6.0:
            return SeverityLevel.HIGH
        elif score >= 4.0:
            return SeverityLevel.MEDIUM
        elif score >= 2.0:
            return SeverityLevel.LOW
        return SeverityLevel.MINIMAL

    def _compute_feature_contributions(self, features: FeatureVector) -> dict[str, float]:
        return {
            "magnitude": round(features.magnitude_normalized * 3.5, 3),
            "population_density": round(features.population_density_factor * 2.0, 3),
            "historical_risk": round(features.historical_risk_score * 1.5, 3),
            "geographic_risk": round(features.is_high_risk_region * 0.5, 3),
            "casualties": round(features.casualty_normalized * 2.0, 3),
            "displacement": round(features.displacement_normalized * 1.5, 3),
            "affected_area": round(features.affected_area_log * 0.5, 3),
            "interaction_magnitude_population": round(features.magnitude_x_population * 1.0, 3),
        }

    def _build_explanation(
        self, features: FeatureVector, score: float, event: CrisisEvent
    ) -> dict[str, Any]:
        contributions = self._compute_feature_contributions(features)
        top_factors = sorted(contributions.items(), key=lambda x: abs(x[1]), reverse=True)[:5]
        return {
            "primary_drivers": [{"factor": k, "contribution": v} for k, v in top_factors],
            "data_completeness": "full" if features.has_casualty_data else "partial",
            "confidence_adjustment": round(features.confidence_weight, 3),
            "model_type": "rule_based" if not self._model_loaded else "xgboost",
            "model_version": self._model_version,
            "score_interpretation": self._score_to_level(score).value,
            "assumptions": [
                "Population density estimated from regional averages",
                "Historical risk derived from event type baseline",
                "Geographic risk based on country-level historical data",
            ],
            "limitations": [
                "Does not account for real-time relief capacity",
                "Temporal factors simplified to hour/month cyclical encoding",
                "Casualty data may be incomplete in early reporting",
            ],
        }

    async def compute_severity(self, event: CrisisEvent) -> SeverityScore:
        features = self._extract_features(event)
        feature_array = self._features_to_array(features).reshape(1, -1)

        if self._model_loaded and self._model is not None:
            try:
                raw_score = float(self._model.predict(feature_array)[0])
                score = max(0.0, min(raw_score * 10.0, 10.0))
                logger.debug("ml_severity_computed", event_id=str(event.id), score=score)
            except Exception as exc:
                logger.warning("ml_model_predict_failed", error=str(exc))
                score = self._rule_based_score(features, event)
        else:
            score = self._rule_based_score(features, event)

        lower, upper = self._compute_confidence_interval(score, features)
        level = self._score_to_level(score)
        feature_contributions = self._compute_feature_contributions(features)
        explanation = self._build_explanation(features, score, event)

        return SeverityScore(
            event_id=event.id,
            score=round(score, 3),
            confidence_lower=round(lower, 3),
            confidence_upper=round(upper, 3),
            severity_level=level,
            feature_contributions=feature_contributions,
            model_version=self._model_version,
            explanation=explanation,
        )

    async def batch_compute(self, events: list[CrisisEvent]) -> list[SeverityScore]:
        results = []
        for event in events:
            try:
                score = await self.compute_severity(event)
                results.append(score)
            except Exception as exc:
                logger.error("severity_batch_compute_error", event_id=str(event.id), error=str(exc))
        return results

