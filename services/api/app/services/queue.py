import json
from redis.asyncio import Redis
from app.core.config import get_settings


async def enqueue_test_run(run_id: str) -> None:
    settings = get_settings()
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    await redis.lpush(settings.worker_queue, json.dumps({"run_id": run_id}))
    await redis.aclose()
