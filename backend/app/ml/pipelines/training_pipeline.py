import os
import pickle
import time
from datetime import datetime
from typing import Any

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor, IsolationForest
from sklearn.metrics import (
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class TrainingResult:
    def __init__(
        self,
        model_name: str,
        version: str,
        metrics: dict[str, float],
        artifact_path: str,
        training_samples: int,
        duration_seconds: float,
        feature_importance: dict[str, float] | None = None,
        parameters: dict[str, Any] | None = None,
    ):
        self.model_name = model_name
        self.version = version
        self.metrics = metrics
        self.artifact_path = artifact_path
        self.training_samples = training_samples
        self.duration_seconds = duration_seconds
        self.feature_importance = feature_importance or {}
        self.parameters = parameters or {}
        self.trained_at = datetime.utcnow()


class SeverityModelTrainer:
    MODEL_NAME = "severity_scorer"
    FEATURE_NAMES = [
        "magnitude_normalized",
        "magnitude_squared",
        "population_density_factor",
        "historical_risk_score",
        "is_high_risk_region",
        "temporal_hour_sin",
        "temporal_hour_cos",
        "temporal_month_sin",
        "temporal_month_cos",
        "event_type_encoded",
        "recency_score",
        "confidence_weight",
        "has_casualty_data",
        "casualty_normalized",
        "displacement_normalized",
        "affected_area_log",
        "magnitude_x_population",
        "historical_x_region",
    ]

    def __init__(self, model_dir: str | None = None):
        self._model_dir = model_dir or settings.ML_MODEL_DIR
        os.makedirs(self._model_dir, exist_ok=True)

    def train(self, X: np.ndarray, y: np.ndarray, version: str | None = None) -> TrainingResult:
        if version is None:
            version = datetime.utcnow().strftime("v%Y%m%d_%H%M%S")

        start = time.perf_counter()

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        params = {
            "n_estimators": 300,
            "learning_rate": 0.05,
            "max_depth": 5,
            "min_samples_leaf": 10,
            "subsample": 0.8,
            "random_state": 42,
        }

        model = GradientBoostingRegressor(**params)
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        metrics = {
            "mse": float(mean_squared_error(y_test, y_pred)),
            "mae": float(mean_absolute_error(y_test, y_pred)),
            "r2": float(r2_score(y_test, y_pred)),
        }

        feature_importance = {}
        if hasattr(model, "feature_importances_") and len(self.FEATURE_NAMES) == len(
            model.feature_importances_
        ):
            feature_importance = {
                name: float(imp)
                for name, imp in zip(self.FEATURE_NAMES, model.feature_importances_, strict=False)
            }

        artifact_path = os.path.join(self._model_dir, "severity_model.pkl")
        with open(artifact_path, "wb") as f:
            pickle.dump(model, f)

        duration = time.perf_counter() - start
        logger.info("severity_model_trained", version=version, r2=metrics["r2"], samples=len(X))

        return TrainingResult(
            model_name=self.MODEL_NAME,
            version=version,
            metrics=metrics,
            artifact_path=artifact_path,
            training_samples=len(X),
            duration_seconds=duration,
            feature_importance=feature_importance,
            parameters=params,
        )

    def evaluate(self, model, X_test: np.ndarray, y_test: np.ndarray) -> dict[str, float]:
        y_pred = model.predict(X_test)
        return {
            "mse": float(mean_squared_error(y_test, y_pred)),
            "mae": float(mean_absolute_error(y_test, y_pred)),
            "r2": float(r2_score(y_test, y_pred)),
        }


class EscalationModelTrainer:
    MODEL_NAME = "escalation_forecaster"
    FEATURE_NAMES = [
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

    def __init__(self, model_dir: str | None = None):
        self._model_dir = model_dir or settings.ML_MODEL_DIR
        os.makedirs(self._model_dir, exist_ok=True)

    def train(self, X: np.ndarray, y: np.ndarray, version: str | None = None) -> TrainingResult:
        if version is None:
            version = datetime.utcnow().strftime("v%Y%m%d_%H%M%S")

        start = time.perf_counter()

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )

        params = {
            "n_estimators": 200,
            "learning_rate": 0.05,
            "max_depth": 4,
            "min_samples_leaf": 5,
            "subsample": 0.8,
            "random_state": 42,
        }

        base_model = GradientBoostingClassifier(**params)
        model = CalibratedClassifierCV(base_model, method="sigmoid", cv=5)
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        y_prob = model.predict_proba(X_test)[:, 1]

        metrics = {
            "auc": float(roc_auc_score(y_test, y_prob)),
            "precision": float(precision_score(y_test, y_pred, zero_division=0)),
            "recall": float(recall_score(y_test, y_pred, zero_division=0)),
            "f1": float(f1_score(y_test, y_pred, zero_division=0)),
        }

        feature_importance = {}
        if hasattr(model, "estimators_") and hasattr(model.estimators_[0], "base_estimator"):
            base = model.estimators_[0].base_estimator
            if hasattr(base, "feature_importances_"):
                feature_importance = {
                    name: float(imp)
                    for name, imp in zip(
                        self.FEATURE_NAMES, base.feature_importances_, strict=False
                    )
                }

        artifact_path = os.path.join(self._model_dir, "escalation_model.pkl")
        with open(artifact_path, "wb") as f:
            pickle.dump(model, f)

        duration = time.perf_counter() - start
        logger.info("escalation_model_trained", version=version, auc=metrics["auc"], samples=len(X))

        return TrainingResult(
            model_name=self.MODEL_NAME,
            version=version,
            metrics=metrics,
            artifact_path=artifact_path,
            training_samples=len(X),
            duration_seconds=duration,
            feature_importance=feature_importance,
            parameters=params,
        )


class AnomalyModelTrainer:
    MODEL_NAME = "anomaly_detector"

    def __init__(self, model_dir: str | None = None):
        self._model_dir = model_dir or settings.ML_MODEL_DIR
        os.makedirs(self._model_dir, exist_ok=True)

    def train(
        self, X: np.ndarray, contamination: float = 0.05, version: str | None = None
    ) -> TrainingResult:
        if version is None:
            version = datetime.utcnow().strftime("v%Y%m%d_%H%M%S")

        start = time.perf_counter()

        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        params = {
            "n_estimators": 200,
            "contamination": contamination,
            "random_state": 42,
            "n_jobs": -1,
        }

        model = IsolationForest(**params)
        model.fit(X_scaled)

        model.decision_function(X_scaled)
        labels = model.predict(X_scaled)
        anomaly_rate = float(np.sum(labels == -1) / len(labels))

        scaler_path = os.path.join(self._model_dir, "anomaly_scaler.pkl")
        model_path = os.path.join(self._model_dir, "anomaly_model.pkl")

        with open(model_path, "wb") as f:
            pickle.dump(model, f)
        with open(scaler_path, "wb") as f:
            pickle.dump(scaler, f)

        duration = time.perf_counter() - start
        logger.info(
            "anomaly_model_trained", version=version, anomaly_rate=anomaly_rate, samples=len(X)
        )

        return TrainingResult(
            model_name=self.MODEL_NAME,
            version=version,
            metrics={"anomaly_rate": anomaly_rate, "contamination": contamination},
            artifact_path=model_path,
            training_samples=len(X),
            duration_seconds=duration,
            parameters=params,
        )
