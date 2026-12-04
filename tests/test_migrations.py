"""Testes de migração do Alembic."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError


@pytest.fixture
def alembic_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    url_postgres: str | None,
) -> Iterator[tuple[Config, str]]:
    """Config do Alembic sobre um banco limpo do dialeto em uso.

    Sem ``GESTLOG_TEST_DATABASE_URL`` usa um arquivo SQLite temporário. Com a
    variável definida, cria um banco Postgres descartável por teste (exige
    permissão de ``CREATEDB``) e o derruba no teardown.
    """
    if url_postgres is None:
        db_url = f"sqlite+pysqlite:///{tmp_path / 'mig.db'}"
        monkeypatch.setenv("DATABASE_URL", db_url)
        yield _config_alembic(), db_url
        return
    nome = f"gestlog_mig_{uuid4().hex[:12]}"
    db_url = _url_com_banco(url_postgres, nome)
    _executar_admin(url_postgres, f'CREATE DATABASE "{nome}"')
    monkeypatch.setenv("DATABASE_URL", db_url)
    try:
        yield _config_alembic(), db_url
    finally:
        _executar_admin(url_postgres, f'DROP DATABASE IF EXISTS "{nome}" WITH (FORCE)')


def _config_alembic() -> Config:
    """Config do Alembic apontando para o diretório de scripts do repositório."""
    cfg = Config("alembic.ini")
    cfg.set_main_option("script_location", "alembic")
    return cfg


def _url_com_banco(url: str, banco: str) -> str:
    """URL equivalente apontando para outro banco do mesmo servidor."""
    return make_url(url).set(database=banco).render_as_string(hide_password=False)


def _executar_admin(url_postgres: str, comando: str) -> None:
    """Executa DDL administrativo (criar/derrubar banco) fora de transação."""
    engine = create_engine(
        _url_com_banco(url_postgres, "postgres"), isolation_level="AUTOCOMMIT"
    )
    with engine.connect() as conexao:
        conexao.execute(text(comando))
    engine.dispose()


def _dialeto(db_url: str) -> str:
    """Nome do dialeto do banco de teste em uso."""
    return make_url(db_url).get_backend_name()


def test_upgrade_head_cria_tabelas(alembic_config: tuple[Config, str]) -> None:
    cfg, db_url = alembic_config
    command.upgrade(cfg, "head")

    tabelas = set(inspect(create_engine(db_url)).get_table_names())
    assert {"empresa", "user", "stock_item", "audit_log"} <= tabelas
    assert "item_correcao" in tabelas
    assert "alembic_version" in tabelas


def test_item_correcao_tem_indices(alembic_config: tuple[Config, str]) -> None:
    cfg, db_url = alembic_config
    command.upgrade(cfg, "head")

    inspetor = inspect(create_engine(db_url))
    indices = {indice["name"] for indice in inspetor.get_indexes("item_correcao")}
    assert {"ix_item_correcao_empresa_status", "ix_item_correcao_alvo"} <= indices


def test_upgrade_head_cria_colunas_e_historico(
    alembic_config: tuple[Config, str],
) -> None:
    cfg, db_url = alembic_config
    command.upgrade(cfg, "head")

    inspetor = inspect(create_engine(db_url))
    assert "catalogo_historico" in inspetor.get_table_names()
    colunas_estoque = {coluna["name"] for coluna in inspetor.get_columns("stock_item")}
    colunas_transporte = {
        coluna["name"] for coluna in inspetor.get_columns("transport_record")
    }
    assert "categoria" in colunas_estoque
    assert {"previsao_entrega", "data_entrega"} <= colunas_transporte


def test_catalogo_historico_tem_indices(alembic_config: tuple[Config, str]) -> None:
    cfg, db_url = alembic_config
    command.upgrade(cfg, "head")

    inspetor = inspect(create_engine(db_url))
    indices = {indice["name"] for indice in inspetor.get_indexes("catalogo_historico")}
    assert {
        "ix_catalogo_historico_empresa_dominio_em",
        "ix_catalogo_historico_empresa_dominio_chave",
    } <= indices


def test_downgrade_remove_historico_e_colunas(
    alembic_config: tuple[Config, str],
) -> None:
    cfg, db_url = alembic_config
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "9c2f7a41b6d3")

    inspetor = inspect(create_engine(db_url))
    assert "catalogo_historico" not in inspetor.get_table_names()
    assert "categoria" not in {
        col["name"] for col in inspetor.get_columns("stock_item")
    }
    assert "previsao_entrega" not in {
        col["name"] for col in inspetor.get_columns("transport_record")
    }


def _como_utc(valor: str | datetime) -> datetime:
    """Normaliza o ``importado_em`` lido (str no SQLite, datetime no Postgres)."""
    if isinstance(valor, str):
        return datetime.strptime(valor, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=UTC)
    if valor.tzinfo is None:
        return valor.replace(tzinfo=UTC)
    return valor


def test_backfill_historico_dos_catalogos(alembic_config: tuple[Config, str]) -> None:
    cfg, db_url = alembic_config
    command.upgrade(cfg, "9c2f7a41b6d3")
    engine = create_engine(db_url)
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
                "INSERT INTO stock_item "
                "(id, empresa_id, sku, nome, quantidade, minimo, local) "
                "VALUES (:id, :empresa, 'SKU-1', 'Caixa', 5, 1, 'A1')"
            ),
            {"id": uuid4().hex, "empresa": empresa_id},
        )
        conn.execute(
            text(
                "INSERT INTO supplier "
                "(id, empresa_id, fornecedor_id, nome, categoria, prazo_dias, "
                "avaliacao, ativo) "
                "VALUES (:id, :empresa, 'F-1', 'TransLog', 'transporte', 5, 4.5, TRUE)"
            ),
            {"id": uuid4().hex, "empresa": empresa_id},
        )
        conn.execute(
            text(
                "INSERT INTO transport_record "
                "(id, empresa_id, codigo_rastreio, origem, destino, peso_kg, status) "
                "VALUES (:id, :empresa, 'GL-1', 'SP', 'CWB', 10, 'ok')"
            ),
            {"id": uuid4().hex, "empresa": empresa_id},
        )

    antes = datetime.now(UTC)
    command.upgrade(cfg, "head")
    depois = datetime.now(UTC)

    with engine.connect() as conn:
        total = conn.execute(
            text("SELECT COUNT(*) FROM catalogo_historico")
        ).scalar_one()
        dominios = set(
            conn.execute(text("SELECT dominio FROM catalogo_historico")).scalars()
        )
        jobs_nulos = conn.execute(
            text(
                "SELECT COUNT(*) FROM catalogo_historico " "WHERE import_job_id IS NULL"
            )
        ).scalar_one()
        importados_em = (
            conn.execute(text("SELECT importado_em FROM catalogo_historico"))
            .scalars()
            .all()
        )
    assert total == 3
    assert dominios == {"estoque", "fornecedores", "transporte"}
    assert jobs_nulos == 3
    assert len(set(importados_em)) == 1
    gravado = _como_utc(importados_em[0])
    assert antes <= gravado <= depois


_FKS_USER = (
    ("membership", "user_id"),
    ("conversation", "user_id"),
    ("feedback", "user_id"),
    ("audit_log", "user_id"),
    ("item_correcao", "decidido_por"),
)


def _linhas_fk_legadas(
    empresa_id: str, legado: str, conversa_id: str, recomendacao_id: str
) -> list[tuple[str, dict[str, str]]]:
    """SQL e bind de uma linha legada por tabela que referencia ``user.id``."""
    return [
        (
            "INSERT INTO membership (id, user_id, empresa_id, papel, created_at) "
            "VALUES (:id, :user, :empresa, 'admin', CURRENT_TIMESTAMP)",
            {"id": uuid4().hex, "user": legado, "empresa": empresa_id},
        ),
        (
            "INSERT INTO conversation (id, empresa_id, user_id, created_at) "
            "VALUES (:id, :empresa, :user, CURRENT_TIMESTAMP)",
            {"id": conversa_id, "empresa": empresa_id, "user": legado},
        ),
        (
            "INSERT INTO recommendation "
            "(id, conversation_id, dominio, texto, justificativa, fontes, created_at) "
            "VALUES (:id, :conversa, 'transporte', 't', 'j', NULL, CURRENT_TIMESTAMP)",
            {"id": recomendacao_id, "conversa": conversa_id},
        ),
        (
            "INSERT INTO feedback "
            "(id, recommendation_id, decisao, user_id, created_at) "
            "VALUES (:id, :rec, 'aceito', :user, CURRENT_TIMESTAMP)",
            {"id": uuid4().hex, "rec": recomendacao_id, "user": legado},
        ),
        (
            "INSERT INTO audit_log "
            "(id, empresa_id, user_id, evento, detalhe, created_at) "
            "VALUES (:id, :empresa, :user, 'evt', NULL, CURRENT_TIMESTAMP)",
            {"id": uuid4().hex, "empresa": empresa_id, "user": legado},
        ),
        (
            "INSERT INTO item_correcao "
            "(id, empresa_id, tipo, alvo_chave, campo, valor_no_pedido, justificativa, "
            "fonte, status, decidido_por, created_at) "
            "VALUES (:id, :empresa, 'estoque', 'SKU-1', 'nome', 'A', 'j', 'manual', "
            "'aprovado', :user, CURRENT_TIMESTAMP)",
            {"id": uuid4().hex, "empresa": empresa_id, "user": legado},
        ),
    ]


def _semear_fk_legadas(
    engine: Engine, empresa_id: str, usuario_id: str, valor_fk: str
) -> None:
    """Grava empresa, usuário e uma linha por tabela com a FK no valor dado."""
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
                'INSERT INTO "user" (id, email, hashed_password, is_active, '
                "is_superuser, is_verified) "
                "VALUES (:id, 'u@a.com', 'x', TRUE, FALSE, TRUE)"
            ),
            {"id": usuario_id},
        )
        linhas = _linhas_fk_legadas(empresa_id, valor_fk, uuid4().hex, uuid4().hex)
        for sql, params in linhas:
            conn.execute(text(sql), params)


def _valor_fk(engine: Engine, tabela: str, coluna: str) -> str:
    """Lê o valor da coluna FK da única linha semeada, como texto."""
    with engine.connect() as conn:
        return str(conn.execute(text(f"SELECT {coluna} FROM {tabela}")).scalar_one())


def _contagem_join(engine: Engine, tabela: str, coluna: str) -> int:
    """Conta quantas linhas da tabela casam com ``user.id`` por JOIN direto."""
    with engine.connect() as conn:
        return conn.execute(
            text(f'SELECT COUNT(*) FROM {tabela} t JOIN "user" u ON t.{coluna} = u.id')
        ).scalar_one()


def test_migracao_normaliza_fk_user_para_guid(
    alembic_config: tuple[Config, str],
) -> None:
    cfg, db_url = alembic_config
    if _dialeto(db_url) != "sqlite":
        pytest.skip("dados legados de 32 caracteres sem hífen só existem no SQLite")
    command.upgrade(cfg, "c4a81f0d9e2b")
    engine = create_engine(db_url)
    empresa_id = uuid4().hex
    usuario_id = str(uuid4())
    legado = usuario_id.replace("-", "")
    _semear_fk_legadas(engine, empresa_id, usuario_id, legado)

    assert [_valor_fk(engine, t, c) for t, c in _FKS_USER] == [legado] * len(_FKS_USER)
    assert [_contagem_join(engine, t, c) for t, c in _FKS_USER] == [0] * len(_FKS_USER)

    command.upgrade(cfg, "head")

    assert [_valor_fk(engine, t, c) for t, c in _FKS_USER] == [usuario_id] * len(
        _FKS_USER
    )
    assert [_contagem_join(engine, t, c) for t, c in _FKS_USER] == [1] * len(_FKS_USER)

    command.downgrade(cfg, "c4a81f0d9e2b")

    assert [_valor_fk(engine, t, c) for t, c in _FKS_USER] == [legado] * len(_FKS_USER)
    assert [_contagem_join(engine, t, c) for t, c in _FKS_USER] == [0] * len(_FKS_USER)


def test_migracao_postgres_nao_altera_fk_user(
    alembic_config: tuple[Config, str],
) -> None:
    """No Postgres as colunas já são UUID nativo: a migração é no-op."""
    cfg, db_url = alembic_config
    if _dialeto(db_url) != "postgresql":
        pytest.skip("cenário de UUID nativo específico do Postgres")
    command.upgrade(cfg, "c4a81f0d9e2b")
    engine = create_engine(db_url)
    empresa_id = uuid4().hex
    usuario_id = str(uuid4())
    _semear_fk_legadas(engine, empresa_id, usuario_id, usuario_id)

    assert [_valor_fk(engine, t, c) for t, c in _FKS_USER] == [usuario_id] * len(
        _FKS_USER
    )
    assert [_contagem_join(engine, t, c) for t, c in _FKS_USER] == [1] * len(_FKS_USER)

    command.upgrade(cfg, "head")

    assert [_valor_fk(engine, t, c) for t, c in _FKS_USER] == [usuario_id] * len(
        _FKS_USER
    )
    assert [_contagem_join(engine, t, c) for t, c in _FKS_USER] == [1] * len(_FKS_USER)

    command.downgrade(cfg, "c4a81f0d9e2b")

    assert [_valor_fk(engine, t, c) for t, c in _FKS_USER] == [usuario_id] * len(
        _FKS_USER
    )
    assert [_contagem_join(engine, t, c) for t, c in _FKS_USER] == [1] * len(_FKS_USER)


_REV_QUOTA = "f1a2b3c4d5e6"
_REV_EMAIL_CI = "f2b3c4d5e6f7"
_REV_RETENCAO = "f3c4d5e6f7a8"


def _semear_usuarios(engine: Engine, emails: list[str]) -> None:
    """Grava usuários com os e-mails dados (semeadura bruta para migrações)."""
    with engine.begin() as conn:
        for email in emails:
            conn.execute(
                text(
                    'INSERT INTO "user" (id, email, hashed_password, is_active, '
                    "is_superuser, is_verified) "
                    "VALUES (:id, :email, 'x', TRUE, FALSE, TRUE)"
                ),
                {"id": str(uuid4()), "email": email},
            )


def _tem_indice_email_ci(engine: Engine) -> bool:
    """Presença do índice funcional no catálogo (inspetor pula expressões)."""
    if engine.dialect.name == "sqlite":
        stmt = text(
            "SELECT count(*) FROM sqlite_master "
            "WHERE type = 'index' AND name = 'uq_user_email_ci'"
        )
    else:
        stmt = text(
            "SELECT count(*) FROM pg_indexes WHERE indexname = 'uq_user_email_ci'"
        )
    with engine.connect() as conn:
        return bool(conn.execute(stmt).scalar_one())


def test_migracao_aborta_com_duplicatas_de_email(
    alembic_config: tuple[Config, str],
) -> None:
    """E-mails case-divergentes abortam o upgrade listando conflitos (IDT-02)."""
    cfg, db_url = alembic_config
    command.upgrade(cfg, _REV_QUOTA)
    engine = create_engine(db_url)
    _semear_usuarios(engine, ["Ana@X.COM", "ana@x.com"])

    with pytest.raises(RuntimeError, match="ana@x.com"):
        command.upgrade(cfg, "head")


def test_migracao_email_ci_indice_round_trip(
    alembic_config: tuple[Config, str],
) -> None:
    """Sem duplicatas: índice nasce, recusa colisão e some no downgrade (IDT-02)."""
    cfg, db_url = alembic_config
    command.upgrade(cfg, "head")
    engine = create_engine(db_url)

    assert _tem_indice_email_ci(engine)

    _semear_usuarios(engine, ["ana@x.com"])
    with pytest.raises(IntegrityError):
        _semear_usuarios(engine, ["Ana@X.COM"])

    command.downgrade(cfg, _REV_QUOTA)

    assert not _tem_indice_email_ci(engine)
    _semear_usuarios(engine, ["Ana@X.COM"])


def _tem_constraint_retention(engine: Engine) -> bool:
    """Presença da check constraint de retenção no catálogo do dialeto."""
    checks = inspect(engine).get_check_constraints("empresa")
    return "ck_empresa_retention_positiva" in {c["name"] for c in checks}


def _semear_empresa_retention(engine: Engine, retention_days: int | None) -> None:
    """Grava uma empresa com o prazo dado (semeadura bruta para migrações)."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO empresa (id, nome, retention_days, created_at) "
                "VALUES (:id, 'A', :prazo, CURRENT_TIMESTAMP)"
            ),
            {"id": str(uuid4()), "prazo": retention_days},
        )


