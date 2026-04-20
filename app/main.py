import logging


from fastapi.responses import RedirectResponse, PlainTextResponse
import re

from starlette.responses import HTMLResponse

from app.redis_store import get_sms
import datetime
import uuid
from typing import Any, Optional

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





def _normalize_payload(d: dict[str, Any]) -> dict[str, Any]:
    """
    Приводим разные варианты ключей к единому формату.
    """
    text = d.get("text") or d.get("TEXT") or d.get("msg") or d.get("key") or ""
    sender = d.get("from") or d.get("FROM") or d.get("in-number") or d.get("sender") or ""
    time_ = d.get("time") or d.get("TIME") or ""
    sim = d.get("sim") or d.get("SIM") or d.get("in-sim") or ""

    out = dict(d)
    out["text"] = str(text)
    out["from"] = str(sender)
    out["time"] = str(time_)
    out["sim"] = str(sim)
    return out


async def _parse_request_to_dict(request: Request) -> dict[str, Any]:
    """
    Пытаемся распарсить тело запроса в dict:
    - JSON -> dict
    - x-www-form-urlencoded / multipart -> dict(form)
    - raw text -> пробуем key=value&... или key=value\n...
    """
    ct = (request.headers.get("content-type") or "").lower()

    # 1) JSON
    if "application/json" in ct:
        data = await request.json()
        if not isinstance(data, dict):
            raise HTTPException(status_code=400, detail="JSON body must be an object")
        return data

    # 2) Form
    if "application/x-www-form-urlencoded" in ct or "multipart/form-data" in ct:
        form = await request.form()
        return {k: (v if isinstance(v, str) else str(v)) for k, v in dict(form).items()}

    # 3) Raw (fallback)
    raw = (await request.body()).decode(errors="ignore").strip()
    if not raw:
        return {}

    # 3a) key=value&key2=value2
    if "&" in raw and "=" in raw:
        out: dict[str, Any] = {}
        for part in raw.split("&"):
            if "=" in part:
                k, v = part.split("=", 1)
                out[k.strip()] = v.strip()
        return out

    # 3b) key=value\nkey2=value2
    out2: dict[str, Any] = {}
    for line in raw.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out2[k.strip()] = v.strip()
    if out2:
        return out2

    # 3c) просто текст
    return {"text": raw}



@app.post("/sms/incoming")
async def incoming(request: Request) -> dict[str, Any]:
    # 🔐 auth
    secret = request.query_params.get("secret")
    if secret != settings.SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")

    payload_raw = await _parse_request_to_dict(request)
    payload = _normalize_payload(payload_raw)

    text = payload.get("text", "")
    parsed = parse_sms(text)

    sms_id = str(uuid.uuid4())
    record = {
        "id": sms_id,
        "time": datetime.datetime.utcnow().isoformat(),
        "raw": text,
        "parsed": parsed,
        "meta": payload,  # сохраняем уже нормализованный dict
    }

    await save_sms(record)

    log.info("sms_saved", sms_id=sms_id, from_=payload.get("from"), ct=request.headers.get("content-type"))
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

from urllib.parse import unquote, quote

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



@app.get("/happ/open", response_class=HTMLResponse)
async def happ_open(url: str = Query(..., description="Subscription URL")):
    """
    HTML redirect page:
    - пытается открыть happ://
    - если не получилось → fallback на сайт скачивания
    """

    decoded = unquote(url).strip()

    if not decoded.startswith("http://") and not decoded.startswith("https://"):
        raise HTTPException(400, "Invalid subscription URL")

    encoded = quote(decoded, safe="")
    happ_url = f"happ://add/{encoded}"

    html = f"""
    <!doctype html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Подключение...</title>
    </head>
    <body style="font-family: sans-serif; text-align:center; padding-top:40px;">

        <h3>Подключаем VPN...</h3>
        <p>Если приложение не открылось — нажмите кнопку ниже</p>

        <a href="{happ_url}" style="
            display:inline-block;
            padding:12px 20px;
            background:#4CAF50;
            color:white;
            text-decoration:none;
            border-radius:8px;
            margin-top:10px;
        ">
            Открыть Happ
        </a>

        <br><br>

        <a href="https://www.happ.su/main/ru">
            Скачать приложение
        </a>

        <script>
            const happUrl = "{happ_url}";
            const fallback = "https://www.happ.su/main/ru";

            // пробуем открыть приложение
            setTimeout(() => {{
                window.location.href = happUrl;
            }}, 100);

            // fallback если не установлено
            setTimeout(() => {{
                window.location.href = fallback;
            }}, 2000);
        </script>

    </body>
    </html>
    """

    return HTMLResponse(content=html)



