import asyncio
from datetime import datetime, timedelta

from app.infrastructure.external.clients.usgs_client import USGSClient
from app.ml.models.anomaly_engine import AnomalyDetectionEngine


async def main():
    async with USGSClient() as client:
        events = await client.fetch_recent_earthquakes(
            start_time=datetime.utcnow() - timedelta(days=365),
            end_time=datetime.utcnow(),
            min_magnitude=4.0,
            max_results=3000,
        )

    print(f"Fetched {len(events)} historical events")

    engine = AnomalyDetectionEngine()
    result = await engine.train_on_historical(events)
    print(result)


if __name__ == "__main__":
    asyncio.run(main())