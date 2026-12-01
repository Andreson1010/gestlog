"""Testes de configuração."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from gestlog.config import Settings, get_settings


def test_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.llm_base_url.startswith("http")
    assert settings.max_tool_steps == 6
    assert settings.recursion_limit == 25
    assert settings.supervisor_llm_model == settings.llm_model


def test_mvp_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.database_url.startswith("postgresql")
    assert settings.auth_secret
    assert settings.session_expire_minutes > 0
    assert settings.default_retention_days > 0
    assert settings.llm_monthly_token_quota > 0


def test_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite+pysqlite:///:memory:")
    settings = Settings(_env_file=None)
    assert settings.database_url == "sqlite+pysqlite:///:memory:"


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("session_expire_minutes", 0),
        ("default_retention_days", 0),
        ("llm_monthly_token_quota", -1),
    ],
)
def test_valores_positivos_obrigatorios(campo: str, valor: int) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{campo: valor})


def test_dev_aceita_segredo_padrao() -> None:
    settings = Settings(_env_file=None)
    assert settings.ambiente == "dev"
    assert settings.auth_secret.get_secret_value() == "dev-secret-change-me"


def test_prod_rejeita_segredo_de_dev() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ambiente="prod")


def test_prod_rejeita_segredo_curto() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ambiente="prod", auth_secret="curto")


def test_prod_aceita_segredo_forte() -> None:
    segredo = "s" * 40
    settings = Settings(_env_file=None, ambiente="prod", auth_secret=segredo)
    assert settings.auth_secret.get_secret_value() == segredo


def test_host_externo_com_segredo_dev_nao_sobe_independente_do_ambiente() -> None:
    """CFG-02/EDG-10: host externo é produção mesmo com AMBIENTE=dev esquecido."""
    url = "postgresql+psycopg://u:p@db.exemplo.com:5432/gestlog"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=url)


def test_host_externo_via_query_string_nao_burla_a_heuristica() -> None:
    """CFG-02/EDG-10: ``?host=dbserver`` também é externo (honrado pelo psycopg)."""
    url = "postgresql+psycopg://u:p@/gestlog?host=dbserver"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=url)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://u:p@[::1]:5432/gestlog",
        "postgresql+psycopg://u:p@/gestlog",
        "sqlite+pysqlite:///arquivo-local.db",
    ],
)
def test_hosts_locais_nao_sao_producao(url: str) -> None:
    """CFG-02: ::1, socket Unix (host vazio) e sqlite em arquivo seguem dev."""
    assert Settings(_env_file=None, database_url=url)


def test_dev_local_com_segredo_default_sobe() -> None:
    """CFG-02: banco local (localhost/sqlite) com segredo de dev é dev de verdade."""
    assert Settings(_env_file=None)  # default: localhost/Postgres
    assert Settings(_env_file=None, database_url="sqlite+pysqlite:///:memory:")


def test_prod_recusa_database_url_sqlite() -> None:
    """CFG-03: AMBIENTE=prod exige Postgres — SQLite não é banco de produção."""
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            ambiente="prod",
            auth_secret="s" * 40,
            database_url="sqlite+pysqlite:///:memory:",
        )


def test_database_url_malformada_recusa_subida_com_mensagem_limpa() -> None:
    """EDG-10: URL malformada não sobe como ValidationError, sem vazar a string."""
    with pytest.raises(ValidationError, match="DATABASE_URL inválida") as erro:
        Settings(
            _env_file=None,
            database_url="postgresql+psycopg://usuario:senha-secreta@host:nao-int/g",
        )
    assert "senha-secreta" not in str(erro.value)


def test_repr_nao_exponha_segredo_nem_api_key() -> None:
    """CFG-04: segredos ficam mascarados no repr/log de Settings."""
    settings = Settings(_env_file=None)
    texto = repr(settings)
    assert "dev-secret-change-me" not in texto
    assert "ollama" not in texto


def test_supervisor_model_override() -> None:
    settings = Settings(_env_file=None, supervisor_model="llama3.1")
    assert settings.supervisor_llm_model == "llama3.1"


def test_get_settings_is_cached() -> None:
    assert get_settings() is get_settings()
