#!/usr/bin/env bash
set -e

echo "🚀 Installing SMS FastAPI Server..."

PROJECT="sms_server"
mkdir -p $PROJECT/app
cd $PROJECT

echo "📁 Creating files..."

# requirements.txt
cat > requirements.txt <<'EOF'
fastapi==0.110.0
uvicorn[standard]==0.27.1
python-dotenv==1.0.1
redis==5.0.1
structlog==24.1.0
pydantic==2.6.1
EOF

# .env.example
cat > .env.example <<'EOF'
API_KEY=super-secret-key
REDIS_URL=redis://localhost:6379/0
LOG_LEVEL=INFO
DEDUP_TTL_SECONDS=300
EOF

cp .env.example .env

# config.py
cat > app/config.py <<'EOF'
from pydantic import BaseModel
from dotenv import load_dotenv
import os

load_dotenv()

class Settings(BaseModel):
    API_KEY: str
    REDIS_URL: str
    LOG_LEVEL: str = "INFO"
    DEDUP_TTL_SECONDS: int = 300

settings = Settings(
    API_KEY=os.getenv("API_KEY", ""),
    REDIS_URL=os.getenv("REDIS_URL", ""),
    LOG_LEVEL=os.getenv("LOG_LEVEL", "INFO"),
    DEDUP_TTL_SECONDS=int(os.getenv("DEDUP_TTL_SECONDS", 300)),
)
EOF

# logger.py
cat > app/logger.py <<'EOF'
import logging, sys, structlog

def setup_logging(level):
    logging.basicConfig(level=level, stream=sys.stdout, format="%(message)s")
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
EOF

# security.py
cat > app/security.py <<'EOF'
from fastapi import HTTPException
from app.config import settings

def verify_secret(raw: str):
    if f"SECRET={settings.API_KEY}" not in raw:
        raise HTTPException(403, "Invalid secret")
EOF

# parser.py
cat > app/parser.py <<'EOF'
import re

def parse_sms(raw: str) -> dict:
    data = {}
    for line in raw.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip()

    text = data.get("TEXT", "")

    payment = {"amount": None, "currency": None, "direction": None, "method": None}

    m = re.search(r"(\\d+[.,]?\\d*)\\s?(₽|RUB|USD|EUR)", text)
    if m:
        payment["amount"] = m.group(1)
        payment["currency"] = m.group(2)

    if any(w in text.lower() for w in ["списание", "оплата", "покупка"]):
        payment["direction"] = "out"
    elif any(w in text.lower() for w in ["поступление", "зачисление"]):
        payment["direction"] = "in"

    m = re.search(r"\\*{2,4}\\d{4}", text)
    if m:
        payment["method"] = f"card {m.group(0)}"

    return {"raw": data, "payment": payment}
EOF

# redis_store.py
cat > app/redis_store.py <<'EOF'
import redis.asyncio as redis
from app.config import settings

r = redis.from_url(settings.REDIS_URL, decode_responses=True)

async def is_duplicate(key: str) -> bool:
    if await r.get(key):
        return True
    await r.set(key, "1", ex=settings.DEDUP_TTL_SECONDS)
    return False
EOF

# main.py
cat > app/main.py <<'EOF'
from fastapi import FastAPI, Request
import hashlib, structlog

from app.config import settings
from app.logger import setup_logging
from app.security import verify_secret
from app.parser import parse_sms
from app.redis_store import is_duplicate

setup_logging(settings.LOG_LEVEL)
log = structlog.get_logger()

app = FastAPI(title="SMS Webhook Server", version="1.0")

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/sms/incoming")
async def sms_incoming(request: Request):
    raw = (await request.body()).decode()
    verify_secret(raw)

    key = hashlib.sha256(raw.encode()).hexdigest()
    if await is_duplicate(key):
        return {"status": "duplicate"}

    parsed = parse_sms(raw)
    log.info("sms_received", data=parsed)
    return {"status": "ok", "payment": parsed["payment"]}
EOF

# init
touch app/init.py

echo "🐍 Creating venv..."
python3 -m venv .venv
source .venv/bin/activate

echo "📦 Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

echo "✅ DONE"
echo "🚀 Run server:"
echo "   source .venv/bin/activate"
echo "   uvicorn app.main:app --host 0.0.0.0 --port 8000"
