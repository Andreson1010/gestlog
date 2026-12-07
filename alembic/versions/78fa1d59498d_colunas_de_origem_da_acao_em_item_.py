"""colunas de origem da acao em item_correcao

Revision ID: 78fa1d59498d
Revises: f4d5e6f7a8b9
Create Date: 2026-12-07 19:45:39.599360

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "78fa1d59498d"
down_revision: str | Sequence[str] | None = "f4d5e6f7a8b9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Adiciona as colunas de origem da ação à fila de correções.

    ``origem`` nasce NOT NULL com default no banco: as linhas existentes da F2
    retroalimentam como ``'completude'``; itens do copiloto gravam
    ``'copiloto'`` com a ferramenta e os parâmetros canônicos da chamada.

    O índice de dedup ``(empresa_id, ferramenta, alvo_chave, status)`` foi
    avaliado e **não** criado: a equivalência do dedup (decisão 5) compara os
    parâmetros canônicos serializados em JSON — comparação que nenhum índice
    B-tree cobre, ficando em nível de aplicação; a busca de pendente
    equivalente é servida por ``ix_item_correcao_empresa_status`` (a
    seletividade dominante é empresa+status pendente) e a fila pendente por
    empresa é pequena, então um índice novo só agregaria custo de escrita em
    cada decisão sem ganho de leitura mensurável.
    """
    op.add_column(
        "item_correcao",
        sa.Column(
            "origem",
            sa.String(length=12),
            nullable=False,
            server_default="completude",
        ),
    )
    op.add_column(
        "item_correcao",
        sa.Column("ferramenta", sa.String(length=60), nullable=True),
    )
    op.add_column(
        "item_correcao",
        sa.Column("parametros", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    """Remove as colunas de origem da ação da fila de correções."""
    op.drop_column("item_correcao", "parametros")
    op.drop_column("item_correcao", "ferramenta")
    op.drop_column("item_correcao", "origem")
