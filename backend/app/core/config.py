from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "通用缺陷检测智能体平台"
    api_v1_prefix: str = "/api/v1"
    project_root: Path = Path("/home/cgz/HSJ/Agent/agent-service-toolkit-main")
    data_dir: Path = project_root.parent / "platform_runtime"
    database_url: str = "sqlite:////home/cgz/HSJ/Agent/platform_runtime/platform.db"
    enable_real_training: bool = False
    training_device: str = "auto"
    enable_real_inference: bool = False
    enable_real_llm: bool = False
    enable_model_asset_execution: bool = False


settings = Settings()
