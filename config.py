from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    NEBIUS_API_KEY: str
    MODEL_NAME: str = "Qwen/Qwen3-235B-A22B-Instruct-2507"
    NEBIUS_API_BASE: str = "https://api.studio.nebius.com/v1/"
    GITHUB_TOKEN: str = ""
    MAX_CONTEXT_TOKENS: int = 64_000


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


CHARS_PER_TOKEN = 3.5
REQUEST_TIMEOUT_SECONDS = 300