def test_migracao_retention_constraint_round_trip(
    alembic_config: tuple[Config, str],
) -> None:
    """A constraint nasce no upgrade, recusa 0 e some no downgrade (PII-04)."""
    cfg, db_url = alembic_config
    command.upgrade(cfg, _REV_EMAIL_CI)

    inspetor = inspect(create_engine(db_url))
    antes = {c["name"] for c in inspetor.get_check_constraints("empresa")}
    assert "ck_empresa_retention_positiva" not in antes

    command.upgrade(cfg, "head")

    engine = create_engine(db_url)
    assert _tem_constraint_retention(engine)
    with pytest.raises(IntegrityError):
        _semear_empresa_retention(engine, 0)

    command.downgrade(cfg, _REV_EMAIL_CI)

    assert not _tem_constraint_retention(engine)
    _semear_empresa_retention(engine, 0)


_REV_HISTORICO = "f4d5e6f7a8b9"


def _semear_pai_de_conversa(engine: Engine) -> tuple[str, str]:
    """Grava empresa e usuário pais das conversas da migração T5."""
    empresa_id = uuid4().hex
    usuario_id = str(uuid4())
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
                'INSERT INTO "user" (id, email, hashed_password, is_active, '
                "is_superuser, is_verified) "
                "VALUES (:id, 'a@x.com', 'x', TRUE, FALSE, TRUE)"
            ),
            {"id": usuario_id},
        )
    return empresa_id, usuario_id


