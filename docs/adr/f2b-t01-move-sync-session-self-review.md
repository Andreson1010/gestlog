# ADR: f2b-t01-move-sync-session

## 1. Contexto & Objetivo

Desde a F1, a dependência que fornece a sessão síncrona de banco para as rotas web —
`get_sync_session`, com sua cadeia memoizada `_get_sync_engine`/`_get_sync_factory` —
morava em `src/gestlog/web/ingestion_ui.py`, o módulo de UI do fluxo de importação. Ela
nasceu ali porque o primeiro consumidor foi o upload de planilhas; mas, a cada tela que
precisava de banco síncrono (chat, KPIs, relatórios, feedback, correções), o código era
obrigado a importar de dentro do módulo do *outro* recurso. O efeito prático era um
acoplamento lateral entre features da mesma camada: `correcoes.py` dependia de
`ingestion_ui.py` não por lógica de negócio, e sim por conveniência de onde a função
havia sido escrita primeiro. Esse é o tipo de dívida que não quebra nada hoje e cobra
juros depois — a F2b, que vai adicionar escritas via copiloto em cima de `correcoes/`,
tornaria esse acoplamento ainda mais difícil de desfazer. O épico registrou a quitação
como requisito próprio (F2B-27, derivado das notas de planejamento do ROADMAP F2b).

O objetivo da T1 é, portanto, puramente estrutural: mover `get_sync_session` para um
módulo novo, `src/gestlog/web/deps.py`, e atualizar os sete consumidores mais o reexport
de `web/__init__.py` — **sem nenhuma mudança de comportamento**. O ganho para o produto
é indireto, mas real: as features de escrita da F2b (captura, execução e UI de
ação — T9–T15 do `tasks.md`) herdam uma base
web onde a dependência de sessão é um utilitário compartilhado de camada, e não um
subproduto do histórico de importação. O desafio arquitetural central é o oposto do
usual: provar que *nada mudou* — zero regressão, zero teste ajustado, zero API quebrada —
num refactor cujo valor está inteiramente na forma, não no efeito.

## 2. Decisões de Arquitetura

**1. `web/deps.py` é o lugar certo porque o que ali mora não é feature, é infraestrutura
de rota — e a convenção FastAPI já dá nome a isso.**

O FastAPI organiza dependências compartilhadas (`Depends`) em módulos `deps` por
convenção da comunidade, e a função cumpre exatamente esse papel: `get_sync_session()`
é um gerador que fornece uma `Session` por requisição via
`with _get_sync_factory()() as session` — o corpo (três linhas) foi movido **verbatim**,
preservando a memoização (`@lru_cache(maxsize=1)` na engine e na fábrica, na mesma
ordem de composição: `build_engine(get_settings())` → `build_session_factory(engine)`).
A camada continua respeitando as fronteiras do repositório: `deps.py` vive em `apps`
(`web/`), não escreve SQL — ele apenas compõe `build_engine`/`build_session_factory`
de `gestlog.db.session` (`libs`), que é a única porta de acesso ao banco. Não há ciclo
de import: `deps.py` importa só de `config` e `db.session`, nunca de outro módulo `web`,
o que o torna o ponto mais baixo da camada — exatamente o que uma dependência
transversal precisa ser. A alternativa de colocá-lo em `web/session.py` ou na raiz do
pacote foi descartada: `deps` é o nome que qualquer desenvolvedor FastAPI procura
primeiro, e a sessão é dependência de rota, não config de aplicação.

**2. O reexport em `web/__init__.py` preserva a API pública e deixa um único caminho de
import — sem shim de compat sobrando.**

Todos os consumidores importam a função via `from gestlog.web.deps import
get_sync_session` (correcoes, chat, chat_ui, feedback, ingestion_ui, kpis, relatorios) e
os testes via reexport `from gestlog.web import ..., get_sync_session` — mantido em
`__all__` com a entrada `ingestion_ui` enxuta para `create_ingestion_router`. A spec da
T1 pede explicitamente "sem reexport de compat sobrando", e isso foi verificado por
busca: **nenhum** arquivo continua importando `gestlog.web.ingestion_ui.get_sync_session`;
o caminho antigo deixa de existir em vez de ser mantido como alias morto. O efeito
prático é que os *overrides* de teste (`aplicacao.dependency_overrides[get_sync_session]
= _override_sync_session`, presentes nas suítes web e de aceitação) continuam funcionando
sem edição nenhuma — eles interceptam a dependência no ponto de injeção do FastAPI, não
no módulo de definição, então a movimentação é invisível para os testes.

