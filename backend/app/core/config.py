from __future__ import annotations

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=os.getenv("ENV_FILE", ".env"), env_file_encoding="utf-8", extra="ignore")

    app_name: str = "通用缺陷检测智能体平台"
    api_v1_prefix: str = "/api/v1"
    app_env: str = "local"
    host: str = "127.0.0.1"
    port: int = 8080
    project_root: Path = Path(__file__).resolve().parents[3]
    data_dir: Path = project_root / "runtime" / app_env
    database_url: str = "sqlite:///./runtime/local/platform.db"
    enable_real_training: bool = False
    training_device: str = "auto"
    enable_real_inference: bool = False
    enable_real_llm: bool = False
    llm_encryption_key: str = ""
    enable_model_asset_execution: bool = False


settings = Settings()