def _semear_conversa_do_par(engine: Engine, empresa_id: str, usuario_id: str) -> str:
    """Grava uma conversa do par dado (semeadura bruta) e devolve o id."""
    id_conversa = uuid4().hex
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO conversation (id, empresa_id, user_id, created_at) "
                "VALUES (:id, :empresa, :usuario, CURRENT_TIMESTAMP)"
            ),
            {"id": id_conversa, "empresa": empresa_id, "usuario": usuario_id},
        )
    return id_conversa


def _tem_constraint_conversa(engine: Engine) -> bool:
    """Presença da constraint única de conversa no catálogo do dialeto."""
    unicas = inspect(engine).get_unique_constraints("conversation")
    return "uq_conversation_empresa_user" in {u["name"] for u in unicas}


def test_migracao_aborta_com_conversas_duplicadas(
    alembic_config: tuple[Config, str],
) -> None:
    """Pares (empresa, usuário) duplicados abortam o upgrade listando ids (I-9).

    EDG-09: TODOS os ids das linhas conflitantes (plural) constam na mensagem.
    """
    cfg, db_url = alembic_config
    command.upgrade(cfg, _REV_RETENCAO)
    engine = create_engine(db_url)
    empresa_id, usuario_id = _semear_pai_de_conversa(engine)
    primeira = _semear_conversa_do_par(engine, empresa_id, usuario_id)
    segunda = _semear_conversa_do_par(engine, empresa_id, usuario_id)

    with pytest.raises(RuntimeError) as erro:
        command.upgrade(cfg, _REV_HISTORICO)
    assert primeira in str(erro.value)
    assert segunda in str(erro.value)


