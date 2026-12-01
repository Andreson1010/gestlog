"""Configuração central do sistema (fonte única via variáveis de ambiente)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

SEGREDO_DEV = "dev-secret-change-me"
TAMANHO_MINIMO_SEGREDO = 32

_HOSTS_LOCAIS = {"localhost", "127.0.0.1", "::1", ""}


class Settings(BaseSettings):
    """Configuração do sistema carregada do ambiente e/ou arquivo ``.env``."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: SecretStr = SecretStr("ollama")
    llm_model: str = "qwen2.5:7b"
    supervisor_model: str = ""
    llm_temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    llm_timeout_s: int = Field(default=60, gt=0)
    llm_max_retries: int = Field(default=1, ge=0, le=5)

    max_tool_steps: int = Field(default=6, gt=0, le=20)
    recursion_limit: int = Field(default=25, gt=0)
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://gestlog:gestlog@localhost:5432/gestlog"
    ambiente: Literal["dev", "prod"] = "dev"
    auth_secret: SecretStr = SecretStr(SEGREDO_DEV)
    auth_cookie_name: str = "gestlog_auth"
    auth_cookie_secure: bool = True
    session_expire_minutes: int = Field(default=1440, gt=0)
    default_retention_days: int = Field(default=365, gt=0)
    llm_monthly_token_quota: int = Field(default=1_000_000, gt=0)

    rate_limit_tentativas: int = Field(default=5, gt=0)
    rate_limit_janela_segundos: int = Field(default=60, gt=0)
    convite_validade_dias: int = Field(default=7, gt=0)

    def _url_database(self) -> URL:
        """Parseia ``database_url``; URL malformada recusa a subida (fail-closed).

        A mensagem não reproduz a string original para não vazar credencial
        embutida na URL em log de erro.
        """
        try:
            return make_url(self.database_url)
        except (ArgumentError, ValueError):
            raise ValueError(
                "DATABASE_URL inválida: não foi possível interpretar a URL do "
                "banco; confira o formato (ex.: "
                "postgresql+psycopg://usuario:senha@host:5432/gestlog)."
            ) from None

    def _execucao_prod(self) -> bool:
        """Detecta produção por AMBIENTE ou pelo host do database_url (fail-closed).

        Um deploy esquecido com ``AMBIENTE=dev`` ainda é produção quando o
        banco aponta para host externo — o segredo de desenvolvimento não pode
        subir nessa configuração (CFG-02/EDG-10). O host também pode vir na
        query-string (``...?host=dbserver``, honrado pelo psycopg); host
        ausente no netloc é socket Unix → local. Backend ``sqlite`` é sempre
        dev; URL malformada falha fechada via ``_url_database``.
        """
        if self.ambiente == "prod":
            return True
        url = self._url_database()
        if url.get_backend_name() == "sqlite":
            return False
        host = str(url.host or url.query.get("host") or "")
        return host not in _HOSTS_LOCAIS

    @model_validator(mode="after")
    def _validar_segredo(self) -> Settings:
        """Recusa segredo default/curto em produção e SQLite em AMBIENTE=prod.

        Produção é detectada por ``AMBIENTE`` ou pela heurística de host
        externo (fail-closed, CFG-02); com ``AMBIENTE=prod`` o banco precisa
        ser Postgres (CFG-03).
        """
        segredo = self.auth_secret.get_secret_value()
        if self._execucao_prod():
            if segredo == SEGREDO_DEV:
                raise ValueError(
                    "AUTH_SECRET deve ser definido quando a execução é de produção."
                )
            if len(segredo) < TAMANHO_MINIMO_SEGREDO:
                raise ValueError(
                    f"AUTH_SECRET deve ter ao menos {TAMANHO_MINIMO_SEGREDO} "
                    "caracteres em produção."
                )
        if (
            self.ambiente == "prod"
            and self._url_database().get_backend_name() == "sqlite"
        ):
            raise ValueError(
                "DATABASE_URL deve apontar para Postgres quando AMBIENTE=prod."
            )
        return self

    @property
    def supervisor_llm_model(self) -> str:
        """Modelo do supervisor; cai para ``llm_model`` quando não definido."""
        return self.supervisor_model or self.llm_model


@lru_cache
def get_settings() -> Settings:
    """Retorna (e memoiza) a configuração do processo."""
    return Settings()
