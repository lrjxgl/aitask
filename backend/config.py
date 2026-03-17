from pydantic_settings import BaseSettings
from functools import lru_cache
from pathlib import Path


class Settings(BaseSettings):
    AI_API_KEY: str = ""
    AI_BASE_URL: str = ""
    AI_MODEL: str = ""
    AI_MAX_TOKENS: int = 8000
    AI_TEMPERATURE: float = 1.0
    
    VSAI_API_KEY: str = ""
    VSAI_API_BASE_URL: str = ""
    VSAI_API_MODEL: str = ""
    VSAI_API_MAX_TOKENS: int = 8000
    VSAI_API_TEMPERATURE: float = 1.0
    
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000
    SERVER_URL: str = "http://localhost:8000"
    
    class Config:
        env_file = str(Path(__file__).parent / ".env")
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    settings = Settings()
    #print(f"[Config] AI_BASE_URL: {settings.AI_BASE_URL}")
    #print(f"[Config] AI_MODEL: {settings.AI_MODEL}")
    return settings