def test_migracao_conversa_unica_round_trip(
    alembic_config: tuple[Config, str],
) -> None:
    """Sem duplicatas: constraint nasce, recusa par repetido e some no downgrade.

    HST-02/I-9.
    """
    cfg, db_url = alembic_config
    command.upgrade(cfg, _REV_RETENCAO)
    engine = create_engine(db_url)
    empresa_id, usuario_id = _semear_pai_de_conversa(engine)
    _semear_conversa_do_par(engine, empresa_id, usuario_id)

    command.upgrade(cfg, _REV_HISTORICO)

    assert _tem_constraint_conversa(engine)
    with pytest.raises(IntegrityError):
        _semear_conversa_do_par(engine, empresa_id, usuario_id)

    command.downgrade(cfg, _REV_RETENCAO)

    assert not _tem_constraint_conversa(create_engine(db_url))
    _semear_conversa_do_par(engine, empresa_id, usuario_id)


def test_migracao_quota_da_empresa_coluna(alembic_config: tuple[Config, str]) -> None:
    """A coluna de quota nasce no upgrade, aceita NULL e some no downgrade (QUO-04)."""
    cfg, db_url = alembic_config
    command.upgrade(cfg, "e8a1c5d9f3b7")

    antes = {c["name"] for c in inspect(create_engine(db_url)).get_columns("empresa")}
    assert "token_quota_mensal" not in antes

    command.upgrade(cfg, "head")

    engine = create_engine(db_url)
    depois = {c["name"] for c in inspect(engine).get_columns("empresa")}
    assert "token_quota_mensal" in depois

    empresa_com_quota = uuid4().hex
    empresa_sem_quota = uuid4().hex
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO empresa (id, nome, token_quota_mensal, retention_days, "
                "created_at) VALUES (:id, 'ComQuota', 500, NULL, CURRENT_TIMESTAMP)"
            ),
            {"id": empresa_com_quota},
        )
        conn.execute(
            text(
                "INSERT INTO empresa (id, nome, retention_days, created_at) "
                "VALUES (:id, 'SemQuota', NULL, CURRENT_TIMESTAMP)"
            ),
            {"id": empresa_sem_quota},
        )
        lidas = dict(
            conn.execute(text("SELECT nome, token_quota_mensal FROM empresa")).all()
        )
    assert lidas["ComQuota"] == 500
    assert lidas["SemQuota"] is None

    command.downgrade(cfg, "e8a1c5d9f3b7")

    sem_coluna = {
        c["name"] for c in inspect(create_engine(db_url)).get_columns("empresa")
    }
    assert "token_quota_mensal" not in sem_coluna


