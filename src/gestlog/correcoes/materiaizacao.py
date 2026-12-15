"""Registro declarativo de materialização das tools de ação (decisão 2).

Fonte única da semântica por ferramenta: classe de efeito, alvo com sua chave
natural e o roteiro de execução. Dados declarativos — sem dependências.
Nenhuma declaração inclui efeito externo (fronteira F2c).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ClasseEfeito = Literal["mutacao", "evento_operacional", "so_trilha"]


class FerramentaDesconhecida(KeyError):
    """Ferramenta fora do catálogo de ação; a captura recusa sem vazar nada."""

    def __init__(self, ferramenta: str) -> None:
        super().__init__(f"Ferramenta fora do catálogo de ação: {ferramenta}")
        self.ferramenta = ferramenta


@dataclass(frozen=True)
class DeclaracaoTool:
    """Semântica de materialização declarada para uma tool de ação (F2B-03).

    ``alvo``/``chave_alvo`` nomeiam o registro alvo e sua chave natural
    (``alvo="empresa"`` para evento operacional sem registro alvo);
    ``campos_alvo`` são os campos do modelo que a mutação pode tocar — validação
    de parâmetros e base do snapshot de conflito; ``executor`` é o roteiro de
    aplicação (qual upsert/evento do catálogo).
    """

    ferramenta: str
    dominio: str
    classe: ClasseEfeito
    alvo: str
    chave_alvo: str | None
    campos_alvo: tuple[str, ...]
    executor: str


CATALOGO_ACAO: tuple[DeclaracaoTool, ...] = (
    DeclaracaoTool(
        ferramenta="gerenciar_inventario",
        dominio="estoque",
        classe="mutacao",
        alvo="StockItem",
        chave_alvo="sku",
        campos_alvo=("quantidade", "minimo", "local"),
        executor="StockRepository.upsert",
    ),
    DeclaracaoTool(
        ferramenta="gerenciar_qualidade",
        dominio="estoque",
        classe="mutacao",
        alvo="StockItem",
        chave_alvo="sku",
        campos_alvo=("categoria",),
        executor="StockRepository.upsert",
    ),
    DeclaracaoTool(
        ferramenta="escalar_operacoes",
        dominio="estoque",
        classe="evento_operacional",
        alvo="empresa",
        chave_alvo=None,
        campos_alvo=(),
        executor="evento_operacional",
    ),
    DeclaracaoTool(
        ferramenta="organizar_envio",
        dominio="transporte",
        classe="mutacao",
        alvo="TransportRecord",
        chave_alvo="codigo_rastreio",
        campos_alvo=("origem", "destino", "peso_kg", "status"),
        executor="TransportRepository.upsert",
    ),
    DeclaracaoTool(
        ferramenta="coordenar_operacoes",
        dominio="transporte",
        classe="evento_operacional",
        alvo="empresa",
        chave_alvo=None,
        campos_alvo=(),
        executor="evento_operacional",
    ),
    DeclaracaoTool(
        ferramenta="gerenciar_manuseio_especial",
        dominio="transporte",
        classe="mutacao",
        alvo="TransportRecord",
        chave_alvo="codigo_rastreio",
        campos_alvo=("status",),
        executor="TransportRepository.upsert",
    ),
    DeclaracaoTool(
        ferramenta="processar_devolucoes",
        dominio="transporte",
        classe="mutacao",
        alvo="TransportRecord",
        chave_alvo="codigo_rastreio",
        campos_alvo=("status",),
        executor="TransportRepository.upsert",
    ),
    DeclaracaoTool(
        ferramenta="gerenciar_disrupcoes",
        dominio="transporte",
        classe="evento_operacional",
        alvo="empresa",
        chave_alvo=None,
        campos_alvo=(),
        executor="evento_operacional",
    ),
    DeclaracaoTool(
        ferramenta="regularizar_fornecedor",
        dominio="fornecedores",
        classe="mutacao",
        alvo="Supplier",
        chave_alvo="fornecedor_id",
        campos_alvo=("categoria", "prazo_dias", "avaliacao", "ativo"),
        executor="SupplierRepository.upsert",
    ),
)

_DECLARACOES: dict[str, DeclaracaoTool] = {d.ferramenta: d for d in CATALOGO_ACAO}


def declaracao(ferramenta: str) -> DeclaracaoTool:
    """Devolve a declaração da ferramenta ou recusa com erro de domínio."""
    try:
        return _DECLARACOES[ferramenta]
    except KeyError as erro:
        raise FerramentaDesconhecida(ferramenta) from erro
