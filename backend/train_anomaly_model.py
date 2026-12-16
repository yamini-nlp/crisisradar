import asyncio
import os
from datetime import datetime, timedelta
from pathlib import Path

from app.core.config import settings
from app.infrastructure.external.clients.usgs_client import USGSClient
from app.ml.models.anomaly_engine import AnomalyDetectionEngine


async def main():
    settings.ML_MODEL_DIR = os.environ.get("ML_MODEL_DIR") or str(
        Path(__file__).resolve().parent / "ml_models"
    )

    async with USGSClient() as client:
        events = await client.fetch_recent_earthquakes(
            start_time=datetime.utcnow() - timedelta(days=365),
            end_time=datetime.utcnow(),
            min_magnitude=4.0,
            max_results=3000,
        )

    print(f"Fetched {len(events)} historical events")
    print(f"Writing artifacts to {settings.ML_MODEL_DIR}")

    engine = AnomalyDetectionEngine()
    result = await engine.train_on_historical(events)
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
