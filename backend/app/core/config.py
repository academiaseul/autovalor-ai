from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AV_", env_file=".env", extra="ignore")

    database_url: str = "postgresql://postgres@localhost:5432/autovalor"
    redis_url: str = "redis://localhost:6379/0"
    object_store_dir: Path = Path("/tmp/autovalor-objects")   # S3-compatible store in production
    identifier_pepper: str = "dev-only-pepper-change-me"       # HMAC key for VIN/plate hashes (KMS in prod)
    admin_token: str = "dev-admin-token"                       # replaced by staff JWT roles in Phase 1b
    jwt_secret: str = "dev-jwt-secret-change-me"               # Supabase project JWT secret
    jwt_audience: str = "authenticated"
    country: str = "CL"
    currency: str = "CLP"
    removal_grace_runs: int = 1                                # full syncs a listing may be missing


@lru_cache
def get_settings() -> Settings:
    return Settings()
