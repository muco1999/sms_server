import logging


from fastapi.responses import RedirectResponse, PlainTextResponse
import re
from app.redis_store import get_sms
import datetime
import uuid
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field, ConfigDict
import structlog

from app.config import settings
from app.parser import parse_sms
from app.redis_store import save_sms


from app.logger import setup_logging

setup_logging(logging.INFO)


app = FastAPI(title="Bank SMS Service")
log = structlog.get_logger()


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
class SmsIncoming(BaseModel):
    """
    Payload from Android forwarder (JSON).
    """
    model_config = ConfigDict(extra="allow")  # сохраняем все лишние поля в meta

    text: str = Field(..., min_length=1)
    from_: Optional[str] = Field(default=None, alias="from")
    time: Optional[str] = None
    sim: Optional[str] = None
    filter: Optional[str] = None  # если приложение сможет прислать filter-name


@app.post("/sms/incoming")
async def incoming(payload: SmsIncoming, request: Request, secret: str = Query(...)) -> Dict[str, Any]:
    # --- auth ---
    if secret != settings.SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")

    # --- normalize ---
    text = payload.text.strip()
    parsed = parse_sms(text)

    sms_id = str(uuid.uuid4())
    now = datetime.datetime.utcnow().isoformat()

    # meta: сохраняем все, что пришло (включая extra поля)
    meta = payload.model_dump(by_alias=True)

    record = {
        "id": sms_id,
        "time": now,
        "raw": text,
        "parsed": parsed,
        "meta": meta,
    }

    await save_sms(record)

    log.info(
        "sms_saved",
        sms_id=sms_id,
        from_sender=meta.get("from"),
        sim=meta.get("sim"),
        has_amount=parsed.get("amount") is not None,
    )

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

    if not decoded.startswith("vless://"):
        raise HTTPException(400, "Invalid VLESS link")

    return f"v2raytun://import/{decoded}"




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

