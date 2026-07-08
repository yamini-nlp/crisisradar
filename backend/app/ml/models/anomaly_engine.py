import os
import pickle
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from app.core.config import settings
from app.core.logging import get_logger
from app.domain.entities.crisis_event import AnomalyDetection, CrisisEvent

logger = get_logger(__name__)


class AnomalyDetectionEngine:
    def __init__(self):
        self._isolation_forest: IsolationForest | None = None
        self._scaler: StandardScaler | None = None
        self._model_loaded = False
        self._contamination = 0.05
        self._load_models()

    def _load_models(self) -> None:
        model_path = os.path.join(settings.ML_MODEL_DIR, "anomaly_model.pkl")
        scaler_path = os.path.join(settings.ML_MODEL_DIR, "anomaly_scaler.pkl")

        if os.path.exists(model_path):
            try:
                with open(model_path, "rb") as f:
                    self._isolation_forest = pickle.load(f)
                with open(scaler_path, "rb") as f:
                    self._scaler = pickle.load(f)
                self._model_loaded = True
                logger.info("anomaly_models_loaded")
            except Exception as exc:
                logger.warning("anomaly_model_load_failed", error=str(exc))
                self._init_default_model()
        else:
            self._init_default_model()

    def _init_default_model(self) -> None:
        self._isolation_forest = IsolationForest(
            n_estimators=200,
            contamination=self._contamination,
            random_state=42,
            n_jobs=-1,
        )
        self._scaler = StandardScaler()
        logger.info("anomaly_default_model_initialized")

    def _extract_features(self, event: CrisisEvent) -> np.ndarray:
        magnitude = event.magnitude or 0.0
        severity = event.severity_score.score if event.severity_score else 0.0
        confidence = event.confidence_score
        has_casualties = 1.0 if event.casualty_count is not None else 0.0
        casualty_count = np.log1p(event.casualty_count or 0)
        displacement = np.log1p(event.displacement_count or 0)
        affected_area = np.log1p(event.affected_area_km2 or 0)
        hour = event.occurred_at.hour
        day_of_week = event.occurred_at.weekday()
        month = event.occurred_at.month - 1

        return np.array(
            [
                magnitude,
                severity,
                confidence,
                has_casualties,
                casualty_count,
                displacement,
                affected_area,
                np.sin(2 * np.pi * hour / 24),
                np.cos(2 * np.pi * hour / 24),
                np.sin(2 * np.pi * day_of_week / 7),
                np.cos(2 * np.pi * day_of_week / 7),
                np.sin(2 * np.pi * month / 12),
                np.cos(2 * np.pi * month / 12),
            ],
            dtype=np.float32,
        )

    def _determine_anomaly_type(self, features: np.ndarray, event: CrisisEvent) -> str:
        magnitude = features[0]
        severity = features[1]
        casualty = features[4]
        displacement = features[5]

        if magnitude > 7.0:
            return "extreme_magnitude"
        if severity > 8.5:
            return "extreme_severity"
        if casualty > np.log1p(5000):
            return "mass_casualty"
        if displacement > np.log1p(1000000):
            return "mass_displacement"
        return "statistical_outlier"

    def _compute_contributing_features(
        self, features: np.ndarray, anomaly_score: float
    ) -> dict[str, float]:
        feature_names = [
            "magnitude",
            "severity",
            "confidence",
            "has_casualties",
            "casualty_count_log",
            "displacement_log",
            "affected_area_log",
            "hour_sin",
            "hour_cos",
            "day_sin",
            "day_cos",
            "month_sin",
            "month_cos",
        ]
        contributions = {}
        for i, name in enumerate(feature_names):
            contributions[name] = round(float(features[i]) * abs(anomaly_score), 4)
        return dict(sorted(contributions.items(), key=lambda x: abs(x[1]), reverse=True)[:5])

    def _build_description(self, anomaly_type: str, score: float, event: CrisisEvent) -> str:
        descriptions = {
            "extreme_magnitude": f"Unusually high magnitude ({event.magnitude}) detected for this event type and region.",
            "extreme_severity": "Extreme severity score indicating exceptional impact potential.",
            "mass_casualty": f"Reported casualties ({event.casualty_count or 0:,}) significantly exceed historical norms.",
            "mass_displacement": f"Displacement scale ({event.displacement_count or 0:,}) is statistically anomalous.",
            "statistical_outlier": f"Event characteristics deviate significantly from historical patterns (anomaly score: {score:.3f}).",
        }
        return descriptions.get(anomaly_type, f"Anomalous event detected with score {score:.3f}.")

    async def detect(self, event: CrisisEvent) -> AnomalyDetection:
        features = self._extract_features(event).reshape(1, -1)

        if self._scaler is not None:
            try:
                if self._model_loaded:
                    features_scaled = self._scaler.transform(features)
                else:
                    features_scaled = features
            except Exception:
                features_scaled = features
        else:
            features_scaled = features

        anomaly_score = 0.0
        is_anomaly = False

        if self._isolation_forest is not None and self._model_loaded:
            try:
                raw_score = self._isolation_forest.decision_function(features_scaled)[0]
                anomaly_score = float(-raw_score)
                is_anomaly = bool(self._isolation_forest.predict(features_scaled)[0] == -1)
            except Exception as exc:
                logger.warning("isolation_forest_predict_failed", error=str(exc))
                anomaly_score = self._heuristic_anomaly_score(features[0], event)
                is_anomaly = anomaly_score > 0.7
        else:
            anomaly_score = self._heuristic_anomaly_score(features[0], event)
            is_anomaly = anomaly_score > 0.7

        anomaly_type = ""
        if is_anomaly:
            anomaly_type = self._determine_anomaly_type(features[0], event)

        contributing_features = self._compute_contributing_features(features[0], anomaly_score)
        description = (
            self._build_description(anomaly_type, anomaly_score, event) if is_anomaly else ""
        )

        return AnomalyDetection(
            event_id=event.id,
            anomaly_score=round(anomaly_score, 4),
            is_anomaly=is_anomaly,
            anomaly_type=anomaly_type,
            contributing_features=contributing_features,
            description=description,
        )

    def _heuristic_anomaly_score(self, features: np.ndarray, event: CrisisEvent) -> float:
        score = 0.0
        if features[0] > 7.0:
            score += 0.4
        if features[1] > 8.0:
            score += 0.3
        if features[4] > np.log1p(1000):
            score += 0.2
        if features[5] > np.log1p(100000):
            score += 0.1
        return min(score, 1.0)

    async def batch_detect(self, events: list[CrisisEvent]) -> list[AnomalyDetection]:
        if not events:
            return []

        features_list = []
        for event in events:
            features_list.append(self._extract_features(event))

        features_matrix = np.stack(features_list)

        if self._scaler is not None and self._model_loaded:
            try:
                features_scaled = self._scaler.transform(features_matrix)
            except Exception:
                features_scaled = features_matrix
        else:
            features_scaled = features_matrix

        results = []
        if self._isolation_forest is not None and self._model_loaded:
            try:
                raw_scores = self._isolation_forest.decision_function(features_scaled)
                predictions = self._isolation_forest.predict(features_scaled)

                for i, event in enumerate(events):
                    anomaly_score = float(-raw_scores[i])
                    is_anomaly = bool(predictions[i] == -1)
                    anomaly_type = (
                        self._determine_anomaly_type(features_list[i], event) if is_anomaly else ""
                    )
                    contrib = self._compute_contributing_features(features_list[i], anomaly_score)
                    description = (
                        self._build_description(anomaly_type, anomaly_score, event)
                        if is_anomaly
                        else ""
                    )
                    results.append(
                        AnomalyDetection(
                            event_id=event.id,
                            anomaly_score=round(anomaly_score, 4),
                            is_anomaly=is_anomaly,
                            anomaly_type=anomaly_type,
                            contributing_features=contrib,
                            description=description,
                        )
                    )
            except Exception as exc:
                logger.error("batch_anomaly_detect_failed", error=str(exc))
                for event in events:
                    results.append(await self.detect(event))
        else:
            for event in events:
                results.append(await self.detect(event))

        return results

    async def train_on_historical(self, events: list[CrisisEvent]) -> dict[str, Any]:
        if len(events) < 50:
            return {"status": "insufficient_data", "required": 50, "provided": len(events)}

        features_list = [self._extract_features(e) for e in events]
        features_matrix = np.stack(features_list)

        self._scaler = StandardScaler()
        features_scaled = self._scaler.fit_transform(features_matrix)

        self._isolation_forest = IsolationForest(
            n_estimators=200,
            contamination=self._contamination,
            random_state=42,
            n_jobs=-1,
        )
        self._isolation_forest.fit(features_scaled)
        self._model_loaded = True

        os.makedirs(settings.ML_MODEL_DIR, exist_ok=True)
        with open(os.path.join(settings.ML_MODEL_DIR, "anomaly_model.pkl"), "wb") as f:
            pickle.dump(self._isolation_forest, f)
        with open(os.path.join(settings.ML_MODEL_DIR, "anomaly_scaler.pkl"), "wb") as f:
            pickle.dump(self._scaler, f)

        logger.info("anomaly_model_trained", n_samples=len(events))
        return {"status": "success", "n_samples": len(events), "contamination": self._contamination}
