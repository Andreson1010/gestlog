"""Contrato de estado compartilhado pelo grafo multiagente."""

from __future__ import annotations

import operator
from typing import Annotated, Literal, NotRequired, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

SpecialistName = Literal["transporte", "fornecedores", "estoque"]
Route = Literal["transporte", "fornecedores", "estoque", "FINISH"]


class AgentState(TypedDict):
    """Estado que trafega entre supervisor e especialistas.

    ``messages`` acumula o histórico (reducer ``add_messages``) e ``next`` é a
    decisão mais recente do supervisor, consumida pelas arestas condicionais.
    ``dominio`` registra qual especialista encerrou a resposta com a ferramenta
    comum, permitindo ao copiloto estruturar a recomendação (T21).
    ``tokens_usados`` soma (reducer ``operator.add``) os tokens reportados por
    cada nó do grafo — roteamentos do supervisor e respostas dos especialistas,
    base da medição de uso da T27/T28.
    ``especialistas_visitados`` acumula (reducer ``operator.add``) os domínios já
    executados, para o supervisor não reencaminhar em ciclo ao mesmo especialista.
    ``tools_consultadas`` acumula (reducer ``operator.add``) o nome de cada
    ferramenta efetivamente invocada — intermediária ou terminal —, base da
    validação de fontes do copiloto (FNT-02): fontes só são persistidas se o
    turno consultou dados reais.
    """

    messages: Annotated[list[BaseMessage], add_messages]
    next: NotRequired[Route]
    dominio: NotRequired[str]
    tokens_usados: NotRequired[Annotated[int, operator.add]]
    especialistas_visitados: NotRequired[Annotated[list[SpecialistName], operator.add]]
    tools_consultadas: NotRequired[Annotated[list[str], operator.add]]
