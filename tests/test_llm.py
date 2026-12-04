"""Testes da fábrica de modelos."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from gestlog.config import Settings
from gestlog.llm import build_chat_model


def test_build_chat_model_uses_settings() -> None:
    settings = Settings(
        _env_file=None,
        llm_model="meu-modelo",
        llm_base_url="http://localhost:9999/v1",
    )
    model = build_chat_model(settings=settings)
    assert model.model_name == "meu-modelo"


def test_timeout_e_retries_chegam_ao_chat_openai() -> None:
    """CFG-01: timeout e retries da configuração chegam ao construtor (sem rede)."""
    settings = Settings(_env_file=None, llm_timeout_s=17, llm_max_retries=4)

    model = build_chat_model(settings=settings)

    assert model.request_timeout == 17
    assert model.max_retries == 4


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("llm_timeout_s", 0),
        ("llm_max_retries", -1),
        ("llm_max_retries", 6),
    ],
)
def test_timeout_e_retries_sao_validados(campo: str, valor: int) -> None:
    """CFG-01: fora da faixa (0..5 retries, timeout positivo) é recusado."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{campo: valor})
