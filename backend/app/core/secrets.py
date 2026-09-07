from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings
from app.core.exceptions import ValidationError


class LLMSecretCipher:
    """Authenticated encryption for provider credentials stored in the database."""

    prefix = "fernet:v1:"

    def encrypt(self, value: str) -> str:
        if not value.strip():
            raise ValidationError("API Key 不能为空。")
        return f"{self.prefix}{self._fernet().encrypt(value.strip().encode('utf-8')).decode('utf-8')}"

    def decrypt(self, value: str) -> str:
        if not value.startswith(self.prefix):
            raise ValidationError("该 API 配置使用旧的未加密密钥，请在 API 池中重新输入并保存 API Key。")
        try:
            return self._fernet().decrypt(value.removeprefix(self.prefix).encode("utf-8")).decode("utf-8")
        except InvalidToken as exc:
            raise ValidationError("无法解密 API Key：请确认 LLM_ENCRYPTION_KEY 与创建该配置时一致。") from exc

    def is_encrypted(self, value: str | None) -> bool:
        return bool(value and value.startswith(self.prefix))

    @staticmethod
    def _fernet() -> Fernet:
        key = settings.llm_encryption_key.strip()
        if not key:
            raise ValidationError(
                "未配置 LLM_ENCRYPTION_KEY，系统拒绝保存 API Key。请先在后端 .env.local 或 .env.server 中设置加密密钥后重启服务。"
            )
        try:
            return Fernet(key.encode("utf-8"))
        except ValueError as exc:
            raise ValidationError("LLM_ENCRYPTION_KEY 格式无效，必须是 Fernet.generate_key() 生成的 URL-safe Base64 密钥。") from exc


llm_secret_cipher = LLMSecretCipher()