**3. Movimento verbatim como critério de correção: a prova de zero comportamento é a
suíte inteira verde sem um único teste tocado.**

Refactor de movimentação tem um modo de falha próprio: a "melhorinha" escondida — um
default novo, uma ordem de memoização trocada, um import removido que ainda era usado.
A mitigação foi copiar o corpo intacto (mesmos docstrings, mesma assinatura
`Iterator[Session]`, mesmo `lru_cache`), remover de `ingestion_ui.py` **todos** os
imports que ficaram órfãos (`Iterator`, `lru_cache`, `Engine`, `sessionmaker`,
`get_settings`, `build_engine`, `build_session_factory`) mantendo só os vivos
(`Session`, `Annotated`), e deixar os gates provarem a equivalência: 163 testes web e a
suíte completa de 693 passam **sem que nenhum teste tenha sido editado ou removido**.
A contagem idêntica à anterior ao PR é a evidência de que o "Done when" de
"suíte web íntegra" foi cumprido à letra.

## 3. Concessões e Escolhas Práticas (Trade-offs)

* **Docstrings dos helpers ainda falam em "fluxo de importação".** Os textos de
  `_get_sync_engine`/`_get_sync_factory`/`get_sync_session` foram herdados de quando a
  função servia só ao upload e hoje a dependência alimenta sete módulos. Manteve-se o
  corpo verbatim porque a spec da T1 fixa "movida, sem mudança de corpo" — a renomeação
  de textos seria uma segunda decisão misturada num refactor cujo mérito é ser
  invisível. O docstring do **módulo** novo ("Dependências compartilhadas das rotas web")
  contextualiza corretamente o escopo atual; o ajuste fino dos docstrings internos pode
  acompanhar a primeira task que extender o arquivo (T13+).
* **`lru_cache` singleton em vez de `app.state`.** O engine/fábrica continuam
  memorizados no módulo, não no ciclo de vida da aplicação FastAPI. É o padrão
  pré-existente, preservado de propósito: trocar para `app.state` mudaria o modo de
  teste de todos os consumidores e sairia do escopo de dívida da F2B-27. O mecanismo é
  seguro para o uso atual (settings imutáveis em runtime, sessão descartada por request
  pelo `with`).
* **Arquivo novo em vez de módulo de utilitários generalista.** `deps.py` nasce com
  30 linhas e uma família de funções. Poderia-se argumentar por um `web/common.py`
  multiuso, mas a fronteira única e nomeada facilita exatamente a evolução esperada na
  F2b (dependências de escrita/auditoria podem morar ali), sem espalhar por vários
  arquivos de conveniência.

## 4. O que vem a seguir (Roadmap Imediato)

* **T2 (Migração de colunas):** adiciona `origem`/`ferramenta`/`parametros` em
  `item_correcao` — base de dados para a trilha de origem do copiloto; não depende de T1.
* **T14 (fila e histórico web para itens de ação):** consome as colunas da T2 nas
  telas de correções, apoiada na sessão agora importada de `web/deps.py` — a primeira
  consumidora direta do novo endereçamento, sem acoplamento a `ingestion_ui`.

## 5. Validação de Qualidade e Segurança

* **Garantias de negócio/privacidade:** nenhum caminho de dado mudou — a mesma sessão
  síncrona (com o mesmo isolamento por empresa feito nas rotas) atende as mesmas
  requisições. Nenhum consumidor novo, nenhum reexport de compat remanescente; a API
  pública de `gestlog.web` permanece idêntica (`get_sync_session` presente em `__all__`).
* **Cobertura e testes automatizados (re-rodados neste self-review, via WSL):**
  gate focado `uv run pytest tests/web --no-cov -q` → **163 passed**; suíte completa
  `uv run pytest -q` → **693 passed, 3 skipped, 99,08% de cobertura** (gate de 80%
  atendido), contagem idêntica à do PR — nenhum teste removido ou alterado.
* **Padrões de qualidade:** `uv run ruff check src/ tests/ alembic/` → *All checks
  passed!*; `uv run black --check src/ tests/ alembic/` → *158 files would be left
  unchanged*. `from __future__ import annotations` presente no módulo novo; docstrings
  em português; sem comentários fora de docstrings; funções muito abaixo do teto de 50
  linhas; imports ordenados (isort) em todos os sete arquivos tocados.
