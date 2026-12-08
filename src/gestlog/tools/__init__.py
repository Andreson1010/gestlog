"""Ferramentas de domínio expostas aos agentes especialistas.

Os ``TOOLS`` de domínio reexportados são os mocks determinísticos, exclusivos
do REPL read-only (``cli.py``; decisão 6/F2B-26): nenhuma tool de ação do
AD-010 entra neles — tools de ação do copiloto web vêm das fábricas por tenant
(T6–T8). ``COMMON_TOOLS`` reexporta ``enviar_resposta_logistica``, que apenas
compõe a resposta (sem envio externo) e atende REPL e copiloto web.
"""

from __future__ import annotations

from gestlog.tools.common import COMMON_TOOLS
from gestlog.tools.inventory import TOOLS as INVENTORY_TOOLS
from gestlog.tools.suppliers import TOOLS as SUPPLIER_TOOLS
from gestlog.tools.transport import TOOLS as TRANSPORT_TOOLS

__all__ = ["COMMON_TOOLS", "INVENTORY_TOOLS", "SUPPLIER_TOOLS", "TRANSPORT_TOOLS"]
