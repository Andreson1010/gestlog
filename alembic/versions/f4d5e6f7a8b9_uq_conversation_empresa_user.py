"""constraint única de conversa por empresa e usuário

Revision ID: f4d5e6f7a8b9
Revises: f3c4d5e6f7a8
Create Date: 2026-12-01 00:00:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.engine import Connection

revision: str = "f4d5e6f7a8b9"
down_revision: str | Sequence[str] | None = "f3c4d5e6f7a8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CONSTRAINT = "uq_conversation_empresa_user"


def _conversas_duplicadas(conexao: Connection) -> list[str]:
    """Ids (em hex) das conversas de pares (empresa_id, user_id) duplicados.

    O id é normalizado para hex sem traços: é como o SQLite o armazena (o
    operador pode colar o valor direto na consulta) e o Postgres aceita o
    mesmo formato como entrada de ``uuid``. A resolução manual é o
    procedimento do ADR da task T5: manter a conversa mais recente de cada
    par e arquivar/excluir as demais.
    """
    stmt = sa.text(
        "SELECT c.id FROM conversation c WHERE EXISTS ("
        "  SELECT 1 FROM conversation d"
        "  WHERE d.empresa_id = c.empresa_id AND d.user_id = c.user_id"
        "  GROUP BY d.empresa_id, d.user_id HAVING count(*) > 1)"
    )
    return [str(linha[0]).replace("-", "") for linha in conexao.execute(stmt)]


def upgrade() -> None:
    """Exige conversa única por (empresa, usuário); aborta listando duplicatas.

    ``batch_alter_table`` recria a tabela no SQLite (que não aceita
    ``ADD CONSTRAINT``) e segue o caminho nativo no Postgres. Pares duplicados
    legados falham a migração antes da constraint (fail-closed).
    """
    duplicadas = _conversas_duplicadas(op.get_bind())
    if duplicadas:
        raise RuntimeError(
            "conversation tem pares (empresa_id, user_id) duplicados; resolva "
            "manualmente antes de migrar (procedimento no ADR da task T5): "
            + ", ".join(duplicadas)
        )
    with op.batch_alter_table("conversation") as batch:
        batch.create_unique_constraint(_CONSTRAINT, ["empresa_id", "user_id"])


def downgrade() -> None:
    """Remove a constraint única de conversa."""
    with op.batch_alter_table("conversation") as batch:
        batch.drop_constraint(_CONSTRAINT, type_="unique")
