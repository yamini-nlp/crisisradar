import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class FeatureRecord:
    def __init__(self, entity_id: str, feature_group: str, features: Dict[str, Any],
                 version: str = "1.0", computed_at: datetime = None):
        self.id = str(uuid4())
        self.entity_id = entity_id
        self.feature_group = feature_group
        self.features = features
        self.version = version
        self.computed_at = computed_at or datetime.utcnow()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "entity_id": self.entity_id,
            "feature_group": self.feature_group,
            "features": self.features,
            "version": self.version,
            "computed_at": self.computed_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FeatureRecord":
        record = cls(
            entity_id=data["entity_id"],
            feature_group=data["feature_group"],
            features=data["features"],
            version=data.get("version", "1.0"),
            computed_at=datetime.fromisoformat(data["computed_at"]) if data.get("computed_at") else None,
        )
        record.id = data.get("id", str(uuid4()))
        return record


class FileSystemFeatureStore:
    def __init__(self, base_path: str = None):
        self._base_path = base_path or settings.FEATURE_STORE_PATH
        os.makedirs(self._base_path, exist_ok=True)

    def _group_path(self, feature_group: str) -> str:
        path = os.path.join(self._base_path, feature_group)
        os.makedirs(path, exist_ok=True)
        return path

    def _entity_file(self, feature_group: str, entity_id: str) -> str:
        safe_id = entity_id.replace("/", "_").replace(":", "_")
        return os.path.join(self._group_path(feature_group), f"{safe_id}.json")

    def write(self, record: FeatureRecord) -> bool:
        try:
            path = self._entity_file(record.feature_group, record.entity_id)
            with open(path, "w") as f:
                json.dump(record.to_dict(), f, default=str)
            return True
        except Exception as exc:
            logger.error("feature_store_write_failed", entity_id=record.entity_id, error=str(exc))
            return False

    def read(self, feature_group: str, entity_id: str) -> Optional[FeatureRecord]:
        try:
            path = self._entity_file(feature_group, entity_id)
            if not os.path.exists(path):
                return None
            with open(path) as f:
                data = json.load(f)
            return FeatureRecord.from_dict(data)
        except Exception as exc:
            logger.error("feature_store_read_failed", entity_id=entity_id, error=str(exc))
            return None

    def list_entities(self, feature_group: str) -> List[str]:
        try:
            group_dir = self._group_path(feature_group)
            return [
                f.replace(".json", "")
                for f in os.listdir(group_dir)
                if f.endswith(".json")
            ]
        except Exception:
            return []

    def delete(self, feature_group: str, entity_id: str) -> bool:
        try:
            path = self._entity_file(feature_group, entity_id)
            if os.path.exists(path):
                os.remove(path)
            return True
        except Exception as exc:
            logger.warning("feature_store_delete_failed", entity_id=entity_id, error=str(exc))
            return False

    def bulk_write(self, records: List[FeatureRecord]) -> int:
        written = 0
        for record in records:
            if self.write(record):
                written += 1
        return written

    def read_all(self, feature_group: str, limit: int = 10000) -> List[FeatureRecord]:
        entity_ids = self.list_entities(feature_group)[:limit]
        records = []
        for eid in entity_ids:
            r = self.read(feature_group, eid)
            if r:
                records.append(r)
        return records

    def get_stats(self, feature_group: str) -> Dict[str, Any]:
        entities = self.list_entities(feature_group)
        records = self.read_all(feature_group, limit=100)
        oldest = None
        newest = None
        for r in records:
            if oldest is None or r.computed_at < oldest:
                oldest = r.computed_at
            if newest is None or r.computed_at > newest:
                newest = r.computed_at
        return {
            "feature_group": feature_group,
            "entity_count": len(entities),
            "oldest_record": oldest.isoformat() if oldest else None,
            "newest_record": newest.isoformat() if newest else None,
        }


feature_store = FileSystemFeatureStore()

FEATURE_GROUPS = {
    "event_severity": "event_severity",
    "event_escalation": "event_escalation",
    "event_anomaly": "event_anomaly",
    "event_nlp": "event_nlp",
    "source_health": "source_health",
}
