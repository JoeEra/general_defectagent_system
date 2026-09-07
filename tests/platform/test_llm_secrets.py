from app.core.secrets import llm_secret_cipher
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.repositories import LLMProviderConfigRepository
from app.schemas.agent import LLMProviderConfigCreate
from cryptography.fernet import Fernet
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def test_llm_api_key_is_encrypted_and_decrypted(monkeypatch):
    monkeypatch.setattr("app.core.secrets.settings.llm_encryption_key", Fernet.generate_key().decode("utf-8"))

    encrypted = llm_secret_cipher.encrypt("sk-test-do-not-use")

    assert encrypted.startswith("fernet:v1:")
    assert "sk-test-do-not-use" not in encrypted
    assert llm_secret_cipher.decrypt(encrypted) == "sk-test-do-not-use"


def test_llm_api_key_rejects_legacy_plaintext(monkeypatch):
    monkeypatch.setattr("app.core.secrets.settings.llm_encryption_key", Fernet.generate_key().decode("utf-8"))

    assert llm_secret_cipher.is_encrypted("sk-legacy") is False


def test_provider_repository_never_persists_a_plaintext_api_key(tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.secrets.settings.llm_encryption_key", Fernet.generate_key().decode("utf-8"))
    engine = create_engine(f"sqlite:///{tmp_path / 'llm.db'}")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    with SessionLocal() as session:
        repo = LLMProviderConfigRepository(session)
        created = repo.create(
            LLMProviderConfigCreate(name="DeepSeek", provider="deepseek", model_name="deepseek-chat", api_key="sk-test-do-not-use")
        )
        raw = session.get(models.LLMProviderConfigModel, created.config_id)

        assert raw is not None
        assert raw.api_key == ""
        assert raw.api_key_encrypted.startswith("fernet:v1:")
        assert "sk-test-do-not-use" not in raw.api_key_encrypted
        assert repo._call_config(raw).api_key == "sk-test-do-not-use"
        assert created.key_status == "ready"
