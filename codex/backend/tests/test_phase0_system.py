import pytest
from fastapi.testclient import TestClient

from app import config
from app.config import Credential
from app.main import app


def test_resolve_credential_prefers_api_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-api-test")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "sk-ant-oauth-test")
    monkeypatch.setattr(config, "_read_pid1_oauth_token", lambda: "sk-ant-pid1-test")

    credential = config.resolve_credential()

    assert credential.kind == "api_key"
    assert credential.value == "sk-ant-api-test"


def test_resolve_credential_uses_env_oauth(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "sk-ant-oauth-test")
    monkeypatch.setattr(config, "_read_pid1_oauth_token", lambda: "sk-ant-pid1-test")

    credential = config.resolve_credential()

    assert credential.kind == "oauth"
    assert credential.value == "sk-ant-oauth-test"


def test_resolve_credential_uses_pid1_fallback(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    monkeypatch.setattr(config, "_read_pid1_oauth_token", lambda: "sk-ant-pid1-test")

    credential = config.resolve_credential()

    assert credential.kind == "oauth"
    assert credential.value == "sk-ant-pid1-test"


def test_resolve_credential_raises_without_token(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    monkeypatch.setattr(config, "_read_pid1_oauth_token", lambda: None)

    with pytest.raises(config.CredentialError):
        config.resolve_credential()


def test_health_reports_unavailable_llm_without_secret(monkeypatch):
    monkeypatch.setattr(
        "app.main.resolve_credential",
        lambda: (_ for _ in ()).throw(config.CredentialError("missing test token")),
    )

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["llm"]["available"] is False
    assert "value" not in payload["llm"]


def test_health_reports_credential_kind_without_leaking_secret(monkeypatch):
    secret = "sk-ant-api-secret-test"
    monkeypatch.setattr("app.main.resolve_credential", lambda: Credential(secret, "api_key"))

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["llm"] == {"available": True, "kind": "api_key"}
    assert secret not in response.text
