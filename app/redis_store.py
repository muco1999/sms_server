import redis.asyncio as redis
import json
from typing import Any
from datetime import datetime, timezone
from app.config import settings

r = redis.from_url(settings.REDIS_URL, decode_responses=True)

_SMS_ZSET = "sms:index"  # индекс последних сообщений

def _ts_now() -> float:
    return datetime.now(timezone.utc).timestamp()

async def save_sms(data: dict) -> None:
    sms_id = data["id"]
    key = f"sms:{sms_id}"

    payload = json.dumps(data, ensure_ascii=False)
    pipe = r.pipeline()

    pipe.set(key, payload, ex=settings.SMS_TTL)
    pipe.zadd(_SMS_ZSET, {sms_id: _ts_now()})
    pipe.expire(_SMS_ZSET, settings.SMS_TTL)

    await pipe.execute()



async def get_sms(limit: int = 50) -> list[dict[str, Any]]:
    ids = await r.zrevrange(_SMS_ZSET, 0, limit - 1)  # ✅ последние N id
    if not ids:
        return []

    keys = [f"sms:{sms_id}" for sms_id in ids]
    vals = await r.mget(keys)

    result: list[dict[str, Any]] = []
    for v in vals:
        if not v:
            continue
        try:
            result.append(json.loads(v))
        except Exception:
            continue
    return result
