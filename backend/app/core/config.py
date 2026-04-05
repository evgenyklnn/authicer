from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"

_cfg: dict = {"env_file_encoding": "utf-8", "extra": "ignore"}
if _ROOT_ENV.is_file():
    _cfg["env_file"] = _ROOT_ENV


class Settings(BaseSettings):

    model_config = SettingsConfigDict(**_cfg)
    database_url: str


settings = Settings()
