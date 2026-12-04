"""ACEITA: encadeamento de segurança do turno seguro (T1..T5) ponta a ponta.

Não usa app HTTP: opera ``CopilotService`` direto sobre ``db_session`` com o
modelo fake (padrão de ``tests/copilot/test_service.py``), validando que os
controles do épico de segurança atuam JUNTOS em um único fluxo de turno.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from apoio import criar_usuario
from langchain_core.language_models.chat_models import BaseChatModel
from sqlalchemy.orm import Session

from gestlog.config import Settings
from gestlog.copilot.service import (
    MENSAGEM_QUOTA_EXCEDIDA,
    CopilotService,
)
from gestlog.db.models import UsageRecord
from gestlog.repositories.catalog import StockRepository
from gestlog.repositories.conversations import (
    ConversationRepository,
    MessageRepository,
    RecommendationRepository,
)
from gestlog.repositories.empresas import EmpresaRepository
from gestlog.repositories.telemetry import AuditRepository, UsageRepository

_PERGUNTA_PII = (
    "Enviar para ana.silva@x.com, CPF 123.456.789-01 "
    "e CNPJ 12.345.678/0001-99: como está o estoque do SKU-1?"
)


def _tool_comum(
    resposta: str, fontes: str = "", justificativa: str = ""
) -> list[dict[str, Any]]:
    return [
        {
            "name": "enviar_resposta_logistica",
            "args": {
                "resposta": resposta,
                "fontes": fontes,
                "justificativa": justificativa,
            },
            "id": "call-1",
            "type": "tool_call",
        }
    ]


def _texto_recebido(model: BaseChatModel) -> str:
    partes = [
        str(getattr(mensagem, "content", mensagem))
        for lote in model.mensagens_recebidas
        for mensagem in lote
    ]
    return "\n".join(partes)


def _empresa(session: Session, nome: str, quota: int | None = None) -> UUID:
    empresa = EmpresaRepository(session).create(nome, token_quota_mensal=quota)
    session.commit()
    return empresa.id


def _servico(
    session: Session, model: BaseChatModel, empresa_id: UUID, user_id: UUID
) -> CopilotService:
    return CopilotService(
        session=session,
        empresa_id=empresa_id,
        user_id=user_id,
        model=model,
        settings=Settings(_env_file=None),
    )


def _assert_pii_redigida(model: BaseChatModel, servico: CopilotService) -> None:
    """I-5: prompt enviado ao modelo e histórico do turno chegam sem PII."""
    prompt = _texto_recebido(model)
    assert model.mensagens_recebidas
    assert "ana.silva@x.com" not in prompt
    assert "123.456.789-01" not in prompt
    assert "12.345.678/0001-99" not in prompt
    assert "[EMAIL]" in prompt
    assert "[DOCUMENTO]" in prompt
    turno = servico.historico()[0]
    assert "ana.silva@x.com" not in turno.pergunta
    assert "[EMAIL]" in turno.pergunta
    assert "Repor SKU-1" in turno.resposta


def _assert_auditoria(db_session: Session, empresa: UUID, usuario: UUID) -> None:
    """I-5: eventos pergunta + recomendação gravados com dado redigido."""
    por_evento = {
        evento.evento: evento for evento in AuditRepository(db_session).list(empresa)
    }
    assert por_evento["pergunta"].user_id == usuario
    assert set(por_evento["pergunta"].detalhe["pii"]) == {"email", "documento"}
    assert por_evento["recomendacao"].detalhe["fontes"] == ["estoque"]


def _segundo_turno_na_mesma_conversa(
    fake_model_cls: type,
    db_session: Session,
    empresa: UUID,
    usuario: UUID,
    conversa_id: UUID,
) -> None:
    """I-9: serviço novo deve continuar na MESMA conversa, sem criar outra."""
    model = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("Segunda resposta", fontes="estoque")],
        tokens=5,
    )
    _servico(db_session, model, empresa, usuario).answer_com_recomendacao(
        "segunda pergunta"
    )
    assert len(ConversationRepository(db_session).list(empresa)) == 1
    mensagens = MessageRepository(db_session).list_by_conversation(conversa_id)
    assert [m.papel for m in mensagens] == ["user", "assistant"] * 2


def test_turno_seguro_encadeia_redacao_quota_conversa_fontes_uso_e_auditoria(
    db_session: Session, fake_model_cls: type
) -> None:
    """C-1 + I-5 + I-9 no MESMO fluxo de dois turnos do tenant.

    O bloqueio de quota (I-8) é o teste seguinte; o caminho de estimativa do
    I-7 é cobertura de ``tests/agents/test_base.py`` — aqui o fake sempre
    carrega ``usage_metadata``.
    """
    empresa = _empresa(db_session, "A", quota=1_000_000)
    usuario = criar_usuario(db_session)
    StockRepository(db_session).upsert(empresa, "SKU-1", "Caixa", 120, 50, "A1")
    db_session.commit()

    model = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("Repor SKU-1", fontes="estoque")],
        tokens=10,
    )
    servico = _servico(db_session, model, empresa, usuario)

    resposta, recomendacao_id = servico.answer_com_recomendacao(_PERGUNTA_PII)

    assert "Repor SKU-1" in resposta
    assert recomendacao_id is not None
    tools = {tool.name: tool for tool in servico.tools_por_dominio()["estoque"]}
    assert "quantidade 120" in tools["consultar_estoque"].invoke({"sku": "SKU-1"})
    _assert_pii_redigida(model, servico)

    conversas = ConversationRepository(db_session).list(empresa)
    assert len(conversas) == 1
    gravada = RecommendationRepository(db_session).list_by_conversation(
        conversas[0].id
    )[0]
    assert gravada.id == recomendacao_id
    assert gravada.dominio == "estoque"
    assert gravada.fontes == ["estoque"]

    registros = UsageRepository(db_session).list(empresa)
    assert len(registros) == 1
    assert registros[0].tokens > 0

    _assert_auditoria(db_session, empresa, usuario)

    _segundo_turno_na_mesma_conversa(
        fake_model_cls, db_session, empresa, usuario, conversas[0].id
    )


def test_quota_da_empresa_b_bloqueia_antes_do_modelo_sem_afetar_empresa_a(
    db_session: Session, fake_model_cls: type
) -> None:
    """I-8 + EDG-02: recusa local à empresa B; empresa A segue respondendo."""
    bloqueada = _empresa(db_session, "B", quota=1)
    db_session.add(
        UsageRecord(
            empresa_id=bloqueada,
            modelo="modelo",
            tokens=1,
            created_at=datetime.now(UTC) + timedelta(days=1),
        )
    )
    db_session.commit()
    saudavel = _empresa(db_session, "A")
    usuario_b = criar_usuario(db_session)
    usuario_a = criar_usuario(db_session)

    model_b = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("não deveria chegar aqui")],
    )
    resposta, recomendacao_id = _servico(
        db_session, model_b, bloqueada, usuario_b
    ).answer_com_recomendacao("estoque?")

    assert resposta == MENSAGEM_QUOTA_EXCEDIDA
    assert recomendacao_id is None
    assert model_b.mensagens_recebidas == []
    assert ConversationRepository(db_session).list(bloqueada) == []
    assert len(UsageRepository(db_session).list(bloqueada)) == 1

    model_a = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("Repor SKU-1", fontes="estoque")],
        tokens=10,
    )
    resposta_a = _servico(db_session, model_a, saudavel, usuario_a).answer("estoque?")

    assert "Repor SKU-1" in resposta_a
    assert len(UsageRepository(db_session).list(saudavel)) == 1
    assert len(ConversationRepository(db_session).list(saudavel)) == 1
