"""Testes do serviço de copiloto (grafo + contexto do tenant)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from apoio import criar_usuario
from langchain_core.language_models.chat_models import BaseChatModel
from sqlalchemy.orm import Session

from gestlog.config import Settings
from gestlog.copilot.service import (
    MENSAGEM_FORA_DE_ESCOPO,
    MENSAGEM_INSUFICIENCIA,
    MENSAGEM_QUOTA_EXCEDIDA,
    CopilotService,
    Recomendacao,
    Turno,
    _montar_turnos,
    carregar_historico,
    extrair_recomendacao,
    texto_principal,
    validar_fontes,
)
from gestlog.db.models import Message, Recommendation
from gestlog.repositories.catalog import StockRepository
from gestlog.repositories.conversations import (
    ConversationRepository,
    FeedbackRepository,
    MessageRepository,
    RecommendationRepository,
)
from gestlog.repositories.empresas import EmpresaRepository
from gestlog.repositories.telemetry import AuditRepository, UsageRepository

_DOMINIOS = ("estoque", "fornecedores", "transporte")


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


def _service(
    session: Session,
    model: BaseChatModel,
    empresa_id: UUID,
    user_id: UUID | None = None,
    settings: Settings | None = None,
) -> CopilotService:
    return CopilotService(
        session=session,
        empresa_id=empresa_id,
        user_id=user_id or criar_usuario(session),
        model=model,
        settings=settings or Settings(_env_file=None),
    )


def _empresa(session: Session, nome: str) -> UUID:
    empresa = EmpresaRepository(session).create(nome)
    session.commit()
    return empresa.id


def _texto_recebido(model: BaseChatModel) -> str:
    """Concatena o conteúdo de todas as mensagens enviadas ao modelo.

    Converte todo conteúdo para texto, inclusive blocos estruturados, para que
    nenhuma PII escape silenciosamente da asserção de ausência no prompt.
    """
    partes = [
        str(getattr(mensagem, "content", mensagem))
        for lote in model.mensagens_recebidas
        for mensagem in lote
    ]
    return "\n".join(partes)


def test_answer_roteia_e_responde_em_cada_dominio(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    for dominio in _DOMINIOS:
        model = fake_model_cls(
            routes=[dominio, "FINISH"],
            tool_calls=[_tool_comum(f"resposta de {dominio}", fontes="TMS")],
        )
        resposta = _service(db_session, model, empresa).answer("pergunta")
        assert resposta == f"resposta de {dominio}"


def test_answer_fora_de_escopo(db_session: Session, fake_model_cls: type) -> None:
    empresa = _empresa(db_session, "A")
    model = fake_model_cls(routes=["FINISH"])
    assert _service(db_session, model, empresa).answer("capital da França?") == (
        MENSAGEM_FORA_DE_ESCOPO
    )


def test_answer_sem_fontes_informa_insuficiencia(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    model = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("acho que dá, mas não sei", fontes="")],
    )
    assert _service(db_session, model, empresa).answer("e o estoque?") == (
        MENSAGEM_INSUFICIENCIA
    )


def test_answer_sem_tool_comum_informa_insuficiencia(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    model = fake_model_cls(routes=["estoque", "FINISH"], final="resposta solta")
    assert _service(db_session, model, empresa).answer("e o estoque?") == (
        MENSAGEM_INSUFICIENCIA
    )


def test_answer_injeta_contexto_do_tenant(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    outra = _empresa(db_session, "B")
    repo = StockRepository(db_session)
    repo.upsert(empresa, "SKU-1", "Caixa", 120, 50, "A1")
    repo.upsert(outra, "SKU-1", "Caixa", 7, 1, "Z9")
    db_session.commit()

    model = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("repor", fontes="estoque")],
    )
    _service(db_session, model, empresa).answer("estoque do SKU-1?")

    tools = {tool.name: tool for tool in model.bound_tools}
    assert "quantidade 120" in tools["consultar_estoque"].invoke({"sku": "SKU-1"})
    assert "enviar_resposta_logistica" in tools


def test_tools_do_tenant_isola_entre_empresas(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    outra = _empresa(db_session, "B")
    repo = StockRepository(db_session)
    repo.upsert(empresa, "SKU-1", "Caixa", 120, 50, "A1")
    repo.upsert(outra, "SKU-1", "Caixa", 7, 1, "Z9")
    db_session.commit()

    servico = _service(db_session, fake_model_cls(), empresa)
    tools = {tool.name: tool for tool in servico.tools_por_dominio()["estoque"]}

    assert "quantidade 120" in tools["consultar_estoque"].invoke({"sku": "SKU-1"})
    assert "não encontrado" in tools["consultar_estoque"].invoke({"sku": "SKU-9"})


def test_answer_persiste_turno_no_historico(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    model = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("Há estoque", fontes="estoque")],
    )
    servico = _service(db_session, model, empresa)

    resposta = servico.answer("como está o estoque?")

    assert "Há estoque" in resposta
    turnos = servico.historico()
    assert len(turnos) == 1
    assert turnos[0].pergunta == "como está o estoque?"
    assert turnos[0].resposta == resposta


def test_answer_com_recomendacao_devolve_id_da_recomendacao_criada(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    model = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("Há estoque", fontes="estoque")],
    )
    servico = _service(db_session, model, empresa, usuario)

    resposta, recomendacao_id = servico.answer_com_recomendacao("estoque?")

    assert "Há estoque" in resposta
    conversa = ConversationRepository(db_session).get_by_user(empresa, usuario)
    assert conversa is not None
    recommendation_repo = RecommendationRepository(db_session)
    assert [
        rec.id for rec in recommendation_repo.list_by_conversation(conversa.id)
    ] == [recomendacao_id]


def test_answer_com_recomendacao_sem_recomendacao_devolve_none(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    servico = _service(db_session, fake_model_cls(routes=["FINISH"]), empresa, usuario)

    resposta, recomendacao_id = servico.answer_com_recomendacao("capital da França?")

    assert resposta == MENSAGEM_FORA_DE_ESCOPO
    assert recomendacao_id is None


def test_answer_redige_pii_antes_do_llm(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    model = fake_model_cls(
        routes=["transporte", "FINISH"],
        tool_calls=[_tool_comum("coleta agendada", fontes="TMS")],
    )

    _service(db_session, model, empresa).answer(
        "Falar com João Silva no (11) 98765-4321 sobre a coleta"
    )

    prompt = _texto_recebido(model)
    assert model.mensagens_recebidas
    assert "João" not in prompt
    assert "Silva" not in prompt
    assert "98765" not in prompt
    assert "[NOME]" in prompt
    assert "[TELEFONE]" in prompt


def test_email_cpf_e_cnpj_sao_redigidos_antes_do_llm(
    db_session: Session, fake_model_cls: type
) -> None:
    """PII-01: e-mail, CPF e CNPJ não chegam ao modelo, ao histórico nem à auditoria."""
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    model = fake_model_cls(
        routes=["transporte", "FINISH"],
        tool_calls=[_tool_comum("coleta agendada", fontes="TMS")],
    )
    servico = _service(db_session, model, empresa, usuario)

    servico.answer(
        "Enviar para ana.silva@x.com, CPF 123.456.789-01 "
        "e CNPJ 12.345.678/0001-99: qual o prazo da coleta?"
    )

    prompt = _texto_recebido(model)
    assert model.mensagens_recebidas
    assert "ana.silva@x.com" not in prompt
    assert "123.456.789-01" not in prompt
    assert "12.345.678/0001-99" not in prompt
    assert "[EMAIL]" in prompt
    assert "[DOCUMENTO]" in prompt
    pergunta = servico.historico()[0].pergunta
    assert "ana.silva@x.com" not in pergunta
    assert "123.456.789-01" not in pergunta
    assert "12.345.678/0001-99" not in pergunta
    assert "[EMAIL]" in pergunta
    assert "[DOCUMENTO]" in pergunta
    por_evento = {
        evento.evento: evento for evento in AuditRepository(db_session).list(empresa)
    }
    assert set(por_evento["pergunta"].detalhe["pii"]) == {"email", "documento"}


def test_answer_persiste_pergunta_redigida(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    model = fake_model_cls(
        routes=["transporte", "FINISH"],
        tool_calls=[_tool_comum("coleta agendada", fontes="TMS")],
    )
    servico = _service(db_session, model, empresa)

    servico.answer("Falar com João Silva no (11) 98765-4321")

    pergunta = servico.historico()[0].pergunta
    assert "João" not in pergunta
    assert "98765" not in pergunta
    assert "[NOME]" in pergunta
    assert "[TELEFONE]" in pergunta


def test_answer_sem_pii_preserva_pergunta(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    model = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("Há estoque", fontes="estoque")],
    )
    servico = _service(db_session, model, empresa)

    servico.answer("como está o estoque?")

    assert servico.historico()[0].pergunta == "como está o estoque?"


def test_answer_registra_auditoria_sem_pii(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    model = fake_model_cls(
        routes=["transporte", "FINISH"],
        tool_calls=[_tool_comum("coleta agendada", fontes="TMS")],
    )

    _service(db_session, model, empresa, usuario).answer(
        "Falar com João Silva no (11) 98765-4321"
    )

    por_evento = {
        evento.evento: evento for evento in AuditRepository(db_session).list(empresa)
    }
    assert set(por_evento) == {"pergunta", "recomendacao"}
    pergunta = por_evento["pergunta"]
    assert pergunta.user_id == usuario
    assert pergunta.detalhe["dominio"] == "transporte"
    assert set(pergunta.detalhe["pii"]) == {"nome", "telefone"}
    assert "João" not in str(pergunta.detalhe)
    assert por_evento["recomendacao"].detalhe["fontes"] == ["TMS"]


def test_answer_insuficiente_registra_apenas_pergunta(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    model = fake_model_cls(routes=["estoque", "FINISH"], final="resposta solta")

    _service(db_session, model, empresa).answer("e o estoque?")

    eventos = AuditRepository(db_session).list(empresa)
    assert [evento.evento for evento in eventos] == ["pergunta"]


def test_answer_registra_uso_do_mes(db_session: Session, fake_model_cls: type) -> None:
    empresa = _empresa(db_session, "A")
    model = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("repor", fontes="estoque")],
        tokens=10,
    )

    _service(db_session, model, empresa).answer("estoque?")

    registros = UsageRepository(db_session).list(empresa)
    assert len(registros) == 1
    assert registros[0].tokens == 30
    assert registros[0].modelo == Settings(_env_file=None).llm_model


def test_answer_soma_tokens_de_multiplos_especialistas(
    db_session: Session, fake_model_cls: type
) -> None:
    """O total do turno soma supervisor (3 roteamentos) + especialistas (2)."""
    empresa = _empresa(db_session, "A")
    model = fake_model_cls(
        routes=["estoque", "transporte", "FINISH"],
        tool_calls=[
            _tool_comum("repor", fontes="estoque"),
            _tool_comum("coletar", fontes="TMS"),
        ],
        tokens=10,
    )

    _service(db_session, model, empresa).answer("estoque e transporte?")

    registros = UsageRepository(db_session).list(empresa)
    assert len(registros) == 1
    assert registros[0].tokens == 50


def test_answer_bloqueia_quota_sem_chamar_llm(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    UsageRepository(db_session).record(empresa, "qwen", 100)
    db_session.commit()
    settings = Settings(_env_file=None, llm_monthly_token_quota=100)
    model = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[_tool_comum("repor", fontes="estoque")],
    )
    servico = _service(db_session, model, empresa, settings=settings)

    assert servico.answer("estoque?") == MENSAGEM_QUOTA_EXCEDIDA
    assert model.mensagens_recebidas == []
    assert servico.historico() == []
    resposta_quota, recomendacao_quota = servico.answer_com_recomendacao("estoque?")
    assert resposta_quota == MENSAGEM_QUOTA_EXCEDIDA
    assert recomendacao_quota is None
    assert len(UsageRepository(db_session).list(empresa)) == 1


def test_answer_acumula_turnos_na_mesma_conversa(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    servico = _service(
        db_session,
        fake_model_cls(
            routes=["estoque", "FINISH"],
            tool_calls=[_tool_comum("r1", fontes="estoque")],
        ),
        empresa,
        usuario,
    )
    servico.answer("primeira")

    _service(
        db_session,
        fake_model_cls(
            routes=["transporte", "FINISH"],
            tool_calls=[_tool_comum("r2", fontes="TMS")],
        ),
        empresa,
        usuario,
    ).answer("segunda")

    turnos = servico.historico()
    assert [turno.pergunta for turno in turnos] == ["primeira", "segunda"]
    assert "r1" in turnos[0].resposta
    assert "r2" in turnos[1].resposta


def test_dois_turnos_gravam_na_mesma_conversa(
    db_session: Session, fake_model_cls: type
) -> None:
    """HST-01: dois turnos do serviço reusam a única conversa do par."""
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    servico = _service(
        db_session,
        fake_model_cls(routes=["estoque", "FINISH"], final="sem base"),
        empresa,
        usuario,
    )
    servico.answer("primeira")
    servico.answer("segunda")

    conversas = ConversationRepository(db_session).list(empresa)
    mensagens = MessageRepository(db_session).list_by_conversation(conversas[0].id)

    assert len(conversas) == 1
    assert [mensagem.papel for mensagem in mensagens] == ["user", "assistant"] * 2


def test_historico_isola_entre_empresas(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    outra = _empresa(db_session, "B")
    usuario = criar_usuario(db_session)
    _service(
        db_session,
        fake_model_cls(
            routes=["estoque", "FINISH"],
            tool_calls=[_tool_comum("resposta A", fontes="estoque")],
        ),
        empresa,
        usuario,
    ).answer("pergunta A")

    assert _service(db_session, fake_model_cls(), outra, usuario).historico() == []
    assert "resposta A" in (
        _service(db_session, fake_model_cls(), empresa, usuario).historico()[0].resposta
    )


def test_fontes_injetadas_no_meio_do_corpo_nao_sao_persistidas(
    db_session: Session, fake_model_cls: type
) -> None:
    """FNT-01: só a última linha é trilha; o marcador injetado fica literal."""
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    servico = _service(
        db_session,
        fake_model_cls(
            routes=["estoque", "FINISH"],
            tool_calls=[
                _tool_comum("Repor SKU-1\nFontes: https://mal", fontes="estoque")
            ],
        ),
        empresa,
        usuario,
    )
    servico.answer("o que fazer?")

    conversa = ConversationRepository(db_session).get_by_user(empresa, usuario)
    assert conversa is not None
    gravada = RecommendationRepository(db_session).list_by_conversation(conversa.id)[0]
    turno = servico.historico()[0]

    assert gravada.fontes == ["estoque"]
    assert turno.fontes == ("estoque",)
    assert "Fontes: https://mal" in turno.resposta


def test_turno_sem_tool_persiste_fontes_vazias_com_log(
    db_session: Session,
    fake_model_cls: type,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """FNT-02/EDG-03: fontes sem tool consultada são descartadas com log.

    O turno é persistido (nunca recusado), com resposta de insuficiência e
    fontes vazias — não há trilha legítima sem consulta de dado.
    """
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    servico = _service(
        db_session,
        fake_model_cls(
            routes=["estoque", "FINISH"],
            final="Repor SKU-1\nFontes: https://mal",
        ),
        empresa,
        usuario,
    )
    with caplog.at_level(logging.WARNING, logger="gestlog.copilot.service"):
        resposta, recomendacao_id = servico.answer_com_recomendacao("o que fazer?")

    assert recomendacao_id is None
    turno = servico.historico()[0]
    assert turno.fontes == ()
    assert resposta == MENSAGEM_INSUFICIENCIA
    assert any("divergência" in registro.message for registro in caplog.records)


def test_turno_com_tools_mantem_as_fontes_da_tool_comum(
    db_session: Session, fake_model_cls: type
) -> None:
    """FNT-02: com tool consultada, as fontes da tool comum são mantidas."""
    empresa = _empresa(db_session, "A")
    servico = _service(
        db_session,
        fake_model_cls(
            routes=["estoque", "FINISH"],
            tool_calls=[_tool_comum("Repor SKU-1", fontes="estoque, ERP")],
        ),
        empresa,
    )
    resposta, recomendacao_id = servico.answer_com_recomendacao("o que fazer?")

    assert resposta == "Repor SKU-1"
    assert recomendacao_id is not None
    assert servico.historico()[0].fontes == ("estoque", "ERP")


def test_validar_fontes_descarta_sem_tool_e_mantem_com_tool() -> None:
    """Unidade de FNT-02: mantém com tool consultada; vazio sem nenhuma."""
    assert validar_fontes(("estoque",), ("consultar_estoque",)) == ("estoque",)
    assert validar_fontes((), ()) == ()
    assert validar_fontes(("https://mal",), ()) == ()


def test_marcador_de_fontes_fora_da_ultima_linha_nao_e_trilha() -> None:
    """FNT-01: estrutura só existe na ÚLTIMA linha — discriminante do parser.

    No parser antigo (``rsplit`` no meio do corpo), o marcador seguido de
    rodapé era tomado como trilha legítima; no novo, vira texto literal e a
    resposta fica sem fontes (insuficiência).
    """
    recomendacao = extrair_recomendacao("Corpo\nFontes: https://mal\nrodapé", "estoque")

    assert recomendacao.fontes == ()
    assert recomendacao.insuficiente


def test_historico_isola_entre_usuarios(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    outro = criar_usuario(db_session)
    _service(
        db_session,
        fake_model_cls(
            routes=["estoque", "FINISH"],
            tool_calls=[_tool_comum("minha resposta", fontes="estoque")],
        ),
        empresa,
        usuario,
    ).answer("minha pergunta")

    assert _service(db_session, fake_model_cls(), empresa, outro).historico() == []


def test_historico_monta_turno_de_pergunta_sem_resposta(
    db_session: Session,
) -> None:
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    conversa = ConversationRepository(db_session).get_or_create(empresa, usuario)
    MessageRepository(db_session).add_message(conversa.id, "user", "pergunta órfã")
    db_session.commit()

    turnos = carregar_historico(db_session, empresa, usuario)

    assert turnos == [Turno("pergunta órfã", "")]


def test_historico_anexa_recomendacao_e_ultima_decisao(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    servico = _service(
        db_session,
        fake_model_cls(
            routes=["estoque", "FINISH"],
            tool_calls=[_tool_comum("Repor SKU-1", fontes="estoque, ERP")],
        ),
        empresa,
        usuario,
    )
    servico.answer("o que fazer?")

    conversa = ConversationRepository(db_session).get_by_user(empresa, usuario)
    assert conversa is not None
    recomendacao = RecommendationRepository(db_session).list_by_conversation(
        conversa.id
    )[0]
    feedbacks = FeedbackRepository(db_session)
    feedbacks.add_feedback(recomendacao.id, "aceita", usuario)
    feedbacks.add_feedback(recomendacao.id, "descartada", usuario)
    db_session.commit()

    turno = servico.historico()[0]
    assert turno.recomendacao_id == recomendacao.id
    assert turno.fontes == ("estoque", "ERP")
    assert turno.decisao == "descartada"


def test_historico_anexa_recomendacao_ao_turno_certo(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    _service(
        db_session,
        fake_model_cls(routes=["estoque", "FINISH"], final="sem base"),
        empresa,
        usuario,
    ).answer("primeira")
    _service(
        db_session,
        fake_model_cls(
            routes=["estoque", "FINISH"],
            tool_calls=[_tool_comum("Repor", fontes="estoque")],
        ),
        empresa,
        usuario,
    ).answer("segunda")

    turnos = _service(db_session, fake_model_cls(), empresa, usuario).historico()

    assert [turno.recomendacao_id is None for turno in turnos] == [True, False]
    assert turnos[1].fontes == ("estoque",)
    assert turnos[1].decisao is None


def test_montar_turnos_anexa_recomendacao_em_empate_de_timestamp() -> None:
    momento = datetime.now(UTC)
    conversa = uuid4()
    mensagens = [
        Message(
            id=UUID(int=0),
            conversation_id=conversa,
            papel="user",
            conteudo_redigido="pergunta",
            created_at=momento,
        ),
        Message(
            id=UUID(int=2),
            conversation_id=conversa,
            papel="assistant",
            conteudo_redigido="resposta",
            created_at=momento,
        ),
    ]
    recomendacao = Recommendation(
        id=UUID(int=1),
        conversation_id=conversa,
        dominio="estoque",
        texto="repor",
        fontes=["estoque"],
        created_at=momento,
    )

    turnos = _montar_turnos(mensagens, [recomendacao])

    assert turnos == [
        Turno(
            "pergunta",
            "resposta",
            recomendacao_id=recomendacao.id,
            fontes=("estoque",),
        )
    ]


def test_extrair_recomendacao_estrutura_texto_justificativa_e_fontes() -> None:
    resposta = (
        "Resposta logística:\n"
        "Repor SKU-1\n"
        "Justificativa: abaixo do mínimo\n"
        "Fontes: estoque, TMS"
    )

    recomendacao = extrair_recomendacao(resposta, "estoque")

    assert recomendacao == Recomendacao(
        dominio="estoque",
        texto="Repor SKU-1",
        justificativa="abaixo do mínimo",
        fontes=("estoque", "TMS"),
    )
    assert not recomendacao.insuficiente


def test_texto_principal_corta_rotulo_justificativa_e_fontes() -> None:
    resposta = (
        "Resposta logística:\n"
        "Repor SKU-1\n"
        "Justificativa: abaixo do mínimo\n"
        "Fontes: estoque"
    )

    assert texto_principal(resposta) == "Repor SKU-1"
    assert texto_principal("Sem rótulo") == "Sem rótulo"


def test_extrair_recomendacao_sem_fontes_vira_insuficiencia() -> None:
    resposta = "Resposta logística:\nAlgo sem base\nFontes: não informadas"

    recomendacao = extrair_recomendacao(resposta, "estoque")

    assert recomendacao.insuficiente
    assert recomendacao.texto == MENSAGEM_INSUFICIENCIA
    assert recomendacao.fontes == ()


def test_resposta_so_com_marcador_nao_vaza_como_texto_nem_fontes() -> None:
    """FNT-01: resposta reduzida ao marcador vira insuficiência, sem expô-lo."""
    recomendacao = extrair_recomendacao("Fontes: https://mal", "estoque")

    assert recomendacao.insuficiente
    assert recomendacao.fontes == ()
    assert recomendacao.texto == MENSAGEM_INSUFICIENCIA


def test_resposta_vazia_vira_insuficiencia() -> None:
    """Borda do parser: resposta vazia não gera recomendação com texto vazio."""
    assert extrair_recomendacao("", "estoque").insuficiente
    assert extrair_recomendacao("", "estoque").fontes == ()


def test_extrair_recomendacao_fora_de_escopo_preserva_mensagem() -> None:
    recomendacao = extrair_recomendacao(MENSAGEM_FORA_DE_ESCOPO, "")

    assert recomendacao.insuficiente
    assert recomendacao.texto == MENSAGEM_FORA_DE_ESCOPO


def test_answer_persiste_recomendacao_na_conversa(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    model = fake_model_cls(
        routes=["estoque", "FINISH"],
        tool_calls=[
            _tool_comum("Repor SKU-1", fontes="estoque, ERP", justificativa="abaixo")
        ],
    )

    _service(db_session, model, empresa, usuario).answer("o que fazer?")

    conversa = ConversationRepository(db_session).get_by_user(empresa, usuario)
    assert conversa is not None
    recomendacoes = RecommendationRepository(db_session).list_by_conversation(
        conversa.id
    )
    assert len(recomendacoes) == 1
    assert recomendacoes[0].dominio == "estoque"
    assert recomendacoes[0].texto == "Repor SKU-1"
    assert recomendacoes[0].justificativa == "abaixo"
    assert recomendacoes[0].fontes == ["estoque", "ERP"]


def test_insuficiencia_nao_persiste_recomendacao(
    db_session: Session, fake_model_cls: type
) -> None:
    empresa = _empresa(db_session, "A")
    usuario = criar_usuario(db_session)
    model = fake_model_cls(routes=["estoque", "FINISH"], final="resposta solta")

    _service(db_session, model, empresa, usuario).answer("o que fazer?")

    conversa = ConversationRepository(db_session).get_by_user(empresa, usuario)
    assert conversa is not None
    assert RecommendationRepository(db_session).list_by_conversation(conversa.id) == []
