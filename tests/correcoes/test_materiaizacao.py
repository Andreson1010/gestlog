"""Testes unitários do registro declarativo de materialização (F2B-03)."""

from __future__ import annotations

import pytest

from gestlog.correcoes.materiaizacao import (
    CATALOGO_ACAO,
    ClasseEfeito,
    DeclaracaoTool,
    FerramentaDesconhecida,
    declaracao,
)

NOMES_CANONICOS = (
    "gerenciar_inventario",
    "gerenciar_qualidade",
    "escalar_operacoes",
    "organizar_envio",
    "coordenar_operacoes",
    "gerenciar_manuseio_especial",
    "processar_devolucoes",
    "gerenciar_disrupcoes",
    "regularizar_fornecedor",
)

EXECUTORES_PERMITIDOS = {
    "StockRepository.upsert",
    "TransportRepository.upsert",
    "SupplierRepository.upsert",
    "evento_operacional",
}


def test_catalogo_declara_as_nove_tools_do_ad010() -> None:
    assert len(CATALOGO_ACAO) == 9
    assert {d.ferramenta for d in CATALOGO_ACAO} == set(NOMES_CANONICOS)


def test_catalogo_segue_a_ordem_canonica_do_design() -> None:
    assert tuple(d.ferramenta for d in CATALOGO_ACAO) == NOMES_CANONICOS


def test_catalogo_nao_tem_ferramenta_repetida() -> None:
    nomes = [d.ferramenta for d in CATALOGO_ACAO]
    assert len(nomes) == len(set(nomes))


@pytest.mark.parametrize(
    ("ferramenta", "dominio", "classe"),
    [
        ("gerenciar_inventario", "estoque", "mutacao"),
        ("gerenciar_qualidade", "estoque", "mutacao"),
        ("escalar_operacoes", "estoque", "evento_operacional"),
        ("organizar_envio", "transporte", "mutacao"),
        ("coordenar_operacoes", "transporte", "evento_operacional"),
        ("gerenciar_manuseio_especial", "transporte", "mutacao"),
        ("processar_devolucoes", "transporte", "mutacao"),
        ("gerenciar_disrupcoes", "transporte", "evento_operacional"),
        ("regularizar_fornecedor", "fornecedores", "mutacao"),
    ],
)
def test_declaracao_bate_com_a_tabela_do_design(
    ferramenta: str, dominio: str, classe: ClasseEfeito
) -> None:
    d = declaracao(ferramenta)
    assert d.dominio == dominio
    assert d.classe == classe


@pytest.mark.parametrize(
    ("ferramenta", "alvo", "chave"),
    [
        ("gerenciar_inventario", "StockItem", "sku"),
        ("gerenciar_qualidade", "StockItem", "sku"),
        ("escalar_operacoes", "empresa", None),
        ("organizar_envio", "TransportRecord", "codigo_rastreio"),
        ("coordenar_operacoes", "empresa", None),
        ("gerenciar_manuseio_especial", "TransportRecord", "codigo_rastreio"),
        ("processar_devolucoes", "TransportRecord", "codigo_rastreio"),
        ("gerenciar_disrupcoes", "empresa", None),
        ("regularizar_fornecedor", "Supplier", "fornecedor_id"),
    ],
)
def test_declaracao_traz_a_chave_natural_do_alvo(
    ferramenta: str, alvo: str, chave: str | None
) -> None:
    d = declaracao(ferramenta)
    assert d.alvo == alvo
    assert d.chave_alvo == chave


@pytest.mark.parametrize(
    ("ferramenta", "campos"),
    [
        ("gerenciar_inventario", ("quantidade", "minimo", "local")),
        ("gerenciar_qualidade", ("categoria",)),
        ("escalar_operacoes", ()),
        ("organizar_envio", ("origem", "destino", "peso_kg", "status")),
        ("coordenar_operacoes", ()),
        ("gerenciar_manuseio_especial", ("status",)),
        ("processar_devolucoes", ("status",)),
        ("gerenciar_disrupcoes", ()),
        ("regularizar_fornecedor", ("categoria", "prazo_dias", "avaliacao", "ativo")),
    ],
)
def test_campos_alvo_batem_com_o_design(
    ferramenta: str, campos: tuple[str, ...]
) -> None:
    assert declaracao(ferramenta).campos_alvo == campos


@pytest.mark.parametrize(
    ("ferramenta", "executor"),
    [
        ("gerenciar_inventario", "StockRepository.upsert"),
        ("gerenciar_qualidade", "StockRepository.upsert"),
        ("escalar_operacoes", "evento_operacional"),
        ("organizar_envio", "TransportRepository.upsert"),
        ("coordenar_operacoes", "evento_operacional"),
        ("gerenciar_manuseio_especial", "TransportRepository.upsert"),
        ("processar_devolucoes", "TransportRepository.upsert"),
        ("gerenciar_disrupcoes", "evento_operacional"),
        ("regularizar_fornecedor", "SupplierRepository.upsert"),
    ],
)
def test_executor_eh_upsert_ou_evento_operacional(
    ferramenta: str, executor: str
) -> None:
    assert declaracao(ferramenta).executor == executor


def test_declaracao_congelada() -> None:
    d = declaracao("gerenciar_inventario")
    assert isinstance(d, DeclaracaoTool)
    with pytest.raises((AttributeError, TypeError)):
        d.classe = "so_trilha"  # type: ignore[misc]


def test_declaracao_desconhecida_lanca_erro_de_dominio() -> None:
    with pytest.raises(FerramentaDesconhecida) as exc:
        declaracao("gerenciar_qualquer")
    assert "gerenciar_qualquer" in str(exc.value)
    assert exc.value.ferramenta == "gerenciar_qualquer"


def test_ferramenta_desconhecida_eh_keyerror() -> None:
    with pytest.raises(KeyError):
        declaracao("inexistente")


def test_nenhuma_declaracao_usa_classe_so_trilha() -> None:
    assert {d.classe for d in CATALOGO_ACAO} <= {"mutacao", "evento_operacional"}


def test_fronteira_f2c_nenhuma_declaracao_de_envio_externo() -> None:
    ferramentas = {d.ferramenta for d in CATALOGO_ACAO}
    assert "enviar_resposta_logistica" not in ferramentas
    assert {d.executor for d in CATALOGO_ACAO} <= EXECUTORES_PERMITIDOS
