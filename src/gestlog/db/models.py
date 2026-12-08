"""Modelos ORM do gestlog.

Todas as tabelas de dados carregam ``empresa_id`` para garantir o isolamento
entre empresas-clientes. O modelo ``User`` estende a base do FastAPI Users.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi_users_db_sqlalchemy import SQLAlchemyBaseUserTableUUID
from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from gestlog.db.base import Base


def _agora() -> datetime:
    return datetime.now(UTC)


class Empresa(Base):
    """Empresa-cliente (empresa) do SaaS.

    ``retention_days`` inválido (``<= 0``) faria a rotina de retenção purgar
    tudo (fail-open); a constraint recusa o valor já no banco (PII-04) —
    ``NULL`` cai para o padrão do sistema, que é sempre positivo.
    """

    __tablename__ = "empresa"
    __table_args__ = (
        CheckConstraint(
            "retention_days IS NULL OR retention_days >= 1",
            name="ck_empresa_retention_positiva",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    nome: Mapped[str] = mapped_column(String(120))
    retention_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    token_quota_mensal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )

    members: Mapped[list[Membership]] = relationship(
        back_populates="empresa", cascade="all, delete-orphan"
    )


class User(SQLAlchemyBaseUserTableUUID, Base):
    """Usuário autenticável (base do FastAPI Users).

    Além do unique bruto da coluna (herdado do mixin, sensível a caixa), o
    índice único funcional em ``lower(email)`` (IDT-02) garante a unicidade
    canônica da identidade nos dois dialetos — autogenerate ignora índices
    de expressão, então a migração correspondente é escrita à mão.
    """

    __tablename__ = "user"

    @declared_attr.directive
    def __table_args__(cls) -> tuple[Index, ...]:
        """Índice único funcional em ``lower(email)`` (IDT-02)."""
        return (Index("uq_user_email_ci", func.lower(cls.email), unique=True),)


class Membership(Base):
    """Vínculo de um usuário a um empresa, com papel."""

    __tablename__ = "membership"
    __table_args__ = (UniqueConstraint("user_id", "empresa_id", name="uq_membership"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("user.id"))
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    papel: Mapped[str] = mapped_column(String(20), default="operador")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )

    empresa: Mapped[Empresa] = relationship(back_populates="members")


class ImportJob(Base):
    """Execução de importação de um conjunto de dados."""

    __tablename__ = "import_job"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    tipo: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="processando")
    aceitas: Mapped[int] = mapped_column(Integer, default=0)
    rejeitadas: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )

    errors: Mapped[list[ImportJobError]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class ImportJobError(Base):
    """Erro de validação em uma linha importada."""

    __tablename__ = "import_error"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    import_job_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("import_job.id"))
    linha: Mapped[int] = mapped_column(Integer)
    motivo: Mapped[str] = mapped_column(String(255))

    job: Mapped[ImportJob] = relationship(back_populates="errors")


class StockItem(Base):
    """Item de estoque de um empresa."""

    __tablename__ = "stock_item"
    __table_args__ = (
        UniqueConstraint("empresa_id", "sku", name="uq_stock_empresa_sku"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    sku: Mapped[str] = mapped_column(String(40))
    nome: Mapped[str] = mapped_column(String(120))
    quantidade: Mapped[int] = mapped_column(Integer, default=0)
    minimo: Mapped[int] = mapped_column(Integer, default=0)
    local: Mapped[str] = mapped_column(String(40), default="")
    categoria: Mapped[str] = mapped_column(String(60), default="", server_default="")


class Supplier(Base):
    """Fornecedor de um empresa."""

    __tablename__ = "supplier"
    __table_args__ = (
        UniqueConstraint("empresa_id", "fornecedor_id", name="uq_supplier_empresa"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    fornecedor_id: Mapped[str] = mapped_column(String(40))
    nome: Mapped[str] = mapped_column(String(120))
    categoria: Mapped[str] = mapped_column(String(60), default="")
    prazo_dias: Mapped[int] = mapped_column(Integer, default=0)
    avaliacao: Mapped[float] = mapped_column(Float, default=0.0)
    ativo: Mapped[bool] = mapped_column(default=True)


class TransportRecord(Base):
    """Registro de transporte/frete/rastreio de um empresa."""

    __tablename__ = "transport_record"
    __table_args__ = (
        UniqueConstraint("empresa_id", "codigo_rastreio", name="uq_transport_empresa"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    codigo_rastreio: Mapped[str] = mapped_column(String(40))
    origem: Mapped[str] = mapped_column(String(80), default="")
    destino: Mapped[str] = mapped_column(String(80), default="")
    peso_kg: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(120), default="")
    previsao_entrega: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    data_entrega: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class CatalogoHistorico(Base):
    """Snapshot versionado de um registro de catálogo por importação.

    Cada importação aceita grava um snapshot por registro; o relatório lê o
    último snapshot de cada ``chave`` dentro do período. O histórico é
    *append-only* e ``import_job_id`` é nulo nas linhas do backfill.
    """

    __tablename__ = "catalogo_historico"
    __table_args__ = (
        Index(
            "ix_catalogo_historico_empresa_dominio_em",
            "empresa_id",
            "dominio",
            "importado_em",
        ),
        Index(
            "ix_catalogo_historico_empresa_dominio_chave",
            "empresa_id",
            "dominio",
            "chave",
            "importado_em",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    dominio: Mapped[str] = mapped_column(String(20))
    chave: Mapped[str] = mapped_column(String(80))
    import_job_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("import_job.id"), nullable=True
    )
    importado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )
    nome: Mapped[str | None] = mapped_column(String(120), nullable=True)
    categoria: Mapped[str | None] = mapped_column(String(60), nullable=True)
    local: Mapped[str | None] = mapped_column(String(40), nullable=True)
    quantidade: Mapped[int | None] = mapped_column(Integer, nullable=True)
    minimo: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prazo_dias: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avaliacao: Mapped[float | None] = mapped_column(Float, nullable=True)
    ativo: Mapped[bool | None] = mapped_column(nullable=True)
    origem: Mapped[str | None] = mapped_column(String(80), nullable=True)
    destino: Mapped[str | None] = mapped_column(String(80), nullable=True)
    peso_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str | None] = mapped_column(String(120), nullable=True)
    previsao_entrega: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    data_entrega: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Conversation(Base):
    """Conversa de um usuário dentro de um empresa.

    O par ``(empresa_id, user_id)`` é único (I-9): cada usuário tem exatamente
    uma conversa ativa por empresa. A constraint impede que corridas do
    ``get_or_create`` criem linhas duplicadas e fragmentem o histórico do
    usuário entre conversas concorrentes.
    """

    __tablename__ = "conversation"
    __table_args__ = (
        UniqueConstraint("empresa_id", "user_id", name="uq_conversation_empresa_user"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    user_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("user.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )


class Message(Base):
    """Mensagem de uma conversa (conteúdo já redigido)."""

    __tablename__ = "message"
    __table_args__ = (
        Index("ix_message_conversa_criado", "conversation_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("conversation.id"))
    papel: Mapped[str] = mapped_column(String(20))
    conteudo_redigido: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )


class Recommendation(Base):
    """Recomendação gerada pelo copiloto, com justificativa e fontes."""

    __tablename__ = "recommendation"
    __table_args__ = (
        Index("ix_recommendation_conversa_criado", "conversation_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("conversation.id"))
    dominio: Mapped[str] = mapped_column(String(30))
    texto: Mapped[str] = mapped_column(Text)
    justificativa: Mapped[str] = mapped_column(String(2000), default="")
    fontes: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )


class Feedback(Base):
    """Aceite ou descarte de uma recomendação pelo operador."""

    __tablename__ = "feedback"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    recommendation_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("recommendation.id")
    )
    decisao: Mapped[str] = mapped_column(String(20))
    user_id: Mapped[UUID] = mapped_column(GUID, ForeignKey("user.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )


class UsageRecord(Base):
    """Consumo de LLM atribuído a um empresa."""

    __tablename__ = "usage_record"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    modelo: Mapped[str] = mapped_column(String(80))
    tokens: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )


class AuditLog(Base):
    """Evento de auditoria por empresa."""

    __tablename__ = "audit_log"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    user_id: Mapped[UUID | None] = mapped_column(
        GUID, ForeignKey("user.id"), nullable=True
    )
    evento: Mapped[str] = mapped_column(String(60))
    detalhe: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )


class Convite(Base):
    """Convite pendente para vincular um usuário a uma empresa (AD-015).

    O token em claro nunca é persistido: guarda-se só o SHA-256, de modo que
    um vazamento do banco não permita aceitar convites. Quem aceita define a
    própria senha; o admin não a conhece.
    """

    __tablename__ = "convite"
    __table_args__ = (Index("ix_convite_empresa", "empresa_id"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    email: Mapped[str] = mapped_column(String(254))
    papel: Mapped[str] = mapped_column(String(20))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado_em: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )


class ItemCorrecao(Base):
    """Item de correção cadastral aguardando decisão humana."""

    __tablename__ = "item_correcao"
    __table_args__ = (
        Index("ix_item_correcao_empresa_status", "empresa_id", "status"),
        Index("ix_item_correcao_alvo", "empresa_id", "tipo", "alvo_chave", "campo"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    empresa_id: Mapped[UUID] = mapped_column(Uuid, ForeignKey("empresa.id"))
    tipo: Mapped[str] = mapped_column(String(20))
    alvo_chave: Mapped[str] = mapped_column(String(40))
    campo: Mapped[str] = mapped_column(String(40))
    valor_no_pedido: Mapped[str] = mapped_column(String(255))
    valor_sugerido: Mapped[str | None] = mapped_column(String(255), nullable=True)
    justificativa: Mapped[str] = mapped_column(String(2000))
    fonte: Mapped[str] = mapped_column(String(255))
    origem: Mapped[str] = mapped_column(
        String(12), default="completude", server_default="completude"
    )
    ferramenta: Mapped[str | None] = mapped_column(String(60), nullable=True)
    parametros: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pendente")
    motivo_rejeicao: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    decidido_por: Mapped[UUID | None] = mapped_column(
        GUID, ForeignKey("user.id"), nullable=True
    )
    papel_aprovador: Mapped[str | None] = mapped_column(String(20), nullable=True)
    decidido_em: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    aplicado_em: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    motivo_falha: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_agora
    )
