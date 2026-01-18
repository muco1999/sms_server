import redis.asyncio as redis
import json
from app.config import settings

r = redis.from_url(settings.REDIS_URL, decode_responses=True)

async def save_sms(data: dict):
    key = f"sms:{data['id']}"
    await r.set(key, json.dumps(data), ex=settings.SMS_TTL)

async def get_sms(limit: int = 50):
    keys = await r.keys("sms:*")
    result = []
    for k in keys[:limit]:
        val = await r.get(k)
        result.append(json.loads(val))
    return result