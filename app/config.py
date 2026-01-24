from pydantic import BaseModel
from dotenv import load_dotenv
import os
import structlog


load_dotenv()



class Settings(BaseModel):
    SECRET: str
    REDIS_URL: str
    SMS_TTL: int = 172800
    LOG_LEVEL: str = "INFO"

settings = Settings(
    SECRET=os.getenv("SECRET"),
    REDIS_URL=os.getenv("REDIS_URL"),
    SMS_TTL=int(os.getenv("SMS_TTL", 172800)),
)

print("SECRET: ", os.getenv("SECRET"))