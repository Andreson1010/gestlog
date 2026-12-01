"""Infraestrutura compartilhada dos agentes especialistas."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool

from gestlog.state import AgentState, SpecialistName
from gestlog.tools.common import NOME_TOOL_RESPOSTA

logger = logging.getLogger(__name__)

_PADRAO_MARCADOR = re.compile(r"(?im)^(\s*)fontes\s*:")


def _sanitizar_marcadores(texto: str) -> str:
    """Neutraliza marcadores de estrutura vindos de dado (não da tool comum).

    Conteúdo de ferramenta intermediária pode embutir texto importado (nome de
    fornecedor, status de transporte) que simule a trilha ``Fontes:`` da
    resposta composta (I-6/FNT-01); a reescrita em ``fontes(dado):`` destrói o
    marcador sem alterar a informação. A tool terminal não passa por aqui —
    ela é a única fonte legítima do rótulo.
    """
    return _PADRAO_MARCADOR.sub(r"\1fontes(dado):", texto)


class SpecialistOutput(TypedDict, total=False):
    """Fragmento que o nó especialista devolve ao estado do grafo."""

    messages: list[BaseMessage]
    dominio: str
    tokens_usados: int
    especialistas_visitados: list[SpecialistName]
    tools_consultadas: list[str]


SpecialistNode = Callable[[AgentState], SpecialistOutput]


def _tamanho_do_payload(mensagem: BaseMessage | None) -> int:
    """Comprimento do payload completo: ``content`` somado às tool calls.

    Com structured output, a geração pode não estar em ``content`` (vazio) e
    sim nas ``tool_calls`` — parseadas no atributo ou cruas em
    ``additional_kwargs`` (function calling). Medir só o ``content``
    subestimaria o roteamento para o piso (I-2).
    """
    if mensagem is None:
        return 0
    conteudo = str(getattr(mensagem, "content", "") or "")
    chamadas = getattr(mensagem, "tool_calls", None) or (
        getattr(mensagem, "additional_kwargs", None) or {}
    ).get("tool_calls")
    return len(conteudo) + (len(str(chamadas)) if chamadas else 0)


def tokens_da_mensagem(mensagem: BaseMessage | None) -> int:
    """Tokens reportados pela mensagem; sem metadata, estimativa conservadora.

    A estimativa usa ``max(1, payload // 4)`` (~4 chars/token) sobre o payload
    completo (``content`` + ``tool_calls``), com piso de 1: a meta é não
    subestimar o uso, então até mensagem vazia conta um token.
    """
    uso = getattr(mensagem, "usage_metadata", None)
    if isinstance(uso, Mapping) and int(uso.get("total_tokens") or 0) > 0:
        return int(uso["total_tokens"])
    return max(1, _tamanho_do_payload(mensagem) // 4)


def _fragmento(
    name: SpecialistName,
    messages: list[BaseMessage],
    tokens: int,
    dominio: str | None = None,
    tools: list[str] | None = None,
) -> SpecialistOutput:
    """Monta o fragmento devolvido ao grafo, registrando domínio e tools."""
    fragmento: SpecialistOutput = {
        "messages": messages,
        "tokens_usados": tokens,
        "especialistas_visitados": [name],
        "tools_consultadas": tools or [],
    }
    if dominio is not None:
        fragmento["dominio"] = dominio
    return fragmento


def _ferramentas_intermediarias(
    chamadas: Sequence[Mapping[str, Any]],
    tools_by_name: Mapping[str, BaseTool],
    consultadas: list[str],
) -> list[ToolMessage]:
    """Executa tool calls não-terminais e devolve as ToolMessages sanitizadas.

    Ferramenta desconhecida devolve mensagem de erro e não conta como consulta
    (FNT-02). O resultado da tool comum não é sanitizado mesmo quando o modelo a
    chama em lote com outras ferramentas: ela é a única fonte legítima do rótulo
    ``Fontes:`` (FNT-01) — sanitizá-lo destruiria a trilha.
    """
    mensagens: list[ToolMessage] = []
    for call in chamadas:
        tool = tools_by_name.get(call["name"])
        if tool is None:
            conteudo = f"Ferramenta desconhecida: {call['name']}"
        else:
            consultadas.append(call["name"])
            conteudo = str(tool.invoke(call["args"]))
            if call["name"] != NOME_TOOL_RESPOSTA:
                conteudo = _sanitizar_marcadores(conteudo)
        mensagens.append(ToolMessage(content=conteudo, tool_call_id=call["id"]))
    return mensagens


def create_specialist_node(
    name: SpecialistName,
    system_prompt: str,
    tools: Sequence[BaseTool],
    model: BaseChatModel,
    max_steps: int,
) -> SpecialistNode:
    """Cria um nó ReAct que executa um loop de tool calling com limite de passos.

    O nó devolve apenas a resposta final ao estado pai, evitando poluir o
    histórico do supervisor com mensagens intermediárias de ferramenta, e
    acumula em ``tokens_usados`` o uso reportado pelas chamadas ao modelo.
    Ferramentas efetivamente invocadas (intermediárias e terminal) somam em
    ``tools_consultadas``, base da validação de fontes do copiloto (FNT-02).
    """
    model_with_tools = model.bind_tools(list(tools))
    tools_by_name = {tool.name: tool for tool in tools}

    def node(state: AgentState) -> SpecialistOutput:
        messages: list[BaseMessage] = [
            SystemMessage(content=system_prompt),
            *state["messages"],
        ]
        tokens = 0
        consultadas: list[str] = []
        for _ in range(max_steps):
            response = model_with_tools.invoke(messages)
            tokens += tokens_da_mensagem(response)
            if not isinstance(response, AIMessage) or not response.tool_calls:
                return _fragmento(name, [response], tokens, tools=consultadas)
            terminal = None
            if len(response.tool_calls) == 1:
                chamada = response.tool_calls[0]
                if (
                    chamada["name"] == NOME_TOOL_RESPOSTA
                    and chamada["name"] in tools_by_name
                ):
                    terminal = chamada
            if terminal is not None:
                result = tools_by_name[terminal["name"]].invoke(terminal["args"])
                return _fragmento(
                    name,
                    [AIMessage(content=str(result))],
                    tokens,
                    name,
                    [*consultadas, terminal["name"]],
                )
            messages.append(response)
            messages.extend(
                _ferramentas_intermediarias(
                    response.tool_calls, tools_by_name, consultadas
                )
            )
        logger.warning(
            "%s atingiu o limite de %d passos de ferramenta", name, max_steps
        )
        return _fragmento(
            name,
            [AIMessage(content=f"[{name}] Limite de ferramentas atingido.")],
            tokens,
            tools=consultadas,
        )

    return node
