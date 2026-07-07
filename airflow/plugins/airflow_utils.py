import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Any, AsyncGenerator, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


@asynccontextmanager
async def create_db_session(db_url: str) -> AsyncGenerator[AsyncSession, None]:
    async_url = db_url.replace("postgresql://", "postgresql+asyncpg://").replace(
        "postgresql+psycopg2://", "postgresql+asyncpg://"
    )
    engine = create_async_engine(async_url, pool_size=5, max_overflow=2)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
    await engine.dispose()


async def run_ingestion(source: str, session: AsyncSession, since: Optional[datetime] = None) -> Dict[str, Any]:
    if source == "usgs":
        import sys
        sys.path.insert(0, "/opt/airflow/plugins")
        from crisisradar_backend_stub import fetch_usgs, upsert_events
        events = await fetch_usgs(since=since)
        inserted = await upsert_events(session, events)
        return {"source": "usgs", "fetched": len(events), "inserted": inserted}

    elif source == "nasa_eonet":
        from crisisradar_backend_stub import fetch_nasa_eonet, upsert_events
        events = await fetch_nasa_eonet()
        inserted = await upsert_events(session, events)
        return {"source": "nasa_eonet", "fetched": len(events), "inserted": inserted}

    elif source == "reliefweb":
        from crisisradar_backend_stub import fetch_reliefweb, upsert_events
        events = await fetch_reliefweb()
        inserted = await upsert_events(session, events)
        return {"source": "reliefweb", "fetched": len(events), "inserted": inserted}

    return {"source": source, "fetched": 0, "inserted": 0}


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        return f"{seconds / 60:.1f}m"
    else:
        return f"{seconds / 3600:.1f}h"


def log_task_result(task_id: str, result: Dict[str, Any], duration: float) -> None:
    print(f"[{task_id}] Completed in {format_duration(duration)}: {result}")