def test_convite_tem_tabela_e_upgrade_downgrade_simetricos(
    alembic_config: tuple[Config, str],
) -> None:
    """A tabela ``convite`` nasce no head e desaparece no downgrade (round-trip)."""
    cfg, db_url = alembic_config
    command.upgrade(cfg, "head")

    inspetor = inspect(create_engine(db_url))
    assert "convite" in inspetor.get_table_names()
    colunas = {coluna["name"] for coluna in inspetor.get_columns("convite")}
    assert {
        "id",
        "empresa_id",
        "email",
        "papel",
        "token_hash",
        "expira_em",
        "usado_em",
        "created_at",
    } <= colunas
    indices = {
        idx["name"]: set(idx["column_names"]) for idx in inspetor.get_indexes("convite")
    }
    assert indices["ix_convite_empresa"] == {"empresa_id"}

    command.downgrade(cfg, "d5e6f8a2b7c4")

    assert "convite" not in inspect(create_engine(db_url)).get_table_names()

    command.upgrade(cfg, "head")

    assert "convite" in inspect(create_engine(db_url)).get_table_names()


def test_downgrade_base_remove_tabelas(alembic_config: tuple[Config, str]) -> None:
    cfg, db_url = alembic_config
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")

    tabelas = set(inspect(create_engine(db_url)).get_table_names())
    assert "empresa" not in tabelas
    assert "item_correcao" not in tabelas
    assert "catalogo_historico" not in tabelas


