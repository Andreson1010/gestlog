"""Dependências compartilhadas das rotas web (sessão síncrona por request)."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from gestlog.config import get_settings
from gestlog.db.session import build_engine, build_session_factory


@lru_cache(maxsize=1)
def _get_sync_engine() -> Engine:
    """Retorna (e memoiza) o engine síncrono usado pelo fluxo de importação."""
    return build_engine(get_settings())


@lru_cache(maxsize=1)
def _get_sync_factory() -> sessionmaker[Session]:
    """Retorna (e memoiza) a fábrica de sessões síncronas de importação."""
    return build_session_factory(_get_sync_engine())


def get_sync_session() -> Iterator[Session]:
    """Fornece uma sessão síncrona por requisição para a importação."""
    with _get_sync_factory()() as session:
        yield session
