"""Testes de migração das colunas de ação em ``item_correcao`` (F2b T2, F2B-03).

As colunas ``origem``/``ferramenta``/``parametros`` nascem no upgrade, o
``origem`` retroalimenta os itens legados da F2 com ``'completude'`` e o
round-trip é simétrico no downgrade. 1 asserção por coluna em ``upgrade`` **e**
``downgrade`` (L-037). Arquivo separado de ``test_migrations.py`` pelo teto de
800 linhas; a fixture de Alembic é reusada do módulo irmão.
"""

from __future__ import annotations

import json
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect, text
from test_migrations import alembic_config  # noqa: F401 -- fixture compartilhada

_REV_PAI = "f4d5e6f7a8b9"


def _semear_item_legado(engine: Engine) -> None:
    """Grava empresa + item pendente no pai da migração (semeadura bruta)."""
    empresa_id = uuid4().hex
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO empresa (id, nome, retention_days, created_at) "
                "VALUES (:id, 'A', NULL, CURRENT_TIMESTAMP)"
            ),
            {"id": empresa_id},
        )
        conn.execute(
            text(
                "INSERT INTO item_correcao (id, empresa_id, tipo, alvo_chave, campo, "
                "valor_no_pedido, valor_sugerido, justificativa, fonte, status, "
                "created_at) VALUES (:id, :empresa, 'estoque', 'SKU-1', 'nome', 'A', "
                "'B', 'j', 'manual', 'pendente', CURRENT_TIMESTAMP)"
            ),
            {"id": uuid4().hex, "empresa": empresa_id},
        )


def _semear_item_copiloto(engine: Engine) -> None:
    """Grava um item de ação do copiloto com ferramenta e parâmetros."""
    empresa_id = uuid4().hex
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO empresa (id, nome, retention_days, created_at) "
                "VALUES (:id, 'B', NULL, CURRENT_TIMESTAMP)"
            ),
            {"id": empresa_id},
        )
        conn.execute(
            text(
                "INSERT INTO item_correcao (id, empresa_id, tipo, alvo_chave, campo, "
                "valor_no_pedido, justificativa, fonte, status, origem, ferramenta, "
                "parametros, created_at) VALUES (:id, :empresa, 'estoque', 'SKU-2', "
                "'acao', 'C', 'proposta do copiloto', 'copiloto', 'pendente', "
                "'copiloto', 'gerenciar_inventario', :params, CURRENT_TIMESTAMP)"
            ),
            {"id": uuid4().hex, "empresa": empresa_id, "params": '{"sku": "SKU-1"}'},
        )


def _linha_de_origem(
    engine: Engine, origem: str
) -> tuple[str, str | None, str | dict | None]:
    """Lê ``(origem, ferramenta, parametros)`` da linha semeada da origem dada."""
    with engine.connect() as conn:
        linha = conn.execute(
            text(
                "SELECT origem, ferramenta, parametros FROM item_correcao "
                "WHERE origem = :origem"
            ),
            {"origem": origem},
        ).one()
    return str(linha[0]), linha[1], linha[2]


def _colunas(engine: Engine) -> dict[str, bool]:
    """Mapa ``{nome: nullable}`` das colunas de ``item_correcao`` no dialeto."""
    return {
        c["name"]: bool(c["nullable"])
        for c in inspect(engine).get_columns("item_correcao")
    }


def test_migracao_colunas_acao_round_trip(
    alembic_config: tuple[Config, str],  # noqa: F811 -- fixture injetada
) -> None:
    """As três colunas nascem, retroalimentam origem legada e somem no downgrade."""
    cfg, db_url = alembic_config
    command.upgrade(cfg, _REV_PAI)
    engine = create_engine(db_url)
    _semear_item_legado(engine)

    command.upgrade(cfg, "head")

    colunas = _colunas(engine)
    assert "origem" in colunas
    assert "ferramenta" in colunas
    assert "parametros" in colunas
    assert not colunas["origem"]
    origem, ferramenta, parametros = _linha_de_origem(engine, "completude")
    assert origem == "completude"
    assert ferramenta is None
    assert parametros is None
    _semear_item_copiloto(engine)
    origem, ferramenta, parametros = _linha_de_origem(engine, "copiloto")
    assert origem == "copiloto"
    assert ferramenta == "gerenciar_inventario"
    assert (json.loads(parametros) if isinstance(parametros, str) else parametros) == {
        "sku": "SKU-1"
    }

    command.downgrade(cfg, _REV_PAI)

    colunas_depois = _colunas(engine)
    assert "origem" not in colunas_depois
    assert "ferramenta" not in colunas_depois
    assert "parametros" not in colunas_depois