_REV_TEXT = "b7d2e9a4f108"
_CONTEUDO_LONGO = "x" * 5000
_COLUNAS_TEXT = (
    ("message", "conteudo_redigido"),
    ("recommendation", "texto"),
)


def _semear_conversa(engine: Engine) -> None:
    """Grava empresa, usuário, conversa e uma linha curta em message/recommendation."""
    empresa_id = uuid4().hex
    usuario_id = str(uuid4())
    conversa_id = uuid4().hex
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
                'INSERT INTO "user" (id, email, hashed_password, is_active, '
                "is_superuser, is_verified) "
                "VALUES (:id, 'u@a.com', 'x', TRUE, FALSE, TRUE)"
            ),
            {"id": usuario_id},
        )
        conn.execute(
            text(
                "INSERT INTO conversation (id, empresa_id, user_id, created_at) "
                "VALUES (:id, :empresa, :user, CURRENT_TIMESTAMP)"
            ),
            {"id": conversa_id, "empresa": empresa_id, "user": usuario_id},
        )
        conn.execute(
            text(
                "INSERT INTO message (id, conversation_id, papel, conteudo_redigido, "
                "created_at) VALUES (:id, :conversa, 'user', 'oi', CURRENT_TIMESTAMP)"
            ),
            {"id": uuid4().hex, "conversa": conversa_id},
        )
        conn.execute(
            text(
                "INSERT INTO recommendation "
                "(id, conversation_id, dominio, texto, justificativa, fontes, "
                "created_at) "
                "VALUES (:id, :conversa, 'transporte', 't', 'j', NULL, "
                "CURRENT_TIMESTAMP)"
            ),
            {"id": uuid4().hex, "conversa": conversa_id},
        )


