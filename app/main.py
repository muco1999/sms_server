from fastapi import FastAPI, Request, HTTPException
import uuid, datetime

from app.config import settings
from app.security import verify_secret
from app.parser import parse_sms
from app.redis_store import save_sms, get_sms

app = FastAPI(title="Bank SMS Service")


# ========================
# HEALTH CHECK
# ========================
@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "sms-server",
        "time": datetime.datetime.utcnow().isoformat()
    }


# ========================
# INCOMING SMS
# ========================
@app.post("/sms/incoming")
async def incoming(request: Request):
    body = (await request.body()).decode()

    data = {}
    for line in body.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip()

    # проверка секрета
    # print(data.get("SECRET"))
    # verify_secret(data.get("SECRET"))
    secret = request.query_params.get("secret")

    if secret != settings.SECRET:
        raise HTTPException(401)


    text = data.get("TEXT", "")
    parsed = parse_sms(text)

    sms_id = str(uuid.uuid4())
    record = {
        "id": sms_id,
        "time": datetime.datetime.utcnow().isoformat(),
        "raw": text,
        "parsed": parsed,
        "meta": data,
    }

    await save_sms(record)

    return {"status": "ok", "id": sms_id}


# ========================
# QUERY SMS
# ========================
@app.get("/sms/query")
async def query(limit: int = 50):
    items = await get_sms(limit)
    return {"results": items}