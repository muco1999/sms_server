from fastapi import HTTPException
from app.config import settings

def verify_secret(raw: str):
    print("raw: ", raw)
    if f"{settings.SECRET}" not in raw:
        raise HTTPException(403, "Invalid secret")