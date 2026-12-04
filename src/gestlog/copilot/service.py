"""Serviço de copiloto: roda o grafo com o contexto do tenant.

O serviço prende a sessão e a empresa em cada tool (via as fábricas de
``tools/``) e delega a resposta ao grafo multiagente. Nesta task o serviço também
estrutura a resposta como recomendação (texto, justificativa e fontes), detecta
dado insuficiente sem alucinar e persiste o turno e a ``Recommendation`` por
usuário e empresa. Antes de enviar a pergunta ao LLM, redige a PII (T24), grava a
versão redigida no histórico e registra os eventos de auditoria do turno. Cada
chamada tem o uso medido e é bloqueada quando a quota mensal da empresa estoura.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from uuid import UUID

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.tools import BaseTool
from sqlalchemy.orm import Session

from gestlog.audit import EVENTO_PERGUNTA, EVENTO_RECOMENDACAO, registrar_evento
from gestlog.config import Settings, get_settings
from gestlog.copilot.metering import (
    QuotaExcedida,
    check_quota,
    check_teto_global,
    record_usage,
    travar_empresa,
)
from gestlog.db.models import Message, Recommendation
from gestlog.graph import build_graph, run_query
from gestlog.privacy import redact
from gestlog.repositories.catalog import (
    StockRepository,
    SupplierRepository,
    TransportRepository,
)
from gestlog.repositories.conversations import (
    ConversationRepository,
    FeedbackRepository,
    MessageRepository,
    RecommendationRepository,
)
from gestlog.tools.common import (
    FONTES_VAZIAS,
    ROTULO_FONTES,
    ROTULO_JUSTIFICATIVA,
    ROTULO_RESPOSTA,
)
from gestlog.tools.inventory import build_inventory_tools
from gestlog.tools.suppliers import build_supplier_tools
from gestlog.tools.transport import build_transport_tools

logger = logging.getLogger(__name__)

MENSAGEM_FORA_DE_ESCOPO = (
    "Não encontrei dados sobre essa solicitação na sua operação. "
    "Pergunte sobre estoque, fornecedores ou transporte."
)

MENSAGEM_INSUFICIENCIA = (
    "Não há dados suficientes na sua operação para recomendar com segurança. "
    "Importe ou complete os dados de estoque, fornecedores e transporte."
)

MENSAGEM_QUOTA_EXCEDIDA = (
    "A quota mensal de uso do copiloto foi atingida. "
    "Fale com o administrador para ampliar o limite."
)

MENSAGEM_ERRO_COPILOTO = (
    "Não foi possível concluir a resposta agora. Tente novamente em instantes."
)

_SEPARADORES_FONTES = (";", ",")


@dataclass(frozen=True)
class Turno:
    """Par pergunta/resposta do histórico, com a recomendação associada.

    ``recomendacao_id``, ``fontes`` e ``decisao`` ficam vazios em turnos sem
    recomendação (insuficiência/fora de escopo), preservando a tela da T19.
    """

    pergunta: str
    resposta: str
    recomendacao_id: UUID | None = None
    fontes: tuple[str, ...] = ()
    decisao: str | None = None


@dataclass(frozen=True)
class Recomendacao:
    """Recomendação estruturada, com justificativa e fontes do dado usado."""

    dominio: str
    texto: str
    justificativa: str = ""
    fontes: tuple[str, ...] = ()
    insuficiente: bool = False


def _separar_fontes(referencia: str) -> tuple[str, ...]:
    """Converte a string de fontes da tool comum em lista, sem o sentinela vazio."""
    texto = referencia.strip()
    if not texto or texto == FONTES_VAZIAS:
        return ()
    for separador in _SEPARADORES_FONTES:
        texto = texto.replace(separador, "|")
    return tuple(parte.strip() for parte in texto.split("|") if parte.strip())


def _quebrar_resposta(resposta: str) -> tuple[str, str, tuple[str, ...]]:
    """Separa texto, justificativa e fontes de uma resposta composta pela tool.

    Só a ÚLTIMA linha pode carregar o rótulo de fontes (I-6/FNT-01): um
    ``Fontes:`` injetado no meio do corpo (dado importado) permanece texto
    literal — nunca é interpretado como trilha.
    """
    corpo = resposta
    prefixo = f"{ROTULO_RESPOSTA}:"
    if corpo.startswith(prefixo):
        corpo = corpo[len(prefixo) :].lstrip("\n")
    linhas = corpo.rstrip("\n").split("\n")
    referencia = ""
    if linhas and linhas[-1].startswith(f"{ROTULO_FONTES}:"):
        referencia = linhas.pop()[len(f"{ROTULO_FONTES}:") :]
    corpo = "\n".join(linhas)
    marcador_justificativa = f"\n{ROTULO_JUSTIFICATIVA}:"
    justificativa = ""
    if marcador_justificativa in corpo:
        corpo, justificativa = corpo.rsplit(marcador_justificativa, 1)
    return corpo.strip(), justificativa.strip(), _separar_fontes(referencia)


def texto_principal(resposta: str) -> str:
    """Devolve só o corpo da resposta, sem rótulo, justificativa e fontes.

    O chat exibe apenas o texto principal; justificativa e fontes seguem
    gravados na ``Recommendation`` para relatórios futuros. Também é aplicado ao
    reidratar o histórico, limpando turnos gravados no formato antigo.
    """
    corpo, _, _ = _quebrar_resposta(resposta)
    return corpo or resposta


def extrair_recomendacao(resposta: str, dominio: str) -> Recomendacao:
    """Estrutura a resposta em recomendação; sem base virá insuficiência."""
    if resposta == MENSAGEM_FORA_DE_ESCOPO:
        return Recomendacao(dominio=dominio, texto=resposta, insuficiente=True)
    texto, justificativa, fontes = _quebrar_resposta(resposta)
    if not texto or not fontes:
        return Recomendacao(
            dominio=dominio, texto=MENSAGEM_INSUFICIENCIA, insuficiente=True
        )
    return Recomendacao(
        dominio=dominio, texto=texto, justificativa=justificativa, fontes=fontes
    )


def validar_fontes(
    fontes: tuple[str, ...], tools_consultadas: tuple[str, ...]
) -> tuple[str, ...]:
    """Fontes persistidas só existem se o turno consultou tools (decisão 6).

    Sem ferramenta consultada não há trilha legítima de dado: fontes presentes
    só podem ser alucinação ou injeção (FNT-02) e são descartadas com log de
    divergência. O turno nunca é recusado por isso.
    """
    if not tools_consultadas:
        if fontes:
            logger.warning("Fontes sem tool consultada; descartadas por divergência.")
        return ()
    return fontes


def texto_resposta(messages: Sequence[BaseMessage]) -> str:
    """Devolve a última resposta do especialista ou o aviso de fora de escopo."""
    for mensagem in reversed(messages):
        if isinstance(mensagem, AIMessage) and mensagem.content:
            return str(mensagem.content)
    return MENSAGEM_FORA_DE_ESCOPO


_texto_resposta = texto_resposta


def _montar_turnos(
    mensagens: Sequence[Message],
    recomendacoes: Sequence[Recommendation] = (),
    decisoes: Mapping[UUID, str] | None = None,
) -> list[Turno]:
    """Agrupa mensagens em turnos e anexa a recomendação de cada turno.

    Mensagens e recomendações são intercaladas por ``created_at``; o ``tipo``
    (mensagem antes de recomendação) precede o ``id`` no desempate para que uma
    recomendação criada no mesmo instante da resposta seja anexada ao turno que
    a precede, e não arrastada para o turno anterior por um ``id`` aleatório.
    A recomendação é gravada logo após a resposta, sem depender de acoplamento
    por conteúdo.
    """
    decididas = decisoes or {}
    eventos = sorted(
        [(m.created_at, 0, m.id, m) for m in mensagens]
        + [(r.created_at, 1, r.id, r) for r in recomendacoes]
    )
    turnos: list[Turno] = []
    pergunta: str | None = None
    for _, tipo, _, objeto in eventos:
        if tipo == 0:
            if objeto.papel == "user":
                pergunta = objeto.conteudo_redigido
            elif objeto.papel == "assistant":
                turnos.append(Turno(pergunta or "", objeto.conteudo_redigido))
                pergunta = None
        elif turnos:
            turnos[-1] = replace(
                turnos[-1],
                recomendacao_id=objeto.id,
                fontes=tuple(objeto.fontes or ()),
                decisao=decididas.get(objeto.id),
            )
    if pergunta is not None:
        turnos.append(Turno(pergunta, ""))
    return turnos


def _registrar_auditoria(
    session: Session,
    empresa_id: UUID,
    user_id: UUID,
    categorias_pii: tuple[str, ...],
    dominio: str,
    recomendacao: Recomendacao,
) -> None:
    """Registra os eventos de auditoria do turno, sem o valor sensível."""
    registrar_evento(
        session,
        empresa_id,
        EVENTO_PERGUNTA,
        user_id,
        detalhe={"dominio": dominio, "pii": list(categorias_pii)},
    )
    if not recomendacao.insuficiente:
        registrar_evento(
            session,
            empresa_id,
            EVENTO_RECOMENDACAO,
            user_id,
            detalhe={"dominio": dominio, "fontes": list(recomendacao.fontes)},
        )


def carregar_historico(
    session: Session, empresa_id: UUID, user_id: UUID
) -> list[Turno]:
    """Carrega os turnos da conversa do usuário, restritos à empresa."""
    conversa = ConversationRepository(session).get_by_user(empresa_id, user_id)
    if conversa is None:
        return []
    mensagens = MessageRepository(session).list_by_conversation(conversa.id)
    recomendacoes = RecommendationRepository(session).list_by_conversation(conversa.id)
    decisoes = FeedbackRepository(session).latest_by_conversation(conversa.id)
    return _montar_turnos(mensagens, recomendacoes, decisoes)


def registrar_turno(
    session: Session,
    empresa_id: UUID,
    user_id: UUID,
    pergunta: str,
    resposta: str,
    recomendacao: Recomendacao | None = None,
) -> UUID | None:
    """Grava pergunta, resposta e (se houver base) a recomendação na conversa.

    Devolve o id da recomendação gravada (``None`` em turno sem recomendação),
    para o caller referenciar exatamente o turno criado sem reler o histórico.
    """
    conversa = ConversationRepository(session).get_or_create(empresa_id, user_id)
    mensagens = MessageRepository(session)
    mensagens.add_message(conversa.id, "user", pergunta)
    mensagens.add_message(conversa.id, "assistant", resposta)
    recomendacao_id: UUID | None = None
    if recomendacao is not None and not recomendacao.insuficiente:
        gravada = RecommendationRepository(session).add_recommendation(
            conversa.id,
            recomendacao.dominio,
            recomendacao.texto,
            recomendacao.justificativa,
            list(recomendacao.fontes),
        )
        recomendacao_id = gravada.id
    session.commit()
    return recomendacao_id


@dataclass(frozen=True)
class CopilotService:
    """Responde perguntas logísticas com os dados do tenant (read-only)."""

    session: Session
    empresa_id: UUID
    user_id: UUID
    model: BaseChatModel
    settings: Settings | None = None

    def tools_por_dominio(self) -> dict[str, Sequence[BaseTool]]:
        """Constrói as tools de cada domínio amarradas ao tenant da sessão."""
        return {
            "estoque": build_inventory_tools(
                StockRepository(self.session), self.empresa_id
            ),
            "fornecedores": build_supplier_tools(
                SupplierRepository(self.session), self.empresa_id
            ),
            "transporte": build_transport_tools(
                TransportRepository(self.session), self.empresa_id
            ),
        }

    def historico(self) -> list[Turno]:
        """Devolve os turnos já gravados da conversa do usuário no tenant."""
        return carregar_historico(self.session, self.empresa_id, self.user_id)

    def _checar_quota(self, resolvido: Settings) -> None:
        """Serializa o turno e valida a quota da empresa e o teto global (I-8).

        O lock da linha da empresa vive até o commit do turno, que já inclui o
        ``record_usage``: check e record ficam na mesma transação serializada.
        """
        empresa = travar_empresa(self.session, self.empresa_id)
        check_quota(self.session, empresa, resolvido)
        check_teto_global(self.session, resolvido, datetime.now(UTC))

    def _rodar_grafo(self, pergunta_redigida: str, resolvido: Settings) -> dict:
        """Roda o grafo com as tools do tenant e devolve o estado final."""
        grafo = build_graph(
            model=self.model,
            settings=resolvido,
            specialist_tools=self.tools_por_dominio(),
        )
        return run_query(
            grafo, pergunta_redigida, recursion_limit=resolvido.recursion_limit
        )

    def answer(self, pergunta: str) -> str:
        """Roda o grafo e responde com o texto do turno; para callers simples."""
        return self.answer_com_recomendacao(pergunta)[0]

    def answer_com_recomendacao(self, pergunta: str) -> tuple[str, UUID | None]:
        """Roda o grafo, estrutura a recomendação, persiste o turno e responde.

        A pergunta é redigida antes de ir ao LLM e a versão redigida é a que fica
        no histórico; o texto original não é enviado ao provedor nem persistido.
        A empresa é travada antes da chamada: ao estourar a quota dela (ou o teto
        global), devolve uma mensagem clara sem chamar o modelo. Devolve
        ``(resposta, recomendacao_id)``, onde o id é ``None`` em turno sem
        recomendação (fora de escopo, quota estourada) — nunca inferido de
        turnos anteriores.
        """
        resolvido = self.settings or get_settings()
        try:
            self._checar_quota(resolvido)
        except QuotaExcedida:
            return MENSAGEM_QUOTA_EXCEDIDA, None
        redacao = redact(pergunta)
        estado = self._rodar_grafo(redacao.texto, resolvido)
        bruto = texto_resposta(estado["messages"])
        dominio = str(estado.get("dominio", ""))
        recomendacao = extrair_recomendacao(bruto, dominio)
        fontes = validar_fontes(
            recomendacao.fontes, tuple(estado.get("tools_consultadas") or ())
        )
        if fontes != recomendacao.fontes:
            recomendacao = Recomendacao(
                dominio=dominio, texto=MENSAGEM_INSUFICIENCIA, insuficiente=True
            )
        resposta = recomendacao.texto
        _registrar_auditoria(
            self.session,
            self.empresa_id,
            self.user_id,
            redacao.categorias,
            dominio,
            recomendacao,
        )
        record_usage(
            self.session,
            self.empresa_id,
            resolvido.llm_model,
            int(estado.get("tokens_usados", 0)),
        )
        registrar_id = registrar_turno(
            self.session,
            self.empresa_id,
            self.user_id,
            redacao.texto,
            resposta,
            recomendacao,
        )
        return resposta, registrar_id
