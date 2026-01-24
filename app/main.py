import logging

from fastapi import Request
import uuid, datetime
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import RedirectResponse, PlainTextResponse
from pydantic import BaseModel
from urllib.parse import unquote
import re
from app.config import settings
from app.parser import parse_sms
from app.redis_store import save_sms, get_sms





from app.logger import setup_logging
import structlog

setup_logging(logging.INFO)
log = structlog.get_logger()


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



# ============================
# Utils
# ============================

from urllib.parse import unquote

VLESS_REGEX = re.compile(r"^vless://.+", re.IGNORECASE)

def validate_vless(link: str) -> str:
    decoded = unquote(link)
    print(link)
    if not VLESS_REGEX.match(decoded):
        raise HTTPException(status_code=400, detail="Invalid VLESS link")

    return decoded



# ============================
# API
# ============================

class VlessRequest(BaseModel):
    link: str


@app.get("/connect")
def connect(link: str = Query(..., description="VLESS link")):
    """
    Redirect → app auto opens and imports config
    """
    vless = validate_vless(link)
    return RedirectResponse(url=vless)


@app.post("/connect")
def connect_post(body: VlessRequest):
    """
    POST version (for bots, backend)
    """
    vless = validate_vless(body.link)
    return RedirectResponse(url=vless)


@app.get("/connect/raw")
def connect_raw(link: str):
    """
    Return raw VLESS link (for copy / QR)
    """
    vless = validate_vless(link)
    return PlainTextResponse(vless)