def _gravar(engine: Engine, tabela: str, coluna: str, conteudo: str) -> None:
    """Grava ``conteudo`` na coluna da tabela (única linha semeada)."""
    with engine.begin() as conn:
        conn.execute(
            text(f"UPDATE {tabela} SET {coluna} = :conteudo"),
            {"conteudo": conteudo},
        )


def _ler(engine: Engine, tabela: str, coluna: str) -> str:
    """Lê o conteúdo da coluna da única linha semeada."""
    with engine.connect() as conn:
        return str(conn.execute(text(f"SELECT {coluna} FROM {tabela}")).scalar_one())


def _tipo_coluna(engine: Engine, tabela: str, coluna: str) -> str:
    """Tipo declarado da coluna conforme o inspetor do dialeto em uso."""
    colunas = {c["name"]: c for c in inspect(engine).get_columns(tabela)}
    return str(colunas[coluna]["type"])


def _indices(engine: Engine, tabela: str) -> dict[str, set[str]]:
    """Índices da tabela: nome -> conjunto de colunas cobertas."""
    return {
        idx["name"]: set(idx["column_names"])
        for idx in inspect(engine).get_indexes(tabela)
    }


def test_migracao_conteudo_para_text(alembic_config: tuple[Config, str]) -> None:
    """Colunas de conteúdo passam a aceitar texto além de 4000 chars (e voltam)."""
    cfg, db_url = alembic_config
    command.upgrade(cfg, _REV_TEXT)
    engine = create_engine(db_url)
    _semear_conversa(engine)

    command.upgrade(cfg, "head")

    for tabela, coluna in _COLUNAS_TEXT:
        _gravar(engine, tabela, coluna, _CONTEUDO_LONGO)
    for tabela, coluna in _COLUNAS_TEXT:
        assert len(_ler(engine, tabela, coluna)) == len(_CONTEUDO_LONGO)
    for tabela, coluna in _COLUNAS_TEXT:
        assert "TEXT" in _tipo_coluna(engine, tabela, coluna).upper()
    assert _indices(engine, "message")["ix_message_conversa_criado"] == {
        "conversation_id",
        "created_at",
    }
    assert _indices(engine, "recommendation")["ix_recommendation_conversa_criado"] == {
        "conversation_id",
        "created_at",
    }

    for tabela, coluna in _COLUNAS_TEXT:
        _gravar(engine, tabela, coluna, "curto")
    command.downgrade(cfg, _REV_TEXT)

    for tabela, coluna in _COLUNAS_TEXT:
        assert "VARCHAR" in _tipo_coluna(engine, tabela, coluna).upper()
        assert _ler(engine, tabela, coluna) == "curto"
    for tabela in ("message", "recommendation"):
        assert all(not nome.startswith("ix_") for nome in _indices(engine, tabela))
