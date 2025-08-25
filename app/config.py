import os
from functools import lru_cache
from pydantic import BaseModel

class Settings(BaseModel):
    project_id: str | None = os.getenv("FIREBASE_PROJECT_ID")
    allowed_origins: list[str] = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    # Path to your Firebase service account JSON (or use ADC on Colab)
    google_creds: str | None = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")

@lru_cache
def get_settings() -> Settings:
    return Settings()