from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    ai_base_url: HttpUrl = HttpUrl("https://tooken.club/v1")
    ai_api_key: SecretStr
    ai_model: str = Field(min_length=1)
    ai_mode: Literal["responses", "chat_schema", "chat_json"] = "responses"
    ai_timeout: float = Field(default=40, gt=0, le=45)
    ai_max_output_tokens: int = Field(default=4096, ge=256)
    rate_per_minute: int = Field(default=5, ge=1)
    daily_limit: int = Field(default=100, ge=1)
    concurrent_limit: int = Field(default=3, ge=1)
